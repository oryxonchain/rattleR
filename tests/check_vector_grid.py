"""Optional differential sweep against the cached x86-64 GNU R runtime."""
import argparse
import csv
import io
from itertools import product
from pathlib import Path
import random
import subprocess
import sys
import tempfile

from test_vectors import BINARY, FIELDS, ROOT, differences

sys.path.insert(0, str(ROOT / "tools"))
from reference_env import REF, expected_manifest, manifest, run_r, runtime


def expressions():
    # Build only from fixed test syntax. Never interpolate a user program into R.
    operands = ("NA", "NA_integer_", "NA_real_", "NaN", "Inf", "-Inf", "1", "0", "-0",
                "TRUE", "1L", "NULL", "numeric(0)", "integer(0)", "c(a=1, b=NA, 3)")
    samples = operands + ("c(NA, NaN)", "c(NaN, NA)", "c(Inf, -Inf)", "c(1e16,1)",
                          "c(-1e16,2)", "c(1e308,1e308)", "c(-1e308,1)")
    for fn in ("sum", "min", "max"):
        for a, b in product(samples, repeat=2):
            yield f"{fn}({a},{b})"
    for fn in ("sum", "mean", "min", "max", "is.na", "length"):
        for a in samples:
            yield f"{fn}({a})"
            if fn not in ("is.na", "length"):
                yield f"{fn}({a},na.rm=TRUE)"
    for a, b in product(operands, repeat=2):
        for op in "+-*/^":
            yield f"({a}){op}({b})"
        if "NULL" not in (a, b):
            yield f"log({a},{b})"
    for fn in ("integer", "numeric", "logical", "double"):
        for arg in ("", "1L", "3", "length = 5"):
            yield f"{fn}({arg})"
    parts = ("integer(0)", "NULL", "c(a=TRUE,b=NA)", "NA_real_", "c(1L,2L)", "TRUE",
             "c(a=2,1)", "c(1,b=2)", "c(p=numeric(0),1)")
    for a, b in product(parts, repeat=2):
        for tag in ("", "A="):
            yield f"c({tag}{a}, {b})"

    rng = random.Random(925)
    terms = ("1e-300", "1e16", "1e-5", "1.23", "2.0", "0.01", "1e+308", "1e-320",
             "0.0", "5e-324", "1e+7", "1e+30", "1e-9")
    for _ in range(180):
        cells = [rng.choice(("-", "")) + rng.choice(terms) for _ in range(rng.randint(1, 13))]
        for fn in ("sum", "mean"):
            yield f"{fn}(c({','.join(cells)}))"


def reference():
    extra = [f'record("grid_{i}", {expr})' for i, expr in enumerate(expressions())]
    with runtime(offline=True) as home:
        if manifest(home) != expected_manifest():
            raise ValueError("GNU R manifest mismatch")
        script = home.parent / "grid.R"
        script.write_text((REF / "vectors.R").read_text(encoding="utf-8") + "\n"
                          + "\n".join(extra) + "\n", encoding="utf-8")
        data = run_r(home, script)
    fixed = (REF / "vectors.tsv").read_text(encoding="utf-8")
    if not data.startswith(fixed):
        raise ValueError("Frozen GNU R results changed")
    records = csv.DictReader(io.StringIO(data), delimiter="\t")
    rows = [r for r in records if r["id"].startswith("grid_")]
    if [r["id"] for r in rows] != [f"grid_{i}" for i in range(len(extra))]:
        raise ValueError("Incomplete GNU R grid")
    return rows


def check(binary):
    rows = reference()
    with tempfile.TemporaryDirectory() as work:
        for row in rows:
            p = subprocess.run([binary, "--fields"], cwd=work, input=row["source"], text=True,
                               capture_output=True, timeout=5)
            warnings = p.stderr.splitlines()
            if p.returncode or p.stdout.count("\n") != 1 or any(
                    not w.startswith("warning: ") for w in warnings):
                raise ValueError(f"{row['source']} gave unexpected output {p!r}")
            result = dict(zip(FIELDS, p.stdout.removesuffix("\n").split("\t"), strict=True))
            result["warnings"] = " | ".join(w.removeprefix("warning: ") for w in warnings) or "-"
            problems = list(differences(row, result))
            if problems:
                raise ValueError(f"{row['source']} failed comparison: {', '.join(problems)}")
    print(f"{len(rows):,} additional expressions matched GNU R.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path, nargs="?", default=BINARY)
    check(parser.parse_args().binary.resolve())
