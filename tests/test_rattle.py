"""Regression checks for the proof runner. The actual proof runs separately."""
import csv
from decimal import Decimal
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_rattle as proof
import rattle_toolchain as toolchain


def action(mnemonic, label=proof.TARGET, **extra):
    return {"mnemonic": mnemonic, "targetLabel": label, **extra}


class ProofRunnerTests(unittest.TestCase):
    def test_study_matches_source_rows(self):
        with (ROOT / "examples/replicates.csv").open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([row["Sample"] for row in rows], ["S1", "S2", "S3"])
        readings = []
        for row in rows:
            for key in ("A", "B"):
                if key == "B" and row[key] == "NA":
                    readings.append("1501")
                    continue
                value = Decimal(row[key]) * 10
                self.assertTrue(0 <= value <= 1500 and value == int(value))
                readings.append(str(int(value)))
        source = (ROOT / proof.MAIN).read_text(encoding="utf-8")
        self.assertIn(f"flask::numerator({', '.join(readings)})", source)

    def test_mutation_only_changes_the_main_contract(self):
        expected = (ROOT / proof.MAIN).read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            proof.copy_study(scratch, True)
            changed = (scratch / proof.MAIN).read_text(encoding="utf-8")
            self.assertNotEqual(expected, changed)
            self.assertEqual(expected, changed.replace("result ≡ 93", "result ≡ 92"))
            self.assertEqual(expected, (ROOT / proof.MAIN).read_text(encoding="utf-8"))

    def test_unrelated_failure_is_not_a_proof_rejection(self):
        for code, reason in [(1, "syntax error"), (1, "download failed"),
                             (137, "out of memory"), (0, "build passed"),
                             (1, "`main` has goals that its tactic doesn't prove")]:
            with self.subTest(reason=reason), self.assertRaises(ValueError):
                proof.check_rejection(code, reason)

    def test_rejection_requires_the_specific_failed_goal(self):
        message = "error: `main` has goals that its tactic doesn't prove\n"
        goal = "    goal returns, line 9 : ⟦result ≡ 93⟧ where result = numerator-sum.result / 60"
        proof.check_rejection(1, message + goal)
        for wrong_goal in (goal.replace("returns", "prove"), goal.replace("93", "92"),
                           "    goal returns, line 93 : ⟦result ≡ 92⟧"):
            with self.subTest(goal=wrong_goal), self.assertRaises(ValueError):
                proof.check_rejection(1, message + wrong_goal)

    def test_theorem_without_verdict_is_incomplete(self):
        entries = [action("RattleTheorem", "//kernel:flask"), action("RattleTheorem")]
        with self.assertRaises(ValueError):
            proof.check_actions(entries, False)
        proof.check_actions(entries + [action("RattleVerdict")], False)

    def test_disallowed_assumptions_and_proof_reuse(self):
        for extra in [action("RattleTake"), action("RattleTheorem", cacheHit=True),
                      action("RattleTheorem", commandArgs=["--unproved-module", "study"]),
                      action("RattleVerdict", commandArgs=["--axiom", "example"]),
                      action("RattleVerdict", commandArgs=["--axiom=example"]),
                      action("RattleTheorem", commandArgs=["--unproved-module=study"]),
                      action("RattleBuild", commandArgs=["--unproved"])]:
            with self.subTest(action=extra), self.assertRaises(ValueError):
                proof.check_actions([action("RattleTheorem", "//kernel:flask"),
                                     action("RattleTheorem"), action("RattleVerdict"), extra], False)

    def test_bad_compiler_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "rattle"
            executable.write_bytes(b"wrong compiler")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                toolchain.verify(executable, toolchain.RATTLE_SHA)


if __name__ == "__main__":
    unittest.main()
