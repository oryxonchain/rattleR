"""Regression tests for the GNU R comparison runner."""
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import check_reference as runner
import reference_env as env


class ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (env.REF / "expected.tsv").read_text(encoding="utf-8")
        cls.expected = runner.parse(cls.text, "frozen")

    def test_detect_each_field(self):
        changes = {
            "value": ("study.equal", "90.4"),
            "type": ("study.n_samples", "double"),
            "names": ("study.samples", 'c("S3", "S2", "S1")'),
            "missing": ("study.b", "c(FALSE, FALSE, FALSE)"),
            "warnings": ("warning.ordered", 'c("NAs introduced by coercion", "NaNs produced")'),
            "error": ("error.after_warning", "NULL"),
        }
        self.assertEqual(changes.keys(), set(runner.FIELDS))
        for field, (key, value) in changes.items():
            with self.subTest(field=field):
                actual = copy.deepcopy(self.expected)
                actual[key][field] = value
                errors = list(runner.differences(self.expected, actual))
                self.assertEqual(len(errors), 1)
                self.assertIn(f"{key}.{field}", errors[0])

    def test_reject_invalid_transcripts(self):
        header, row = self.text.splitlines()[:2]
        short = row.rsplit("\t", 1)[0]
        blank = row.replace("double", "")
        for text in ("", header, row, f"{header}\n{row}\n{row}", f"{header}\n{row}\textra",
                     f"{header}\n{short}", f"{header}\n{blank}"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                runner.parse(text, "invalid")

    def test_missing_and_extra_cases(self):
        actual = self.expected.copy()
        actual["other"] = actual.pop("study.equal")
        self.assertEqual(list(runner.differences(self.expected, actual)),
                         ["missing case study.equal", "unexpected case other"])

    def test_manifest_drift(self):
        changed = env.expected_manifest().replace("timezone\tUTC", "timezone\tAmerica/Chicago")
        with self.assertRaisesRegex(ValueError, "America/Chicago"):
            runner.check_environment(changed)

    def test_bad_archive_fails_offline(self):
        name, digest = next(env.packages())
        with tempfile.TemporaryDirectory() as temp:
            cache = Path(temp)
            with self.assertRaisesRegex(ValueError, "Missing archive"):
                env.obtain(cache, name, digest, True)
            (cache / name).write_bytes(b"incomplete")
            with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
                env.obtain(cache, name, digest, True)

    def test_pooled_result_fails_at_command_line(self):
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "pooled.tsv"
            bad.write_text(self.text.replace("study.equal\t92\t", "study.equal\t90.4\t"),
                           encoding="utf-8")
            result = subprocess.run(
                [sys.executable, ROOT / "tools/check_reference.py", "--offline", "--candidate", bad],
                capture_output=True, text=True, timeout=90,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("study.equal.value expected '92', got '90.4'", result.stderr)
            print("Negative control passed. The runner rejected 90.4% in place of 92.0%.")


if __name__ == "__main__":
    unittest.main()
