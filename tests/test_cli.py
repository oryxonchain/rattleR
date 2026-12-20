"""Run the same black-box checks against a Rattle or Cargo executable."""
import csv
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "target/debug/rattleR"


def run(source, *args):
    data = source.encode("utf-8") if isinstance(source, str) else source
    with tempfile.TemporaryDirectory() as sandbox:
        return subprocess.run([BINARY, *args], cwd=sandbox, input=data, capture_output=True, timeout=5)


class CliTests(unittest.TestCase):
    def rejected(self, source, line, column, message):
        result = run(source)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stdout, b"")
        self.assertEqual(result.stderr.decode(), f"line {line}, column {column}: {message}\n")

    def test_reference_values_and_types(self):
        with (ROOT / "reference/scalars.tsv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        self.assertTrue(rows)
        for row in rows:
            with self.subTest(case=row["id"]):
                source = row["source"].replace(r"\n", "\n").replace(r"\r", "\r")
                result = run(source, "--typed")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr, b"")
                self.assertEqual(result.stdout.count(b"\n"), 1)
                kind, value = result.stdout.decode().strip().split("\t")
                self.assertEqual(kind, row["type"])
                if kind == "integer":
                    self.assertEqual(value, row["value"])
                else:
                    self.assertEqual(struct.pack(">d", float(value)), struct.pack(">d", float(row["value"])))
        print(f"Checked {len(rows)} scalar examples against the GNU R transcript.")

    def test_reject_without_partial_output(self):
        for case in [
            ("", 1, 1, "expected an expression"),
            ("# empty", 1, 8, "expected an expression"),
            ("2+", 1, 3, "expected an expression"),
            ("2 ^ )", 1, 5, "expected an expression"),
            ("(2 + 3", 1, 7, "expected ')'"),
            ("1 2", 1, 3, "expected an operator or statement separator"),
            ("1; 2.5L", 1, 4, "expected whole digits in range before L"),
            ("2\n1e+", 2, 2, "expected exponent digits"),
            ("1; 3.5.1", 1, 7, "expected an operator or statement separator"),
            ("1; 1e309", 1, 4, "numeric literal out of range"),
            ("mean()", 1, 1, "missing argument x"),
            ("mean(1,2)", 1, 8, "mean requires one input vector"),
            ("mean(1,trim=0)", 1, 8, "unknown argument name"),
            ("mean(1,na.rm=NA)", 1, 8, "na.rm must be TRUE or FALSE"),
            ("sum(1,na.rm=1)", 1, 7, "na.rm must be TRUE or FALSE"),
            ("max(na.rm=c(TRUE,FALSE))", 1, 5, "na.rm must be TRUE or FALSE"),
            ("min(na.rm=TRUE,na.rm=FALSE)", 1, 16, "duplicate argument"),
            ("c(1,use.names=TRUE)", 1, 5, "unsupported c option"),
            ("c(1,)", 1, 5, "expected an expression"),
            ("-NULL", 1, 1, "invalid argument to unary operator"),
            ("integer(-1)", 1, 1, "expected a nonnegative whole length"),
            ("double(1.5)", 1, 1, "expected a nonnegative whole length"),
            ("integer(TRUE)", 1, 1, "expected a nonnegative whole length"),
            ("logical(NA)", 1, 1, "expected a nonnegative whole length"),
            ("sqrt(-1); absent", 1, 11, "unknown name"),
            ("1; NA_character_", 1, 4, "unsupported reserved name"),
            ("1; abs(1,2)", 1, 10, "too many arguments"),
            ("log(x=8,x=2)", 1, 9, "duplicate argument"),
            ("log(a=1)", 1, 5, "unknown argument name"),
            ("log(base=2)", 1, 1, "missing argument x"),
            ("2; log(1,)", 1, 10, "expected an expression"),
            ("x <- y <- 1", 1, 8, "expected an operator or statement separator"),
            ("1; x[1]", 1, 5, "unsupported token"),
            ("2 < 3", 1, 3, "unsupported token"),
            ("1\n  unknown + 1", 2, 3, "unknown name"),
            ("x <- 2\n  median(x)", 2, 3, "unsupported function 'median'"),
            ("2\n  system('echo')", 2, 3, "unsupported function 'system'"),
            ("1\n  source(1)", 2, 3, "unsupported function 'source'"),
            ("2 # µg\r\n\tfoo(2)", 2, 2, "unsupported function 'foo'"),
            (b"1\n\xff", 2, 1, "invalid UTF-8"),
        ]:
            with self.subTest(source=case[0]):
                self.rejected(*case)

    def test_display(self):
        example = (ROOT / "examples/missing.R").read_bytes()
        p = run(example)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, b"c(all = NA, observed = 3)\n", b""))
        self.assertEqual(run("NA_real_", "--typed").stdout, b"double\tNA\n")
        self.assertEqual(run("c()").stdout, b"NULL\n")
        self.assertEqual(run("numeric()").stdout, b"numeric(0)\n")
        self.assertEqual(run("integer(length=2)").stdout, b"c(0, 0)\n")
        self.assertEqual(run("logical(2)").stdout, b"c(FALSE, FALSE)\n")
        self.assertEqual(run("1", "--fields", "--typed").returncode, 2)

    def test_vector_limits(self):
        self.assertEqual(run("length(integer(4096))").stdout, b"4096\n")
        self.rejected("numeric(4097)", 1, 1, "vector length limit exceeded")
        self.rejected("c(integer(4096), 1)", 1, 1, "vector length limit exceeded")
        self.rejected("c(longname=integer(4096))", 1, 1, "vector name limit exceeded")
        self.rejected("x <- numeric(4096)\n" + "x\n" * 14, 15, 1, "evaluation storage limit exceeded")
        self.rejected("x <- c(" + "a" * 510 + "=numeric(64))\n" + "x\n" * 7,
                      8, 1, "evaluation storage limit exceeded")

    def test_resource_limits(self):
        self.rejected("1" + " " * 8192, 1, 8193, "input exceeds byte limit")
        self.rejected("1;" * 512 + "2", 1, 1025, "token limit exceeded")
        self.rejected("(" * 64 + "1" + ")" * 64, 1, 65, "nesting limit exceeded")
        self.rejected("2^" * 64 + "1", 1, 129, "nesting limit exceeded")
        for source in ("1" + " " * 8191, "1;" * 512, "(" * 63 + "1" + ")" * 63):
            result = run(source)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"1\n", b""))

    def test_invocations_do_not_share_bindings(self):
        self.assertEqual(run("x <- 7; x + 2").stdout, b"9\n")
        self.rejected("x", 1, 1, "unknown name")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        BINARY = Path(sys.argv.pop()).resolve()
    unittest.main()
