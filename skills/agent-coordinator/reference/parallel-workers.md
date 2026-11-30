# Parallel workers and swarm mode

**Explicit opt-in only.** The default in Antigravity (and every other orchestrator) is **one single worker subagent**
per milestone or task. **Never** start a `/swarm` or spawn multiple parallel `invoke_subagent` calls on your own — even
when a milestone looks splittable. Only follow this guide when the user **explicitly asks** to tackle a task with a
swarm or parallel workers (e.g. invokes `/swarm`, or says *"use a swarm"*, *"run parallel workers"*, or *"split this
across subagents"*). If a task looks like it would benefit from parallel workers and the user didn't ask for it, stick
to one worker or ask first.

## 1. Split by disjoint file ownership before dispatching
Parallel workers collide fast if two branches touch the same file. Before launching anyone:
1. Give each worker its own prompt (`docs/prompts/<MILESTONE>-<part>.md`), its own branch (`<milestone>-<part>`), and
   its own report path (`docs/reports/<MILESTONE>-<part>.md`), each passing `check-prompt.py`.
2. In each prompt's **Task-specific constraints**, spell out:
   - **Owned files** (exact files/folders this worker may edit);
   - **Read-only / off-limits** (files owned by other workers, plus coordinator-owned files).
3. **Shared-file rule:** during a parallel run, the **coordinator** owns shared index/log files (`docs/research/INDEX.md`,
   `CHANGELOG.md`, `docs/HANDOFF.md`, `docs/MILESTONES.md`). Workers write their findings into dedicated research files
   (or list new index/changelog lines in their report) and let the coordinator update the shared index once at merge
   time.

## 2. Dispatch
- **If the user invoked `/swarm`:** follow the active swarm rules; post each worker's brief pointing to its prompt file,
  branch name, owned file scope, and done-criteria, with `workspace: "share"` (or `"branch"`) for authors and
  `inherit` for read-only reviewers/verifiers.
- **If the user explicitly asked for parallel subagents (no `/swarm`):** launch one `invoke_subagent` per part with
  `TypeName: "self"`, `Workspace: "share"` or `"branch"`, `Model: "flash"` by default (unless another model was
  requested), and the role-lock instruction (*"You are a worker, not the coordinator. Do not load `agent-coordinator`
  or `project-handoff`."*). Stop calling tools and wait for their notifications (no polling).

## 3. Review, merge in order, and verify the combined result
1. **Read every worker's report from its branch.** Local Antigravity `share` / `branch` workers may commit to a local
   branch without pushing to `origin` — check `git show <branch>:docs/reports/<file>` locally (or `git fetch origin
   <branch>` if pushed).
2. **Review each branch** with the normal checklist (`check-report.py`, tool versions, tests, spot-checks). Fix or
   re-run any failing part before merging the set.
3. **Merge in dependency order** (shared interfaces / core logic first, consumers / UI / docs after) into an
   integration branch or `main` once approved.
4. **Update shared files once:** add any new research entries to `docs/research/INDEX.md`, add the `CHANGELOG.md` line,
   and run `check-research.py` and `check-handoff.py`.
5. **Re-run the full test suite on the combined merge.** Passing on separate branches does not prove the parts work
   together.
6. **Clean up:** give the user exact test steps for the combined build; once confirmed and tagged, delete the merged
   local worker branches (`git branch -d <branch>`) and any finished swarm workers.
