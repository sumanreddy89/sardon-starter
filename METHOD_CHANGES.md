# Method changes

Changes to how the kit's agents are checked, with the date and the reason, so verdicts before and after stay comparable. `hub/done_when.json` is the only list of checks. Agents never write their own checks, and a test fails if that file changes without a row here naming its new hash.

| Date | Change | Why |
|---|---|---|
| 11 Dec 2026 | **First check list (v0.5)**, done_when sha256 e45d3ab1a998. Weather: rows for today and tomorrow written by the run, and every temperature in its Summary is in those rows (own rows). Inbox tidy: its "still waiting" count matches the proposals you haven't declined, let expire or done, and nothing you approved a week ago is still undone (independent: your marks). Commitments: only that it ran and logged a row (presence only; a known gap). Every agent: a routine that fired has a Run log row. You run the check by hand ([CHECK_PROMPT.md](starter/CHECK_PROMPT.md)). | Brought over from the full build, where the same checks run unattended every morning, for the kit's three agents only. Inbox tidy's instructions now count "still waiting" the same way the check does: open proposals, including ones you approved and haven't done. |
| 11 Dec 2026 | **Not doing:** checks against Gmail or the live forecast, and checks that nothing extra was sent. | The check runs with as little access as possible: giving it Gmail or the web would make it one more agent to trust. The cost: Verified does not mean independently confirmed. A wrong forecast copied faithfully, or a promise misread consistently, passes. |
