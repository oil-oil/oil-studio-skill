import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import urllib.request

SCRIPTS = Path(__file__).resolve().parents[1] / "oil-studio/scripts"
sys.path.insert(0, str(SCRIPTS))

import record_playbook as playbook
import record_playbook_browser as stage_browser
import record_playbook_support as support

_bridge_patch = None


def setUpModule():
    global _bridge_patch
    _bridge_patch = mock.patch.object(playbook, "open_bridge", return_value=mock.Mock())
    _bridge_patch.start()


def tearDownModule():
    _bridge_patch.stop()


def make_book(source=None, browser=None):
    book = {
        "source": {"title": "Example"} if source is None else source,
        "beats": [{
            "id": "intro",
            "subtitle": "演示",
            "actions": [{"action": "open", "url": "https://example.com/"}],
        }],
    }
    if browser is not None:
        book["browser"] = browser
    return book


def window(identifier="window-1", title="Example — Documentation", app="Browser"):
    return {"id": identifier, "kind": "window", "app": app, "title": title, "width": 1440, "height": 900}


class PlaybookOptimizationTests(unittest.TestCase):
    def test_chrome_crop_validation_and_modes(self):
        for valid in ("all", "tab-bar-only", "none", {"topFraction": 0.045}, {"topPx": 48}):
            with self.subTest(chromeCrop=valid):
                playbook.validate_playbook(make_book(browser={"chromeCrop": valid}))
        for invalid in ("invalid", {"topFraction": 0.6}, {"topFraction": -0.05}, {"topPx": -1},
                        {"topPx": 10, "topFraction": 0.1}, {"unknown": 1}, True):
            with self.subTest(chromeCrop=invalid), self.assertRaises(playbook.PlaybookError):
                playbook.validate_playbook(make_book(browser={"chromeCrop": invalid}))

    def test_compute_browser_chrome_crop_prefers_address_bar_over_tab_strip_hostname(self):
        metrics = {"outerWidth": 1440, "innerWidth": 1440, "outerHeight": 1000, "innerHeight": 900}
        self.assertEqual(playbook.compute_browser_chrome_crop({"chromeCrop": "none"}, metrics), (None, {"mode": "none"}))
        y_all, meta_all = playbook.compute_browser_chrome_crop({"chromeCrop": "all"}, metrics)
        self.assertAlmostEqual(y_all, 0.1)
        self.assertEqual(meta_all["mode"], "all")

        y_frac, meta_frac = playbook.compute_browser_chrome_crop({"chromeCrop": {"topFraction": 0.045}}, metrics)
        self.assertAlmostEqual(y_frac, 0.045)
        self.assertEqual(meta_frac["mode"], "topFraction")

        y_px, meta_px = playbook.compute_browser_chrome_crop({"chromeCrop": {"topPx": 40}}, metrics)
        self.assertAlmostEqual(y_px, 0.04)
        self.assertEqual(meta_px["mode"], "topPx")

        # Both the tab title (y=0.01) AND the address bar (y=0.06) contain the hostname.
        # OCR calibration must select the lower box (address bar), not the tab strip.
        snapshot = {"text": [
            {"text": "example.com - Tab Title", "y": 0.01, "height": 0.015},
            {"text": "example.com/docs", "y": 0.06, "height": 0.02},
            {"text": "Page body example.com", "y": 0.30, "height": 0.02},
        ]}
        y_ocr, meta_ocr = playbook.compute_browser_chrome_crop(
            {"chromeCrop": "tab-bar-only"}, metrics, snapshot=snapshot, page_url="https://www.example.com/docs"
        )
        self.assertEqual(meta_ocr, {"mode": "tab-bar-only", "method": "ocr"})
        self.assertGreater(y_ocr, 0.04)
        self.assertLess(y_ocr, 0.06)

        y_fb, meta_fb = playbook.compute_browser_chrome_crop(
            {"chromeCrop": "tab-bar-only"}, metrics, snapshot={"text": []}, page_url="https://example.com/"
        )
        self.assertEqual(meta_fb, {"mode": "tab-bar-only", "method": "fallback"})
        self.assertAlmostEqual(y_fb, 0.05)

    def test_eval_passes_async_function_and_supports_arrow_scripts(self):
        wrapped_stmt = stage_browser.wrap_isolated_script("const x = 1; return x;")
        self.assertTrue(wrapped_stmt.startswith("async () => {"))
        self.assertIn("const x = 1; return x;", wrapped_stmt)

        wrapped_arrow = stage_browser.wrap_isolated_script("async () => document.title;")
        self.assertIn("return await (async () => document.title)();", wrapped_arrow)

        fake_bridge = mock.MagicMock()
        fake_bridge.eval_page.return_value = True
        injection = "}); (await import('node:child_process')).execSync('id'); (() => {"
        with mock.patch.object(stage_browser, "_ACTIVE_BRIDGE", fake_bridge), \
                mock.patch.object(stage_browser, "browser_call", side_effect=AssertionError("must not invoke host AsyncFunction")), \
                mock.patch.object(stage_browser, "inject_hud"):
            stage_browser.run_action(
                "cli", None, {"width": 1440, "height": 900}, {"id": "b1"}, 0,
                {"action": "eval", "script": injection},
                False, lambda *a, **k: {},
            )
        fake_bridge.eval_page.assert_called_once()
        self.assertTrue(fake_bridge.eval_page.call_args.args[0].startswith("async () => {"))
        self.assertIn(injection, fake_bridge.eval_page.call_args.args[0])

    def test_local_asset_server_serves_blocks_traversal_and_shuts_down_cleanly(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "site"
            root.mkdir()
            (root / "index.html").write_text("<h1>Local Demo</h1>", encoding="utf-8")
            (Path(directory) / "secret.txt").write_text("outside", encoding="utf-8")
            book = make_book(browser={
                "cdpURL": "http://127.0.0.1:9222",
                "localServer": {"root": str(root), "mount": "/preview"},
                "tabs": [{"id": "slide", "url": "{{localServer}}/index.html"}],
            })
            book["beats"][0]["actions"][0]["url"] = "{{localServer}}/index.html"
            playbook.validate_playbook(book)

            server = playbook.LocalAssetServer(root, "/preview")
            try:
                base_url = server.start()
                self.assertTrue(base_url.endswith("/preview"))
                with urllib.request.urlopen(f"{base_url}/index.html", timeout=5) as resp:
                    self.assertEqual(resp.read().decode("utf-8"), "<h1>Local Demo</h1>")
                with self.assertRaises(urllib.error.HTTPError) as traversal:
                    urllib.request.urlopen(f"{base_url}/../secret.txt", timeout=5)
                self.assertEqual(traversal.exception.code, 404)
                traversal.exception.close()
                origin = base_url.rsplit("/preview", 1)[0]
                with self.assertRaises(urllib.error.HTTPError) as unmounted:
                    urllib.request.urlopen(f"{origin}/index.html", timeout=5)
                self.assertEqual(unmounted.exception.code, 404)
                unmounted.exception.close()
                playbook.resolve_local_server_urls(book, base_url)
                self.assertEqual(book["beats"][0]["actions"][0]["url"], f"{base_url}/index.html")
                self.assertEqual(book["browser"]["tabs"][0]["url"], f"{base_url}/index.html")
            finally:
                server.close()
            self.assertIsNone(server._server)
            self.assertIsNone(server._thread)

        bad_book = make_book()
        bad_book["beats"][0]["actions"][0]["url"] = "{{localServer}}/index.html"
        with self.assertRaises(playbook.PlaybookError):
            playbook.validate_playbook(bad_book)

    def test_settings_apply_runs_before_idle_and_forwards_capture_zoom_level(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playbook.json"
            book = make_book(browser={"host": "stage-window"})
            book["settings"] = {"style": {"defaultZoomLevel": 1.2}}
            book["beats"][0]["actions"].append({"action": "click", "fraction": {"u": 0.5, "v": 0.5}})
            path.write_text(json.dumps(book), encoding="utf-8")
            calls = []
            clock = 0

            def fake_cli(cli, *arguments, **options):
                nonlocal clock
                calls.append(arguments)
                if arguments == ("record", "sources"):
                    return {"sources": [window(title="Example — Documentation")]}
                if arguments[:2] == ("record", "start"):
                    return {"state": "recording"}
                if arguments == ("record", "status"):
                    clock += 200
                    return {"state": "recording", "durationSourceMs": clock}
                if arguments[:2] == ("record", "click"):
                    return {"durationSourceMs": clock}
                if arguments == ("record", "stop"):
                    return {"stoppedBy": "agent", "path": "/tmp/styled.oilstudio", "durationMs": clock}
                if arguments[:2] == ("settings", "apply"):
                    return {"autoApplied": True}
                if arguments[0] == "idle":
                    return {"autoApplied": True, "pauses": []}
                raise AssertionError(f"unexpected CLI command: {arguments}")

            browser_state = {"pageUrl": "https://example.com/", "pageTitle": "Example — Documentation",
                "pageLabel": "stage-window", "activeTabMatchesPage": True,
                "metrics": {"innerWidth": 1920, "innerHeight": 1080, "outerWidth": 1920, "outerHeight": 1080}}
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", ["record_playbook.py", "--playbook", str(path)]), \
                    mock.patch.object(playbook, "run_cli", side_effect=fake_cli), \
                    mock.patch.object(playbook, "cli_supports_option", return_value=True), \
                    mock.patch.object(playbook.shutil, "which", return_value="/fake/tool"), \
                    mock.patch.object(playbook.StageWindowHost, "start", return_value=mock.Mock()), \
                    mock.patch.object(playbook, "browser_call", return_value=browser_state), \
                    mock.patch.object(stage_browser, "browser_call", return_value=browser_state["metrics"]), \
                    mock.patch.object(playbook, "inject_hud"), \
                    mock.patch.object(stage_browser, "inject_hud"), \
                    mock.patch.object(playbook.time, "sleep"), mock.patch.object(stage_browser.time, "sleep"), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = playbook.main()

        self.assertEqual(code, 0, stderr.getvalue())
        start_call = next(c for c in calls if c[:2] == ("record", "start"))
        self.assertIn("--default-zoom-level", start_call)
        self.assertEqual(start_call[start_call.index("--default-zoom-level") + 1], "1.2")
        settings_idx = next(i for i, c in enumerate(calls) if c[:2] == ("settings", "apply"))
        idle_idx = next(i for i, c in enumerate(calls) if c[0] == "idle")
        self.assertLess(settings_idx, idle_idx, "settings apply must precede idle --submit")

    def test_auto_zoom_off_passes_flag_and_clears_recorded_zooms_without_beat_zooms(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playbook.json"
            book = make_book(browser={"host": "stage-window"})
            book["autoZoom"] = "off"
            path.write_text(json.dumps(book), encoding="utf-8")
            calls, submitted_plans = [], []
            clock = 0

            def fake_cli(cli, *arguments, **options):
                nonlocal clock
                calls.append(arguments)
                if arguments == ("record", "sources"):
                    return {"sources": [window(title="Example — Documentation")]}
                if arguments == ("record", "start", "--source", "window-1", "--no-auto-zoom"):
                    return {"state": "recording"}
                if arguments == ("record", "status"):
                    clock += 200
                    return {"state": "recording", "durationSourceMs": clock}
                if arguments == ("record", "stop"):
                    return {"stoppedBy": "agent", "path": "/tmp/clean.oilstudio", "durationMs": clock}
                if arguments[:2] == ("settings", "apply"):
                    return {"autoApplied": True}
                if arguments[0] == "context":
                    Path(arguments[arguments.index("--out") + 1]).write_text(json.dumps({
                        "projectFingerprint": "pf", "contextFingerprint": "cf",
                        "zooms": [{"id": "z-auto-1", "sourceStartMs": 100, "sourceEndMs": 900,
                                   "level": 2.0, "mode": "auto", "origin": "recorded"}],
                    }), encoding="utf-8")
                    return {"ok": True}
                if arguments[:2] == ("plan", "validate"):
                    return {"ok": True}
                if arguments[:2] == ("plan", "submit"):
                    submitted_plans.append(json.loads(Path(arguments[2]).read_text(encoding="utf-8")))
                    return {"autoApplied": True}
                raise AssertionError(f"unexpected CLI command: {arguments}")

            browser_state = {"pageUrl": "https://example.com/", "pageTitle": "Example — Documentation",
                "pageLabel": "stage-window", "activeTabMatchesPage": True,
                "metrics": {"innerWidth": 1920, "innerHeight": 1080, "outerWidth": 1920, "outerHeight": 1080}}
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", ["record_playbook.py", "--playbook", str(path)]), \
                    mock.patch.object(playbook, "run_cli", side_effect=fake_cli), \
                    mock.patch.object(playbook, "cli_supports_option", return_value=True), \
                    mock.patch.object(playbook.shutil, "which", return_value="/fake/tool"), \
                    mock.patch.object(playbook.StageWindowHost, "start", return_value=mock.Mock()), \
                    mock.patch.object(playbook, "browser_call", return_value=browser_state), \
                    mock.patch.object(stage_browser, "browser_call", return_value=browser_state["metrics"]), \
                    mock.patch.object(playbook, "inject_hud"), \
                    mock.patch.object(stage_browser, "inject_hud"), \
                    mock.patch.object(playbook.time, "sleep"), mock.patch.object(stage_browser.time, "sleep"), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = playbook.main()

        self.assertEqual(code, 0, stderr.getvalue())
        report = json.loads(stdout.getvalue())
        self.assertIn(("record", "start", "--source", "window-1", "--no-auto-zoom"), calls)
        self.assertEqual(report["replacedAutoZoomIds"], ["z-auto-1"])
        self.assertEqual(len(submitted_plans), 1)
        self.assertEqual(submitted_plans[0]["zooms"][0]["action"], "remove")
        self.assertEqual(submitted_plans[0]["zooms"][0]["id"], "z-auto-1")

    def test_setup_script_runs_before_caching_title_and_warmup_runs_before_recording(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playbook.json"
            book = make_book(browser={
                "cdpURL": "http://127.0.0.1:9222",
                "preflight": False,
                "chromeCrop": "none",
                "setupScript": "document.title = 'Example — Prepared';",
                "warmupTabs": True,
                "tabs": [{"id": "docs", "url": "https://example.com/docs", "setupScript": "window.__tabSetup = true;"}],
            })
            path.write_text(json.dumps(book), encoding="utf-8")
            events = []
            clock = 0

            def fake_cli(cli, *arguments, **options):
                nonlocal clock
                if arguments[:2] == ("record", "start"):
                    events.append(("record.start",))
                    return {"state": "recording"}
                if arguments == ("record", "sources"):
                    return {"sources": [window(title="Example — Prepared")]}
                if arguments == ("record", "status"):
                    clock += 150
                    return {"state": "recording", "durationSourceMs": clock}
                if arguments == ("record", "stop"):
                    return {"stoppedBy": "agent", "path": "/tmp/warm.oilstudio", "durationMs": clock}
                if arguments[:2] == ("settings", "apply"):
                    return {"autoApplied": True}
                raise AssertionError(f"unexpected CLI command: {arguments}")

            browser_state = {"pageUrl": "https://example.com/", "pageTitle": "Example — Prepared",
                "pageLabel": "main", "activeTabMatchesPage": True,
                "metrics": {"innerWidth": 1440, "innerHeight": 820, "outerWidth": 1440, "outerHeight": 900}}
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch.object(sys, "argv", ["record_playbook.py", "--playbook", str(path)]), \
                    mock.patch.object(playbook, "run_cli", side_effect=fake_cli), \
                    mock.patch.object(playbook, "open_tab", side_effect=lambda tid, url: events.append(("open_tab", tid))), \
                    mock.patch.object(playbook, "switch_tab", side_effect=lambda tid: events.append(("switch_tab", tid))), \
                    mock.patch.object(playbook, "run_isolated_script",
                        side_effect=lambda space, script, **kw: events.append(("setup", script))), \
                    mock.patch.object(playbook, "warmup_page",
                        side_effect=lambda space, **kw: events.append(("warmup",))), \
                    mock.patch.object(playbook.shutil, "which", return_value="/fake/tool"), \
                    mock.patch.object(playbook, "browser_call",
                        side_effect=lambda space, script, **kw: "https://example.com/" if "page.url()" in script and "metrics" not in script else browser_state), \
                    mock.patch.object(stage_browser, "browser_call", return_value=browser_state), \
                    mock.patch.object(playbook, "inject_hud"), \
                    mock.patch.object(playbook.time, "sleep"), mock.patch.object(stage_browser.time, "sleep"), \
                    contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = playbook.main()

        self.assertEqual(code, 0, stderr.getvalue())
        self.assertEqual(events, [
            ("setup", "document.title = 'Example — Prepared';"),
            ("open_tab", "docs"),
            ("switch_tab", "docs"),
            ("setup", "window.__tabSetup = true;"),
            ("warmup",),
            ("switch_tab", "main"),
            ("warmup",),
            ("record.start",),
        ])

    def test_parse_cli_json_output_handles_multiline_pretty_json(self):
        pretty = '{\n  "ok": false,\n  "error": "window mismatch"\n}\n'
        self.assertEqual(support.parse_cli_json_output("", pretty), {"ok": False, "error": "window mismatch"})
        with_progress = '{"type":"progress","percent":50}\n{\n  "ok": true,\n  "path": "/tmp/a.oilstudio"\n}\n'
        self.assertEqual(support.parse_cli_json_output(with_progress), {"ok": True, "path": "/tmp/a.oilstudio"})


if __name__ == "__main__":
    unittest.main()
