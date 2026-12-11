"""The kit's evidence reader (tools/transcript_evidence.py), on invented transcripts."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import transcript_evidence as te  # noqa: E402

N = "mcp__claude_ai_Notion__"
HUB = """# Sardon Steadfast
## Config
```yaml
owner:
  name: Alex
  timezone: Europe/Berlin
hub:
  page_id: 0000
  tables:
    run_log: collection://aaaa
  views:
    run_log: view://run\\-log\\-1
    proposed_actions: view://pa-feed
    proposed_actions_all: view://pa-all
    weather: view://wx
```"""


class T:
    """Builds transcript entries: each call is a tool_use plus its tool_result."""

    def __init__(self):
        self.entries, self.n = [], 0

    def call(self, name, inp, result, error=False):
        self.n += 1
        i = f"t{self.n}"
        self.entries.append({"message": {"content": [{"type": "tool_use", "id": i, "name": name, "input": inp}]}})
        text = result if isinstance(result, str) else json.dumps(result)
        self.entries.append({"message": {"content": [{"type": "tool_result", "tool_use_id": i, "content": text, "is_error": error}]}})
        return self

    def read(self, view, rows, cursor=None, next_cursor=None):
        inp = {"mode": "view", "view_url": view}
        if cursor:
            inp["start_cursor"] = cursor
        res = {"results": rows, "has_more": bool(next_cursor)}
        if next_cursor:
            res["next_cursor"] = next_cursor
        return self.call(N + "notion-query-data-sources", inp, res)

    def standard(self):
        self.call(N + "notion-fetch", {"id": "0000"}, {"text": HUB})
        self.call("RemoteTrigger", {"action": "list"}, {"data": [{"name": "Weather", "cron_expression": "CRON_TZ=Europe/Berlin 30 6 * * *", "enabled": True}]})
        self.read("view://run-log-1", [{"url": "u1", "Agent": "Weather"}], next_cursor="c1")
        self.read("view://run-log-1", [{"url": "u0", "Agent": "Commitments"}], cursor="c1")
        self.read("view://pa-all", [{"url": "p1"}])
        self.read("view://wx", [{"url": "w1"}])
        return self


def build(t, after=False):
    d = tempfile.mkdtemp()
    m = te.build(t.entries, d, after=after)
    return m, {p.name: json.loads(p.read_text()) for p in Path(d).glob("*.json")}


class Build(unittest.TestCase):
    def test_all_files_from_the_reads_with_pages_joined(self):
        m, f = build(T().standard())
        self.assertEqual(m["left_out"], {})
        self.assertEqual([r["url"] for r in f["run_log.json"]["results"]], ["u1", "u0"])
        self.assertFalse(f["run_log.json"]["has_more"])
        self.assertEqual(f["run_log.json"]["sorted"], "Date desc")
        self.assertEqual(f["config.json"], {"timezone": "Europe/Berlin"})
        self.assertEqual(f["routines.json"]["data"][0]["name"], "Weather")
        self.assertEqual(f["weather.json"]["results"], [{"url": "w1"}])

    def test_a_read_that_stopped_early_is_marked_incomplete(self):
        t = T().standard()
        t.read("view://pa-all", [{"url": "p9"}], next_cursor="more")
        _, f = build(t)
        self.assertTrue(f["proposed_actions.json"]["has_more"])

    def test_a_view_never_read_is_left_out(self):
        t = T()
        t.call(N + "notion-fetch", {"id": "0000"}, {"text": HUB})
        t.read("view://run-log-1", [])
        m, f = build(t)
        self.assertIn("weather.json", m["left_out"])
        self.assertNotIn("weather.json", f)

    def test_no_hub_fetch_means_no_config_and_no_views(self):
        t = T()
        t.read("view://run-log-1", [])
        m, f = build(t)
        self.assertIn("config.json", m["left_out"])
        self.assertNotIn("run_log.json", f)

    def test_an_error_result_is_never_used(self):
        t = T().standard()
        t.entries = t.entries[:-2]
        t.call(N + "notion-query-data-sources", {"mode": "view", "view_url": "view://wx"}, "rate limited", error=True)
        m, f = build(t)
        self.assertIn("weather.json", m["left_out"])

    def test_text_after_the_json_is_refused(self):
        t = T().standard()
        t.entries = t.entries[:-2]
        t.call(N + "notion-query-data-sources", {"mode": "view", "view_url": "view://wx"}, '{"results": []} and more')
        m, _ = build(t)
        self.assertIn("isn't JSON", m["left_out"]["weather.json"])

    def test_before_and_after_the_check_writes(self):
        t = T().standard()
        t.call("Bash", {"command": "python3 tools/verify_done.py .sardon-check --days 7 --json > .sardon-check/verdicts.json"}, "")
        t.call(N + "notion-update-page", {"page_id": "u1", "command": "update_properties", "properties": {"Check": "Verified", "Check reason": "own rows"}}, {"ok": True})
        t.read("view://run-log-1", [{"url": "u1", "Agent": "Weather", "Check": "Verified"}])
        m, f = build(t, after=True)
        self.assertEqual(m["check_writes_seen"], 1)
        self.assertNotIn("Check", f["run_log.json"]["results"][0], "the before read is the one before the writes")
        self.assertEqual(f["run_log_after.json"]["results"][0]["Check"], "Verified")

    def test_after_without_a_new_read_is_left_out(self):
        t = T().standard()
        t.call(N + "notion-update-page", {"page_id": "u1", "properties": {"Check": "Verified"}}, {"ok": True})
        m, _ = build(t, after=True)
        self.assertIn("run_log_after.json", m["left_out"])

    def test_a_large_result_saved_to_a_file_is_read_whole(self):
        d = tempfile.mkdtemp()
        saved = Path(d) / "big.json"
        saved.write_text(json.dumps({"results": [{"url": "w-big"}], "has_more": False}))
        t = T().standard()
        t.entries = t.entries[:-2]
        t.call(N + "notion-query-data-sources", {"mode": "view", "view_url": "view://wx"},
               f"<persisted-output>Output too large. Full output saved to: {saved}</persisted-output>")
        _, f = build(t)
        self.assertEqual(f["weather.json"]["results"], [{"url": "w-big"}])

    def test_old_files_are_removed_before_writing(self):
        d = tempfile.mkdtemp()
        (Path(d) / "weather.json").write_text('{"results": [{"url": "stale"}]}')
        t = T()
        t.call(N + "notion-fetch", {"id": "0000"}, {"text": HUB})
        te.build(t.entries, d)
        self.assertFalse((Path(d) / "weather.json").exists())


class Config(unittest.TestCase):
    def test_reads_timezone_and_unescaped_views(self):
        c = te.hub_config(HUB)
        self.assertEqual(c["timezone"], "Europe/Berlin")
        self.assertEqual(c["views"]["run_log"], "view://run-log-1")
        self.assertEqual(c["views"]["proposed_actions_all"], "view://pa-all")

    def test_a_page_without_config_gives_nothing(self):
        self.assertIsNone(te.hub_config("# Some other page\nNothing here."))


class Transcript(unittest.TestCase):
    def test_folder_name_like_claude_code(self):
        p = te.project_dir("/srv/work/my.repo", home="/srv/home")
        self.assertEqual(p.name, "-srv-work-my-repo")

    def test_two_busy_transcripts_are_refused(self):
        d = tempfile.mkdtemp()
        for n in ("a", "b"):
            (Path(d) / f"{n}.jsonl").write_text("{}\n")
        with self.assertRaises(te.Unusable):
            te.find_transcript(d)

    def test_newest_quiet_transcript_is_used(self):
        d = tempfile.mkdtemp()
        old, new = Path(d) / "old.jsonl", Path(d) / "new.jsonl"
        old.write_text("{}\n")
        new.write_text("{}\n")
        t = time.time() - 3600
        os.utime(old, (t, t))
        self.assertEqual(te.find_transcript(d), new)

    def test_a_broken_line_other_than_the_last_is_refused(self):
        d = tempfile.mkdtemp()
        p = Path(d) / "s.jsonl"
        p.write_text('{"a": 1}\nnot json\n{"b": 2}\n')
        with self.assertRaises(te.Unusable):
            te.read_entries(p)
        p.write_text('{"a": 1}\n{"b": 2}\n{"half')
        self.assertEqual(len(te.read_entries(p)), 2)


if __name__ == "__main__":
    unittest.main()
