# Sardon Steadfast starter

![Cover: the word Sardon beside a Home page showing a Needs you row, three ranked items with their buttons, and an agenda with an invite to answer](docs/images/01-cover.png)

*A pattern for governing personal agents: an agent's "done" is a claim until something that didn't do the work checks it, and a win counts only when you confirm it. Three scheduled Claude agents are the worked example.*

Screenshots are from the full build's [public demo](https://sumanreddy89.github.io/sardon-starter/home/demo.html), with invented data. The kit sets up three agents and the check, and you read results in your Notion hub.

## In 60 seconds

One run from the invented week in [`tests/sample`](tests/sample/make_session.py). All four steps are in what `python3 tools/try_check.py` prints.

1. **The claim.** On Sunday 6 Dec, Inbox tidy logs Result *Done* and the Summary "2 still waiting".
2. **The evidence.** A script that took no part in the run reads Proposed actions. Exactly two Inbox tidy proposals from before 6 Dec are still open: one still Proposed, one you Approved. Those statuses are your marks, not the agent's.
3. **The verdict.** Check: **Verified · independent**, beside the agent's own Done. If the counts had disagreed it would say **Not verified** and name the check; if the evidence was missing or rewritten, **Couldn't check**, which never counts as a pass.
4. **The win.** Agents log what they think helped in the Value ledger. That week it holds two wins: newsletters cleared with a search Inbox tidy proposed, which you marked **Used it**, and an umbrella call from Weather, which you didn't mark. One counts. Until you mark a win, it is one more claim.

That loop is the product. The agents are examples of it.

## The pattern

> **An agent saying "done" is a claim. This kit treats it as one.**

Most agent setups take the agent's word for it: the run says "done", the log says "done", and that's the record. Here an agent's report is only its claim. Three things stand between the claim and what counts:

1. **A short list of facts, checked by something that didn't do the work.** Each agent has a few checks written down in advance ([`hub/done_when.json`](hub/done_when.json)): "the forecast rows for today and tomorrow exist and were written by this run", "the count of things still waiting matches the table". A script that took no part in the run checks them and writes **Check**: Verified, Not verified or Couldn't check, with the reason. The agent's own Result stays beside it, so you can see where they disagree.
2. **Each check says what it rests on.** "Verified · independent" means at least one check used something the agent didn't write: your own approvals and marks, or a platform fact such as whether the routine fired. "Verified · own rows" means the agent's rows agree with each other and with the hub, and nothing more. The second is weaker, and the page says so.
3. **A win counts only when you confirm it.** Agents log what they think helped; it counts when you mark it "Used it", and not before.

The agents in this kit (Commitments, Inbox tidy and Weather) are the worked example, not the product. What's meant to carry over is the pattern: claim, independent check, owner's confirmation, and a public record of what didn't work.

**The evidence so far:** [what it costs](COSTS.md) (measured run time, bad numbers included) and the [kill log](KILL_LOG.md) (every agent retired, merged or cut back, and why).

Status: [`v0.5`](../../releases/tag/v0.5), released 11 Dec 2026. This kit is a small, tested part of a fuller system one person runs every day (the "full build"). Where the two differ, this README says so. **Checked from a clean clone and read cold by an agent with no context. Not yet run end to end on a second account.**

## What the check looks like

![The Agents tab: this week's runs, each tagged Verified, Not verified or Couldn't check, and a last-7-days grid of every agent's runs](docs/images/04-every-run-checked.png)

*Each run is marked Verified, Not verified or Couldn't check by a script that didn't do the work.* Invented data, from the full build's [public demo](https://sumanreddy89.github.io/sardon-starter/home/demo.html).

Three runs from the invented week in [`tests/sample`](tests/sample/make_session.py), checked at 10 Dec 2026 12:00, each with the evidence that decided it:

| Run | Agent's Result | Check | What decided it |
|---|---|---|---|
| Inbox tidy, Sun 6 Dec | Done | **Verified** · independent | Its Summary says "2 still waiting". Proposed actions has exactly 2 Inbox tidy rows proposed before 6 Dec and not declined, expired or done: one still Proposed, one you Approved. Those statuses are your marks, not the agent's, so the Check reason reads "independent". |
| Weather, Wed 9 Dec | Done | **Not verified** | "Summary temperature(s) 12° not in the rows this run wrote": the log line gives a high of 12°, and no row the run wrote has it. |
| Weather, Tue 8 Dec | Done | **Couldn't check** | "Weather row for 9 Dec was rewritten after this run": the next morning's run replaced the row this one is checked against. Never counted as a pass. |

Across the whole invented week, 6 of the 15 runs are Couldn't check, all of them older Weather runs: each Weather run rewrites the next day's row, so only the newest Weather run can be checked. That is a limit of what Weather leaves behind, not a failed check.

The agent said Done all three times. For a Verified run the checker writes only what the pass rests on ("independent"); the counts above are the sample's rows.

### Try the checker without connecting anything

```
python3 tools/try_check.py
```

It builds the invented week from `tests/sample`, runs the same two steps the real check runs ([`transcript_evidence.py`](tools/transcript_evidence.py), then [`verify_done.py`](tools/verify_done.py)), and prints the three runs above with what each agent said and the reason that decided it, the count for the week, and the week's two invented wins with the one that counts (`--all` prints every run). No Claude account, Notion or Gmail: only Python 3 and git. Right after cloning it takes about a quarter of a second (measured on a clean clone, Python 3.9).

## How the check runs

- **In the full build** it runs unattended every morning at 09:05, as part of a daily health check, at a pinned commit of the script. It writes only the Check and Check reason columns, then checks its own writes.
- **In this kit you run it by hand.** Open Claude Code in your fork and paste [CHECK_PROMPT.md](starter/CHECK_PROMPT.md). Claude reads your hub, runs [`tools/verify_done.py`](tools/verify_done.py) and shows you the verdicts. It writes Check and Check reason only after you say yes, and then checks that it changed nothing else. No scheduled agent grades itself, and the kit adds no fourth routine.
- **The evidence is never copied by the model.** Claude makes the reads; [`tools/transcript_evidence.py`](tools/transcript_evidence.py) takes the results from the session's own transcript, where Claude Code keeps every tool result whole. A read that's missing or incomplete makes its checks "Couldn't check", never a guess.
- **The list is fixed.** Agents never write their own checks. `hub/done_when.json` changes only by a pull request, and a test fails if it changes without a [method change](METHOD_CHANGES.md) entry saying why.

What each agent is checked on:

| Agent | Checks | Rests on |
|---|---|---|
| **Inbox tidy** | "N still waiting" matches its proposals that are still open (not declined, expired or done); no proposal you approved a week or more ago is still undone | Independent (your approvals) |
| **Commitments** | Only that it ran and logged a row. No content check yet: a promise it wrongly leaves open is not caught (see below) | Presence only |
| **Weather** | A row for today and tomorrow, written by this run; every temperature in its log line appears in those rows | Own rows only |

## What it looks like

Screenshots are from the full build's [public demo](https://sumanreddy89.github.io/sardon-starter/home/demo.html), with invented data. The kit sets up three agents and the check, and you read results in your Notion hub.

![The Today tab: today's and tomorrow's weather with what to wear, an hourly chart, approvals waiting with Approve and Decline, and a to-do list](docs/images/02-morning-page.png)

*One page each morning: weather, approvals and your own to-dos.* Invented data, from the [public demo](https://sumanreddy89.github.io/sardon-starter/home/demo.html).

![Decisions and clashes raised by agents, one past its date, each with buttons to set a new date, resolve or ask](docs/images/03-needs-your-decision.png)

*Agents raise decisions and clashes; nothing happens until you choose.* Invented data, from the [public demo](https://sumanreddy89.github.io/sardon-starter/home/demo.html).

![What your agents earned: 4 wins used this month, estimated time saved, money saved from cancellations you confirmed, and wins waiting for Used it or Didn't need it](docs/images/05-what-agents-earned.png)

*Only wins you confirm you used count.* Invented data, from the [public demo](https://sumanreddy89.github.io/sardon-starter/home/demo.html).

## Start here

Not sure yet? Download `home/demo.html` and open it in a browser. It's the full build's Home page with an invented person's week: approvals, promises, wins to confirm, and each agent's own result beside its Check. Every button works except Ask the hub, which needs the full build, and nothing is saved. **The kit doesn't install a Home page:** you use your Notion hub directly.

### What you need

- A paid Claude plan that includes scheduled tasks (see [What it costs](#what-it-costs)), with Claude Code.
- Notion connected at claude.ai → Settings → Connectors. Gmail only for stage 2.
- A GitHub fork of this repo, with the Claude GitHub app allowed to read it (the Weather agent runs a script from it).
- Python 3 and git on your computer (setup runs the kit's tests).
- Time: not yet measured. Nobody has run setup end to end on a second account, so there is no honest figure yet.

Before stage 2 connects Gmail, read [where your data goes and what it can reach](#how-it-runs-and-what-it-can-see) and [what the gate does not stop](#what-the-gate-does-not-stop). Both are further down so the setup path stays short, not because they matter less.

### Set it up

Setup comes in two stages, so you see one checked result before you connect your email.

**Stage 1: Weather and your first check (Notion only).**

1. Try the checker: `python3 tools/try_check.py` ([above](#try-the-checker-without-connecting-anything)).
2. Fork this repo, clone your fork and open Claude Code in the clone.
3. Paste the stage 1 prompt from [SETUP_PROMPT.md](starter/SETUP_PROMPT.md). It creates your hub with the four tables Weather needs ([HUB_SCHEMA.md](starter/HUB_SCHEMA.md), [HUB_PAGE.md](starter/HUB_PAGE.md)), writes your Config and creates the Weather routine, asking before each step.
4. Before Weather's first run, protect your fork's `main` branch, because Weather has your fork attached and can reach GitHub as you. Settings > Branches > add a classic branch protection rule for `main`. Tick "Require a pull request before merging", untick "Require approvals" (you're the only reviewer), and tick "Do not allow bypassing the above settings". This stops direct pushes; see [Safety](#safety) for what it doesn't stop. The prompt waits for this, checks it, then test-runs Weather once.
5. Run your first check: start a new Claude Code session in the clone and paste [CHECK_PROMPT.md](starter/CHECK_PROMPT.md). The test run should come back Verified · own rows. Commitments and Inbox tidy show Couldn't check ("no routine named …") until stage 2.

**Stage 2: the Gmail agents, whenever you want them.** It adds to the hub stage 1 builds; setting up without Weather isn't supported yet.

6. Connect Gmail at claude.ai → Settings → Connectors.
7. Paste the stage 2 prompt from [SETUP_PROMPT.md](starter/SETUP_PROMPT.md). It asks for your Gmail address and the senders Inbox tidy should leave alone, adds the three tables Commitments and Inbox tidy need, creates their routines and test-runs each once.

## Owned, gated, measured

- **Owned.** The agents run on your own Claude plan, from your own fork, and write to your own Notion hub. Your data stays in accounts you own and can export. You can read every instruction the agents follow, and the kit's author receives nothing. Switch off any agent and the rest keep running.
- **Gated.** Agents read your email and write to your hub without asking. Anything else is proposed first, and no agent sends, books, spends or logs in anywhere.
- **Measured.** Most agent projects count what their agents do; this counts what you used. Every run is logged, and a win counts only when you mark it "Used it". The full build also subtracts your supervision time, so the measure can come out negative, and retires agents that stop earning their place ([kill log](KILL_LOG.md)). A number that can't go down proves nothing.

## What's in this kit, and what isn't yet

| Part | In this kit | In the full build |
|---|---|---|
| Agents propose changes outside the hub; you approve | Yes | Yes |
| Check: a fixed list of facts per agent, checked by a script that didn't do the work | Yes, run by hand ([CHECK_PROMPT.md](starter/CHECK_PROMPT.md)) | Yes, unattended every morning |
| Miss log: failures the check passed or couldn't see | No | Yes |
| Home page (approve, mark wins, ask the hub) | No; use Notion directly. [Demo](home/demo.html) | Yes |
| A win counts only when you mark it "Used it" | Yes | Yes |
| Weekly review: supervision time subtracted, net time per agent | Not yet | Yes |
| Retirement proposals for agents nobody uses (4 weeks, no confirmed wins) | Not yet | Yes |
| [Kill log](KILL_LOG.md): every agent retired, merged or cut back, with the evidence | Yes | Yes |

## The agents

All three are scheduled: they run while you're away and leave proposals and reports in your hub. None of them works websites for you, logs in, books or pays. That's deliberate.

| Agent | When | What it does | What it can change |
|---|---|---|---|
| **Commitments** | Weekdays 07:20 | Finds promises in your email, both ways ("I'll send it Friday", "refund in 5 days"), tracks them, and closes them when the thread shows they were kept (with the evidence; you can reopen) | The hub. If someone owes you and is late, it proposes a polite nudge; after you approve, it writes a Gmail draft and never sends it |
| **Inbox tidy** | Sundays 11:00 | Proposes clearing unread newsletters and promotions out of your inbox, in plain English, with the Gmail search to do it yourself | Nothing in Gmail: every Gmail tool that changes mail is removed from its routine. Nothing in the kit carries out a tidy-up for you yet |
| **Weather** (stage 1) | 06:30 daily | Today's and tomorrow's forecast where you are, plus trip destinations, with what to wear. Numbers straight from MET Norway (yr.no); clothing from fixed, tested rules | Nothing outside the hub. Its routine has your fork attached; see [Safety](#safety) |

The full build's other agents aren't in the kit.

## What it costs

- **A paid Claude plan that includes scheduled tasks (routines).** Free plans don't run scheduled agents.
- **Agent runs count against the same usage limits as your own chats.** The full build hit its weekly limit once while being developed, and runs that hit the limit fail. The kit is designed to be much lighter.
- **Measured run time and confirmed wins, per agent: [COSTS.md](COSTS.md)**, from one week of the full build, bad numbers included. The kit's three agents (all Sonnet) made 11 runs and used about 6 minutes in that week. There's no euro figure yet: plan usage is reported as a share of a weekly limit, and that share wasn't captured. It has not yet been tested by anyone outside.

## How it runs and what it can see

- **It runs on your Claude plan.** The agents are scheduled tasks (routines) in Claude's cloud. You need a paid plan that includes them, and their runs count against the same usage limits as your own chats ([What it costs](#what-it-costs)). There's no API key and nothing to host: no server and no database. You do need a GitHub fork of this repo, plus Python 3 and git on your computer for setup and for running the check.
- **Where your data goes.**
  - What an agent reads goes to Anthropic to run the model: your email for Commitments and Inbox tidy, and your hub for all three.
  - Results go to your Notion hub, as push notifications to you, and, for a nudge you approve, as an unsent Gmail draft.
  - There is no Sardon server, and nothing goes to the kit's author.
  - Weather sends MET Norway (api.met.no) map coordinates, never a place name. For a city not in the kit's built-in list of 80, it first sends the city name to a place-name lookup (Open-Meteo).
  - Full table: [THREAT_MODEL.md](THREAT_MODEL.md#where-your-data-goes).
- **What it can reach.**
  - **Connectors:** each routine gets only the connectors setup gives it: Notion and Gmail for Commitments and Inbox tidy, Notion only for Weather. Setup then shows you what each routine actually got.
  - **Deny lists:** every agent's deny list removes Notion's delete and move. The two Gmail agents' lists also remove Gmail's send, reply, forward, trash and label tools. Commitments keeps create-draft, for nudges you approve. The deny list is what's enforced; a routine's *allowed* tool list limits nothing.
  - **Approvals:** agents read your email and write to the hub without asking. Anything else is proposed in the hub and waits for you. That wait is an instruction to the model, not a technical block.
  - **The check:** a script that took no part in the run checks each agent against a fixed list of facts. In this kit you run it by hand (see below).
  - The Notion connector can still reach your whole workspace. See [Safety](#safety).

## What Verified does not mean

Verified does not mean independently confirmed against the outside world. The check reads your hub and the platform; it never reads your email, the live forecast, or what was sent. So these all pass:

- a wrong forecast, copied faithfully into the hub;
- a promise the agent misread, recorded consistently;
- an email that was wrong or never needed.

That's a choice, not an oversight: the check runs with as little access as possible, and giving it Gmail or the web would make it one more agent to trust.

Only the newest Weather run can be checked. Each run updates the next day's Weather row in place, so earlier runs show **Couldn't check** ("rewritten after this run"). That's expected, and it never turns into Not verified.

To keep the gap visible, the full build keeps a miss log: every failure found by the owner or by Claude, and whether the check caught it. **A replay and review of its runs from 27 Nov to 10 Dec 2026 found 6 failures; the check would have caught 3.** Of the other 3, one was outside the hub (a page whose picture contradicted the forecast), one was an agent with no checks (Commitments), and one was flagged in the replay only because the evidence it needed was added later that day, so the check couldn't have caught it at the time. The miss rate is reported in the full build's weekly review.

The check has also failed itself. On its first scheduled morning it crashed on a formatting quirk in Notion's replies and graded nothing; it was fixed the same day, and one broken check now gives "Couldn't check" for that check only instead of stopping the run.

## Safety

What's enforced and what's only an instruction is spelled out in [THREAT_MODEL.md](THREAT_MODEL.md). In short:

- **Automatic, without asking:** reading your email, writing to your hub, push notifications.
- **Proposed first:** anything outside the hub. Commitments' Gmail drafts wait for your approval, but that rule is an instruction to the model, not a technical block.
- **Removed from every routine (its deny list):** sending, replying, forwarding, trashing, labelling and marking spam in Gmail, plus deleting or moving Notion pages. Commitments keeps create-draft for nudges you approve; Inbox tidy can only search and read. A routine's *allowed* tool list doesn't limit anything: in a 19 Nov test, a routine allowed only three Gmail reading tools still created a Gmail label. The deny list is what stopped it. Setup shows you each routine's deny list and connectors after creating it.
- **Only the connectors each agent needs:** Notion and Gmail for Commitments and Inbox tidy, Notion only for Weather. Setup names them; a routine created without a list gets every connector you have.
- **GitHub:** Commitments and Inbox tidy have no repo attached and download instructions pinned to one commit, so changes to your fork don't reach them until you update. Weather has your fork attached, which gives it GitHub access as you; protecting `main` stops direct pushes but not a pull request it opens and merges itself. Its instructions forbid that; nothing else does.
- **Notion:** the connector reaches your whole workspace. Agents are told to stay inside the hub; nothing enforces it. Connect a workspace with nothing sensitive in it if that matters to you.
- Pause Inbox tidy with a Facts row "Pause inbox tidy" updated by you. Switch off any agent by asking Claude Code to disable its routine; nothing is deleted, and no agent depends on another.
- Your personal values live only in your private Notion Config, never in the repo.

### What the gate does not stop

The approval gate covers actions outside the hub. It does not stop:

- **An agent reading your email.** Reading is allowed without asking; that's how the agents work.
- **Wrong or misleading rows in your hub.** Agents write to the hub on their own. A malicious email could steer what they write.
- **An agent reaching other Notion pages.** The connector can reach your whole workspace; staying inside the hub is an instruction, not a block.
- **Commitments creating a Gmail draft you didn't approve.** It's never sent, but *when* a draft is created is an instruction.
- **Weather merging a pull request in your fork.** Its routine has GitHub access as you, and GitHub's review rules don't stop the account they act as.
- **Usage.** Runs count against your Claude plan's limits like your own chats; nothing caps an agent's run time.

Details and tests: [THREAT_MODEL.md](THREAT_MODEL.md).

## Measuring it

Each run logs whether it was on time. Each win goes in the Value ledger and counts only when you mark it "Used it". The ledger also gives each win an **estimated** number of minutes from a fixed rate card (a deadline caught is 15, a prep page 20); that's a rough score, not measured time. The confirmed wins are the number to trust.

Tests: `python3 -m unittest discover tests` covers the Weather script, the check and its evidence reader (with invented hub data, including Notion's escaped text), the rule that the check list can't change silently, the tidy guard (written for a future executor; no agent uses it yet), and a consistency check that agents, schema, Config and setup agree. Tests with invented data are not the real path: the full build's check passed its tests and still failed live, twice, in its first week. Until the kit has been run end to end from a fresh setup, the status line at the top says so.

## Before you trust it

- [THREAT_MODEL.md](THREAT_MODEL.md): what's enforced by code, what's only an instruction, where your data goes, and what a malicious email could and couldn't do.
- [FRIEND_TEST.md](FRIEND_TEST.md): the pass/fail criteria for a first outside test, which hasn't run.

## Licence

[MIT](LICENSE).

## What we won't build

Ideas that don't strengthen governance, measurement or operability go on the [someday list](SOMEDAY.md), not into the kit.
