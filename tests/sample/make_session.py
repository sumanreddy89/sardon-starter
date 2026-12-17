"""Writes an invented check session for the kit's checker, so it can be run end to end
without a hub: python3 tests/sample/make_session.py OUT.jsonl [VERDICTS_JSON]

Without VERDICTS_JSON it writes the reads CHECK_PROMPT.md steps 1-3 make (hub page,
routine list, Run log, Proposed actions All, Weather). With it, it also writes step 6's
Check writes and step 7's re-read, as if every verdict was written as the script said.

The week, checked at 10 Dec 2026 12:00 Europe/Berlin, holds on purpose:
- Weather: 9 Dec's Summary says 12°, a number no row it wrote has (Not verified);
  10 Dec's run logged no row (missed). Each run rewrites the next day's row the next
  morning, as the agent does, so the runs before 9 Dec are Couldn't check.
- Commitments: no row on 8 Dec (missed); the others are presence only.
- Inbox tidy: Sunday 6 Dec, "2 still waiting", which the Proposed actions rows agree with.
- Value ledger: two wins agents logged. The owner marked one "Used it" (it counts); the
  other is not marked (it doesn't). The check never reads this table; tools/try_check.py
  prints it as the last step of the story.
All names, ids and rows are invented.
"""
import json
import sys
from datetime import date, timedelta

N = "mcp__claude_ai_Notion__"
HUB = """# Sardon Steadfast
## Config
```yaml
owner:
  name: Alex
  timezone: Europe/Berlin
hub:
  page_id: 00000000
  tables:
    run_log: collection://sample-run-log
  views:
    run_log: view://sample-run-log
    proposed_actions: view://sample-pa
    proposed_actions_all: view://sample-pa-all
    weather: view://sample-weather
```"""
ROUTINES = {"data": [
    {"name": "Weather", "cron_expression": "CRON_TZ=Europe/Berlin 30 6 * * *", "enabled": True},
    {"name": "Commitments", "cron_expression": "CRON_TZ=Europe/Berlin 20 7 * * 1-5", "enabled": True},
    {"name": "Inbox tidy", "cron_expression": "CRON_TZ=Europe/Berlin 0 11 * * 0", "enabled": True},
]}


def day(n):
    return date(2026, 12, n)


def run_log():
    rows = []
    for n in range(3, 10):  # Weather 3-9 Dec; none on 10 Dec
        low, high = n - 3, n
        said = 12 if n == 9 else high
        rows.append({"url": f"https://www.notion.so/sample-wx-{n}", "Agent": "Weather", "Result": "Done",
                     "Summary": f"{low}° to {said}°, light rain later.",
                     "date:Date:start": f"{day(n)}", "date:Published at:start": f"{day(n)}T06:34:00+01:00"})
    for n in (3, 4, 7, 9, 10):  # Commitments weekdays; none on 8 Dec
        rows.append({"url": f"https://www.notion.so/sample-cm-{n}", "Agent": "Commitments", "Result": "Done",
                     "Summary": "1 promise due this week.",
                     "date:Date:start": f"{day(n)}", "date:Published at:start": f"{day(n)}T07:26:00+01:00"})
    rows.append({"url": "https://www.notion.so/sample-it-6", "Agent": "Inbox tidy", "Result": "Done",
                 "Summary": "Proposed 1 tidy-up; 2 still waiting.",
                 "date:Date:start": f"{day(6)}", "date:Published at:start": f"{day(6)}T11:08:00+01:00"})
    return sorted(rows, key=lambda r: r["date:Date:start"], reverse=True)


def weather():
    rows = []
    for n in range(3, 10):
        for d in (day(n), day(n) + timedelta(days=1)):
            if n < 9 and d == day(n + 1):
                continue  # the next run rewrote tomorrow's row; keep only each day's own
            rows.append({"url": f"https://www.notion.so/sample-wrow-{d}", "Kind": "Home", "date:Date:start": f"{d}",
                         "date:Updated:start": f"{day(n)}T06:32:00+01:00", "Low": d.day - 3, "High": d.day, "Feels": d.day - 5})
    return sorted(rows, key=lambda r: r["date:Date:start"])


PROPOSED = [
    {"url": "https://www.notion.so/sample-pa-1", "From agent": "Inbox tidy", "Status": "Proposed", "date:Proposed on:start": "2026-11-29"},
    {"url": "https://www.notion.so/sample-pa-2", "From agent": "Inbox tidy", "Status": "Approved", "date:Proposed on:start": "2026-12-03"},
    {"url": "https://www.notion.so/sample-pa-3", "From agent": "Inbox tidy", "Status": "Done", "date:Proposed on:start": "2026-11-29",
     "date:Done on:start": "2026-12-01"},
    {"url": "https://www.notion.so/sample-pa-4", "From agent": "Inbox tidy", "Status": "Proposed", "date:Proposed on:start": "2026-12-06"},
]

# Wins agents logged (hub/RULES.md: "Leave Used? empty; only I fill it"). Not part of the check's reads.
VALUE_LEDGER = [
    {"Win": "Newsletters cleared with the search proposed on 29 Nov", "Kind": "Time saved", "Agent": "Inbox tidy",
     "date:Date:start": "2026-12-01", "Minutes saved": 5, "Used?": "Used it"},
    {"Win": "Umbrella flagged for the afternoon of 9 Dec", "Kind": "Time saved", "Agent": "Weather",
     "date:Date:start": "2026-12-09", "Minutes saved": 5, "Used?": ""},
]


class Session:
    def __init__(self):
        self.lines, self.n = [], 0

    def call(self, name, inp, result):
        self.n += 1
        i = f"toolu_sample{self.n}"
        self.lines.append({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": i, "name": name, "input": inp}]}})
        self.lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": i,
                                                                    "content": result if isinstance(result, str) else json.dumps(result)}]}})

    def read(self, view, rows):
        self.call(N + "notion-query-data-sources", {"mode": "view", "view_url": view}, {"results": rows, "has_more": False})


def main(out, verdicts=None):
    s = Session()
    s.call(N + "notion-fetch", {"id": "00000000"}, {"text": HUB})
    s.call("RemoteTrigger", {"action": "list"}, ROUTINES)
    log = run_log()
    s.read("view://sample-run-log", log)
    s.read("view://sample-pa-all", PROPOSED)
    s.read("view://sample-weather", weather())
    if verdicts:
        written = {}
        for v in json.load(open(verdicts)):
            if v.get("url"):
                props = {"Check": v["verdict"], "Check reason": v["check_reason"]}
                s.call(N + "notion-update-page", {"page_id": v["url"], "command": "update_properties", "properties": props},
                       {"page_id": v["url"]})
                written[v["url"]] = props
        s.read("view://sample-run-log", [{**r, **written.get(r["url"], {})} for r in log])
    with open(out, "w") as f:
        f.write("\n".join(json.dumps(x) for x in s.lines) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
