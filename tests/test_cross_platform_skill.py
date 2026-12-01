"""Unit tests for unified macOS + Windows cross-platform Skill routing and playbook support."""

from __future__ import annotations

import contextlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "oil-studio"
SCRIPTS = SKILL / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import record_playbook as playbook
import record_playbook_bridge as bridge_module
import record_playbook_browser as stage_browser


class WindowsStageHostTests(unittest.TestCase):
    def test_build_command_sets_isolated_app_cdp_flags(self):
        profile = Path("/tmp/scratch/profile")
        cmd = stage_browser.WindowsStageHost.build_command(
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            "https://example.com/demo",
            9333,
            profile,
            window_size=(1280, 720),
        )
        self.assertEqual(cmd[0], r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
        self.assertIn("--app=https://example.com/demo", cmd)
        self.assertIn("--remote-debugging-port=9333", cmd)
        self.assertIn(f"--user-data-dir={profile}", cmd)
        self.assertIn("--no-first-run", cmd)
        self.assertIn("--no-default-browser-check", cmd)
        self.assertIn("--disable-session-crashed-bubble", cmd)
        self.assertIn("--window-size=1280,720", cmd)

    def test_build_command_supports_custom_window_size(self):
        cmd = stage_browser.WindowsStageHost.build_command(
            "chrome.exe", "http://127.0.0.1:8000", 9444, Path("/tmp/p"), window_size=(1200, 900)
        )
        self.assertIn("--window-size=1200,900", cmd)

    def test_find_windows_chromium_browser_prefers_edge_then_chrome_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            edge = root / "pf86" / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            chrome = root / "pf" / "Google" / "Chrome" / "Application" / "chrome.exe"
            edge.parent.mkdir(parents=True)
            chrome.parent.mkdir(parents=True)
            chrome.write_text("", encoding="utf-8")

            env = {
                "PROGRAMFILES(X86)": str(root / "pf86"),
                "PROGRAMFILES": str(root / "pf"),
                "LOCALAPPDATA": str(root / "local"),
            }
            with mock.patch.object(stage_browser.shutil, "which", return_value=None):
                self.assertEqual(stage_browser.find_windows_chromium_browser(env=env), str(chrome))
                edge.write_text("", encoding="utf-8")
                self.assertEqual(stage_browser.find_windows_chromium_browser(env=env), str(edge))

            with mock.patch.object(
                stage_browser.shutil,
                "which",
                side_effect=lambda name: r"C:\bin\msedge.exe" if name == "msedge.exe" else None,
            ):
                self.assertEqual(stage_browser.find_windows_chromium_browser(env={}), r"C:\bin\msedge.exe")

            with mock.patch.object(stage_browser.shutil, "which", return_value=None):
                self.assertIsNone(stage_browser.find_windows_chromium_browser(env={}))

    def test_windows_stage_host_start_waits_for_cdp_and_cleans_up_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory) / "stage"
            fake_proc = mock.Mock()
            fake_proc.poll.return_value = None
            version_payload = json.dumps({"webSocketDebuggerUrl": "ws://127.0.0.1:45123/devtools/browser/1"}).encode("utf-8")
            list_payload = json.dumps([{"type": "page", "url": "https://example.com/demo", "id": "p1"}]).encode("utf-8")

            class _Resp:
                def __init__(self, payload: bytes):
                    self._payload = payload

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

                def read(self):
                    return self._payload

            def fake_urlopen(url, timeout=2):
                return _Resp(version_payload if url.endswith("/json/version") else list_payload)

            with mock.patch.object(stage_browser, "find_windows_chromium_browser", return_value=r"C:\Edge\msedge.exe"), \
                    mock.patch.object(stage_browser, "_pick_free_loopback_port", return_value=45123), \
                    mock.patch.object(stage_browser.subprocess, "Popen", return_value=fake_proc) as popen, \
                    mock.patch.object(stage_browser.urllib.request, "urlopen", side_effect=fake_urlopen) as urlopen:
                host = stage_browser.WindowsStageHost.start("https://example.com/demo", scratch, window_size=(1200, 900))
                self.assertEqual(host.cdp_url, "http://127.0.0.1:45123")
                self.assertTrue(host.profile_dir.is_dir())
                self.assertEqual([call.args[0] for call in urlopen.call_args_list], [
                    "http://127.0.0.1:45123/json/version",
                    "http://127.0.0.1:45123/json/list",
                ])
                launched_cmd = popen.call_args.args[0]
                self.assertIn("--app=https://example.com/demo", launched_cmd)
                self.assertIn("--window-size=1200,900", launched_cmd)
                host.close()
                fake_proc.terminate.assert_called_once()
                self.assertFalse(host.profile_dir.exists())

    def test_start_stage_host_routes_by_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            with mock.patch.object(stage_browser.sys, "platform", "win32"), \
                    mock.patch.object(stage_browser.WindowsStageHost, "start", return_value="win-host") as win_start, \
                    mock.patch.object(stage_browser.StageWindowHost, "start", return_value="mac-host") as mac_start:
                self.assertEqual(stage_browser.start_stage_host("https://example.com", scratch), "win-host")
                win_start.assert_called_once()
                mac_start.assert_not_called()

            with mock.patch.object(stage_browser.sys, "platform", "darwin"), \
                    mock.patch.object(stage_browser.WindowsStageHost, "start", return_value="win-host") as win_start, \
                    mock.patch.object(stage_browser.StageWindowHost, "start", return_value="mac-host") as mac_start:
                self.assertEqual(stage_browser.start_stage_host("https://example.com", scratch), "mac-host")
                mac_start.assert_called_once()
                win_start.assert_not_called()

    def test_open_bridge_routes_windows_stage_host_through_cdp_mode(self):
        fake_win_host = mock.Mock(cdp_url="http://127.0.0.1:45555", base_url="http://127.0.0.1:45555", token=None)
        fake_mac_host = mock.Mock(spec=stage_browser.StageWindowHost)
        fake_mac_host.base_url = "http://127.0.0.1:41111"
        fake_mac_host.token = "secret-token"
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory)
            with mock.patch.object(playbook.BrowserBridge, "start", return_value=mock.Mock()) as bridge_start, \
                    mock.patch.object(playbook, "activate_bridge"):
                playbook.open_bridge("stage-window", scratch, stage_host=fake_win_host, first_url="https://example.com/")
                self.assertEqual(bridge_start.call_args.args[0], "cdp")
                self.assertEqual(bridge_start.call_args.kwargs["cdp_url"], "http://127.0.0.1:45555")
                self.assertEqual(bridge_start.call_args.kwargs["first_url"], "https://example.com/")
                self.assertIsNone(bridge_start.call_args.kwargs["stage_url"])

                bridge_start.reset_mock()
                playbook.open_bridge("stage-window", scratch, stage_host=fake_mac_host, first_url="https://example.com/")
                self.assertEqual(bridge_start.call_args.args[0], "stage")
                self.assertEqual(bridge_start.call_args.kwargs["stage_url"], "http://127.0.0.1:41111")
                self.assertEqual(bridge_start.call_args.kwargs["stage_token"], "secret-token")


class BrowserBridgeCrossPlatformTests(unittest.TestCase):
    def test_popen_session_kwargs_uses_creationflags_on_windows_and_start_new_session_on_posix(self):
        with mock.patch.object(bridge_module.os, "name", "nt"):
            kwargs = bridge_module._popen_session_kwargs()
            self.assertIn("creationflags", kwargs)
            self.assertNotIn("start_new_session", kwargs)
            self.assertEqual(kwargs["creationflags"], getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200))

        with mock.patch.object(bridge_module.os, "name", "posix"):
            kwargs = bridge_module._popen_session_kwargs()
            self.assertEqual(kwargs, {"start_new_session": True})
            self.assertNotIn("creationflags", kwargs)

    def test_browser_bridge_start_passes_platform_popen_kwargs(self):
        for is_win, expected_key in ((True, "creationflags"), (False, "start_new_session")):
            with self.subTest(is_windows=is_win), tempfile.TemporaryDirectory() as directory:
                fake_proc = mock.Mock()
                fake_proc.stdin = io.BytesIO()
                fake_proc.poll.return_value = None
                fake_conn = mock.Mock()
                with mock.patch.object(bridge_module, "_is_windows", return_value=is_win), \
                        mock.patch.object(bridge_module.subprocess, "Popen", return_value=fake_proc) as popen, \
                        mock.patch.object(bridge_module.BrowserBridge, "_accept", return_value=(fake_conn, b'{"ready": true}\n')):
                    bridge = bridge_module.BrowserBridge.start("cdp", Path(directory), cdp_url="http://127.0.0.1:9222")
                self.assertIn(expected_key, popen.call_args.kwargs)
                if is_win:
                    self.assertNotIn("start_new_session", popen.call_args.kwargs)
                else:
                    self.assertNotIn("creationflags", popen.call_args.kwargs)
                bridge.close()

    def test_terminate_handles_oserror_gracefully(self):
        proc = mock.Mock()
        proc.poll.return_value = None
        proc.terminate.side_effect = PermissionError("already exited")
        bridge_module._terminate(proc)
        proc.terminate.assert_called_once()


class WindowsSourceMatchingAndPreflightTests(unittest.TestCase):
    def test_windows_app_and_browser_title_suffix_matching(self):
        sources = [
            {"id": "hwnd-1", "kind": "window", "app": "msedge.exe", "title": "Example Demo - Microsoft\u200b Edge", "width": 1280, "height": 720},
            {"id": "hwnd-2", "kind": "window", "app": "notepad.exe", "title": "Notes", "width": 800, "height": 600},
        ]
        with mock.patch.object(playbook.sys, "platform", "win32"):
            picked = playbook.pick_source_for_page(sources, {"app": "Microsoft Edge", "title": "Example"}, "Example Demo")
            self.assertEqual(picked["id"], "hwnd-1")
            self.assertTrue(playbook.native_title_matches(picked["title"], "Example Demo"))

    def test_windows_unconstrained_exact_title_collision_refuses_unrelated_app_and_stage_host_binds_browser(self):
        sources = [
            {"id": "hwnd-notepad", "kind": "window", "app": "notepad.exe", "title": "Demo", "width": 1280, "height": 720, "pid": 1001},
            {"id": "hwnd-edge", "kind": "window", "app": "msedge.exe", "title": "Demo - Microsoft Edge", "width": 1280, "height": 720, "pid": 2002},
        ]
        with mock.patch.object(playbook.sys, "platform", "win32"):
            with self.assertRaises(playbook.PlaybookError):
                playbook.pick_source_for_page(sources, {"title": "Demo"}, "Demo")
            fake_stage = mock.Mock(browser_app="msedge.exe", process=mock.Mock(pid=2002))
            picked = playbook.pick_source_for_page(sources, {"title": "Demo"}, "Demo", stage_host=fake_stage)
            self.assertEqual(picked["id"], "hwnd-edge")

            # A single matching window from another process (e.g. user's personal Edge) must be rejected.
            personal_only = [
                {"id": "hwnd-personal", "kind": "window", "app": "msedge.exe", "title": "Demo - Microsoft Edge", "width": 1280, "height": 720, "pid": 1001},
            ]
            with self.assertRaises(playbook.PlaybookError):
                playbook.pick_source_for_page(personal_only, {"title": "Demo"}, "Demo", stage_host=fake_stage)

            # Explicit source.app must never be silently overwritten to a different browser.
            self.assertEqual(playbook.stage_source_match({"app": "Google Chrome"}, fake_stage)["app"], "Google Chrome")
            with self.assertRaises(playbook.PlaybookError):
                playbook.pick_source_for_page(sources, {"app": "Google Chrome", "title": "Demo"}, "Demo", stage_host=fake_stage)

    def test_windows_native_wire_shape_name_and_bounds_matches_and_normalizes(self):
        # Windows `oilstudio-capture/src/discovery.rs` emits `name` + `bounds: {width, height}` and omits `app`.
        windows_sources = [
            {
                "id": "window:2",
                "nativeId": 2,
                "kind": "window",
                "name": "Example - Microsoft Edge",
                "bounds": {"x": 0, "y": 0, "width": 1280, "height": 720},
            }
        ]
        fake_stage = mock.Mock(browser_app="msedge.exe", process=mock.Mock(pid=999))
        with mock.patch.object(playbook.sys, "platform", "win32"):
            picked = playbook.pick_source_for_page(windows_sources, {"sourceId": "window:2"}, "Example", stage_host=fake_stage)
            self.assertEqual(picked["id"], "window:2")
            self.assertEqual(picked["width"], 1280.0)
            self.assertEqual(picked["height"], 720.0)
            self.assertEqual(picked["title"], "Example - Microsoft Edge")

            picked_direct = playbook.pick_source(windows_sources, {"sourceId": "window:2"})
            self.assertEqual(picked_direct["width"], 1280.0)
            self.assertEqual(picked_direct["height"], 720.0)

    def test_batch_pending_proposals_detects_settings_and_idle_submission_keys(self):
        import batch_record
        for key in ("settings", "idleSubmission", "planSubmission", "subtitleSubmission", "chapterSubmission"):
            self.assertTrue(batch_record._has_pending_proposals({key: {"autoApplied": False}}), key)
            self.assertFalse(batch_record._has_pending_proposals({key: {"autoApplied": True}}), key)

    def test_scratch_dir_rejects_path_inside_project_package(self):
        with self.assertRaises(ValueError):
            playbook.make_scratch_directory("/tmp/Demo.oilstudio/scratch")

    def test_ocr_text_normalizes_pixel_coordinates_for_visible_top(self):
        frame = {
            "width": 1000,
            "height": 1000,
            "text": [
                {"text": "Address Bar", "x": 10, "y": 20, "width": 200, "height": 20, "pixelCoordinates": True},
                {"text": "Page Content", "x": 10, "y": 300, "width": 200, "height": 30, "pixelCoordinates": True},
            ],
        }
        self.assertEqual(playbook.ocr_text(frame, visible_top=0.1), "Page Content")

    def test_run_json_and_screenshot_unsupported_handle_chinese_and_stderr_only(self):
        cases = [
            ("", "error: unrecognized subcommand 'screenshot'"),
            ('{"ok":false,"error":{"code":"USAGE","message":"未知命令。"}}', ""),
        ]
        for stdout, stderr in cases:
            with self.subTest(stdout=stdout, stderr=stderr), \
                    mock.patch.object(playbook.subprocess, "run", return_value=subprocess.CompletedProcess([], 2, stdout, stderr)):
                with self.assertRaises(playbook.PlaybookError) as ctx:
                    playbook.run_json(["oilstudio", "record", "screenshot"])
                self.assertTrue(playbook._is_screenshot_unsupported_error(str(ctx.exception)))

    def test_windows_stage_wait_until_ready_waits_for_loaded_page_target(self):
        class FakeResponse:
            def __init__(self, payload):
                self._data = json.dumps(payload).encode("utf-8")
            def read(self):
                return self._data
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        responses = [
            FakeResponse({"webSocketDebuggerUrl": "ws://127.0.0.1:9222/devtools/browser/1"}),
            FakeResponse([{"type": "page", "url": "about:blank", "id": "p1"}]),
            FakeResponse([{"type": "page", "url": "https://example.com/app", "id": "p1"}]),
        ]
        fake_proc = mock.Mock()
        fake_proc.poll.return_value = None
        host = stage_browser.WindowsStageHost(
            fake_proc, "http://127.0.0.1:9222", Path("/tmp/p"), Path("/tmp/l"),
            browser_path="C:/msedge.exe", initial_url="https://example.com/app",
        )
        with mock.patch.object(stage_browser.urllib.request, "urlopen", side_effect=responses) as urlopen, \
                mock.patch.object(stage_browser.time, "sleep"):
            payload = host.wait_until_ready(timeout=5.0)
        self.assertEqual(payload["webSocketDebuggerUrl"], "ws://127.0.0.1:9222/devtools/browser/1")
        self.assertEqual(urlopen.call_count, 3)

    def test_inspect_closes_bridge_and_stage_before_tempdir_cleanup(self):
        events: list[str] = []
        fake_stage = mock.Mock()
        fake_stage.close.side_effect = lambda: events.append("stage.close")
        fake_bridge = mock.Mock()
        fake_bridge.close.side_effect = lambda: events.append("bridge.close")

        real_tempdir = tempfile.TemporaryDirectory

        @contextlib.contextmanager
        def fake_tempdir(*args, **kwargs):
            with real_tempdir() as directory:
                try:
                    yield directory
                finally:
                    events.append("tempdir.exit")

        with mock.patch.object(sys, "argv", ["record_playbook.py", "--inspect", "https://example.com/"]), \
                mock.patch.object(playbook.shutil, "which", return_value="/node"), \
                mock.patch.object(playbook.tempfile, "TemporaryDirectory", side_effect=fake_tempdir), \
                mock.patch.object(playbook, "start_stage_host", return_value=fake_stage), \
                mock.patch.object(playbook, "open_bridge", return_value=fake_bridge), \
                mock.patch.object(playbook, "inspect_page", return_value={"ok": True}), \
                contextlib.redirect_stdout(io.StringIO()):
            code = playbook.main()
        self.assertEqual(code, 0)
        self.assertEqual(events, ["bridge.close", "stage.close", "tempdir.exit"])

    def test_unavailable_record_screenshot_surfaces_localized_message(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "playbook.json"
            book = {
                "source": {"title": "Example"},
                "browser": {"cdpURL": "http://127.0.0.1:9222"},
                "beats": [{"id": "intro", "actions": [{"action": "open", "url": "https://example.com/"}]}],
            }
            path.write_text(json.dumps(book), encoding="utf-8")

            def fake_cli(cli, *arguments, **options):
                if arguments == ("record", "sources"):
                    return {"sources": [{"id": "w1", "kind": "window", "app": "Chrome", "title": "Example", "width": 1280, "height": 800}]}
                if arguments[:2] == ("record", "screenshot"):
                    raise playbook.PlaybookError('Command failed: unknown subcommand "screenshot"')
                return {"autoApplied": True}

            state = {"pageUrl": "https://example.com/", "pageTitle": "Example", "pageLabel": "p1",
                     "activeTabMatchesPage": True, "metrics": {"innerWidth": 1280, "innerHeight": 720, "outerWidth": 1280, "outerHeight": 800}}
            for lang, expected in (("en", "doesn’t support record screenshot"), ("zh-Hans", "不支持 record screenshot")):
                stderr = io.StringIO()
                with self.subTest(lang=lang), \
                        mock.patch.dict(os.environ, {"OILSTUDIO_LANGUAGE": lang}), \
                        mock.patch.object(sys, "argv", ["record_playbook.py", "--playbook", str(path)]), \
                        mock.patch.object(playbook, "open_bridge", return_value=mock.Mock()), \
                        mock.patch.object(playbook, "run_cli", side_effect=fake_cli), \
                        mock.patch.object(playbook.shutil, "which", return_value="/tool"), \
                        mock.patch.object(playbook, "browser_call", side_effect=lambda space, body, **k: "https://example.com/" if body == "return await page.url();" else state), \
                        contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
                    code = playbook.main()
                self.assertEqual(code, 1)
                report = json.loads(stderr.getvalue())
                self.assertIn(expected, report["error"])


class CrossPlatformDocumentationTests(unittest.TestCase):
    def test_entry_routing_and_quality_guards_present_in_both_languages(self):
        zh_skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        en_skill = (SKILL / "en/SKILL.en.md").read_text(encoding="utf-8")
        zh_rec = (SKILL / "references/recording.md").read_text(encoding="utf-8")
        en_rec = (SKILL / "en/references/recording.md").read_text(encoding="utf-8")

        version_match = re.search(r"^\s+version:\s*(\S+)\s*$", zh_skill, re.MULTILINE)
        self.assertIsNotNone(version_match)
        skill_version = version_match.group(1)

        for doc in (zh_skill, en_skill):
            self.assertIn("macOS and Windows Oil Studio projects", doc)
            self.assertIn(f"$env:OILSTUDIO_SKILL_VERSION='{skill_version}'; oilstudio status", doc)
            self.assertIn("%USERPROFILE%\\.local\\bin\\oilstudio.exe", doc)
            self.assertIn("py -3 -B", doc)
            self.assertIn("Ctrl+Z", doc)
            self.assertIn("H.264 / HEVC", doc)
            self.assertIn("canvasAspect", doc)
            self.assertIn("screenFraming", doc)
            self.assertIn("1000–1280", doc)
            self.assertIn("--disable-session-crashed-bubble", doc)
            self.assertIn("oilstudio audit", doc)

        for doc in (zh_rec, en_rec):
            self.assertIn("canvasAspect", doc)
            self.assertIn("screenFraming", doc)
            self.assertIn("1000–1280", doc)
            self.assertIn("--disable-session-crashed-bubble", doc)
            self.assertIn("oilstudio audit", doc)
            self.assertIn("oilstudio frame", doc)


if __name__ == "__main__":
    unittest.main()
