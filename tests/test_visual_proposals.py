"""Keep the Agent's visual edit examples consistent across both languages."""
import json
from pathlib import Path
import re
import unittest


SKILL = Path(__file__).resolve().parents[1] / "oil-studio"
ENTRIES = [SKILL / "SKILL.md", SKILL / "en/SKILL.en.md"]


def examples(entry):
    doc = (entry.parent / "references/proposal-formats.md").read_text(encoding="utf-8")
    for block in re.findall(r"^`{3}json\n(.*?)\n`{3}$", doc, re.MULTILINE | re.DOTALL):
        if any(key in block for key in ('"tiltPreset"', '"spotlights"', '"demo-broll-1"')):
            yield json.loads(block)


class VisualProposalTests(unittest.TestCase):
    def test_same_plans_in_both_languages(self):
        zh, en = [list(examples(entry)) for entry in ENTRIES]
        self.assertEqual(zh, en)
        zooms = [z for example in zh for z in example.get("zooms", [])]
        tilts = [z for z in zooms if "tiltPreset" in z]
        self.assertEqual([(z["tiltPreset"], z["tiltPitch"], z["tiltYaw"], z["tiltDof"]) for z in tilts],
                         [("left", 2, -10, 0.30), ("left", 20, -9, 0.30)])
        self.assertTrue(any(z.get("display") == "loupe" for z in zooms))
        self.assertFalse(any("tiltPreset" in z and z.get("display") == "loupe" for z in zooms))
        self.assertTrue(any(plan.get("spotlights") for plan in zh))
        videos = [o for plan in zh for o in plan.get("overlays", []) if o["kind"] == "video"]
        self.assertTrue(videos)
        self.assertTrue(all(o["layer"] == "screen" for o in videos))

    def test_capability_checks_and_layout_handoff(self):
        for entry in ENTRIES:
            with self.subTest(entry=entry.name):
                text = entry.read_text(encoding="utf-8")
                for name in ("zoomTilt", "zoomLoupe", "spotlight"):
                    self.assertIn("capabilities." + name, text)
                for term in ("0.3.74-beta.1", "25°", "side-by-side", "transitionDuration"):
                    self.assertIn(term, text)
                self.assertIn("Record a Clip…" if entry.name == "SKILL.en.md" else "录一段…", text)
