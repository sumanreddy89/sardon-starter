# Setup prompt

Setup comes in two stages, so you get one checked result before you connect your email.

- **Stage 1** connects Notion only. It builds your hub with the four tables Weather needs, creates the Weather agent, has you protect your fork's main branch before Weather first runs, test-runs it once, and ends with your first hand check.
- **Stage 2**, whenever you want it, connects Gmail and adds Commitments and Inbox tidy and the tables they need. It needs the hub from stage 1.

Paste each block into Claude Code, started in your fork of this repo. Each stage asks before every step that changes something. If a stage stops partway, paste the same block again: it picks up where it left off.

## Stage 1: Weather and your first check

Connect the **Notion** connector in claude.ai first. Gmail isn't needed yet.

```text
Set up stage 1 of the Sardon starter for me from this repo: the hub, the Weather agent
and one test run. Work step by step, tell me what each step will do before doing it,
and ask before anything that writes to Notion, creates a scheduled routine or runs one.
Never touch Notion pages outside the hub page you create. Don't use Gmail at all.

0. Resume, don't duplicate. Search Notion for a page titled "Sardon" (or "Sardon
   Steadfast", the name before v0.5) and list
   my routines (load the RemoteTrigger tool with ToolSearch, then action "list") for one
   named Weather. If you find more than one hub page, stop and ask which. If any exist,
   show me what's there and continue from the first missing stage 1 piece instead of
   creating a second copy: one of the four stage 1 tables missing from the page, a
   run_log, facts, value_ledger or weather address still "…" in Config, a {{…}} left in
   Config, or the Weather routine missing. Take my answers and the commit from the
   existing Config instead of asking again; if its kit.ref differs from this folder's
   commit, ask me which to use. Never delete anything to start over unless I ask.

1. Check prerequisites. Confirm the Notion connector works (a harmless read).
   Confirm this folder is a git checkout of my fork:
   `gh repo view --json isFork,parent` should show isFork true, with sardon-starter as
   the parent. Tell me its GitHub URL, and note the current commit (git rev-parse HEAD): the routines will be pinned to it.
   Run `python3 -m unittest discover tests` and stop if anything fails.

2. Ask me, in one message: my first name (agents write it in the hub, e.g. "Updated by"),
   timezone (IANA, e.g. Europe/Berlin; every schedule uses it), and home city and
   country (for Weather). Nothing else: stage 2 asks for the rest.

3. Create a private Notion page titled "Sardon" at the top level of my
   workspace (no parent page), with the content of starter/HUB_PAGE.md below its "---"
   line, filling in my answers, kit.fork (my fork as owner/repo) and kit.ref (the commit
   from step 1). Set owner.email and inbox_tidy.keep_senders to "" (empty, in quotes);
   stage 2 fills them. Remove the Config lines for proposed_actions,
   proposed_actions_all, notes and commitments under hub.tables and hub.views; stage 2
   adds them back. Leave the remaining "…" addresses, the view list in "Reading tables"
   and hub.page_id as they are; step 4 fills them.

4. Create four of the tables in starter/HUB_SCHEMA.md as databases under that page:
   Run log, Facts, Value ledger and Weather (create-database, schema = each CREATE
   TABLE with {{owner.name}} replaced). Then add the "Feed" view to each with
   create-view and the configure string from the table in that file. Write each
   collection:// and view:// address, and the page's own id as hub.page_id, into the
   page's Config block, and the view:// strings into the "Reading tables" rule, each in
   a code span so Notion doesn't turn it into a link. Edit the page only with
   notion-update-page command "update_content", replacing each placeholder line; never
   "replace_content". Fetch the page and show me the Config.

5. Create the Weather routine with the RemoteTrigger tool (load it via ToolSearch;
   the /schedule skill explains the body shape, including the cloud environment
   (environment_id) every routine needs). Stage 2 adds its routines to the same
   environment, so step 5b only has to allow api.met.no once. Use agents/weather.md.
   Create it switched off (enabled false); step 6 switches it on. Take name, model,
   `tools` (goes in allowed_tools), disallowed_tools and schedule from the file's front
   matter. The schedule keeps its "CRON_TZ=" prefix, with {{owner.timezone}} replaced by
   my timezone: the routine runs at that local time. Put disallowed_tools in
   job_config.ccr.session_context next to allowed_tools: it is the deny list that
   removes Notion tools that delete or move pages. The allowed list does not limit
   anything on its own. Repositories: attach my fork, because Weather runs
   tools/weather.py. Connectors: set mcp_connections to exactly the front matter's
   `connectors` (Notion only). Each entry needs the connector's connector_uuid, name and
   url, not just its name: the /schedule skill says where to find them. Never leave
   mcp_connections out: a routine without it gets every connector I have. The prompt is
   the bootstrap prompt in agents/README.md, filled in with the agent's name and file,
   my fork's owner/name, the commit from step 1 as {REF}, my hub page id and my Run
   log's collection:// address. Check my fork is public (`gh repo view --json
   visibility`), since the agents download from it. If it isn't, stop and tell me; never
   change its visibility yourself. Show me the body before creating it, and afterwards
   show me what the created routine actually has (RemoteTrigger get): its connectors,
   its repository and its disallowed_tools. If any is missing or different, leave the
   routine switched off, stop and tell me.

5b. Routines run with limited internet access, and MET Norway (api.met.no) isn't
   allowed by default. Tell me to open the Weather routine on claude.ai, open its cloud
   environment's network settings and add api.met.no to the allowed domains. If my home
   city isn't in tools/places.json (compare names ignoring case), also add
   geocoding-api.open-meteo.com. Stage 2's routines will share this environment, so
   these domains will be open to them too; say so. Wait for me to confirm before step 5c.

5c. Protect my fork's main branch before Weather's first run. Weather has my fork
   attached, so it can reach GitHub as me. Tell me to open my fork on GitHub, Settings >
   Branches, and add a classic branch protection rule for main: tick "Require a pull
   request before merging", untick "Require approvals" (I'm the only reviewer), and tick
   "Do not allow bypassing the above settings". Say plainly what that does and doesn't
   do: it stops direct pushes to main, but it can't stop the Weather routine opening
   and merging a pull request of its own, because it acts as me. Weather's instructions
   are pinned to a commit, but its script runs from my fork's default branch, so a
   change merged there reaches Weather's next run. When I say it's done, confirm it
   with a read: `gh api repos/<my fork>/branches/main/protection` should show
   required_pull_request_reviews and enforce_admins enabled. If it doesn't, tell me what
   is missing and wait before step 6.

6. Test, with my go-ahead. This test run happens outside Weather's scheduled time, so
   its Run log row will say it was late; tell me that's expected.
   Run it with RemoteTrigger action "run" while it is still switched off. If the run
   is refused because the routine is off, switch it on (RemoteTrigger update with
   enabled true), run it, and switch it off again afterwards unless the run is clean.
   Then check list_runs every minute until the run has finished (give up after 20
   minutes and tell me). Check the Weather table has rows for today and tomorrow in my
   timezone and that the Run log has its row. Fetch the run log with RemoteTrigger
   get_run_log and report any errors or permission prompts in plain English. When the
   run is clean, make sure the routine is switched on; if it isn't clean, make sure it
   is off, and tell me why.

7. Finish with a short summary: what was created (with links), when Weather next runs
   (from the routine's next_run_at), how to mark a win "Used it" in the Value ledger,
   and how to switch Weather off (ask Claude Code to disable its routine). Then tell me
   the next step, the first check: start a new Claude Code session in this folder and
   paste the prompt in starter/CHECK_PROMPT.md. Say what to expect: the Weather test run
   should come back Verified · own rows, and Commitments and Inbox tidy show "Couldn't
   check: no routine named …" until stage 2 creates them.

Write down anything that was confusing or failed in a file called SETUP_NOTES.md in
this folder, so it can be fixed for the next person. It is listed in .gitignore; never
commit it, because it may hold my details.
```

## Stage 2: the Gmail agents

Run this after stage 1, whenever you want Commitments and Inbox tidy. Connect the **Gmail** connector in claude.ai first.

```text
Set up stage 2 of the Sardon starter for me from this repo: the Gmail agents
Commitments and Inbox tidy and the tables they need. Work step by
step, tell me what each step will do before doing it, and ask before anything that
writes to Notion, creates a scheduled routine or runs one. Never touch Notion pages
outside my hub page, and never change anything in my Gmail during setup.

0. Find stage 1. Search Notion for my page titled "Sardon" (or "Sardon Steadfast", the
   name before v0.5) and fetch it. If you find more than one, stop and ask which. If
   there is none, or its Config has no hub.tables.run_log address, stop and tell me:
   "Stage 2 adds to the hub that stage 1 builds, and there isn't one yet. Paste the
   stage 1 prompt from starter/SETUP_PROMPT.md first: it needs only Notion, sets up
   Weather and your first check, and takes you to stage 2 when it's done. Setting up the
   Gmail agents without Weather isn't supported yet." List my routines (load the RemoteTrigger tool with ToolSearch,
   then action "list") for ones named Commitments or Inbox tidy. If any stage 2 piece
   exists, show me what's there and continue from the first missing one instead of
   creating a second copy: an empty owner.email or inbox_tidy.keep_senders, a
   proposed_actions, proposed_actions_all, notes or commitments address missing or
   still "…" in Config, or a routine missing. Use the commit in Config's kit.ref; if it
   differs from this folder's commit, ask me which to use, and use the same one for
   both routines. Never delete anything to start over unless I ask.

1. Check prerequisites. Confirm the Notion and Gmail connectors work (a harmless read
   each). Confirm this folder is a git checkout of my fork (`gh repo view --json
   isFork,parent`). Run `python3 -m unittest discover tests` and stop if anything fails.

2. Ask me, in one message: the email address of the Gmail account you connected
   (agents tell my own mail apart from others'), and senders I read and never want
   tidied, as email addresses or domains, comma-separated (Inbox tidy will leave them
   alone).

3. Write my answers into Config's owner.email and inbox_tidy.keep_senders with
   notion-update-page command "update_content", replacing only those lines; never
   "replace_content".

4. Create the other tables in starter/HUB_SCHEMA.md as databases under the hub page:
   Proposed actions, Heads-up notes and Commitments (create-database, schema = each
   CREATE TABLE with {{owner.name}} replaced). Then add the "Feed" view to each with
   create-view and the configure string from the table in that file, plus the second "All" view on
   Proposed actions. Add every new collection:// and view:// address to Config, under
   hub.tables and hub.views with the keys starter/HUB_PAGE.md uses, and the new view://
   strings to the "Reading tables" rule, each in a code span. Edit the page only with
   "update_content". Fetch the page and show me the Config.

5. Create the scheduled routines with the RemoteTrigger tool (the /schedule skill
   explains the body shape), one each for agents/commitments.md and
   agents/inbox-tidy.md, in the same cloud environment (environment_id) as my Weather
   routine. Create each one switched off (enabled false); step 6 switches it on. For
   each, take name, model, `tools` (goes in allowed_tools), disallowed_tools and
   schedule from the file's front matter. The schedule keeps its "CRON_TZ=" prefix, with
   {{owner.timezone}} replaced by my timezone from Config. Put disallowed_tools in
   job_config.ccr.session_context next to allowed_tools: it is the deny list that
   removes Gmail and Notion tools that change things. The allowed list does not limit
   anything on its own. Repositories: attach NO repository to either (they download
   their instructions read-only). Connectors: set mcp_connections to exactly the front
   matter's `connectors` (Notion and Gmail). Each entry needs the connector's
   connector_uuid, name and url, not just its name: the /schedule skill says where to
   find them. Never leave mcp_connections out: a routine without it gets every connector
   I have. The prompt is the bootstrap prompt in agents/README.md, filled in with the
   agent's name and file, my fork's owner/name, the commit from step 0 as {REF}, my hub
   page id and my Run log's collection:// address. Show me each body before creating
   it, and afterwards show me what the created routine actually has (RemoteTrigger
   get): its connectors and its disallowed_tools. If either is missing or different,
   leave that routine switched off, stop and tell me.

6. Test, with my go-ahead for each run. These test runs happen outside the agents'
   scheduled times, so their Run log rows will say they were late; tell me that's expected.
   Run each with RemoteTrigger action "run" while it is still switched off. If the run
   is refused because the routine is off, switch it on (RemoteTrigger update with
   enabled true), run it, and switch it off again afterwards unless the run is clean.
   Then check list_runs every minute until the run has finished (give up after 20
   minutes and tell me).
   - Run Inbox tidy once now. Check its Run log row and tell me what it proposed.
     Confirm nothing changed in Gmail: its run log (get_run_log) shows no Gmail tool
     that changes mail, and none was allowed by the deny list.
   - Run Commitments once now and check its Run log row.
   For each run, fetch the run log with RemoteTrigger get_run_log and report any
   errors or permission prompts in plain English. When a run is clean, make sure that
   routine is switched on; if it isn't clean, make sure it is off, and tell me why.

7. Finish with a short summary: what was created (with links), when each new agent
   next runs (from each routine's next_run_at), how to approve a proposal (set Status to
   Approved in Proposed actions), how to pause Inbox tidy (a Facts row with Fact "Pause
   inbox tidy", Updated by = my name and Updated = today), and how
   to switch off any agent (ask Claude Code to disable its routine). Remind me that
   these two routines have no repository attached and follow instructions pinned to one
   commit, so changes to my fork don't reach them until I update them.

Add anything that was confusing or failed to SETUP_NOTES.md in this folder (never
commit it).
```

## Updating the kit later

The routines follow the commit they were pinned to at setup, so changes to your fork (including any an agent makes) don't reach them until you choose. To update: pull the changes you want into your fork, then ask Claude Code to "update my Sardon routines to the current commit". It changes {REF} in each routine's prompt and the `kit.ref` line in your Config. An update must send each routine's whole job configuration (environment, model, allowed tools, deny list and prompt): a partial update replaces the session settings, which erases the prompt and the deny list.

## If something goes wrong

- **A routine can't read the repo:** the Claude GitHub app needs access to your fork (github.com/settings/installations), and the routine environment's network settings must allow raw.githubusercontent.com.
- **Weather writes "Blocked: api.met.no":** the domain isn't in the routine environment's allowed domains (stage 1, step 5b), or MET Norway refused the request. Add the domain, or set `weather.user_agent` in Config to something with your contact details.
- **An agent writes "Failed: can't read Config":** fetch the hub page and check the Config block is a single YAML code block with no `{{…}}` left in it.
- **Notion says a select option doesn't exist:** the agent's name is missing from that table's option list (see the note at the top of `HUB_SCHEMA.md`).
