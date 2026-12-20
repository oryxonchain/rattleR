"""Compare structured CLI results with the pinned GNU R transcript."""
import csv
import math
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "target/debug/rattleR"
# Keep tiny results distinct from zero. These limits apply only to finite doubles.
ABS_TOL = 0.0
REL_TOL = 1e-14
SPECIAL = {"NA", "NaN", "Inf", "-Inf"}
FIELDS = ["type", "length", "values", "names", "missing"]


def matches(expected, actual, kind):
    if kind != "double" or expected in SPECIAL or actual in SPECIAL:
        return expected == actual
    x, y = float(expected), float(actual)
    if x == 0.0 and y == 0.0:
        return math.copysign(1, x) == math.copysign(1, y)
    return math.isfinite(x) and math.isfinite(y) and math.isclose(
        x, y, abs_tol=ABS_TOL, rel_tol=REL_TOL
    )


def differences(expected, actual):
    for key in ("type", "length", "names", "missing", "warnings"):
        if expected[key] != actual[key]:
            yield f"{key} expected {expected[key]!r}, got {actual[key]!r}"
    a, b = (r["values"].split(",") if r["values"] else [] for r in (expected, actual))
    if len(a) != len(b) or len(a) != int(expected["length"]):
        yield "value count"
    for i, (x, y) in enumerate(zip(a, b)):
        if not matches(x, y, expected["type"]):
            yield f"element {i + 1} expected {x}, got {y}"


def cases():
    with (ROOT / "reference/vectors.tsv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


class VectorTests(unittest.TestCase):
    def test_comparison_rejects_drift(self):
        fixture = next(row for row in cases() if row["id"] == "warning_order")
        for key, value in [("type", "double"), ("length", "2"), ("values", "NaN,3,3"),
                           ("names", "a,b,c"), ("missing", "000"), ("warnings", "-"),
                           ("warnings", " | ".join(reversed(fixture["warnings"].split(" | "))))]:
            with self.subTest(field=key):
                self.assertTrue(list(differences(fixture, {**fixture, key: value})))
        for a, b in [("0", "-0"), ("0", "5e-324"), ("1", "1.00000001"),
                     ("NA", "NaN"), ("Inf", "-Inf"), ("NaN", "NA")]:
            self.assertFalse(matches(a, b, "double"))
        self.assertTrue(matches("1", "1.000000000000001", "double"))

    def test_vector_transcript(self):
        rows = cases()
        self.assertTrue(rows)
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        for row in rows:
            with self.subTest(case=row["id"], source=row["source"]):
                p = subprocess.run([BINARY, "--fields"], input=row["source"], capture_output=True,
                                   text=True, timeout=5)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertEqual(p.stdout.count("\n"), 1)
                fields = p.stdout.removesuffix("\n").split("\t")
                self.assertEqual(len(fields), len(FIELDS))
                actual = dict(zip(FIELDS, fields, strict=True))
                warnings = p.stderr.splitlines()
                self.assertTrue(all(w.startswith("warning: ") for w in warnings), p.stderr)
                actual["warnings"] = " | ".join(w.removeprefix("warning: ") for w in warnings) or "-"
                self.assertEqual(list(differences(row, actual)), [])


if __name__ == "__main__":
    if len(sys.argv) == 2 and not sys.argv[1].startswith("-"):
        BINARY = Path(sys.argv.pop()).resolve()
    unittest.main()
