"""The kit's check (tools/verify_done.py), on invented hub data. Run: python3 -m unittest discover tests"""
import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import verify_done as v  # noqa: E402

BERLIN = ZoneInfo("Europe/Berlin")
ROUTINES = {"data": [
    {"name": "Weather", "cron_expression": "CRON_TZ=Europe/Berlin 30 6 * * *", "enabled": True},
    {"name": "Commitments", "cron_expression": "CRON_TZ=Europe/Berlin 20 7 * * 1-5", "enabled": True},
    {"name": "Inbox tidy", "cron_expression": "CRON_TZ=Europe/Berlin 0 11 * * 0", "enabled": True},
]}


def log_row(agent, day, pub, summary, url=None, **kw):
    return {"url": url or f"https://www.notion.so/{agent.replace(' ', '')}-{day}", "Agent": agent, "Summary": summary,
            "Result": "Done", "date:Date:start": day, "date:Published at:start": pub, **kw}


def wx(day, kind, low, high, feels, updated):
    return {"Day": f"Berlin {day}", "Place": "Berlin", "Kind": kind, "date:Date:start": day,
            "Low": low, "High": high, "Feels": feels, "date:Updated:start": updated}


class Hub:
    """An evidence folder with invented reads."""

    def __init__(self, runs, weather=None, proposed=None, routines=ROUTINES, tz="Europe/Berlin"):
        self.dir = tempfile.TemporaryDirectory()
        p = Path(self.dir.name)
        files = {"run_log.json": {"results": runs, "has_more": False, "sorted": "Date desc"},
                 "proposed_actions.json": {"results": proposed or [], "has_more": False},
                 "routines.json": routines, "config.json": {"timezone": tz}}
        if weather is not None:
            files["weather.json"] = {"results": weather, "has_more": False}
        for name, data in files.items():
            if data is not None:
                (p / name).write_text(json.dumps(data))

    def check(self, at, days=0):
        v.TZ = BERLIN
        at = datetime.fromisoformat(at)
        start = datetime.combine(at.astimezone(BERLIN).date(), datetime.min.time(), BERLIN)
        from datetime import timedelta
        start -= timedelta(days=days)
        cfg = json.loads(v.DONE_WHEN.read_text())
        self.last = v.check_at(v.Evidence(self.dir.name), cfg, at, start)
        return {(r["agent"], r["date"].isoformat()): r for r in self.last}


THU = "2026-12-10T12:00:00+01:00"
GOOD_WX = [wx("2026-12-10", "Today", 1, 4, -3, "2026-12-10T05:10:00Z"), wx("2026-12-11", "Tomorrow", 2, 6, 0, "2026-12-10T05:10:00Z")]
WX_RUN = log_row("Weather", "2026-12-10", "2026-12-10T06:41:00+01:00", "Berlin today 1–4°, ice risk; tomorrow 2–6°, dry")
CM_RUN = log_row("Commitments", "2026-12-10", "2026-12-10T07:31:00+01:00", "2 new (1 I owe, 1 they owe), 1 closed")


class Weather(unittest.TestCase):
    def test_rows_and_numbers_agree_verified_own_rows(self):
        r = Hub([WX_RUN, CM_RUN], GOOD_WX).check(THU)[("Weather", "2026-12-10")]
        self.assertEqual((r["verdict"], r["check_reason"]), ("Verified", "own rows"))
        self.assertEqual(r["what"], "06:30 run")

    def test_a_temperature_not_in_the_rows_fails(self):
        run = {**WX_RUN, "Summary": "Berlin today 1–5°, ice risk; tomorrow 2–6°"}
        r = Hub([run, CM_RUN], GOOD_WX).check(THU)[("Weather", "2026-12-10")]
        self.assertEqual(r["verdict"], "Not verified")
        self.assertIn("5°", r["check_reason"])

    def test_no_row_for_tomorrow_fails(self):
        r = Hub([WX_RUN, CM_RUN], GOOD_WX[:1]).check(THU)[("Weather", "2026-12-10")]
        self.assertEqual(r["verdict"], "Not verified")
        self.assertIn("no Weather row for 11 Dec", r["reasons"])

    def test_rows_rewritten_after_the_run_couldnt_check(self):
        later = [{**w, "date:Updated:start": "2026-12-10T10:00:00Z"} for w in GOOD_WX]
        r = Hub([WX_RUN, CM_RUN], later).check(THU)[("Weather", "2026-12-10")]
        self.assertEqual(r["verdict"], "Couldn't check")

    def test_missing_weather_read_couldnt_check_never_pass(self):
        r = Hub([WX_RUN, CM_RUN], None).check(THU)[("Weather", "2026-12-10")]
        self.assertEqual(r["verdict"], "Couldn't check")
        self.assertIn("weather.json missing", r["check_reason"])

    def test_notion_escaped_values_are_read(self):
        run = {**WX_RUN, "date:Published at:start": "2026-12-10T06:41\\:00+01\\:00"}
        r = Hub([run, CM_RUN], GOOD_WX).check(THU)[("Weather", "2026-12-10")]
        self.assertEqual(r["verdict"], "Verified")


class Commitments(unittest.TestCase):
    def test_presence_only_is_said_plainly(self):
        r = Hub([WX_RUN, CM_RUN], GOOD_WX).check(THU)[("Commitments", "2026-12-10")]
        self.assertEqual((r["verdict"], r["check_reason"]), ("Verified", "presence only"))

    def test_fired_without_a_row_fails(self):
        r = Hub([WX_RUN], GOOD_WX).check(THU)[("Commitments", "2026-12-10")]
        self.assertEqual(r["verdict"], "Not verified")
        self.assertIn("fired 10 Dec 07:20, no Run log row", r["check_reason"])

    def test_a_row_published_after_the_check_doesnt_count(self):
        late = {**CM_RUN, "date:Published at:start": "2026-12-10T13:00:00+01:00"}
        r = Hub([WX_RUN, late], GOOD_WX).check(THU)[("Commitments", "2026-12-10")]
        self.assertEqual(r["verdict"], "Not verified")

    def test_a_routine_that_just_fired_isnt_expected_yet(self):
        res = Hub([], GOOD_WX).check("2026-12-10T07:30:00+01:00")
        self.assertNotIn(("Commitments", "2026-12-10"), res)

    def test_switched_off_routine_isnt_expected(self):
        off = {"data": [dict(r, enabled=r["name"] != "Commitments") for r in ROUTINES["data"]]}
        res = Hub([WX_RUN], GOOD_WX, routines=off).check(THU)
        self.assertNotIn(("Commitments", "2026-12-10"), res)

    def test_routine_missing_from_the_list_couldnt_check(self):
        gone = {"data": [r for r in ROUTINES["data"] if r["name"] != "Commitments"]}
        r = Hub([WX_RUN], GOOD_WX, routines=gone).check(THU)[("Commitments", "2026-12-10")]
        self.assertEqual(r["verdict"], "Couldn't check")


SUN = "2026-12-06T15:00:00+01:00"


def tidy(day, status, done=None):
    r = {"url": f"https://www.notion.so/tidy-{day}-{status}", "From agent": "Inbox tidy", "Status": status,
         "date:Proposed on:start": day}
    if done:
        r["date:Done on:start"] = done
    return r


TIDY_RUN = log_row("Inbox tidy", "2026-12-06", "2026-12-06T11:09:00+01:00", "2 new proposals · 3 still waiting for you")


class InboxTidy(unittest.TestCase):
    rows = [tidy("2026-12-03", "Proposed"), tidy("2026-12-04", "Approved"), tidy("2026-12-05", "Proposed"),
            tidy("2026-11-27", "Declined"), tidy("2026-11-20", "Expired"), tidy("2026-11-30", "Done", "2026-12-01"),
            tidy("2026-12-06", "Proposed")]

    def test_waiting_count_matches_your_marks_verified_independent(self):
        r = Hub([TIDY_RUN], GOOD_WX, self.rows).check(SUN)[("Inbox tidy", "2026-12-06")]
        self.assertEqual((r["verdict"], r["check_reason"]), ("Verified", "independent"))

    def test_waiting_count_off_by_one_fails(self):
        run = {**TIDY_RUN, "Summary": "2 new proposals · 2 still waiting for you"}
        r = Hub([run], GOOD_WX, self.rows).check(SUN)[("Inbox tidy", "2026-12-06")]
        self.assertEqual(r["verdict"], "Not verified")
        self.assertIn("Summary says 2 still waiting", r["check_reason"])

    def test_no_count_in_the_summary_fails(self):
        run = {**TIDY_RUN, "Summary": "2 new proposals"}
        r = Hub([run], GOOD_WX, self.rows).check(SUN)[("Inbox tidy", "2026-12-06")]
        self.assertEqual(r["verdict"], "Not verified")

    def test_an_approved_tidy_up_a_week_old_and_not_done_fails(self):
        rows = self.rows + [tidy("2026-11-29", "Approved")]
        run = {**TIDY_RUN, "Summary": "2 new proposals · 4 still waiting for you"}
        r = Hub([run], GOOD_WX, rows).check(SUN)[("Inbox tidy", "2026-12-06")]
        self.assertEqual(r["verdict"], "Not verified")
        self.assertIn("1 approved Inbox tidy row(s), proposed since 29 Nov, not done", r["reasons"])

    def test_incomplete_read_couldnt_check(self):
        h = Hub([TIDY_RUN], GOOD_WX, self.rows)
        p = Path(h.dir.name) / "proposed_actions.json"
        p.write_text(json.dumps({"results": self.rows, "has_more": True}))
        r = h.check(SUN)[("Inbox tidy", "2026-12-06")]
        self.assertEqual(r["verdict"], "Couldn't check")


class Window(unittest.TestCase):
    def test_runs_by_hand_are_checked_too(self):
        extra = log_row("Commitments", "2026-12-10", "2026-12-10T10:02:00+01:00", "1 new", url="https://www.notion.so/byhand")
        h = Hub([WX_RUN, CM_RUN, extra], GOOD_WX)
        h.check(THU)
        mine = [r for r in h.last if r["agent"] == "Commitments"]
        self.assertEqual(sorted(r["what"] for r in mine), ["07:20 run", "run by hand"])
        self.assertTrue(all(r["verdict"] == "Verified" for r in mine))

    def test_days_back_widens_the_window(self):
        res = Hub([WX_RUN, CM_RUN], GOOD_WX).check(THU, days=1)
        self.assertEqual(res[("Commitments", "2026-12-09")]["verdict"], "Not verified")


class SelfCheck(unittest.TestCase):
    def setUp(self):
        self.before = [WX_RUN, CM_RUN]
        self.verdicts = [{"url": WX_RUN["url"], "verdict": "Verified", "check_reason": "own rows"},
                         {"url": CM_RUN["url"], "verdict": "Verified", "check_reason": "presence only"}]

    def run_with(self, after):
        h = Hub(self.before, GOOD_WX)
        (Path(h.dir.name) / "run_log_after.json").write_text(json.dumps({"results": after, "has_more": False}))
        v.TZ = BERLIN
        return v.self_check(v.Evidence(h.dir.name), self.verdicts)

    def test_only_check_columns_changed(self):
        after = [{**WX_RUN, "Check": "Verified", "Check reason": "own rows"},
                 {**CM_RUN, "Check": "Verified", "Check reason": "presence only"}]
        self.assertEqual(self.run_with(after)[0], "Verified")

    def test_another_column_changed_fails(self):
        after = [{**WX_RUN, "Check": "Verified", "Check reason": "own rows", "Result": "Partial"},
                 {**CM_RUN, "Check": "Verified", "Check reason": "presence only"}]
        got, why = self.run_with(after)
        self.assertEqual(got, "Not verified")
        self.assertIn("changed Result", why[0])

    def test_a_different_verdict_written_fails(self):
        after = [{**WX_RUN, "Check": "Not verified", "Check reason": "own rows"},
                 {**CM_RUN, "Check": "Verified", "Check reason": "presence only"}]
        self.assertEqual(self.run_with(after)[0], "Not verified")

    def test_a_deleted_row_fails(self):
        self.assertEqual(self.run_with([{**WX_RUN, "Check": "Verified", "Check reason": "own rows"}])[0], "Not verified")


class FrozenList(unittest.TestCase):
    def test_check_list_changes_only_with_a_method_change_row(self):
        h = hashlib.sha256(v.DONE_WHEN.read_bytes()).hexdigest()[:12]
        log = (ROOT / "METHOD_CHANGES.md").read_text()
        self.assertIn(f"done_when sha256 {h}", log,
                      "hub/done_when.json changed: add a METHOD_CHANGES.md row saying why, naming "
                      f"'done_when sha256 {h}'")

    def test_every_check_on_the_list_exists_and_names_its_source(self):
        cfg = json.loads(v.DONE_WHEN.read_text())
        self.assertEqual(sorted(cfg["agents"]), ["Commitments", "Inbox tidy", "Weather"])
        for name, agent in cfg["agents"].items():
            for spec in agent["checks"]:
                self.assertIn(spec["id"], v.CHECKS, spec["id"])
                self.assertIn(spec["source"], cfg["sources"], spec["id"])
        self.assertIn("known_gap", cfg["agents"]["Commitments"])


if __name__ == "__main__":
    unittest.main()
