# Check prompt

Paste everything inside the block below into Claude Code, started in your clone of your fork, with the **Notion** connector connected. It checks the kit's agents against the fixed list in [`hub/done_when.json`](../hub/done_when.json) and shows you the verdicts. It writes nothing until you say yes, and then only the **Check** and **Check reason** columns of the Run log.

Run it whenever you like; once a week is enough. It looks at the last 7 days of runs unless you ask for a different window.

Your hub needs the two Check columns. Hubs set up before v0.5 don't have them: the prompt adds them, with your yes (step 1).

```text
Check my Sardon starter agents. Follow these steps exactly, in order, and don't
improvise around a failure: if a step fails, stop and tell me.

You must not copy any data from tool results into files or commands yourself. The
script tools/transcript_evidence.py reads this session's own transcript and takes
every result from there. Your job is only to make the reads below, run the scripts
and show me what they print. The one exception is step 6, which writes the script's
own verdicts back to Notion; step 7 checks those writes against the script's file.

1. Hub. Search Notion for my page titled "Sardon" (or "Sardon Steadfast" if
   it was set up before v0.5) and fetch it with
   notion-fetch (the whole page: its Config block holds my timezone and the view
   addresses; Config keys are nested, so hub.views.run_log is views: run_log: under
   hub:). If more than one page has that title, stop and ask which. Then fetch the Run
   log's data source (hub.tables.run_log, a collection:// address) to see its columns.
   If either "Check" or "Check reason" is missing, show me the change and, only after I
   say yes, add the missing one(s) with notion-update-data-source, statements:
     ADD COLUMN "Check" SELECT('Verified':green, 'Not verified':red, 'Couldn''t check':yellow);
     ADD COLUMN "Check reason" RICH_TEXT
   Change nothing else in the hub.

2. Routines. Load RemoteTrigger with ToolSearch and call it once with action "list".

3. Reads. With notion-query-data-sources in mode "view", passing the exact view://
   strings from Config as view_url, read:
   - the Run log Feed view (hub.views.run_log), page after page with next_cursor,
     until a page's last row has a "Date" more than 7 days before today (the view is
     sorted newest first) or there are no more pages. If I asked for a different
     window, use that number of days here and in step 4;
   - the Proposed actions All view (hub.views.proposed_actions_all), every page;
   - the Weather Feed view (hub.views.weather), every page, only if Config has one.
   Don't filter or summarise the results; just make the reads.

4. Evidence and verdicts. Run, from this folder:
     python3 tools/transcript_evidence.py .sardon-check
     python3 tools/verify_done.py .sardon-check --days 7
     python3 tools/verify_done.py .sardon-check --days 7 --json > .sardon-check/verdicts.json
   If transcript_evidence.py says it can't find the transcript, stop and ask me for
   the path of this session's .jsonl (in ~/.claude/projects/, in the folder named after
   this folder's path); then run it again with --transcript and that path.
   Show me the table as printed, then the "left_out" list from
   .sardon-check/manifest.json (the script also prints it) if it isn't empty, in plain
   English. Say what each verdict rests on: "independent" means a
   check used my own marks or a platform fact; "own rows" means agents' rows only;
   "presence only" means the agent has no content checks (Commitments).

5. Ask me: "Write these verdicts to the Check column?" Stop until I answer. If I say
   no, you're done.

6. If I say yes: for each entry in .sardon-check/verdicts.json that has a "url",
   call notion-update-page on that page with command "update_properties" and exactly
   two properties: "Check" = its "verdict", "Check reason" = its "check_reason". The
   verdicts are always exactly one of the three Check options. Never set any other
   property, and never touch a row that isn't in the file.

7. Check your own writes. Read the Run log Feed view again, the same way as in step 3.
   Then run:
     python3 tools/transcript_evidence.py .sardon-check --after
     python3 tools/verify_done.py .sardon-check --self-check .sardon-check/verdicts.json
   Show me the self-check result. "Verified" here means only Check and Check reason
   changed, exactly as the script said. A row that's new since step 3 (an agent ran in
   between) is shown as unsure, not as a failure. Anything else: tell me which rows,
   and change nothing more.
```

## What it can and can't tell you

- **Verified** means every check on the list passed. It does not mean the agent was right about the outside world: the check never reads your email or the live forecast. See "What Verified does not mean" in the [README](../README.md).
- **Couldn't check** means a read was missing or incomplete. It is never a pass. Run the prompt again; if it repeats, the reason says which read.
- **Weather** can be checked only for its newest run. Each run updates the next day's Weather row in place, so the row an earlier run wrote is gone; those runs show **Couldn't check**, "rewritten after this run".
- **Commitments** is checked only for having run and logged a row. That gap is known and listed in `hub/done_when.json`.
- The routine list gives each routine's on/off state **today**. A routine you switched off during the week isn't expected to have fired at all, so a missed run before you switched it off isn't flagged.
