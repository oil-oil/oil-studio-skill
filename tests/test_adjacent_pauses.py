from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "oil-studio/scripts"), *sys.path]):
    import verify_plan


class AdjacentPauseTests(unittest.TestCase):
    def test_dropped_pause_requires_explicit_disposition(self):
        context = dict(projectFingerprint="p", contextFingerprint="c", fillerCandidates=[],
                       pauses=[dict(sourceStartMs=100, sourceEndMs=600)])
        filler = dict(decision="cut", category="filler", confidence="high", sourceMs=[850, 970], reason="hesitation")
        plan = dict(projectFingerprint="p", contextFingerprint="c", decisions=[filler])
        result, _ = verify_plan.verify(context, plan)
        self.assertFalse(result["ok"])
        self.assertEqual(result["coverage"]["omittedAdjacentPauses"][0]["gapMs"], [600, 850])
        for kind in ("cut", "keep", "review"):
            plan["decisions"] = [filler, dict(decision=kind, category="silence", confidence="high",
                                              sourceMs=[100, 600], reason="reviewed")]
            self.assertTrue(verify_plan.verify(context, plan)[0]["ok"])
        plan["decisions"] = [filler]
        context["slices"] = [dict(sourceStartMs=0, sourceEndMs=650), dict(sourceStartMs=800, sourceEndMs=1200)]
        self.assertTrue(verify_plan.verify(context, plan)[0]["ok"])
        context.pop("slices")
        filler["sourceMs"] = [901, 1050]
        self.assertTrue(verify_plan.verify(context, plan)[0]["ok"])
