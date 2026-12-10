import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import check_public  # noqa: E402


class ConfigTerms(unittest.TestCase):
    def test_words_from_config_values_skip_bare_years_but_keep_ids(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "owner.yaml"
            cfg.write_text('note: "Plan agreed 23 Nov 2026 with acct AB12345"\nentry_id: 9081726\n')
            with mock.patch.object(check_public, "CONFIG", cfg):
                terms = check_public.config_terms()
        self.assertNotIn("2026", terms)
        self.assertNotIn("23", terms)  # no digits-only word under 4 digits is split out of "23 Nov"
        self.assertIn("AB12345", terms)
        self.assertIn("9081726", terms)  # a whole value is always private, whatever it looks like


    def test_only_years_are_let_through_other_numbers_still_count(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "owner.yaml"
            cfg.write_text('home: "Flat 4, 10115 Berlin since 2019"\n')
            with mock.patch.object(check_public, "CONFIG", cfg):
                terms = check_public.config_terms()
        self.assertIn("10115", terms)  # a postcode is still private
        self.assertNotIn("2019", terms)


class OwnerYamlNeverInGit(unittest.TestCase):
    def test_a_staged_owner_yaml_fails_the_check(self):
        import subprocess
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            (root / "config").mkdir()
            (root / "config" / "owner.yaml").write_text("owner:\n  name: Someone\n")
            with mock.patch.object(check_public, "ROOT", root):
                self.assertFalse(check_public.private_config_in_git())
                subprocess.run(["git", "add", "-f", "config/owner.yaml"], cwd=root, check=True)
                self.assertTrue(check_public.private_config_in_git())


def labels(line):
    """The generic-pattern labels that fire on one line, the way main() applies them."""
    found = set()
    for label, pattern in check_public.GENERIC_PATTERNS.items():
        for m in pattern.finditer(line):
            if "example" not in m.group(0):
                found.add(label)
    return found


class GenericPatterns(unittest.TestCase):
    """Identifier shapes found by the 10 Dec 2026 line-by-line read that the old check missed."""

    def test_flags_each_identifier_shape(self):
        cases = {
            "Notion ID": ["page 0f1e2d3c4b5a69788796a5b4c3d2e1f0 was opened",
                          "view://0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"],
            "Notion link": ["https://app.notion.com/p/0f1e2d3c4b5a69788796a5b4c3d2e1f0"],
            "artifact link": ["see claude.ai/artifact/AbCdEfGhIjKlMnOpQrSt"],
            "claude.ai session or routine link": ["(https://claude.ai/code/session_0AbCdEfGhIjKlMnOpQrStUv)",
                                                  "https://claude.ai/code/routines/trig_0AbCdEfGhIjKlMnOpQrStUv"],
            "routine id": ["routine trig_0ZyXwVuTsRqPoNmLkJiHgF"],
            "environment or session ID": ["env_0AbCdEfGhIjKlMnOpQrSt", "log cse_0ZyXwVuTsRqPoNmLkJiHgF"],
            "Gmail message ID": ["#inbox/FMfcgzAbCdEfGhIjKlMnOpQrSt", "thread-f:1000000000000000001"],
            "email address": ["alerts@somebank.in"],
            "phone number": ["call +44 20 7946 0000 today", "+1 555 010 0000"],
            "home-folder path": ["/Users/someone/Projects/x", "/home/someone/notes", "~/Projects/backups/x",
                                 "kept in ~/evidence/"],
        }
        for label, lines in cases.items():
            for line in lines:
                with self.subTest(label=label, line=line):
                    self.assertIn(label, labels(line))

    def test_leaves_ordinary_text_alone(self):
        clean = [
            "git commit 0123456789012345678901234567890123456789",  # 40 hex: a commit, not a Notion ID
            "sha256 " + "a" * 64,
            "write to ~/.claude/settings.json or ~/.config/x",
            "clears ~/Library/Caches and ~/Downloads",
            "the routine runs in /home/claude/sardon-starter",
            'cleanMd = (s) => s.replace(/\\~/g, "~")',
            "mail me@example.com or boss@example.org",
            "Europe/Berlin, 2026-12-04T09:00, PR #27, view://demo-9a1ea239",
            "sessions and environments are named in config",
            "costs 20 EUR, call 112",
        ]
        for line in clean:
            with self.subTest(line=line):
                self.assertEqual(labels(line), set())

    def test_private_terms_in_owner_yaml_catch_names_patterns_cannot(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "owner.yaml"
            cfg.write_text("private_terms:\n  - Northwind Legal\n  - Streamly\n")
            with mock.patch.object(check_public, "CONFIG", cfg):
                terms = check_public.config_terms()
        self.assertIn("Northwind Legal", terms)
        self.assertIn("Streamly", terms)


if __name__ == "__main__":
    unittest.main()
