"""Build the fixed study in fresh workspaces and test a false postcondition."""
import argparse
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from rattle_toolchain import BAZEL, ROOT, UPSTREAM, digest, prepare

TARGET = "//examples/study:study"
MAIN = Path("examples/study/src/main.rt")
OUT = ROOT / "build/proof"


def copy_study(workspace, wrong):
    for name in (".bazelversion", "MODULE.bazel", "MODULE.bazel.lock"):
        shutil.copyfile(ROOT / name, workspace / name)
    for folder in ("kernel", "examples/study"):
        shutil.copytree(ROOT / folder, workspace / folder)
    (workspace / "third_party").mkdir()
    (workspace / "third_party/rattle").symlink_to(UPSTREAM, target_is_directory=True)
    path = workspace / MAIN
    source = path.read_text(encoding="utf-8")
    claim = "ensures { result ≡ 92 }"
    if source.count(claim) != 1:
        raise ValueError("Expected exactly one claim of 92 in the study")
    if wrong:
        path.write_text(source.replace(claim, "ensures { result ≡ 93 }"), encoding="utf-8")


def tree_rss(pid):
    """Sample Linux RSS for the batch build and its subprocesses, in KiB."""
    total = 0
    pending = [pid]
    seen = set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        proc = Path("/proc") / str(current)
        try:
            for line in (proc / "status").read_text().splitlines():
                if line.startswith("VmRSS:"):
                    total += int(line.split()[1])
                    break
            for child_list in proc.glob("task/*/children"):
                try:
                    pending.extend(int(pid) for pid in child_list.read_text().split())
                except (ProcessLookupError, FileNotFoundError):
                    pass
        except (ProcessLookupError, FileNotFoundError):
            pass
    return total


def run_build(base, workspace, output):
    # Never reuse proofs. Only the pinned toolchain and dependency downloads persist.
    command = [
        BAZEL, "--batch", "--ignore_all_rc_files", f"--output_base={base}",
        "--host_jvm_args=-Xmx768m", "build", "--jobs=1", "--lockfile_mode=error",
        "--define=checked=off", "--color=no", "--curses=no",
        f"--execution_log_json_file={output / 'actions.json'}", TARGET,
    ]
    before = time.monotonic()
    peak = 0
    with (output / "build.log").open("w", encoding="utf-8") as log:
        with subprocess.Popen(command, cwd=workspace, stdout=log, stderr=subprocess.STDOUT) as proc:
            while proc.poll() is None:
                peak = max(peak, tree_rss(proc.pid))
                time.sleep(0.5)
    metrics = {"seconds": round(time.monotonic() - before, 1), "peak_tree_rss_mib": round(peak / 1024, 1),
               "bazel_exit": proc.returncode}
    print(json.dumps(metrics), flush=True)
    return metrics


def actions(path):
    # Bazel emits a stream of JSON objects, one for each executed action.
    decoder = json.JSONDecoder()
    data = path.read_text(encoding="utf-8")
    pos = 0
    while pos < len(data):
        if data[pos].isspace():
            pos += 1
            continue
        entry, pos = decoder.raw_decode(data, pos)
        yield entry


def check_actions(entries, wrong):
    seen = set()
    for action in entries:
        mnemonic = action["mnemonic"]
        label = action.get("targetLabel")
        args = action.get("commandArgs", [])
        flags = {arg.partition("=")[0] for arg in args}
        if mnemonic == "RattleTake" or flags & {"--unproved", "--axiom"}:
            raise ValueError("Unexpected cached proof, unchecked build or axiom")
        if label in (TARGET, "//kernel:flask") and "--unproved-module" in flags:
            raise ValueError("A rattleR module was excluded from the proof")
        if mnemonic in ("RattleTheorem", "RattleVerdict") and label in (TARGET, "//kernel:flask"):
            if action.get("cacheHit"):
                raise ValueError("Expected a fresh proof action")
            seen.add((label, mnemonic, action.get("exitCode", 0)))
    required = {(TARGET, "RattleTheorem", int(wrong))}
    if not wrong:
        required |= {("//kernel:flask", "RattleTheorem", 0), (TARGET, "RattleVerdict", 0)}
    if not required.issubset(seen):
        raise ValueError(f"Missing proof actions {required - seen}")
    return sorted(seen)


def check_rejection(status, log):
    # An out-of-memory kill, syntax error or download failure is never proof evidence.
    if status != 1 or "`main` has goals that its tactic doesn't prove" not in log:
        raise ValueError("Expected the proof checker to reject main's postcondition")
    if not re.search(r"^\s*goal returns, line [0-9]+\s*:\s*⟦result ≡ 93⟧", log, re.MULTILINE):
        raise ValueError("Expected the unsolved return goal for 93")


def check_case(name):
    wrong = name == "wrong"
    output = OUT / name
    output.mkdir(exist_ok=True, parents=True)
    for filename in ["actions.json", "build.log", "result.json", "study"]:
        (output / filename).unlink(missing_ok=True)
    print(f"Starting {name} in a fresh Bazel output base", flush=True)
    with tempfile.TemporaryDirectory() as temp:
        workspace = Path(temp) / "src"
        workspace.mkdir()
        copy_study(workspace, wrong)
        result = run_build(Path(temp) / "output", workspace, output)
        log = (output / "build.log").read_text(encoding="utf-8")
        binary = workspace / "bazel-bin/examples/study/study"
        try:
            if wrong:
                check_rejection(result["bazel_exit"], log)
                if binary.exists():
                    raise ValueError("The false claim produced an executable")
            elif result["bazel_exit"] != 0:
                raise ValueError("Rattle build failed")
            if "this verdict is conditional" in log or binary.with_suffix(".verdict.axioms").exists():
                raise ValueError("Unexpected conditional verdict")
            result["proof_actions"] = check_actions(actions(output / "actions.json"), wrong)
            if not wrong:
                status = subprocess.run([binary], cwd=workspace, timeout=10, check=False).returncode
                if status != 92:
                    raise ValueError(f"Study returned {status}, expected 92")
                shutil.copy2(binary, output / "study")
                result.update(study_exit=status, sha256=digest(binary))
        except (ValueError, OSError, KeyError):
            print(log[-4000:], file=sys.stderr)
            raise
    result["axioms"] = None if wrong else []
    summary = json.dumps(result, indent=2, sort_keys=True)
    (output / "result.json").write_text(summary + "\n", encoding="utf-8")
    print(summary, flush=True)
    if wrong:
        print("Rattle rejected the claim of 93. No executable was emitted.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("all", "valid", "repeat", "wrong"), default="all")
    args = parser.parse_args()
    prepare()
    if args.case == "all":
        first = check_case("valid")
        second = check_case("repeat")
        if first["sha256"] != second["sha256"]:
            raise ValueError("The two builds produced different executables")
        print("Fresh executables match byte for byte.")
        check_case("wrong")
    else:
        check_case(args.case)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
