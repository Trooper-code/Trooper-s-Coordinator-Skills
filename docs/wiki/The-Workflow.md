# The Workflow

## Roles
| Who | Job |
|-----|-----|
| **Coordinator** (e.g. Antigravity main chat) | Splits work into milestones, writes the worker's prompts, dispatches workers, reviews branches, merges and tags. |
| **Worker** (subagent or external coding agent) | Research, tracing, investigations, big fixes, bulk code. Works on a branch. **Never merges.** |
| **You** | Set the goal, review and test on your real machine. |
| **The repo** | The memory. Findings, status and the next step live in committed docs. |

## Starting a new project
Open a fresh chat in your project workspace and kick it off:

```
Use agent-coordinator. Start a new project: <name>. Repo: <url or folder>. Goal: <...>. Coding agent: Antigravity.
```

The coordinator asks for repo access (if not already in the workspace, and 1–3 questions only if the goal is unclear), writes `AGENTS.md` with a section for your
coding agent, scaffolds `docs/MILESTONES.md`, `docs/HANDOFF.md`, `docs/research/`, `docs/prompts/` and
`docs/reports/TEMPLATE.md`, adds `scripts/check-handoff.py`, plans the milestones, writes the first agent prompt, commits,
and either dispatches the worker subagent directly (in Antigravity) or hands you the line to paste into an external agent. If the repo already has a `HANDOFF.md`, it continues from that
instead of starting over.

## Adding it to an existing project
For a project that already has code or docs but no `HANDOFF.md`:

```
Use agent-coordinator. Adopt my existing project. Repo: <url or folder>. Coding agent: Antigravity.
```

What happens:

| Step | What the coordinator does | Why |
|------|---------------------------|-----|
| Scan | Reads README, `docs/`, TODO/ROADMAP/CHANGELOG-style notes, existing agent rules files, build and test setup (including tool versions), `git log`, branches, tags. About 15–20 tool calls, no code tracing. | Learn what the project already knows without spending the coordinator's tokens on investigation. |
| Inventory | Maps your existing files onto the workflow's: roadmap → `MILESTONES.md`, notes → research docs. | Reuse, don't duplicate. Your files are linked, never moved or overwritten. |
| Create | Adds only what's missing: `AGENTS.md` (or the missing sections of your existing rules file), `docs/MILESTONES.md`, `docs/HANDOFF.md`, `docs/research/`, `docs/prompts/`, `docs/reports/TEMPLATE.md`, `scripts/check-handoff.py`. | The workflow needs these; everything else stays as you had it. |
| Label | Marks facts from old docs **unverified** until tested; notes docs that contradict the code as gaps. | Old docs drift. Treating them as confirmed is how bad facts spread (see [[Memory Model]]). |
| Plan | Builds milestones from half-done branches, failing tests, TODOs and research gaps. Asks 1–3 questions only for real judgment calls. | The plan comes from the project's actual state, not a blank slate. |
| First prompt | M1, or an **M0 survey** if big parts of the code are undocumented: the agent maps them into `docs/research/` with citations. | Code tracing is the agent's job. The survey fills long-term memory before real work starts. |
| Commit | One docs-only commit, existing line endings kept. | Easy to review, and easy to revert. |

You don't need to choose between "start" and "adopt": the coordinator picks the mode from the repo. An empty repo gets the
kickoff, a repo with code but no `HANDOFF.md` gets adopted, and a repo with `HANDOFF.md` just continues.

## Checking in: status mode
`Use agent-coordinator. Status.` The coordinator reads only `MILESTONES.md` and `HANDOFF.md` and answers in about five
lines: where things stand, who's on what, the last test result, and what's next. Cheap enough to use any time.

## The loop
1. **Plan.** Tell the coordinator the goal. It breaks it into milestones in `docs/MILESTONES.md`.
2. **Prompt.** The coordinator writes `docs/prompts/<MILESTONE>-<slug>.md`, commits it, and dispatches a worker
   subagent (or gives you one line to paste into an external agent).
3. **Work.** The agent reads `AGENTS.md` and the prompt, works on its own branch, writes findings into the docs, and
   commits a report to `docs/reports/`. If it gets stuck, it stops and reports. See [[Agent Rules and Reports]].
4. **Review.** When the worker finishes (automatic notification in Antigravity, or you tell the coordinator), the coordinator reads the report from the branch, checks tool versions,
   re-runs the tests, spot-checks the claims and lists **bugs → gaps → nitpicks**.
5. **Test.** The coordinator gives you exact test steps: what to do and what you should see.
6. **Merge, retry or abandon.** It works → the coordinator merges and tags it (e.g. `m2-p1`). It doesn't → the coordinator writes the
   follow-up prompt, and you go back to step 3. Failed twice → the coordinator abandons the branch and restarts from the last
   good tag (see [[Reviewing Agent Work]]).
7. **Handoff.** When the chat gets long, or at the end of a review round, say "update the handoff" and start a
   new chat. See [[Session Handoffs]].

## What the coordinator should *not* do
Open new investigations or do big bug fixes itself. If checking something needs more than ~10 tool calls of new
tracing, it goes into the next prompt instead. That rule is what keeps the reasoning model cheap.

## When to use a swarm / multi-agent mode
**Explicit opt-in only.** In Antigravity, the default is **one worker subagent** per milestone/task. The coordinator
never spawns `/swarm` or multiple parallel subagents on its own — even if a milestone looks splittable. Tell it
explicitly when you want a swarm or parallel workers (e.g. invoke `/swarm` or say *"use a swarm"* / *"run parallel
workers"*). It then splits disjoint file ownership, keeps shared index/log files coordinator-owned, merges in order,
and re-runs the full test suite on the combined result. Never use parallel workers for one linear trace or a small fix;
they burn quota fast.
