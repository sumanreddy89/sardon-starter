"""The checker end to end, as CHECK_PROMPT.md runs it, on the invented session in tests/sample."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AT = "2026-12-10T12:00:00+01:00"


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, check=True, capture_output=True, text=True).stdout


class EndToEnd(unittest.TestCase):
    def test_reads_to_verdicts_to_self_check(self):
        d = Path(tempfile.mkdtemp())
        s, ev = d / "session.jsonl", d / ".sardon-check"
        run("tests/sample/make_session.py", s)
        self.assertEqual(json.loads(run("tools/transcript_evidence.py", ev, "--transcript", s))["left_out"], {})
        verdicts = json.loads(run("tools/verify_done.py", ev, "--days", "7", "--at", AT, "--json"))
        got = {(v["agent"], v["date"]): (v["verdict"], v["check_reason"]) for v in verdicts}
        self.assertEqual(got[("Weather", "2026-12-09")][0], "Not verified")
        self.assertIn("12°", got[("Weather", "2026-12-09")][1])
        self.assertEqual(got[("Weather", "2026-12-08")][0], "Couldn't check")
        self.assertEqual(got[("Weather", "2026-12-10")][0], "Not verified")
        self.assertEqual(got[("Commitments", "2026-12-08")][0], "Not verified")
        self.assertEqual(got[("Commitments", "2026-12-09")], ("Verified", "presence only"))
        self.assertEqual(got[("Inbox tidy", "2026-12-06")], ("Verified", "independent"))
        (d / "v.json").write_text(json.dumps(verdicts))
        run("tests/sample/make_session.py", s, d / "v.json")
        run("tools/transcript_evidence.py", ev, "--after", "--transcript", s)
        self.assertEqual(json.loads(run("tools/verify_done.py", ev, "--self-check", d / "v.json"))["verdict"], "Verified")


if __name__ == "__main__":
    unittest.main()
