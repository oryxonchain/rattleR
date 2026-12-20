"""Compare two fresh GNU R runs with the frozen study and optional candidate."""
import argparse
import csv
from difflib import unified_diff
from pathlib import Path
import subprocess
import sys

from reference_env import REF, ROOT, expected_manifest, manifest, run_r, runtime

FIELDS = ("value", "type", "names", "missing", "warnings", "error")
HEADER = "\t".join(("case", *FIELDS))
EXAMPLE = ROOT / "examples/replicates.csv"


def parse(text, source):
    lines = text.splitlines()
    if not lines or lines[0] != HEADER:
        raise ValueError(f"{source}: expected TSV header {HEADER!r}")
    cases = {}
    for number, line in enumerate(lines[1:], 2):
        key, *fields = line.split("\t")
        if not key.strip() or len(fields) != len(FIELDS) or not all(fields):
            raise ValueError(f"{source}:{number}: invalid case or field count")
        if key in cases:
            raise ValueError(f"{source}:{number}: duplicate case {key!r}")
        cases[key] = dict(zip(FIELDS, fields, strict=True))
    if not cases:
        raise ValueError(f"{source}: empty transcript")
    return cases


def differences(expected, actual):
    for key, row in expected.items():
        if key not in actual:
            yield f"missing case {key}"
            continue
        for field in FIELDS:
            if row[field] != actual[key][field]:
                yield f"{key}.{field} expected {row[field]!r}, got {actual[key][field]!r}"
    for key in sorted(actual.keys() - expected.keys()):
        yield f"unexpected case {key}"


def compare(expected, actual, source):
    errors = list(differences(expected, actual))
    if errors:
        raise ValueError(source + ":\n  " + "\n  ".join(errors))


def check_environment(actual):
    expected = expected_manifest()
    if actual != expected:
        diff = unified_diff(expected.splitlines(True), actual.splitlines(True),
                            fromfile="reference/environment.tsv", tofile="current runtime")
        raise ValueError("GNU R environment changed\n" + "".join(diff))


def show_study(cases):
    equal = float(cases["study.equal"]["value"])
    pooled = float(cases["study.pooled"]["value"])
    samples = int(cases["study.n_samples"]["value"].removesuffix("L"))
    readings = int(cases["study.n_readings"]["value"].removesuffix("L"))
    print(f"Mean of {samples} independent sample means {cases['study.samples']['value']} = {equal:.1f}%")
    print(f"Mean of {readings} pooled readings = {pooled:.1f}%")
    print(f"Missing B reduces S3's pooled weight from 1/{samples} to 1/{readings}. "
          f"The pooled mean is {equal - pooled:.1f} percentage points lower.")


def check_scalars(home):
    # Run the fixed R example code only. The source column is input to rattleR.
    with (REF / "scalars.tsv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    expected = ["id\ttype\tvalue"] + [
        "\t".join([row["id"], row["type"], row["value"]]) for row in rows
    ]
    actual = run_r(home, REF / "scalars.R").splitlines()
    if expected != actual:
        raise ValueError("Scalar reference changed\n" + "\n".join(
            unified_diff(expected, actual, fromfile="reference/scalars.tsv", tofile="GNU R", lineterm="")
        ))
    print(f"{len(rows)} scalar types and values matched GNU R.")


def check_vectors(home):
    expected = (REF / "vectors.tsv").read_text(encoding="utf-8")
    actual = run_r(home, REF / "vectors.R")
    if expected != actual:
        diff = unified_diff(expected.splitlines(True), actual.splitlines(True),
                            fromfile="reference/vectors.tsv", tofile="GNU R")
        raise ValueError("Vector reference changed\n" + "".join(diff))
    print(f"{len(actual.splitlines()) - 1} vector records matched GNU R.")


def check(offline, candidate):
    expected = parse((REF / "expected.tsv").read_text(encoding="utf-8"), "reference")
    with runtime(offline) as home:
        check_environment(manifest(home))
        check_scalars(home)
        check_vectors(home)
        run_r(home, ROOT / "tests/replicates.R", REF / "replicates.R", EXAMPLE)
        command = (REF / "cases.R", REF / "replicates.R", EXAMPLE)
        first = parse(run_r(home, *command), "run 1")
        second = parse(run_r(home, *command), "run 2")
    compare(first, second, "run 2 differs from run 1")
    compare(expected, first, "reference mismatch")
    print(f"Environment matched. {len(first)} cases matched twice across {len(FIELDS)} fields.")
    show_study(first)
    if candidate is not None:
        actual = parse(candidate.read_text(encoding="utf-8"), str(candidate))
        compare(first, actual, str(candidate))
        print(f"{candidate} matched all {len(first)} cases.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use cached archives only")
    parser.add_argument("--candidate", type=Path, help="Check a candidate TSV against GNU R")
    args = parser.parse_args()
    try:
        check(args.offline, args.candidate)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
