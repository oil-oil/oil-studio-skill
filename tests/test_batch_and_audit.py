import json
from pathlib import Path
import struct
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
import zlib

SCRIPTS = Path(__file__).resolve().parents[1] / "oil-studio/scripts"
sys.path.insert(0, str(SCRIPTS))

import audit_project
import batch_record
import record_playbook_support as support


def write_tiny_png(path: Path, width: int = 16, height: int = 12, rgb: tuple[int, int, int] = (40, 120, 200)) -> None:
    """Write a minimal valid RGB PNG without requiring third-party libraries."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    row = b"\x00" + bytes(rgb) * width
    raw = row * height
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


class AuditProjectTests(unittest.TestCase):
    def test_audit_from_context_and_settings_clean_pass(self):
        context = {
            "title": "Demo",
            "projectFingerprint": "pf-1",
            "output": {"durationMs": 12000},
            "slices": [{"sourceStartMs": 0, "sourceEndMs": 12000, "outputStartMs": 0, "outputEndMs": 12000}],
            "zooms": [
                {"id": "z1", "sourceStartMs": 1000, "sourceEndMs": 4000, "level": 1.2, "origin": "user", "visible": True},
                {"id": "z2", "sourceStartMs": 7000, "sourceEndMs": 10000, "level": 1.2, "origin": "user", "visible": True},
            ],
            "activity": [{"kind": "click"}, {"kind": "scroll"}],
            "screenGaps": [],
        }
        settings = {"settings": {"style": {"canvasAspect": {"x": 4, "y": 3}, "pointerClickVisible": True}, "subtitles": {"enabled": True}}}
        result = audit_project.audit_from_context_and_settings(Path("/tmp/demo.oilstudio"), context, settings)
        self.assertTrue(result["passed"])
        self.assertEqual(result["outputDurationMs"], 12000.0)
        self.assertEqual(result["issues"], [])
        self.assertEqual(result["zooms"]["visibleCount"], 2)
        self.assertIsNone(result["mixedDisplayVoiceOver"])
        self.assertIsNone(result["subtitles"]["count"])
        self.assertIsNone(result["subtitles"]["chapterCount"])

    def test_audit_separates_advisory_warnings_from_errors_and_strict_mode(self):
        context = {
            "title": "Noisy",
            "projectFingerprint": "pf-2",
            "output": {"durationMs": 10000},
            "slices": [{"sourceStartMs": 0, "sourceEndMs": 10000, "outputStartMs": 0, "outputEndMs": 10000}],
            "zooms": [
                {"id": "z1", "sourceStartMs": 500, "sourceEndMs": 4000, "level": 1.4, "origin": "recorded", "visible": True},
                {"id": "z2", "sourceStartMs": 1000, "sourceEndMs": 1800, "level": 1.2, "origin": "user", "visible": True},
                {"id": "z3", "sourceStartMs": 4500, "sourceEndMs": 6500, "level": 1.2, "origin": "user", "visible": True},
            ],
            "activity": [],
            "screenGaps": [],
        }
        settings = {"settings": {"style": {}, "subtitles": {}}}
        advisory = audit_project.audit_from_context_and_settings(Path("/tmp/noisy.oilstudio"), context, settings, max_zoom=1.25)
        self.assertTrue(advisory["passed"], "Advisory zoom warnings should not fail non-strict audit")
        codes = {issue["code"] for issue in advisory["issues"]}
        self.assertEqual(codes, {"zoom_exceeds_limit", "rapid_zoom_transition", "short_zoom"})
        pairs = {(item["firstId"], item["secondId"]) for item in advisory["zooms"]["rapidTransitions"]}
        self.assertIn(("z1", "z3"), pairs, "Nested z2 must not mask rapid transition between enclosing z1 and z3")

        strict = audit_project.audit_from_context_and_settings(Path("/tmp/noisy.oilstudio"), context, settings, max_zoom=1.25, strict=True)
        self.assertFalse(strict["passed"])

        context["screenGaps"] = [{"outputStartMs": 8000, "outputEndMs": 9000}]
        with_gap = audit_project.audit_from_context_and_settings(Path("/tmp/noisy.oilstudio"), context, settings, max_zoom=1.25)
        self.assertFalse(with_gap["passed"], "Hard structural screen_gaps_remaining must fail even without --strict")

    def test_audit_projects_voice_over_zooms_via_screen_clips(self):
        context = {
            "title": "VO",
            "voiceOver": True,
            "output": {"durationMs": 20000},
            "slices": [{"sourceStartMs": 0, "sourceEndMs": 20000, "outputStartMs": 0, "outputEndMs": 20000}],
            "screenClips": [{"sourceStartMs": 500000, "sourceEndMs": 505000, "outputStartMs": 10000, "outputEndMs": 15000}],
            "zooms": [{"id": "zv", "sourceStartMs": 501000, "sourceEndMs": 503000, "level": 1.4, "origin": "user", "visible": True}],
            "activity": [],
            "screenGaps": [],
        }
        settings = {"settings": {"style": {}, "subtitles": {}}}
        res = audit_project.audit_from_context_and_settings(Path("/tmp/vo.oilstudio"), context, settings, max_zoom=1.25)
        self.assertEqual(res["zooms"]["overLimit"][0]["outputStartMs"], 11000.0)
        self.assertEqual(res["zooms"]["overLimit"][0]["outputEndMs"], 13000.0)

    def test_audit_project_metadata_native_vs_fallback_and_package_guard(self):
        calls = []

        def fake_native(cli, *args):
            calls.append(args)
            return {"ok": True, "passed": True, "issues": [], "outputDurationMs": 5000}

        native = audit_project.audit_project_metadata(
            Path("/tmp/a.oilstudio"), max_zoom=1.2, min_zoom_gap_ms=2000, min_zoom_duration_ms=1200,
            strict=True, use_native_audit=True, runner=fake_native,
        )
        self.assertTrue(native["passed"])
        self.assertIn("--min-zoom-duration-ms", calls[0])
        self.assertIn("--strict", calls[0])

        with self.assertRaises(ValueError):
            support.require_outside_project(Path("/tmp/demo.oilstudio/report.json"))

        # When native audit lacks --min-zoom-duration-ms, default threshold must not pass that unsupported flag.
        partial_calls = []

        def fake_partial(cli, *args):
            partial_calls.append(args)
            return {"ok": True, "passed": True, "issues": [], "outputDurationMs": 5000}

        audit_project.audit_project_metadata(
            Path("/tmp/a.oilstudio"),
            native_capabilities={"audit": True, "min_zoom_duration_ms": False, "strict": False},
            runner=fake_partial,
        )
        self.assertNotIn("--min-zoom-duration-ms", partial_calls[0])
        self.assertNotIn("--strict", partial_calls[0])

    def test_transitions_strips_custom_offsets_and_shards(self):
        with tempfile.TemporaryDirectory() as directory:
            rp = Path(directory) / "report.json"
            rp.write_text(json.dumps({
                "screenClip": {"outputStartMs": 10000},
                "timedActions": [
                    {"beat": "b1", "atMs": 500, "declaredMs": 520},
                    {"beat": "b2", "atMs": 2000, "declaredMs": None},
                ],
            }), encoding="utf-8")
            self.assertEqual(audit_project.transitions_from_playbook_report(rp), [10520.0, 12000.0])
            self.assertEqual(audit_project.parse_offsets_arg("-200, 0, 500"), (-200, 0, 500))

            strip_dir = Path(directory) / "strips"
            extracted = []

            def fake_frame(cli, *args):
                out_path = Path(args[args.index("--out") + 1])
                extracted.append(float(args[args.index("--output-ms") + 1]))
                write_tiny_png(out_path)
                return {"ok": True}

            strips = audit_project.generate_transition_strips(
                Path("/tmp/demo.oilstudio"),
                [2000.0, 6000.0],
                strip_dir,
                duration_ms=10000.0,
                offsets_ms=(-200, 400),
                workers=2,
                runner=fake_frame,
            )
            self.assertEqual(len(extracted), 4)
            self.assertEqual(len(strips), 2)
            utterances = [
                {"outputStartMs": 1000, "outputEndMs": 3000, "text": "Open settings panel"},
                {"outputStartMs": 5500, "outputEndMs": 7000, "text": "Export the deck"},
            ]
            shards = audit_project.build_review_shards(strips, utterances, shard_count=2)
            self.assertEqual(len(shards), 2)
            self.assertEqual(shards[0]["items"][0]["spokenContext"], "Open settings panel")
            self.assertEqual(shards[1]["items"][0]["spokenContext"], "Export the deck")


class BatchRecordTests(unittest.TestCase):
    def make_minimal_playbook(self, url: str = "https://example.com/", extra_settings=None) -> dict:
        book = {
            "source": {"title": "Example"},
            "beats": [{"id": "b1", "actions": [{"action": "open", "url": url}]}],
        }
        if extra_settings:
            book["settings"] = extra_settings
        return book

    def test_default_without_profile_preserves_auto_zoom_and_click_ripples_and_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "shot1.json").write_text(json.dumps(self.make_minimal_playbook(
                extra_settings={"style": {"canvasAspect": {"x": 4, "y": 3}, "defaultZoomLevel": 1.25}}
            )), encoding="utf-8")
            resolved_default = batch_record.resolve_shot_playbook(
                root, {}, {"id": "s1", "playbook": "shot1.json", "settings": {"style": {"defaultZoomLevel": 1.18}}}
            )
            self.assertNotIn("autoZoom", resolved_default, "Omitting profile must not force autoZoom off")
            self.assertNotEqual(resolved_default["settings"]["style"].get("pointerClickVisible"), False)
            self.assertEqual(resolved_default["settings"]["style"]["defaultZoomLevel"], 1.18,
                "Per-shot settings must override playbook settings")
            self.assertEqual(resolved_default["settings"]["style"]["canvasAspect"], {"x": 4, "y": 3})

            # Explicit balanced profile keeps auto-zoom and click ripples enabled.
            resolved_balanced = batch_record.resolve_shot_playbook(
                root, {"profile": "balanced"}, {"id": "s1", "playbook": "shot1.json"}
            )
            self.assertEqual(resolved_balanced["autoZoom"], "replace")
            self.assertTrue(resolved_balanced["settings"]["style"]["pointerClickVisible"])

    def test_validation_blocks_path_traversal_duplicates_and_unapproved_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "shot1.json").write_text(json.dumps(self.make_minimal_playbook()), encoding="utf-8")

            bad_id = root / "bad_id.json"
            bad_id.write_text(json.dumps({"shots": [{"id": "../escape", "playbook": "shot1.json"}]}), encoding="utf-8")
            with self.assertRaises(batch_record.BatchRecordError):
                batch_record.load_manifest(bad_id)

            dup_export = root / "dup.json"
            dup_export.write_text(json.dumps({
                "shots": [
                    {"id": "s1", "playbook": "shot1.json", "exportOut": "same.mp4"},
                    {"id": "s2", "playbook": "shot1.json", "exportOut": "same.mp4"},
                ],
            }), encoding="utf-8")
            with self.assertRaises(batch_record.BatchRecordError):
                batch_record.run_batch(dup_export, dry_run=True)

            existing = root / "existing.mp4"
            existing.write_bytes(b"old")
            ow_manifest = root / "ow.json"
            ow_manifest.write_text(json.dumps({
                "shots": [{"id": "s1", "playbook": "shot1.json", "exportOut": "existing.mp4"}]
            }), encoding="utf-8")
            with self.assertRaises(batch_record.BatchRecordError):
                batch_record.run_batch(ow_manifest, dry_run=True, overwrite=False)
            self.assertTrue(batch_record.run_batch(ow_manifest, dry_run=True, overwrite=True)["ok"])

    def test_producer_consumer_overlaps_capture_and_bounds_export_concurrency(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for idx in (1, 2):
                (root / f"shot{idx}.json").write_text(
                    json.dumps(self.make_minimal_playbook(f"https://example.com/{idx}")), encoding="utf-8"
                )
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "defaults": {"profile": "balanced"},
                "shots": [
                    {"id": "s1", "playbook": "shot1.json", "exportOut": "out1.mp4"},
                    {"id": "s2", "playbook": "shot2.json", "exportOut": "out2.mp4"},
                ],
            }), encoding="utf-8")

            s1_post_started = threading.Event()
            s2_record_started = threading.Event()
            overlap_observed = {"yes": False}
            export_lock = threading.Lock()
            active_exports = {"current": 0, "max": 0}

            def fake_record(pb_file: Path, report_file: Path, cli: str) -> dict:
                shot_id = pb_file.name.split(".")[0]
                if shot_id == "s2":
                    s1_post_started.wait(timeout=2.0)
                    s2_record_started.set()
                proj = root / f"{shot_id}.oilstudio"
                proj.mkdir(exist_ok=True)
                return {"ok": True, "project": str(proj), "recordingDurationMs": 3000}

            def fake_cli(cli: str, *args, **kwargs) -> dict:
                if args[0] == "audit":
                    if "s1.oilstudio" in args[1]:
                        s1_post_started.set()
                        if s2_record_started.wait(timeout=2.0):
                            overlap_observed["yes"] = True
                    return {"ok": True, "passed": True, "issues": [], "outputDurationMs": 3000}
                if args[0] == "export":
                    self.assertNotIn("--overwrite", args, "export must not pass --overwrite unless enabled")
                    with export_lock:
                        active_exports["current"] += 1
                        active_exports["max"] = max(active_exports["max"], active_exports["current"])
                    time.sleep(0.08)
                    out_path = Path(args[args.index("--out") + 1])
                    self.assertEqual(out_path.parent, root.resolve(), "Relative exportOut must resolve against manifest_dir")
                    out_path.write_bytes(b"mp4")
                    with export_lock:
                        active_exports["current"] -= 1
                    return {"ok": True, "path": str(out_path)}
                raise AssertionError(f"unexpected cli args: {args}")

            with mock.patch.object(
                audit_project,
                "probe_native_audit_capabilities",
                return_value={"audit": True, "min_zoom_duration_ms": True, "strict": True},
            ):
                summary = batch_record.run_batch(
                    manifest,
                    post_workers=2,
                    export_workers=1,
                    record_runner=fake_record,
                    cli_runner=fake_cli,
                )

            self.assertTrue(summary["ok"])
            self.assertTrue(summary["allPassed"])
            self.assertTrue(overlap_observed["yes"])
            self.assertEqual(active_exports["max"], 1)

    def test_partial_failure_persists_completed_shots_and_resume_recovers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for idx in (1, 2, 3):
                (root / f"shot{idx}.json").write_text(
                    json.dumps(self.make_minimal_playbook(f"https://example.com/{idx}")), encoding="utf-8"
                )
            manifest = root / "manifest.json"
            state_file = root / "state.json"
            manifest.write_text(json.dumps({
                "shots": [
                    {"id": "s1", "playbook": "shot1.json"},
                    {"id": "s2", "playbook": "shot2.json"},
                    {"id": "s3", "playbook": "shot3.json"},
                ],
            }), encoding="utf-8")

            recorded: list[str] = []
            fail_s2 = {"flag": True}

            def fake_record(pb_file: Path, report_file: Path, cli: str) -> dict:
                shot_id = pb_file.name.split(".")[0]
                recorded.append(shot_id)
                if shot_id == "s2" and fail_s2["flag"]:
                    raise batch_record.BatchRecordError("transient capture failure")
                proj = root / f"{shot_id}.oilstudio"
                proj.mkdir(exist_ok=True)
                return {"ok": True, "project": str(proj), "recordingDurationMs": 2000}

            def fake_cli(cli: str, *args, **kwargs) -> dict:
                return {"ok": True, "passed": True, "issues": [], "outputDurationMs": 2000}

            with mock.patch.object(
                audit_project,
                "probe_native_audit_capabilities",
                return_value={"audit": True, "min_zoom_duration_ms": True, "strict": True},
            ):
                first = batch_record.run_batch(
                    manifest, state_path=state_file, record_runner=fake_record, cli_runner=fake_cli
                )
                self.assertFalse(first["ok"])
                self.assertTrue(state_file.exists(), "State must be persisted even when a later shot fails")
                saved_state = json.loads(state_file.read_text(encoding="utf-8"))
                by_id = {item["id"]: item for item in saved_state["shots"]}
                self.assertTrue(by_id["s1"]["ok"])
                self.assertFalse(by_id["s2"]["ok"])

                # Resume after fixing s2: s1 must be reused from cache; only s2 and s3 record.
                recorded.clear()
                fail_s2["flag"] = False
                second = batch_record.run_batch(
                    manifest, resume=True, state_path=state_file, record_runner=fake_record, cli_runner=fake_cli
                )
                self.assertTrue(second["ok"])
                self.assertTrue(second["allPassed"])
                self.assertEqual(recorded, ["s2", "s3"])
                cached_map = {item["id"]: item["cached"] for item in second["shots"]}
                self.assertEqual(cached_map, {"s1": True, "s2": False, "s3": False})

    def test_attach_serialization_propagates_early_failure_and_resolves_relative_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sub = root / "shots"
            sub.mkdir()
            (sub / "site").mkdir()
            pb1 = self.make_minimal_playbook("{{localServer}}/index.html")
            pb1["browser"] = {"host": "stage-window", "localServer": {"root": "site", "mount": "/demo"}}
            (sub / "a1.json").write_text(json.dumps(pb1), encoding="utf-8")
            (sub / "a2.json").write_text(json.dumps(self.make_minimal_playbook("https://example.com/2")), encoding="utf-8")
            vo_project = root / "voice.oilstudio"
            vo_project.mkdir()
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({
                "shots": [
                    {"id": "a1", "playbook": "shots/a1.json", "attach": {"project": "voice.oilstudio", "atOutputMs": 1000}},
                    {"id": "a2", "playbook": "shots/a2.json", "attach": {"project": "voice.oilstudio", "atOutputMs": 4000}},
                ],
            }), encoding="utf-8")

            seen_playbooks: dict[str, dict] = {}

            def fake_record(pb_file: Path, report_file: Path, cli: str) -> dict:
                shot_id = pb_file.name.split(".")[0]
                seen_playbooks[shot_id] = json.loads(pb_file.read_text(encoding="utf-8"))
                return {"ok": True, "project": str(vo_project), "recordingDurationMs": 2000}

            call_count = {"n": 0}

            def fake_cli(cli: str, *args, **kwargs) -> dict:
                call_count["n"] += 1
                if call_count["n"] == 1:
                    raise RuntimeError("audit crashed on first attach shot")
                return {"ok": True, "passed": True, "issues": [], "outputDurationMs": 2000}

            with mock.patch.object(
                audit_project,
                "probe_native_audit_capabilities",
                return_value={"audit": True, "min_zoom_duration_ms": True, "strict": True},
            ):
                summary = batch_record.run_batch(manifest, post_workers=2, record_runner=fake_record, cli_runner=fake_cli)

            self.assertFalse(summary["ok"], "Failure in serialized early attach shot must fail overall summary")
            self.assertFalse(summary["allPassed"])
            self.assertEqual(seen_playbooks["a1"]["attach"]["project"], str(vo_project.resolve()))
            self.assertEqual(seen_playbooks["a1"]["browser"]["localServer"]["root"], str((sub / "site").resolve()))


if __name__ == "__main__":
    unittest.main()
