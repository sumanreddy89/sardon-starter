#!/usr/bin/env python3
"""Build verify_done.py's evidence folder from this Claude Code session's own transcript, so the
model copies nothing. starter/CHECK_PROMPT.md runs it twice:

    python3 tools/transcript_evidence.py .sardon-check            # before writing Check
    python3 tools/transcript_evidence.py .sardon-check --after    # after: adds run_log_after.json

Claude Code keeps every tool result of a session in its transcript
(~/.claude/projects/<folder>/<session>.jsonl); a large result is kept whole in a separate file
that the transcript points to ("saved to: ..."). By default this script reads the newest
transcript of the folder you started Claude Code in; pass --transcript PATH to choose one.

It reads the calls Claude made: the hub page fetch (for the Config block: your timezone and the
view addresses), RemoteTrigger list, and the Run log, Proposed actions (All) and Weather view
reads. It joins paged reads by their cursors and writes the files verify_done.py reads. It never
guesses. A file is left out, so its checks say "Couldn't check", when:
- the transcript can't be found, or two transcripts of this folder changed in the last 10 minutes;
- a transcript line other than the last can't be parsed;
- a result is an error, isn't JSON, or points to a saved file that is missing;
- a paged read stopped early: the file is then written with has_more true, which verify_done.py
  treats as incomplete (or, for the newest-first Run log, as complete back to its oldest day);
- the read the file needs was never made.
manifest.json lists what was written and why anything was left out.

Before/after: run_log.json comes from the last Run log read made before the first update that sets
"Check" (or, when there is none, before verify_done.py made its verdicts); run_log_after.json
(--after) from the last Run log read made after both.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

FILES = ["run_log.json", "run_log_after.json", "weather.json", "proposed_actions.json",
         "routines.json", "config.json", "manifest.json"]
VIEWS = {"run_log.json": "run_log", "proposed_actions.json": "proposed_actions_all", "weather.json": "weather"}
NEWEST_FIRST = {"run_log.json"}
BUSY = 10 * 60
NOTION_ESCAPE = re.compile(r"\\([\\`*_{}\[\]()#+\-.!|:$~<>=&\"'/^@%;,?])")


class Unusable(Exception):
    """The transcript as a whole can't be trusted: write nothing."""


# ---------- transcript ----------

def project_dir(cwd=None, home=None):
    """Claude Code's transcript folder for a working folder: every character that isn't a letter
    or digit becomes '-'."""
    cwd = os.path.realpath(cwd or os.getcwd())
    root = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path(home or os.path.expanduser("~")) / ".claude")
    return root / "projects" / re.sub(r"[^A-Za-z0-9]", "-", cwd)


def find_transcript(folder, now=None):
    now = now or time.time()
    files = sorted(Path(folder).glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    if not files:
        raise Unusable(f"no transcript in {folder}; pass --transcript")
    busy = [f for f in files if now - f.stat().st_mtime < BUSY]
    if len(busy) > 1:
        raise Unusable(f"{len(busy)} transcripts in {folder} changed in the last 10 minutes; pass --transcript")
    return files[-1]


def read_entries(path):
    lines = Path(path).read_text(errors="replace").splitlines()
    out = []
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            if i == len(lines) - 1:
                break  # the line being written right now
            raise Unusable(f"transcript line {i + 1} isn't valid JSON")
    return out


def result_text(block):
    """(text, None) or (None, why): the whole result, from the saved file when the transcript points to one."""
    if block.get("is_error"):
        return None, "the tool returned an error"
    c = block.get("content")
    if isinstance(c, list):
        c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(c, str):
        return None, "no result text"
    if "<persisted-output>" in c:
        m = re.search(r"saved to:\s*(\S+?\.(?:txt|json))", c)
        if not m:
            return None, "result was saved to a file, but the path isn't readable"
        p = Path(m.group(1))
        if not p.exists():
            return None, f"saved result file {p.name} is missing"
        return p.read_text(errors="replace"), None
    return c, None


def calls(entries):
    """Every tool call of the main conversation, in order: name, input, and its result (or why not)."""
    uses, order, results = {}, [], {}
    for e in entries:
        if e.get("isSidechain"):
            continue
        content = (e.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for b in content:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "tool_use":
                uses[b["id"]] = b
                order.append(b["id"])
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in uses:
                results[b["tool_use_id"]] = result_text(b)
    out = []
    for i in order:
        u = uses[i]
        text, why = results.get(i, (None, "no result recorded"))
        out.append({"name": u.get("name", ""), "input": u.get("input") or {}, "text": text, "why": why})
    return out


def _snip(t):
    return re.sub(r"\s+", " ", t)[:80]


def parsed(call):
    """(JSON, None) or (None, why). Text that isn't one JSON value is refused."""
    if call["text"] is None:
        return None, call["why"]
    text = call["text"].strip()
    try:
        data = json.loads(text)
    except ValueError:
        return None, f"result isn't JSON (starts '{_snip(text[:80])}', ends '{_snip(text[-80:])}')"
    if isinstance(data, list) and data and all(isinstance(b, dict) and b.get("type") == "text" for b in data):
        return parsed({"text": "\n".join(b.get("text", "") for b in data), "why": None})
    return data, None


def _args(inp):
    return inp.get("data") if isinstance(inp.get("data"), dict) else inp


def cursor_in(inp):
    a = _args(inp)
    return a.get("start_cursor") or a.get("cursor") or a.get("next_cursor")


# ---------- paged reads ----------

def chains(cs):
    """Group paged reads: a read without a cursor starts a chain; a read whose cursor is the last
    page's next_cursor continues it. Returns [(index of first call, [pages])]."""
    out = []
    for idx, c in cs:
        cur = cursor_in(c["input"])
        if not cur:
            out.append((idx, [c]))
            continue
        for _start, pages in reversed(out):
            data, _ = parsed(pages[-1])
            if isinstance(data, dict) and data.get("next_cursor") == cur:
                pages.append(c)
                break
    return out


def combine(pages, key):
    rows, last = [], {}
    for c in pages:
        data, why = parsed(c)
        if isinstance(data, list) and key == "data":
            data = {"data": data}
        if not isinstance(data, dict):
            return None, why or "result isn't a JSON object"
        rows += data.get(key) or []
        last = data
    has_more = bool(last.get("has_more")) or bool(last.get("next_cursor") and last.get("has_more") is not False)
    return {key: rows, "has_more": has_more}, None


def pick(chain_list, before=None, after=None):
    ok = [(s, p) for s, p in chain_list if (before is None or s < before) and (after is None or s > after)]
    return ok[-1] if ok else None


# ---------- the hub's Config ----------

def hub_config(text):
    """{"timezone", "views": {...}} from the Config block of the fetched hub page, or None."""
    t = NOTION_ESCAPE.sub(r"\1", text or "")
    if "## Config" not in t and "Config" not in t:
        return None
    tz = re.search(r"^\s*timezone:\s*[\"']?([A-Za-z_]+/[A-Za-z_/+-]+|UTC)[\"']?\s*$", t, re.M)
    views = {}
    block = re.search(r"^\s*views:\s*$([\s\S]*?)(?:^\s*\w+:\s*$|```|\Z)", t, re.M)
    if block:
        for k, v in re.findall(r"^\s*([a-z_]+):\s*[`\"']?(view://[^\s`\"']+)", block.group(1), re.M):
            views[k] = v
    if not tz or "run_log" not in views:
        return None
    return {"timezone": tz.group(1), "views": views}


# ---------- build ----------

def is_verdict_run(c):
    cmd = str(c["input"].get("command", "")) if c["name"] == "Bash" else ""
    return "verify_done.py" in cmd and "--json" in cmd and "--self-check" not in cmd


def is_check_write(c):
    return c["name"].endswith("notion-update-page") and '"Check"' in json.dumps(c["input"])


def is_trigger_list(c):
    if c["name"].endswith("list_triggers"):
        return True
    return c["name"].endswith("RemoteTrigger") and str(c["input"].get("action", "")).lower() == "list"


def build(entries, out_dir, after=False):
    cs = calls(entries)
    writes = [i for i, c in enumerate(cs) if is_check_write(c)]
    verdict_runs = [i for i, c in enumerate(cs) if is_verdict_run(c)]
    first_write = writes[0] if writes else (verdict_runs[0] if verdict_runs else None)
    marks = writes + verdict_runs
    last_write = max(marks) if marks else None
    written, missing = {}, {}

    cfg = None
    for c in cs:
        if c["name"].endswith("notion-fetch") and c["text"] is not None:
            data, _ = parsed(c)
            text = data.get("text") if isinstance(data, dict) and isinstance(data.get("text"), str) else c["text"]
            cfg = hub_config(text) or cfg
    if not cfg:
        missing["config.json"] = "the hub page (with its Config block) was never fetched"
    else:
        written["config.json"] = {"timezone": cfg["timezone"]}

    def view_chains(view):
        sel = [(i, c) for i, c in enumerate(cs) if c["name"].endswith("notion-query-data-sources")
               and _args(c["input"]).get("view_url") == view]
        return chains(sel)

    for name, key in VIEWS.items():
        view = (cfg or {}).get("views", {}).get(key)
        if not view:
            missing[name] = f"no {key} view in the hub's Config" if cfg else "no Config"
            continue
        ch = view_chains(view)
        got = pick(ch, before=first_write)
        if not got:
            missing[name] = "no read of this view before the Check writes" if ch else "this view was never read"
            continue
        data, why = combine(got[1], "results")
        if data is None:
            missing[name] = why
            continue
        if name in NEWEST_FIRST:
            data["sorted"] = "Date desc"
        written[name] = data

    if after:
        view = (cfg or {}).get("views", {}).get("run_log")
        got = pick(view_chains(view), after=last_write) if view and last_write is not None else None
        if not got:
            missing["run_log_after.json"] = "no Run log read after the Check writes"
        else:
            data, why = combine(got[1], "results")
            if data is None:
                missing["run_log_after.json"] = why
            else:
                data["sorted"] = "Date desc"
                written["run_log_after.json"] = data

    trig = [(i, c) for i, c in enumerate(cs) if is_trigger_list(c)]
    got = pick(chains(trig))
    if not got:
        missing["routines.json"] = "the routines were never listed (RemoteTrigger list)"
    else:
        data, why = combine(got[1], "data")
        if data is None:
            missing["routines.json"] = why
        else:
            written["routines.json"] = data

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name in FILES:  # never leave an older file behind to be taken for this run's evidence
        if (out / name).exists():
            (out / name).unlink()
    for name, data in written.items():
        (out / name).write_text(json.dumps(data, ensure_ascii=False))
    manifest = {"written": sorted(written), "left_out": missing, "check_writes_seen": len(writes)}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out_dir")
    ap.add_argument("--transcript", help="the session .jsonl to read (default: this folder's newest)")
    ap.add_argument("--after", action="store_true", help="also write run_log_after.json")
    a = ap.parse_args(argv)
    try:
        path = Path(a.transcript) if a.transcript else find_transcript(project_dir())
        manifest = build(read_entries(path), a.out_dir, after=a.after)
    except Unusable as e:
        out = Path(a.out_dir)
        out.mkdir(parents=True, exist_ok=True)
        for name in FILES:
            if (out / name).exists():
                (out / name).unlink()
        manifest = {"written": [], "left_out": {"all": str(e)}}
        (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
