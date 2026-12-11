# Setup prompt

Paste everything inside the block below into Claude Code, started in your fork of this repo, with the **Notion** and **Gmail** connectors connected in claude.ai. It builds your hub, writes your Config, creates the starter agents and checks they work. It asks before every step that changes something. If it stops partway, paste it again: it picks up where it left off.

```text
Set up the Sardon starter for me from this repo. Work step by step, tell me
what each step will do before doing it, and ask before anything that writes to Notion,
creates a scheduled routine or runs one. Never touch Notion pages outside the hub page
you create, and never change anything in my Gmail during setup.

0. Resume, don't duplicate. Search Notion for a page titled "Sardon" (or "Sardon
   Steadfast", the name before v0.5) and list
   my routines (load the RemoteTrigger tool with ToolSearch, then action "list") for ones
   named Commitments, Inbox tidy or Weather. If you find more than one hub page, stop and
   ask which. If any exist, show me what's there and continue from the first missing
   piece instead of creating a second copy: a table missing from the page, a
   collection:// or view:// address still "…" in Config, a {{…}} left in Config, a
   routine missing. Take my answers and the commit from the existing Config instead of
   asking again; if its kit.ref differs from this folder's commit, ask me which to use.
   Never delete anything to start over unless I ask.

1. Check prerequisites. Confirm the Notion and Gmail connectors work (a harmless read
   each). Confirm this folder is a git checkout of my fork:
   `gh repo view --json isFork,parent` should show isFork true, with sardon-starter as
   the parent. Tell me its GitHub URL, and note the current commit (git rev-parse HEAD): the routines will be pinned to it.
   Run `python3 -m unittest discover tests` and stop if anything fails.

2. Ask me, in one message: my first name (agents write it in the hub, e.g. "Updated by"),
   the email address of the Gmail account you connected (agents tell my own mail apart
   from others'), timezone (IANA, e.g. Europe/Berlin; every schedule uses it), home city
   and country (for Weather); senders I read and never want tidied, as email addresses
   or domains, comma-separated (Inbox tidy will leave them alone); and whether I want
   the optional Weather agent.

3. Create a private Notion page titled "Sardon" at the top level of my
   workspace (no parent page), with the content of starter/HUB_PAGE.md below its "---"
   line, filling in my answers, kit.fork (my fork as owner/repo) and kit.ref (the commit
   from step 1). Leave the "…" table and view addresses, the view list in "Reading
   tables" and hub.page_id as they are; step 4 fills them.

4. Create the tables in starter/HUB_SCHEMA.md as databases under that page: the six
   always, plus Weather only if I chose it (create-database, schema = each CREATE TABLE
   with {{owner.name}} replaced). Then add the "Feed" view to each with create-view and
   the configure string from the table in that file, plus the second "All" view on
   Proposed actions. Write every collection:// and
   view:// address, and the page's own id as hub.page_id, into the page's Config block
   (remove the weather lines if I didn't choose it), and the view:// strings into the
   "Reading tables" rule, each in a code span so Notion doesn't turn it into a link.
   Edit the page only with notion-update-page command "update_content", replacing each
   placeholder line; never "replace_content". Fetch the page and show me the Config.

5. Create the scheduled routines with the RemoteTrigger tool (load it via ToolSearch;
   the /schedule skill explains the body shape, including the cloud environment
   (environment_id) every routine needs). Use the same environment for all of them, so
   step 5b only has to allow api.met.no once. One routine each for
   agents/commitments.md and agents/inbox-tidy.md, plus agents/weather.md only if I
   chose it. Create each one switched off (enabled false); step 6 switches it on. For each, take
   name, model, `tools` (goes in allowed_tools), disallowed_tools and schedule from the
   file's front matter. The schedule keeps its "CRON_TZ=" prefix, with {{owner.timezone}}
   replaced by my timezone: the routine runs at that local time. Put
   disallowed_tools in job_config.ccr.session_context next to allowed_tools: it is the
   deny list that removes Gmail and Notion tools that change things. The allowed list
   does not limit anything on its own. Repositories: attach NO repository to Commitments
   or Inbox tidy (they download their instructions read-only). Attach my fork to Weather
   only, because it runs tools/weather.py. Connectors: set mcp_connections to exactly the
   front matter's `connectors` (Notion and Gmail for Commitments and Inbox tidy; Notion
   only for Weather). Each entry needs the connector's connector_uuid, name and url, not
   just its name: the /schedule skill says where to find them. Never leave
   mcp_connections out: a routine without it gets every connector I have. The prompt is the bootstrap prompt in agents/README.md, filled in
   with the agent's name and file, my fork's owner/name, the commit from step 1 as
   {REF}, my hub page id and my Run log's collection:// address. Check my fork is public
   (`gh repo view --json visibility`), since the agents download from it. If it isn't,
   stop and tell me; never change its visibility yourself. Show me each body before creating it, and afterwards show
   me what the created routine actually has (RemoteTrigger get): its connectors and its
   disallowed_tools. If either is missing or different, leave that routine switched off,
   stop and tell me.

5b. Weather only, if I chose it: routines run with limited internet access, and MET
   Norway (api.met.no) isn't allowed by default. Tell me to open the Weather routine on
   claude.ai, open its cloud environment's network settings and add api.met.no to the
   allowed domains. If my home city isn't in tools/places.json (compare names ignoring
   case), also add geocoding-api.open-meteo.com. All three routines share the
   environment, so these domains are open to all of them; say so. Wait for me to confirm
   before step 6.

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
   - Weather (if chosen): run it once and check the Weather table has rows for today
     and tomorrow in my timezone.
   For each run, fetch the run log with RemoteTrigger get_run_log and report any
   errors or permission prompts in plain English. When a run is clean, make sure that
   routine is switched on; if it isn't clean, make sure it is off, and tell me why.

7. Finish with a short summary: what was created (with links), when each agent next
   runs (from each routine's next_run_at), how to approve a proposal (set Status to
   Approved in Proposed actions), how to pause Inbox tidy (a Facts row with Fact "Pause
   inbox tidy", Updated by = my name and Updated = today), and how
   to switch off any agent (ask Claude Code to disable its routine). Also tell me to
   protect my fork's main branch on GitHub (Settings > Branches, classic rule for main:
   tick "Require a pull request before merging", untick "Require approvals", tick "Do
   not allow bypassing the above settings"). Say plainly what that does and doesn't do:
   it stops direct pushes to main, but agents act with my GitHub identity, so it can't
   stop the Weather routine merging a pull request of its own. That's why the other
   agents' instructions are pinned to a commit. Weather's instructions are pinned too,
   but its script runs from my fork's default branch, so a change merged there reaches
   Weather's next run.

Write down anything that was confusing or failed in a file called SETUP_NOTES.md in
this folder, so it can be fixed for the next person. It is listed in .gitignore; never
commit it, because it may hold my details.
```

## Updating the kit later

The routines follow the commit they were pinned to at setup, so changes to your fork (including any an agent makes) don't reach them until you choose. To update: pull the changes you want into your fork, then ask Claude Code to "update my Sardon routines to the current commit". It changes {REF} in each routine's prompt and the `kit.ref` line in your Config. An update must send each routine's whole job configuration (environment, model, allowed tools, deny list and prompt): a partial update replaces the session settings, which erases the prompt and the deny list.

## If something goes wrong

- **A routine can't read the repo:** the Claude GitHub app needs access to your fork (github.com/settings/installations), and the routine environment's network settings must allow raw.githubusercontent.com.
- **Weather writes "Blocked: api.met.no":** the domain isn't in the routine environment's allowed domains (step 5b), or MET Norway refused the request. Add the domain, or set `weather.user_agent` in Config to something with your contact details.
- **An agent writes "Failed: can't read Config":** fetch the hub page and check the Config block is a single YAML code block with no `{{…}}` left in it.
- **Notion says a select option doesn't exist:** the agent's name is missing from that table's option list (see the note at the top of `HUB_SCHEMA.md`).
