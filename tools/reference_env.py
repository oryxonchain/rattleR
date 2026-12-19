"""Run the reference in a disposable GNU R installation on Debian 13 amd64."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "reference"
BASE = "https://cran.r-project.org/bin/linux/debian/trixie-cran46/"


def packages():
    for line in (REF / "linux-amd64.sha256").read_text().splitlines():
        digest, name = line.split()
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or not re.fullmatch(
            r"r-[a-z0-9.-]+_[0-9.~+-]+(?:trixiecran)[0-9.]+_(?:amd64|all)\.deb", name
        ):
            raise ValueError(f"Invalid reference package entry: {name}")
        yield name, digest


def verify(path, expected):
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    if digest != expected:
        raise ValueError(f"Checksum mismatch for {path.name}. Remove the bad archive and retry.")


def obtain(cache, name, digest, offline):
    archive = cache / name
    if archive.is_file():
        verify(archive, digest)
        return archive
    if offline:
        raise ValueError(f"Missing archive in offline mode: {name}")
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        pending = Path(tmp) / name
        subprocess.run([
            "curl", "--disable", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
            "--retry", "2", "--max-time", "180", BASE + name, "-o", pending,
        ], check=True)
        verify(pending, digest)
        pending.replace(archive)
    return archive


def install(root, archives):
    for archive in archives:
        subprocess.run(["dpkg-deb", "--extract", archive, root], check=True)
    # Debian's absolute /etc/R symlinks must stay inside this extraction.
    home = root / "usr/lib/R"
    for link in (home / "etc").iterdir():
        if link.is_symlink():
            if os.readlink(link) != "/etc/R/" + link.name:
                raise ValueError(f"Unexpected R configuration link: {link.name}")
            config = root / "etc/R" / link.name
            if link.name == "Renviron":
                config = home / "etc/Renviron.ucf"
            link.unlink()
            shutil.copyfile(config, link)
    return home


@contextmanager
def runtime(offline=False):
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise ValueError("The pinned runtime requires x86-64 Linux. See reference/README.md.")
    cache = ROOT / "build/debs"
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [pool.submit(obtain, cache, name, digest, offline) for name, digest in packages()]
        archives = [job.result() for job in jobs]
    with tempfile.TemporaryDirectory(dir=cache.parent) as tmp:
        home = install(Path(tmp), archives)
        yield home


def run_r(home, script, *args):
    # A fresh HOME and vanilla startup for every run. Only the pinned library is visible.
    with tempfile.TemporaryDirectory(dir=home.parent) as sandbox:
        env = {
            "PATH": "/usr/bin:/bin", "HOME": sandbox, "TMPDIR": sandbox,
            "TZ": "UTC", "LC_ALL": "C", "LANGUAGE": "en",
            "R_HOME": str(home), "R_SHARE_DIR": str(home.parents[1] / "share/R/share"),
            "R_INCLUDE_DIR": str(home.parents[1] / "share/R/include"),
            "R_DOC_DIR": str(home.parents[1] / "share/doc/R"),
            "R_LIBS_SITE": "NULL", "R_LIBS_USER": "NULL",
            "LD_LIBRARY_PATH": str(home / "lib"), "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
        }
        return subprocess.check_output([
            home / "bin/exec/R", "--vanilla", "--slave", "--file=" + str(script),
            "--args", *args,
        ], env=env, cwd=sandbox, text=True, encoding="utf-8", timeout=60)


def manifest(home):
    return run_r(home, REF / "manifest.R")


def expected_manifest():
    return (REF / "environment.tsv").read_text(encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Use cached archives only")
    args = parser.parse_args()
    try:
        with runtime(args.offline) as installation:
            sys.stdout.write(manifest(installation))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
