#!/usr/bin/env python3
"""Check that the kit's agents did what they say, from your hub and the routine list, never from the
agent's own grade. You run it by hand: starter/CHECK_PROMPT.md walks Claude Code through it.

    python3 tools/verify_done.py EVIDENCE_DIR                   # runs in the last 7 days, checked now
    python3 tools/verify_done.py EVIDENCE_DIR --days 3 --json   # machine-readable, for writing Check
    python3 tools/verify_done.py EVIDENCE_DIR --self-check verdicts.json

EVIDENCE_DIR holds the tool results as they came back, written by tools/transcript_evidence.py from
the session's own transcript; the model copies nothing. The checks are listed in hub/done_when.json.

Each run in the window gets one verdict:
- "Verified": every check that applies passed. The reason says what it rests on: "independent"
  (your own marks or a platform fact), "own rows" (agents' rows only) or "presence only".
- "Not verified": a check failed; the reason names it.
- "Couldn't check": an evidence file was missing or incomplete (a paged read that stopped early),
  or the evidence was rewritten after the run; no check failed. Never counted as a pass.

Timing is not checked (that is the Run log's "On time").

Files (each {"results": [...], "has_more": false} unless noted): run_log.json, weather.json,
proposed_actions.json, routines.json (RemoteTrigger list as it came back), config.json
({"timezone": "Europe/Berlin"}, from your hub's Config).

--self-check compares the Run log read before Check was written (run_log.json) with the read after
(run_log_after.json): only Check and Check reason may have changed, only on the rows the verdicts
name, and to exactly those values; no row may appear or disappear.
"""
import argparse
import json
import re
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DONE_WHEN = ROOT / "hub" / "done_when.json"
TZ = ZoneInfo("UTC")  # replaced by your Config timezone in main()

VERIFIED, NOT_VERIFIED, COULDNT = "Verified", "Not verified", "Couldn't check"


class NoEvidence(Exception):
    """An evidence file is missing or incomplete: the check is "Couldn't check", never a pass."""


# ---------- evidence ----------

def _ts(s):
    if not s:
        return None
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=TZ)


def _d(s):
    return date.fromisoformat(s[:10]) if s else None


# Notion's view results put a backslash before markdown punctuation in text values ("13:30\:00",
# "\_"). It is removed once, here where evidence is loaded, so no check ever sees it.
NOTION_ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|:$~<>=&\"'/^@%;,?])")


def unescape(value):
    if isinstance(value, str):
        return NOTION_ESCAPE.sub(r"\1", value)
    if isinstance(value, list):
        return [unescape(v) for v in value]
    if isinstance(value, dict):
        return {k: unescape(v) for k, v in value.items()}
    return value


def couldnt(label, e):
    """Any error inside one check becomes "Couldn't check" for that check only."""
    if isinstance(e, NoEvidence):
        return (COULDNT, f"{label}: {e}" if label else str(e))
    return (COULDNT, f"{label + ': ' if label else ''}check error ({type(e).__name__}: {e})"[:300])


class Evidence:
    def __init__(self, folder):
        self.folder = Path(folder)
        self._cache = {}

    def load(self, name, since=None):
        """The file's JSON. Raises NoEvidence when it is missing, unreadable, or a paged read stopped
        early (has_more true), unless the read is newest first and reaches back to `since`."""
        key = (name, since)
        if key in self._cache:
            return self._cache[key]
        path = self.folder / name
        if not path.exists():
            raise NoEvidence(f"{name} missing")
        try:
            data = unescape(json.loads(path.read_text()))
        except ValueError:
            raise NoEvidence(f"{name} not readable")
        if not isinstance(data, dict):
            raise NoEvidence(f"{name} not readable (not a JSON object)")
        if data.get("has_more"):
            cs = None
            if data.get("sorted") == "Date desc":
                days = [_d(r.get("date:Date:start")) for r in data.get("results", [])]
                days = [d for d in days if d]
                cs = min(days) + timedelta(days=1) if days else None
            if not (cs and since and cs <= since):
                raise NoEvidence(f"{name} incomplete (has_more)")
        self._cache[key] = data
        return data

    def rows(self, name, since=None):
        return self.load(name, since).get("results", [])


def run_log_rows(ev, since):
    return [{**r, "_date": _d(r.get("date:Date:start")), "_pub": _ts(r.get("date:Published at:start"))}
            for r in ev.rows("run_log.json", since)]


def visible(row, at):
    """Was this Run log row in the hub at time `at`? Rows carry the real time they went out in
    "Published at"; a row without it counts only for days before `at`."""
    if row["_pub"] is not None:
        return row["_pub"] <= at
    return row["_date"] is not None and row["_date"] < at.astimezone(TZ).date()


# ---------- schedules ----------

def _field(spec, lo, hi):
    out = set()
    for part in spec.split(","):
        if part == "*":
            out.update(range(lo, hi + 1))
        elif "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def fires(schedule, start, end, tz):
    """Fire times of a 'M H * * DOW' schedule in (start, end], in the routine's zone. DOW: 0 = Sunday."""
    m, h, _dom, _mon, dow = schedule.split()
    minutes, hours, days = _field(m, 0, 59), _field(h, 0, 23), {d % 7 for d in _field(dow, 0, 7)}
    out, day = [], start.astimezone(tz).date() - timedelta(days=1)
    while day <= end.astimezone(tz).date():
        if (day.isoweekday() % 7) in days:
            for hh in sorted(hours):
                for mm in sorted(minutes):
                    t = datetime.combine(day, time(hh, mm), tz)
                    if start < t <= end:
                        out.append(t)
        day += timedelta(days=1)
    return out


def routines_from(data):
    """RemoteTrigger list as it came back ({"data": [...]}, {"triggers": [...]} or a list): name,
    cron (with its CRON_TZ= zone, else UTC) and whether it is switched on now."""
    items = data if isinstance(data, list) else data.get("data") or data.get("triggers") or []
    out = {}
    for r in items:
        cron = (r.get("cron_expression") or r.get("schedule") or "").strip()
        m = re.match(r"^CRON_TZ=(\S+)\s+", cron)
        tz = ZoneInfo(m.group(1)) if m else ZoneInfo("UTC")
        cron = cron[m.end():] if m else cron
        if r.get("name") and cron:
            out[r["name"]] = {"schedule": cron, "tz": tz, "enabled": bool(r.get("enabled"))}
    return out


# ---------- Summary parsing ----------

_RANGE = re.compile(r"(-?\d+)\s*(?:–|—|to)\s*(-?\d+)\s*°")
_SINGLE = re.compile(r"(-?\d+)\s*°")


def summary_temperatures(summary):
    """Every temperature the Summary states, as ints ('-1–0°' gives -1 and 0)."""
    s = (summary or "").replace("−", "-")
    out = []
    for m in _RANGE.finditer(s):
        out += [int(m.group(1)), int(m.group(2))]
    out += [int(x) for x in _SINGLE.findall(_RANGE.sub(" ", s))]
    return out


def summary_waiting(summary):
    m = re.search(r"(\d+)\s+(?:other\s+actions?\s+)?still\s+waiting", summary or "", re.I)
    return int(m.group(1)) if m else None


# ---------- checks: each returns a list of (state, reason); [] means passed ----------

def weather_rows(ev, run):
    d, out = run["date"], []
    rows = [r for r in ev.rows("weather.json") if r.get("Kind") != "Trip"]
    end = run["row"]["_pub"] if run["row"] and run["row"]["_pub"] else run["at"]
    for day in (d, d + timedelta(days=1)):
        mine = [r for r in rows if _d(r.get("date:Date:start")) == day]
        if not mine:
            out.append((NOT_VERIFIED, f"no Weather row for {day:%-d %b}"))
            continue
        issued = _ts(mine[0].get("date:Updated:start"))
        if issued is None:
            out.append((COULDNT, f"Weather row for {day:%-d %b} has no Updated time"))
        elif issued > end:
            # Issued after this run ended: a later run rewrote it.
            out.append((COULDNT, f"Weather row for {day:%-d %b} was rewritten after this run"))
        elif issued.astimezone(TZ).date() != d:
            out.append((NOT_VERIFIED, f"Weather row for {day:%-d %b} is from {issued.astimezone(TZ):%-d %b} (not written by this run)"))
    return out


def weather_summary_numbers(ev, run):
    end, d = run["row"]["_pub"], run["date"]
    if end is None:
        raise NoEvidence("the Run log row has no Published at")
    written, out = [], []
    for r in ev.rows("weather.json"):
        issued = _ts(r.get("date:Updated:start"))
        day = _d(r.get("date:Date:start"))
        if issued is None:
            continue
        if r.get("Kind") != "Trip" and day in (d, d + timedelta(days=1)) and issued > end:
            out.append((COULDNT, f"Weather row for {day:%-d %b} was rewritten after this run"))
        elif end - timedelta(hours=12) <= issued <= end:
            written.append(r)
    if out:
        return out
    allowed = {r.get(k) for r in written for k in ("Low", "High", "Feels") if r.get(k) is not None}
    stray = [t for t in summary_temperatures(run["row"].get("Summary")) if t not in allowed]
    if stray:
        out.append((NOT_VERIFIED, "Summary temperature(s) " + ", ".join(f"{t}°" for t in stray) + " not in the rows this run wrote"))
    return out


def _tidy_rows(ev):
    return [r for r in ev.rows("proposed_actions.json") if r.get("From agent") == "Inbox tidy"]


def _open_on(r, d):
    """Still waiting on day d: not declined or expired, and not done by d."""
    if r.get("Status") in ("Declined", "Expired"):
        return False
    done = _d(r.get("date:Done on:start"))
    return not (done and done <= d)


def inbox_waiting_count(ev, run):
    n = summary_waiting(run["row"].get("Summary"))
    if n is None:
        return [(NOT_VERIFIED, "Summary gives no 'still waiting' count")]
    d = run["date"]
    waiting = [r for r in _tidy_rows(ev) if _d(r.get("date:Proposed on:start")) and _d(r["date:Proposed on:start"]) < d
               and _open_on(r, d)]
    if len(waiting) != n:
        return [(NOT_VERIFIED, f"Summary says {n} still waiting; Proposed actions has {len(waiting)} Inbox tidy row(s) "
                               f"proposed before {d:%-d %b} and not declined, expired or done")]
    return []


def inbox_no_stale_approved(ev, run):
    d = run["date"]
    stale = [r for r in _tidy_rows(ev) if r.get("Status") in ("Approved", "Done") and _open_on(r, d)
             and _d(r.get("date:Proposed on:start")) and _d(r["date:Proposed on:start"]) <= d - timedelta(days=7)]
    if stale:
        since = min(_d(r["date:Proposed on:start"]) for r in stale)
        return [(NOT_VERIFIED, f"{len(stale)} approved Inbox tidy row(s), proposed since {since:%-d %b}, not done")]
    return []


CHECKS = {
    "weather_rows": (weather_rows, False),
    "weather_summary_numbers": (weather_summary_numbers, True),
    "inbox_waiting_count": (inbox_waiting_count, True),
    "inbox_no_stale_approved": (inbox_no_stale_approved, True),
}


def verdict(results):
    if any(s == NOT_VERIFIED for s, _ in results):
        return NOT_VERIFIED
    if any(s == COULDNT for s, _ in results):
        return COULDNT
    return VERIFIED


def run_checks(ev, run, specs):
    results = list(run.get("pre", []))
    for spec in specs:
        try:
            fn, needs_row = CHECKS[spec["id"]]
            if needs_row and not run["row"]:
                continue
            res = list(fn(ev, run))
        except Exception as e:  # noqa: BLE001  (one check's error must not stop the others)
            res = [couldnt(spec.get("id", "?"), e)]
        if not spec.get("presence_only"):
            run.setdefault("applied", []).append(spec.get("source", "own"))
        results += res
    return results


INDEPENDENT = {"owner", "platform"}


def basis(sources):
    """What a Verified rests on (done_when.json, verdicts.basis)."""
    if not sources:
        return "presence only"
    return "independent" if INDEPENDENT & set(sources) else "own rows"


REASON_LIMIT = 1900  # Notion text cells hold 2000 characters


def check_reason(reasons):
    text = "; ".join(reasons)
    return text if len(text) <= REASON_LIMIT else text[:REASON_LIMIT - 1] + "…"


# ---------- one check ----------

def agent_runs(name, agent, routines, log, start, at, matched):
    """The runs of one agent in (start, at]: one per time its routine fired while switched on, plus
    rows nobody scheduled (a run by hand) that went out in the window."""
    runs = []
    r = routines.get(agent["routine"])
    if r and r["enabled"]:
        # RemoteTrigger list gives today's on/off state only: a routine switched off now is not
        # expected to have fired, and one switched on now is assumed on for the whole window.
        for t in fires(r["schedule"], start, at - timedelta(minutes=30), r["tz"]):
            rows = [x for x in log if x.get("Agent") == agent["run_log_agent"]
                    and x["_date"] == t.astimezone(TZ).date() and visible(x, at) and id(x) not in matched]
            row = rows[-1] if rows else None
            if row:
                matched.add(id(row))
            pre = [] if row else [(NOT_VERIFIED, f"fired {t.astimezone(TZ):%-d %b %H:%M}, no Run log row by {at.astimezone(TZ):%-d %b %H:%M}")]
            runs.append({"agent": name, "what": f"{t.astimezone(TZ):%H:%M} run", "date": t.astimezone(TZ).date(),
                         "row": row, "at": at, "log": log, "pre": pre})
    elif r is None:
        runs.append({"agent": name, "what": "", "date": at.astimezone(TZ).date(), "row": None, "at": at, "log": log,
                     "pre": [(COULDNT, f"no routine named '{agent['routine']}' in the routine list")], "no_routine": True})
    for x in log:
        if (x.get("Agent") == agent["run_log_agent"] and id(x) not in matched
                and x["_date"] and start.astimezone(TZ).date() <= x["_date"] <= at.astimezone(TZ).date() and visible(x, at)):
            matched.add(id(x))
            runs.append({"agent": name, "what": "run by hand" if r and r["enabled"] else "run", "date": x["_date"],
                         "row": x, "at": at, "log": log, "pre": []})
    if r is None and len(runs) > 1:
        runs = runs[1:]  # rows exist: check them; the routine is missing only from the list
    return runs


def check_at(ev, cfg, at, start):
    """Every run in (start, at]. An error inside one agent's checks becomes "Couldn't check" for that
    agent only."""
    out = []
    try:
        log = run_log_rows(ev, since=start.astimezone(TZ).date())
    except Exception as e:  # noqa: BLE001
        return [{"date": at.astimezone(TZ).date(), "agent": "All", "what": "", "result": "", "verdict": COULDNT,
                 "reasons": [couldnt("", e)[1]], "check_reason": couldnt("", e)[1]}]
    try:
        routines = routines_from(ev.load("routines.json"))
    except Exception as e:  # noqa: BLE001
        return [{"date": at.astimezone(TZ).date(), "agent": "All", "what": "", "result": "", "verdict": COULDNT,
                 "reasons": [couldnt("", e)[1]], "check_reason": couldnt("", e)[1]}]
    matched = set()
    for name, agent in cfg["agents"].items():
        try:
            runs = agent_runs(name, agent, routines, log, start, at, matched)
        except Exception as e:  # noqa: BLE001
            runs = [{"agent": name, "what": "", "date": at.astimezone(TZ).date(), "row": None, "at": at, "log": log,
                     "pre": [couldnt("", e)]}]
        for run in runs:
            try:
                res = run_checks(ev, run, [] if run.get("no_routine") else agent["checks"])
            except Exception as e:  # noqa: BLE001
                res = [couldnt("", e)]
            reasons = list(dict.fromkeys(r for _, r in res))
            v = verdict(res)
            out.append({"date": run["date"], "agent": name, "what": run["what"],
                        "result": run["row"].get("Result") if run["row"] else "(no row)",
                        "url": run["row"].get("url") if run["row"] else None, "verdict": v, "reasons": reasons,
                        "check_reason": basis(run.get("applied", [])) if v == VERIFIED else check_reason(reasons)})
    return out


# ---------- after writing: only Check and Check reason changed ----------

MAY_CHANGE = {"Check", "Check reason"}


def self_check(ev, verdicts):
    before = {r["url"]: r for r in ev.rows("run_log.json", since=date.max)}
    after_data = ev.load("run_log_after.json", since=date.max)
    after = {r["url"]: r for r in after_data.get("results", [])}
    oldest = min((_d(r.get("date:Date:start")) for r in after.values() if r.get("date:Date:start")), default=None)
    want = {v["url"]: (v["verdict"], v.get("check_reason", check_reason(v.get("reasons", []))))
            for v in verdicts if v.get("url")}
    bad, unsure = [], []
    for url, b in before.items():
        a = after.get(url)
        if a is None:
            if after_data.get("has_more") and oldest and (_d(b.get("date:Date:start")) or date.min) <= oldest:
                continue  # the second read stopped a little earlier; not a deletion
            bad.append(f"row {url} is gone after writing")
            continue
        changed = sorted(k for k in set(a) | set(b) if k not in MAY_CHANGE and a.get(k) != b.get(k))
        if changed:
            bad.append(f"{b.get('Agent')} {b.get('date:Date:start')}: changed {', '.join(changed)}")
        got = (a.get("Check") or "", a.get("Check reason") or "")
        if url in want:
            if got != want[url]:
                bad.append(f"{b.get('Agent')} {b.get('date:Date:start')}: Check is '{got[0]}', the script said '{want[url][0]}'")
        elif got != (b.get("Check") or "", b.get("Check reason") or ""):
            bad.append(f"{b.get('Agent')} {b.get('date:Date:start')}: Check changed on a row the script didn't check")
    before_oldest = min((_d(r.get("date:Date:start")) for r in before.values() if r.get("date:Date:start")), default=None)
    for url, a in after.items():
        if url not in before and not (before_oldest and (_d(a.get("date:Date:start")) or date.max) < before_oldest):
            unsure.append(f"a new {a.get('Agent')} row appeared while checking (a run finished meanwhile?)")
    for url in want:
        if url not in before:
            unsure.append(f"checked row {url} isn't in the first read")
    if bad:
        return NOT_VERIFIED, bad + unsure
    if unsure:
        return COULDNT, unsure
    return VERIFIED, [f"changed only Check and Check reason, on {sum(1 for u in want if u in after)} rows"]


# ---------- output ----------

def table(results):
    lines = ["| Run date | Agent | Run | Agent's Result | Check | Reason |", "|---|---|---|---|---|---|"]
    for r in results:
        why = r.get("check_reason") if r["verdict"] == VERIFIED else "; ".join(r["reasons"])
        lines.append(f"| {r['date']:%a %-d %b} | {r['agent']} | {r['what']} | {r['result']} | {r['verdict']} | {why} |")
    return "\n".join(lines)


def main(argv=None):
    global TZ
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("evidence")
    ap.add_argument("--days", type=int, default=7, help="check runs from this many days back (default 7)")
    ap.add_argument("--at", help="check time, ISO (default now)")
    ap.add_argument("--tz", help="your timezone, if config.json is missing (e.g. Europe/Berlin)")
    ap.add_argument("--self-check", metavar="VERDICTS_JSON")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    ev, cfg = Evidence(a.evidence), json.loads(DONE_WHEN.read_text())
    try:
        TZ = ZoneInfo(a.tz or json.loads((Path(a.evidence) / "config.json").read_text())["timezone"])
    except Exception:  # noqa: BLE001
        print("No timezone: config.json is missing or has none, and --tz wasn't given.", file=sys.stderr)
        return 2
    if a.self_check:
        try:
            got, reasons = self_check(ev, json.loads(Path(a.self_check).read_text()))
        except Exception as e:  # noqa: BLE001
            got, reasons = COULDNT, [couldnt("", e)[1]]
        print(json.dumps({"verdict": got, "check_reason": check_reason(reasons)}))
        return 0
    at = _ts(a.at) if a.at else datetime.now(timezone.utc)
    start = datetime.combine(at.astimezone(TZ).date() - timedelta(days=a.days), time(0, 0), TZ)
    results = check_at(ev, cfg, at, start)
    if a.json:
        print(json.dumps([{**r, "date": r["date"].isoformat()} for r in results], indent=1, ensure_ascii=False))
    else:
        print(table(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
