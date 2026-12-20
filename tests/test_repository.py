"""Catch stale local links and disagreements between the published inventories."""
import csv
from collections import Counter
from pathlib import Path
import re
import subprocess
import unittest
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t", quoting=csv.QUOTE_NONE))


class RepositoryTests(unittest.TestCase):
    def test_local_links(self):
        # Only tracked paths count. A local build or an uncommitted file can hide a bad link.
        index = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        files = {ROOT / name for name in index.decode().split("\0") if name}
        directories = {parent for path in files for parent in path.parents if parent.is_relative_to(ROOT)}
        for page in sorted(files):
            if page.suffix.lower() != ".md":
                continue
            for link in re.findall(r"\]\(([^\s)]+)\)", page.read_text(encoding="utf-8")):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                with self.subTest(page=page.relative_to(ROOT), link=link):
                    target = (page.parent / unquote(url.path)).resolve() if url.path else page
                    self.assertTrue(target in files or target in directories, f"Untracked link target {link}")
                    self.assertTrue(target.exists(), f"Missing link target {link}")
                    if url.fragment and target.suffix.lower() == ".md":
                        headings = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                        slugs = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                        self.assertIn(unquote(url.fragment), slugs)

    def test_package_versions_and_exports(self):
        manifest = {r["field"]: r["value"] for r in rows("reference/environment.tsv")}
        versions = {k.removeprefix("package."): v for k, v in manifest.items() if k.startswith("package.")}
        packages = rows("map/packages.tsv")
        self.assertEqual(len(packages), int(manifest["packages"]))
        self.assertEqual({p["package"]: p["version"] for p in packages}, versions)
        exports = rows("map/exports.tsv")
        self.assertEqual(Counter(r["package"] for r in exports),
                         Counter({p["package"]: int(p["exports"]) for p in packages}))
        for entry in exports:
            self.assertEqual(entry["version"], versions[entry["package"]], entry["package"])

    def test_expression_grammar_map(self):
        grammar = rows("map/grammar.tsv")
        coverage = rows("map/scalars.tsv")
        self.assertEqual([r["line"] for r in grammar], [r["line"] for r in coverage])
        examples = rows("reference/scalars.tsv")
        names = {r["id"] for r in examples}
        self.assertEqual(len(examples), len(names))
        vectors = rows("reference/vectors.tsv")
        vector_names = {"vector:" + r["id"] for r in vectors}
        self.assertEqual(len(vectors), len(vector_names))
        names.update(vector_names)
        for entry in coverage:
            with self.subTest(line=entry["line"]):
                self.assertTrue(entry["scope"].strip())
                self.assertIn(entry["status"], ("case", "gap"))
                if entry["status"] == "case":
                    self.assertIn(entry["case"], names)
                else:
                    self.assertEqual(entry["case"], "-")

    def test_documented_inventory(self):
        readme = (ROOT / "map/README.md").read_text(encoding="utf-8")
        for name in ("grammar", "types", "primitives", "packages", "exports"):
            with self.subTest(table=name):
                table = rows(f"map/{name}.tsv")
                self.assertRegex(readme, rf"\]\({name}\.tsv\)\s*\|\s*{len(table):,}\b")
                if name == "primitives":
                    count = sum(row["platform"] != "windows" for row in table)
                    self.assertRegex(readme, rf"\b{count:,} [^|\n]*non-Windows")


if __name__ == "__main__":
    unittest.main()
