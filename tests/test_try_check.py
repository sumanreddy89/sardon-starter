"""tools/try_check.py runs with no hub, and the README's example is what it really prints."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TryCheck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = subprocess.run([sys.executable, "tools/try_check.py"], cwd=ROOT, check=True,
                                 capture_output=True, text=True).stdout

    def test_one_run_of_each_verdict(self):
        for verdict, agent, day in (("Verified", "Inbox tidy", "2026-12-06"), ("Not verified", "Weather", "2026-12-09"),
                                    ("Couldn't check", "Weather", "2026-12-08")):
            self.assertRegex(self.out, rf"(?m)^{re.escape(verdict)}\s+{agent}\s+{day}\s+\S")

    def test_readme_example_matches_the_output(self):
        readme = (ROOT / "README.md").read_text()
        example = readme[readme.index("## What the check looks like"):readme.index("### Try the checker")]
        self.assertIn("python3 tools/try_check.py", readme)
        for quoted in re.findall(r'\| "([^"]+)": ', example):
            self.assertIn(quoted, self.out)
        self.assertEqual(len(re.findall(r'\| "([^"]+)": ', example)), 2)
        self.assertIn("independent", self.out)

    def test_couldnt_check_is_explained(self):
        m = re.search(r"(\d+) runs: (\d+) Verified, (\d+) Not verified, (\d+) Couldn't check", self.out)
        self.assertIn(f"All {m[4]} Couldn't check are older Weather runs", self.out)
        readme = (ROOT / "README.md").read_text()
        self.assertIn(f"{m[4]} of the {m[1]} runs are Couldn't check, all of them older Weather runs", readme)


if __name__ == "__main__":
    unittest.main()
