"""Checks that the generated manifests match the skills. Run: python3 -m unittest discover -s tests"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/testing"
SKILLS = PLUGIN / "skills"
MANIFESTS = (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json", "plugins/testing/plugin.json",
             "plugins/testing/.claude-plugin/plugin.json", "plugins/testing/.codex-plugin/plugin.json",
             "plugins/testing/skills/index.json")


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class Catalog(unittest.TestCase):
    def test_manifests_are_up_to_date(self):
        before = {path: (ROOT / path).read_bytes() for path in MANIFESTS}
        subprocess.run([sys.executable, str(ROOT / "scripts/build_manifests.py")], check=True)
        self.assertEqual({path: (ROOT / path).read_bytes() for path in MANIFESTS}, before)

    def test_every_catalog_points_at_the_plugin(self):
        claude, codex = load(MANIFESTS[0]), load(MANIFESTS[1])
        self.assertEqual((ROOT / claude["plugins"][0]["source"]).resolve(), PLUGIN)
        self.assertEqual((ROOT / codex["plugins"][0]["source"]["path"]).resolve(), PLUGIN)
        self.assertEqual({load(path)["name"] for path in MANIFESTS[2:5]}, {"testing"})
        self.assertEqual(len({load(path)["version"] for path in MANIFESTS[2:5]}), 1)

    def test_skills_are_valid_and_fully_listed(self):
        listed = {entry["name"]: set(entry["files"]) for entry in load(MANIFESTS[5])["skills"]}
        self.assertEqual(set(listed), {path.parent.name for path in SKILLS.glob("*/SKILL.md")})
        for name, files in listed.items():
            tracked = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "."], cwd=SKILLS / name,
                                     check=True, capture_output=True, text=True).stdout.split()
            self.assertEqual(files, set(tracked), name)
            head = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
            self.assertEqual(re.search(r"^name: (.+)$", head, re.M).group(1), name)
            self.assertLessEqual(len(re.search(r"^description: (.+)$", head, re.M).group(1)), 1024)

    def test_links_resolve(self):
        for page in [ROOT / "README.md", *SKILLS.rglob("*.md")]:
            for link in re.findall(r"\]\(([^)#]+)\)", page.read_text(encoding="utf-8")):
                if "://" not in link:
                    self.assertTrue((page.parent / link).exists(), f"{page}: {link}")


if __name__ == "__main__":
    unittest.main()
