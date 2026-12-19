"""Install the pinned research compiler and Bazel in this checkout."""
import hashlib
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / "third_party/rattle"
SOURCE = "https://github.com/anthropics/rattle.git"
REVISION = "3237c1496bb7566637d2bacf51c67d8c984d4e56"
RUST = "nightly-2026-08-15"
BAZEL = ROOT / "build/toolchain/bazel"
BAZEL_VERSION = "9.3.1"
BAZEL_SHA = "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c"
BAZEL_URL = f"https://releases.bazel.build/{BAZEL_VERSION}/release/bazel-{BAZEL_VERSION}-linux-x86_64"
# Unofficial binary. Two independent bootstraps report the same executable digest.
RATTLE = UPSTREAM / "rattle/build/rattle"
RATTLE_URL = ("https://github.com/aarondcarr/rattle-automata/releases/download/"
              "build-3237c1496/rattle-3237c1496-x86_64-linux.tar.gz")
ARCHIVE_SHA = "b789cff3596df023e9e2111917d9581af5771f19610c300db3619bec0fd88441"
RATTLE_SHA = "f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(path, expected):
    if path.is_symlink() or digest(path) != expected:
        raise ValueError(f"Unexpected file or SHA-256 mismatch at {path}")


def check_host():
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise ValueError("Rattle requires x86-64 Linux")
    if "avx2" not in Path("/proc/cpuinfo").read_text().split():
        raise ValueError("Rattle requires an AVX2 processor")
    print(f"Linux {platform.release()} x86_64 with AVX2")


def check_source():
    def git(*args):
        return subprocess.check_output(["git", "-C", UPSTREAM, *args], text=True).strip()

    if git("rev-parse", "HEAD") != REVISION or git("status", "--porcelain"):
        raise ValueError(f"Expected a clean upstream tree at {REVISION}")
    with (UPSTREAM / "antt/rust-toolchain.toml").open("rb") as f:
        if tomllib.load(f)["toolchain"]["channel"] != RUST:
            raise ValueError("AnTT Rust toolchain changed")
    for directory in (ROOT, UPSTREAM / "rattle"):
        if (directory / ".bazelversion").read_text().strip() != BAZEL_VERSION:
            raise ValueError("Bazel version changed")
    print(f"Rattle {REVISION} | bootstrap Rust {RUST} | Bazel {BAZEL_VERSION}")


def install_binary(path, url, expected, archive=False):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            target = Path(tmp) / path.name
            download = Path(tmp) / "release.tar.gz" if archive else target
            subprocess.run(["curl", "--disable", "-fsSL", "--retry", "3", "--max-time", "300",
                            "--proto", "=https", "--proto-redir", "=https", url, "-o", download],
                           check=True)
            if archive:
                verify(download, ARCHIVE_SHA)
                with tarfile.open(download, "r:gz") as bundle:
                    member = bundle.getmember("rattle")
                    if not member.isfile():
                        raise ValueError("Expected a regular rattle executable")
                    with bundle.extractfile(member) as source, target.open("wb") as dest:
                        shutil.copyfileobj(source, dest)
            verify(target, expected)
            target.chmod(0o755)
            target.replace(path)
    verify(path, expected)
    print(f"{path.name} sha256 {expected}")


def prepare():
    check_host()
    if not UPSTREAM.exists():
        UPSTREAM.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=UPSTREAM.parent) as tmp:
            checkout = Path(tmp) / "rattle"
            subprocess.run(["git", "init", "-q", checkout], check=True)
            subprocess.run(["git", "-C", checkout, "fetch", "--depth=1", SOURCE, REVISION], check=True)
            subprocess.run(["git", "-C", checkout, "checkout", "-q", "--detach", REVISION], check=True)
            checkout.rename(UPSTREAM)
    check_source()
    install_binary(BAZEL, BAZEL_URL, BAZEL_SHA)
    install_binary(RATTLE, RATTLE_URL, RATTLE_SHA, archive=True)


if __name__ == "__main__":
    try:
        prepare()
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as exc:
        sys.exit(str(exc))
