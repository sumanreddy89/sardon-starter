#!/usr/bin/env python3
"""Refuse to go public while personal details remain in tracked files.

Reads every value in config/owner.yaml (plus its optional `private_terms`
list) and searches all git-tracked files for them. Also flags, in any file,
identifiers that should only ever live in config: Notion IDs and links,
routine, environment and session IDs, claude.ai links, Gmail message IDs,
email addresses, phone numbers and paths into someone's home folder.

Names of people, firms, banks, brokers, newsletters and services can't be
told apart from ordinary words by a pattern: list them under `private_terms`
in owner.yaml (it is gitignored, so the list itself stays private).
The same file is used in sardon-steadfast and sardon-starter (10 Dec 2026).

Exit code 0 = clean, 1 = personal details found.
Usage: python3 tools/check_public.py
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "owner.yaml"

GENERIC_PATTERNS = {
    "Notion ID": re.compile(
        r"(collection|view)://[0-9a-f-]{20,}"
        r"|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
        r"|(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])"),  # an undashed page ID; git hashes are 40 or 64 long
    "Notion link": re.compile(r"notion\.(?:so|com|site)/\S*[0-9a-f]{32}"),
    "artifact link": re.compile(r"claude\.ai/(?:public/)?artifacts?/[A-Za-z0-9-]{10,}"),
    "claude.ai session or routine link": re.compile(r"claude\.ai/code/(?:session_|routines/)[A-Za-z0-9_]{10,}"),
    "routine id": re.compile(r"trig_[A-Za-z0-9]{10,}"),
    "environment or session ID": re.compile(r"\b(?:env|cse|session)_[A-Za-z0-9]{12,}"),
    "Gmail message ID": re.compile(r"\bFMfcg[A-Za-z0-9]{10,}|thread-f:\d{10,}|msg-f:\d{10,}"),
    "email address": re.compile(r"[\w.+-]+@(?!example\.(?:com|org|net)\b)[\w-]+\.[\w.]+"),
    "phone number": re.compile(r"(?<![\w+])\+\d{1,3}(?:[ -]?\d{2,5}){2,4}\b"),
    # A path into a real home folder. ~/.claude, ~/.config, the standard macOS folders (~/Library)
    # and the cloud checkout /home/claude/ are the same for everyone, so they're fine. A "~/" inside
    # code (a regex such as /\~/g) isn't a path.
    "home-folder path": re.compile(
        r"/Users/(?!Shared/|you/|<)[^/\s`'\"]+/"
        r"|/home/(?!claude/|user/|runner/|<)[^/\s`'\"]+/"
        r"|(?<![\w\\/~])~/(?![.<]|(?:Library|Downloads|Desktop|Documents|Pictures|Movies|Music|Applications)\b)[A-Za-z][\w.-]*"),
}


def config_terms():
    """Every scalar value in owner.yaml, without needing a YAML library."""
    if not CONFIG.exists():
        return []
    terms = set()
    for line in CONFIG.read_text().splitlines():
        line = line.split(" #", 1)[0].strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            value = line[2:]
        elif ":" in line:
            value = line.split(":", 1)[1]
        else:
            continue
        value = value.strip().strip('"').strip("'")
        if value in ("", ">-", "|", ">") or value.lower() in ("true", "false", "yes", "no"):
            continue
        # Multi-word values: check each distinctive word as well as the whole.
        terms.add(value)
        for word in re.findall(r"[A-Za-z0-9][\w.@-]{3,}", value):
            # Only split out words that identify on their own (IDs, emails);
            # ordinary words inside a name ("Portfolio") are not personal.
            # A bare year ("2026") identifies nobody, and dates in config values made every file
            # that mentions the year fail. Only years are let through: other numbers (postcodes,
            # IDs, house numbers) still count, and every whole value is always checked above.
            if "@" in word or (any(c.isdigit() for c in word) and not re.fullmatch(r"(19|20)\d{2}", word)):
                terms.add(word)
    return sorted(terms, key=len, reverse=True)


def tracked_files():
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / p for p in out.splitlines() if not p.startswith("config/owner.yaml")]


def private_config_in_git():
    """config/owner.yaml must never be tracked or staged; `git ls-files` lists both."""
    out = subprocess.run(["git", "ls-files", "--", "config/owner.yaml"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return bool(out.strip())


def main():
    terms = config_terms()
    problems = []
    if private_config_in_git():
        problems.append("config/owner.yaml is tracked or staged: unstage it (git rm --cached config/owner.yaml); it must never be committed")
    for path in tracked_files():
        if path.name in ("check_public.py", "test_check_public.py"):  # they hold the patterns and invented samples
            continue
        try:
            text = path.read_text()
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        rel = path.relative_to(ROOT)
        for n, line in enumerate(text.splitlines(), 1):
            for term in terms:
                if term in line:
                    problems.append(f"{rel}:{n}: personal value '{term}'")
            for label, pattern in GENERIC_PATTERNS.items():
                for m in pattern.finditer(line):
                    if "example" in m.group(0):
                        continue
                    problems.append(f"{rel}:{n}: {label} '{m.group(0)[:40]}'")
    if problems:
        print(f"Not ready to go public: {len(problems)} personal detail(s) found.\n")
        for p in problems:
            print("  " + p)
        return 1
    print("Clean: no personal details in tracked files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
