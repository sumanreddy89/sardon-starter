#!/usr/bin/env python3
"""Try the checker without connecting anything: python3 tools/try_check.py

Builds the invented week in tests/sample (no Claude account, Notion or Gmail), runs the same two
steps CHECK_PROMPT.md runs on a real hub (tools/transcript_evidence.py, then tools/verify_done.py),
and prints one run of each verdict with the reason that decided it, then the count for the week,
then the week's wins: only those the owner marked "Used it" count. Add --all to print every run. Nothing is written outside a temporary folder.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AT = "2026-12-10T12:00:00+01:00"  # the invented week is checked at 10 Dec 2026 12:00 Europe/Berlin
EXAMPLES = [("Verified", "Inbox tidy", "2026-12-06"),
            ("Not verified", "Weather", "2026-12-09"),
            ("Couldn't check", "Weather", "2026-12-08")]


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def verdicts():
    with tempfile.TemporaryDirectory() as d:
        session, ev = Path(d) / "session.jsonl", Path(d) / "evidence"
        run("tests/sample/make_session.py", session)
        run("tools/transcript_evidence.py", ev, "--transcript", session)
        return json.loads(run("tools/verify_done.py", ev, "--days", "7", "--at", AT, "--json"))


def passed(agent):
    """The checks a Verified run of this agent passed, as hub/done_when.json words them."""
    spec = json.loads((ROOT / "hub" / "done_when.json").read_text())
    return [c["check"] for c in spec["shared"] + spec["agents"][agent]["checks"]]


def sample():
    spec = importlib.util.spec_from_file_location("sample", ROOT / "tests" / "sample" / "make_session.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def claims():
    """What each run's agent said about itself (its Run log Result and Summary): the claim being checked."""
    return {(r["Agent"], r["date:Date:start"]): r for r in sample().run_log()}


def wins():
    """The invented Value ledger. The check never reads it; a win counts only when the owner marks it."""
    return sample().VALUE_LEDGER


def line(v):
    return f"{v['verdict']:<15} {v['agent']:<12} {v['date']}  {v['check_reason']}"


def main(argv):
    vs = verdicts()
    by = {(v["verdict"], v["agent"], v["date"]): v for v in vs}
    print("The invented week, checked at 10 Dec 2026 12:00 (tests/sample):\n")
    said = claims()
    for key in EXAMPLES:
        v = by[key]
        print(line(v))
        r = said[(v["agent"], v["date"])]
        print(f"{'':<15} the agent said: {r['Result']}, \"{r['Summary']}\"")
        if v["verdict"] == "Verified":
            for c in passed(v["agent"]):
                print(f"{'':<15} passed: {c}")
    counts = {}
    for v in vs:
        counts[v["verdict"]] = counts.get(v["verdict"], 0) + 1
    print(f"\n{len(vs)} runs: " + ", ".join(f"{counts.get(k, 0)} {k}" for k, _, _ in EXAMPLES))
    rewritten = [v for v in vs if v["verdict"] == "Couldn't check" and "rewritten after this run" in v["check_reason"]]
    if rewritten and len(rewritten) == counts.get("Couldn't check"):
        print(f"All {len(rewritten)} Couldn't check are older Weather runs: each run rewrites the next day's row, "
              "so only the newest Weather run can be checked.")
    ledger = wins()
    print("\nWins the agents logged (Value ledger). Only the ones you mark Used it count:\n")
    for w in ledger:
        mark = w["Used?"] or "Not marked"
        print(f"{mark:<15} {w['Agent']:<12} {w['date:Date:start']}  {w['Win']}")
    used = [w for w in ledger if w["Used?"] == "Used it"]
    print(f"\n{len(used)} of {len(ledger)} wins count.")
    if "--all" in argv:
        print()
        for v in vs:
            print(line(v))
    else:
        print("Every run: python3 tools/try_check.py --all")


if __name__ == "__main__":
    main(sys.argv[1:])
