# Changelog

## v1.9.1
Team Mode fixes from real multi-person use: prevent lost post-merge handoffs, tag every milestone, and surface both automatically.

### Fixed
- **Merged-branch and missing-tag warnings (`templates/scripts/detect-mode.py`).** In Team Mode git repos, `detect-mode.py` now warns when the current branch is already merged into `origin/main` (including when extra local commits sit on top of a merged remote branch) and when `done` rows in `docs/MILESTONES.md` have an empty `Tag` cell or a tag missing from `git tag`. Adds `merged_branch` and `untagged_done` JSON fields in Team Mode only; solo output is unchanged.
- **Join Mode respects protected `main` (`skills/agent-coordinator/reference/team-mode.md`).** Onboarding now creates `docs/handoffs/<handle>.md` (and any roster row) on a `<handle>/join` branch and opens a PR instead of committing directly to `main`.
- **Prevent lost post-merge handoffs (`skills/agent-coordinator/reference/team-mode.md`, `skills/project-handoff/SKILL.md`).** Clarifies never to commit to a merged branch and to check `git branch -r --merged origin/main` before committing a Team Mode handoff, using the next milestone's branch or `<handle>/handoff` instead.

### Changed
- **Team Mode day-to-day workflow (`skills/agent-coordinator/reference/team-mode.md`).** Documents claiming on the branch (prompt + `MILESTONES.md` claim + handoff as the first commit; review-ready marker as the last), merging `origin/main` in instead of rebasing pushed branches, fenced copy-pasteable PR text, tagging every milestone after its PR merges, resolving `MILESTONES.md` conflicts by keeping both sides, reviewing a teammate's PR without pushing to it, the optional `Parallel work guide`, and noting the enabling commit is the last direct commit to `main`.
- **Templates (`templates/TEAM.md`, `templates/MILESTONES.md`, `templates/AGENTS.md`).** Adds the three new one-line shared rules to `TEAM.md`, a commented Team Mode table variant (with `Depends on`, `Owner`, `Owned files / area`, `Branch`) to `MILESTONES.md`, and the short PR handoff rule to the coordinator bullet in `AGENTS.md`.
- **README (`README.md`).** Adds a short note in the Team Mode section covering milestone tagging and never committing to a merged branch.
- **Tests (`tests/test_scripts.py`).** Adds temp bare-repo git tests for merged-branch warnings, post-merge local commits, fresh/unmerged branches, untagged/missing-tag `done` milestones (including commented tables), non-git Team Mode folders, and unchanged solo-mode output.

### Upgrading
- Run `python scripts/install.py --from-github` (or `git pull` then `python scripts/install.py` from a clone), then run `Use agent-coordinator. Upgrade coordinator files.` in existing Team Mode repos to update `detect-mode.py`. Solo projects need no changes.

## v1.9.0
Multi-person Team Mode and Join Mode so two or more people can each run their own coordinator on the same repo without colliding on `HANDOFF.md` or `main`.

### New
- **Team / Multi-person mode (`skills/agent-coordinator/reference/team-mode.md`, `templates/TEAM.md`).** Splits shared project state (`docs/TEAM.md`: roster, area ownership, pinned `Tool versions`, shared-contract files) from per-person handoffs (`docs/handoffs/<handle>.md`), adds namespaced branches (`<handle>/<milestone>-<slug>`) with PR-only merges to `main`, `git fetch` before planning, and game-dev/binary-scene guardrails.
- **Join mode.** Teammates say `Join this project as <handle>` to verify their local tool versions against `docs/TEAM.md`, install the pre-commit hook, create `docs/handoffs/<handle>.md`, and see unclaimed milestones.
- **`templates/gitattributes`.** Sets `merge=union` on append-only logs (`docs/research/INDEX.md`, `CHANGELOG.md`) to prevent routine merge conflicts, plus optional commented Git LFS rules for original game assets.

### Changed
- **`templates/scripts/check-handoff.py`**: running with no arguments now auto-checks `docs/handoffs/*.md` (as well as `docs/HANDOFF.md` if present), and treats `## Tool versions` as optional in personal team handoffs when `docs/TEAM.md` exists.
- **`templates/scripts/check-research.py`**: reads `## Tool versions` from `docs/TEAM.md` as well as `docs/HANDOFF.md`.
- **`templates/scripts/detect-mode.py`**: detects Team Mode (`docs/TEAM.md` / `docs/handoffs/`), reports `team_mode` and `handoffs`, and points new teammates to Join mode.
- **`templates/DECISIONS.md`**, **`templates/AGENTS.md`**, **`templates/github/workflows/checks.yml`**, and **`skills/project-handoff/SKILL.md`**: updated to support Team Mode (`Status: proposed | agreed` on decisions, worker protection for `docs/TEAM.md` and `docs/handoffs/*.md`, CI handoff checks for `docs/handoffs/*.md`).

### Upgrading
- Run `python scripts/install.py --from-github` (or `git pull` then `python scripts/install.py` from a clone), then run `Use agent-coordinator. Upgrade coordinator files.` in existing projects if you want the updated check scripts. Solo projects continue working with zero changes.

## v1.8.2
XERJ staleness note fixes: no false alarms on docs-only commits.

### Fixed
- **XERJ staleness note no longer fires on docs-only commits.** `check-handoff.py` now compares files outside `docs/`
  between the indexed commit and `HEAD`, so recording the index in `HANDOFF.md` (or any later handoff commit) doesn't
  trigger a false "refresh" note.
- A `<slug> @ <sha>` commit that isn't in the repo's history now gets a "not in this repo's history" note instead of a
  refresh command, and bare hex-looking values that aren't commits (e.g. a date like `20261130`) are ignored.
- The suggested refresh command now includes `--url http://127.0.0.1:9200`, matching the docs.
- `tests/test_check_handoff.py`: XERJ cases now run against a real A→B→C commit history, covering docs-only commits,
  unknown commits, and date-like values.

### Upgrading
- Run `python scripts/install.py` (or `--from-github`), then `Use agent-coordinator. Upgrade coordinator files.` in
  existing projects to update `check-handoff.py`.

## v1.8.1
XERJ staleness guard, incremental refresh guidance, and lead-not-evidence rules.

### Changed
- **XERJ hits are leads, not evidence.** Added an explicit rule in `templates/AGENTS.md` and
  `skills/agent-coordinator/reference/xerj-index.md` requiring workers and reviewers to verify against the real file
  on the branch before citing paths, symbols, or line numbers from XERJ (or any external search index).
- **Faster XERJ refreshes & optional live watch.** Updated `skills/agent-coordinator/reference/xerj-index.md`,
  `README.md`, and `docs/wiki/Long-Haul-Tools.md` to use incremental `xerj autoindex` refreshes (keeping
  `xerj autoindex remove` for full resets only) and documented optional `--no-graph --watch` for fast-moving repos.

### Fixed
- **Stale XERJ index detection.** `templates/scripts/check-handoff.py` now checks any `XERJ` row in `## Setup` or
  `## Tool versions` (e.g. `| XERJ index | <slug> @ <short-sha> |`) against local `HEAD` and prints a non-failing
  refresh note when the index lags behind — without breaking CI or offline clones.

### Upgrading
- Run `python scripts/install.py` from a clone (or `python scripts/install.py --from-github`), then run
  `Use agent-coordinator. Upgrade coordinator files.` in existing projects to update `check-handoff.py` and
  `AGENTS.md`.

## v1.8.0
Upgrade mode for existing projects, explicit opt-in for swarms/parallel workers, a one-command installer script, and checker polish.

### New
- **Upgrade / sync project mode.** Run `Use agent-coordinator. Upgrade coordinator files.` inside any already-adopted
  repo to sync the seven check scripts and `hooks/pre-commit` in place (`scripts/` or `docs/scripts/`), audit
  `AGENTS.md` and `docs/HANDOFF.md` for newly added template sections without overwriting project content, and re-run
  the updated checks. See `skills/agent-coordinator/reference/upgrade.md`.
- **One-command installer (`scripts/install.py`).** Install or update both skills (with `templates/` bundled) from a
  local clone (`python scripts/install.py`) or straight from GitHub Releases (`python scripts/install.py --from-github`).
  Supports `--project <repo>`, `--dest <dir>`, `--skill <name>`, `--version`, and `--dry-run`.
- **Parallel workers & swarm guide (`skills/agent-coordinator/reference/parallel-workers.md`).** Loaded only when you
  explicitly opt in to a swarm or parallel subagents; spells out disjoint file ownership, coordinator-owned shared
  files (`INDEX.md`, `CHANGELOG.md`, `HANDOFF.md`, `MILESTONES.md`), dependency-order merging, and re-running the full
  test suite on the combined result.

### Changed
- **Single worker subagent is now the strict default.** In Google Antigravity, the coordinator spawns one worker
  subagent by default and never auto-starts `/swarm` or multiple parallel subagents unless you explicitly ask for a
  swarm or parallel workers.
- `tests/SCENARIOS.md`: added manual release scenarios `S14`–`S17` covering XERJ index mode, reviewer sternness,
  upgrade mode, and the explicit-only swarm gate.
- `README.md` and `docs/wiki/`: documented upgrade mode, the installer script, and the explicit-only swarm default.

### Fixed
- **`check-prompt.py`** now accepts ``from `main` `` / ``from `master` `` on brand-new projects (M1 before any tag
  exists) while still requiring a feature branch name in backticks and rejecting arbitrary unmerged base branches.
- **`check-handoff.py`** now validates the `Reviewer sternness` row under `## Setup` if present, catching preset typos.
- **`tests/test_scripts.py`** now forces UTF-8 subprocess I/O so non-ASCII filename tests pass cleanly on Windows
  PowerShell.

### Upgrading
- Run `python scripts/install.py` from a clone (or `python scripts/install.py --from-github`), or download the release
  zips and replace your installed skill folders (e.g. `~/.gemini/config/skills/`).
- Then run `Use agent-coordinator. Upgrade coordinator files.` in any existing project to sync its scripts.

## v1.7.5
Configurable reviewer sternness presets for coordinator reviews and follow-up prompt headers.

### New
- **Reviewer sternness presets.** Set `Reviewer sternness` in `docs/HANDOFF.md` under **Setup** (`gentle`, `direct`
  default, `strict` for "Corrective Urgency", or `drill-sergeant`), or override it anytime in chat with
  `Set reviewer sternness to strict.`. Tone applies only to the review verdict and optional top
  `> **Review note (<level>):**` header in follow-up prompts (with an anti-apology guardrail on `strict` /
  `drill-sergeant`), while bugs, gaps, tasks, and acceptance checks remain strictly factual. See
  `skills/agent-coordinator/reference/reviewer-sternness.md`.

### Changed
- `templates/HANDOFF.md`: added `Reviewer sternness` under `## Setup`.
- `README.md` and `docs/wiki/`: documented reviewer sternness presets and guardrails in `Reviewing-Agent-Work.md` and
  `Tips-and-FAQ.md`.

### Upgrading
- Download `agent-coordinator.zip` from this release and replace your installed skill folder (e.g.
  `~/.gemini/config/skills/agent-coordinator/`).

## v1.6.0
Native Google Antigravity orchestration, XERJ index mode, and coordinator-agnostic docs across the README and wiki.

### New
- **Native Google Antigravity orchestration.** `agent-coordinator` now dispatches worker subagents directly
  (`invoke_subagent` in isolated `share` / `branch` workspaces, or `/swarm` for independent parallel tasks) with zero
  copy-paste, while keeping full support for external coding agents (Codex, Cursor, another chat).
- **XERJ index mode.** `Use agent-coordinator. Index <repo> with XERJ.` (or `Adopt <repo> for XERJ lookup.`) indexes
  any local or cloned repo into a local XERJ node under an isolated `--prefix`, records an orientation memory with the
  indexed git commit, and verifies live `file:line` lookup for any MCP-connected agent. See
  `skills/agent-coordinator/reference/xerj-index.md`.

### Changed
- `README.md` and `docs/wiki/`: removed legacy Claude-specific references, updated the workflow and install guides for
  Google Antigravity and coordinator-agnostic use, and documented XERJ index mode.
- `templates/AGENTS.md` and `templates/agents/antigravity.md`: added the coordinator/worker role gate and updated
  Antigravity subagent/swarm rules.

### Upgrading
- Download `agent-coordinator.zip` and `project-handoff.zip` from this release and replace your installed skill
  folders (e.g. `~/.gemini/config/skills/` or `<project>/.agents/skills/`).

## v1.5.0
Fixes from two outside reviews (Qwen and Gemini), each checked against the code before changing anything.

### Fixed
- **Pre-commit hook on Windows.** The hook picked `python3` just because the name existed, and on Windows that's
  often the Microsoft Store shortcut, which fails. It now uses the first of `python3`, `python`, `py` that actually
  runs, and says how to fix it if none do.
- **`check-safe-to-publish.py`** missed files with non-ASCII names (`Pokémon.gb` passed). It now reads git's file
  list safely, and with `--staged` it checks the staged copy of each file (what will be committed), not the one on
  disk. It also blocks `.rom` files and common secrets: `.env`, `.pem`, `.key`, `.p12`, `.pfx`, `id_rsa`,
  `id_ed25519`, `credentials.json`.
- **`check-report.py`** rejected a valid stopped report that kept the template's heading
  (`## Stopped because (only if status is "stopped")`), and read the unfilled `done | stopped | partial` line as
  "done". Empty sections and an empty Tests code block now fail.
- **`check-prompt.py`** let known facts written as bullets skip the confirmed/unverified check. Bullets are now
  flagged (use the table, or write "None."), empty required sections fail, and the Branch must name the tag in
  backticks.
- **`check-research.py`** now works from any folder in the repo, prints paths with `/` on Windows, ignores
  commented-out examples in `INDEX.md` and `#` lines inside code blocks, and flags stamps that name a tool missing
  from the Tool versions table. Research docs missing from the index, or a missing index, now fail (CI still uses
  `--warn-only`).
- **`check-handoff.py`** follows Markdown links from HANDOFF.md's own folder, the way GitHub does, so
  a link to `docs/research/a.md` written inside `docs/HANDOFF.md` (which GitHub opens as
  `docs/docs/research/a.md`) is caught as broken. A Lesson that mentions
  `docs/reports/` no longer passes for the agent-summary line, and `(x2).` with trailing punctuation is recognised.
- **`detect-mode.py`** finds Antigravity's `.agents/rules/` folder, and exits 1 (with a JSON error under `--json`)
  when the folder doesn't exist.
- Tests now fail if a template gains a `<placeholder>` that its check script doesn't catch.

### Changed
- The agent now **pushes its branch** when it writes its report (AGENTS.md, PROMPT.md), since the coordinator reads
  the report from `origin`.
- The agent no longer edits `docs/HANDOFF.md` or `docs/MILESTONES.md` (the coordinator owns them), and the skill
  says how to resolve doc conflicts at merge.
- The skill says plainly that the check scripts check shape, not truth, so the review steps after them still matter.
- README: Claude Code install now uses the release zips, which include `templates/`.
- README: one line under the neural-network table saying this is a borrowed design, not a neural network
  (nothing is trained), with a link to where the comparison stops.

### Upgrading
- Re-upload `agent-coordinator.zip` (or replace its folder in `~/.claude/skills/`, including `templates/`).
- In each project, copy the new `templates/scripts/*.py` and `templates/hooks/pre-commit` over the old ones, then
  reinstall the hook: `cp scripts/hooks/pre-commit .git/hooks/pre-commit`.
- Copy the two new lines from `templates/AGENTS.md` (push your branch; don't edit HANDOFF.md/MILESTONES.md) into
  your project's `AGENTS.md`.
- `check-research.py` without `--warn-only` now fails on research docs missing from `INDEX.md`. Add them, or keep
  `--warn-only`.

## v1.4.1
- **Scripts in `docs/scripts/`.** The check scripts can now live in `docs/scripts/` as well as `scripts/`. The
  coordinator looks in both when it scans a project, `detect-mode.py` reports which one a repo uses, and the
  pre-commit hook and both workflow templates find the scripts in either folder.
- README: new "Where everything goes" section: where the skills go for each Claude app, and a full map of a
  project's files. Wiki FAQ: both questions.

### Upgrading
- Re-upload `agent-coordinator.zip` and `project-handoff.zip` (or replace both folders in `~/.claude/skills/`).
- Projects that already have the hook or workflows: copy the new `templates/hooks/pre-commit` and
  `templates/github/workflows/*.yml` over the old ones only if you want to move your scripts to `docs/scripts/`.

## v1.4.0

### New
- **Release mode.** `Use agent-coordinator. Release v1.2.0.` collects what changed since the last tag, writes the
  `CHANGELOG.md` entry for your users (with an Upgrading section when needed), and tags it. A new release workflow
  template creates the GitHub Release with that section as its notes. This repo's own releases now work the same way.
- **Research import.** `Use agent-coordinator. Import research:` + a deep-research report. Claims are filed as
  unverified with their sources; contradictions of confirmed facts are flagged, not filed; the claims the next
  milestone needs go into a verify prompt for the coding agent.
- **Copyright guard.** `check-safe-to-publish.py`, a pre-commit hook and a CI workflow block ROMs, disc images,
  console executables, saves, emulator states and binaries over 5 MB, with plain-English fixes. Exceptions go in
  `.publish-allowlist`.
- **Version-aware facts.** Confirmed findings are stamped with the tool versions they were proven on
  (`[confirmed @ m3-p1 | xenia-canary=1.2.3]`). `check-research.py` lists facts proven on older versions when the
  Tool versions table changes, and Claude adds re-checking them to the next prompt.
- **Decisions log** (`docs/DECISIONS.md`): decided, rejected, why, revisit-if. Settled questions stay settled.
- **Research index** (`docs/research/INDEX.md`): one line per topic, checked for dead links.
- **Lessons become rules.** A lesson hit twice gets `(x2)`; the handoff checker flags it for promotion into
  `AGENTS.md`, a check script or the prompt template.
- **Report and prompt linters.** `check-report.py` (first step of every review) and `check-prompt.py` (before every
  prompt goes out).
- **Agent profiles** in `templates/agents/` for Antigravity, Codex, Claude Code and Cursor, plus a generic one. Each
  fact is labeled confirmed or unverified. Antigravity's rules loading is confirmed against its docs.
- **Skill tests.** `tests/test_scripts.py` (25 tests across every script), `detect-mode.py` implementing the skill's
  mode table, a validator check that every file a skill mentions exists, and `tests/SCENARIOS.md`, a 12-row
  checklist for testing skill behavior in a live chat.

### Changed
- `agent-coordinator`: new Release and Research import modes; kickoff scaffolds the decisions log, research index,
  check scripts, hook and workflows; adopt runs the copyright guard and indexes existing research; reviews start
  with `check-report.py` and `check-research.py`. Mode details moved into `reference/` files to keep the skill short.
- `project-handoff`: stamps, index lines and decisions as part of saving findings; runs `check-research.py` when
  versions change; promotes repeated lessons.
- Release zips now bundle the `templates/` folder inside each skill, so Claude can copy templates into a project
  without fetching anything.
- `AGENTS.md`, `PROMPT.md`, `REPORT.md` and `HANDOFF.md` templates: index-first lookups, stamping, decisions,
  `check-report.py` before reporting.
- README: "Why I built this" section on the neural-network inspiration; "Built for the long haul" section; full
  command table. Wiki: new **Inspiration** and **Long-Haul Tools** pages; Memory Model gains a staleness section.

### Upgrading
- Re-upload both skill zips (or replace both folders in `~/.claude/skills/`).
- Existing projects: `Use agent-coordinator. Adopt my existing project.` adds the new files without touching yours.
  Install the hook with `cp scripts/hooks/pre-commit .git/hooks/pre-commit`.

## v1.3.0
- **`AGENTS.md`: the agent's standing rules.** New template. Holds the always/never rules, the tool-versions rule,
  stop conditions and the report format, so prompts only carry task-specific constraints. Kickoff and adopt create
  it (adopt adds missing sections to an existing rules file instead of replacing it).
- **Agent-specific constraints.** Whenever you name your coding agent, Claude writes an
  `## Agent-specific constraints: <agent>` section for that app: how it loads rules (with a pointer file if it reads
  a different one), its tools and when to use each, permission limits for high-privilege tools, and known quirks.
  It asks which tools you have instead of guessing. Switching agents updates the section.
- **Agent reports in the repo.** The agent writes `docs/reports/<MILESTONE>-<slug>.md` (new `REPORT.md` template)
  and commits it on its branch. Claude reads it from the branch, so summaries no longer need pasting between apps.
  Pasting still works as a fallback.
- **Stop conditions.** The agent stops and reports after 3 failed attempts, missing access, a contradicted confirmed
  fact, or a task much bigger than expected. Prompts can add their own.
- **Tool versions.** New table in `HANDOFF.md`. The agent reports the versions it used, and Claude checks them first
  on review.
- **Handoff checker.** New `templates/scripts/check-handoff.py`: checks size budget, required sections, the
  agent-summary line, and that every path `HANDOFF.md` points to exists. `project-handoff` runs it before every
  commit. Tested in CI (`scripts/test_check_handoff.py`).
- **Status mode.** `Use agent-coordinator. Status.` reads only `MILESTONES.md` and `HANDOFF.md` and answers in about
  five lines.
- **Abandon rule.** After two failed review rounds, or when a fix heads the wrong way, Claude keeps the branch for
  reference, records why, and restarts from the last good tag.
- README: new "What keeps the agent on track" section; both loops and Quick start updated. Wiki: new
  "Agent Rules and Reports" page; Workflow, Prompts, Reviewing, Handoffs, Memory Model and FAQ updated.

## v1.2.0
- **agent-coordinator: adopt an existing project.** New mode for projects that already have code or docs but no
  `HANDOFF.md`. Claude scans the README, docs, notes, build/test setup and git history (reading, not tracing code),
  maps what exists onto the workflow's files, creates only the missing ones (`MILESTONES.md`, `HANDOFF.md`,
  `docs/research/`, `docs/prompts/`), labels what it learned as unverified until tested, plans milestones from the
  project's real state, and writes the first agent prompt (an M0 survey if the code is undocumented).
- **Automatic mode pick.** Claude chooses kickoff, adopt or continue from what's in the repo, so either command works.
- README: "Add it to an existing project" in Quick start. Wiki: "Adding it to an existing project" on The Workflow.

## v1.1.0
- **agent-coordinator: new-project kickoff.** `/agent-coordinator Start a new project: ...` (Claude Code) or
  `Use agent-coordinator. Start a new project: ...` (Claude apps). Claude gets repo access, asks 1–3 scope questions
  only if needed, scaffolds the docs, plans milestones, writes the first prompt and commits.
- README: kickoff and continue commands in Quick start; the handoff explained with its own diagram.

## v1.0.0
- First release: `agent-coordinator` and `project-handoff` skills, templates, validator, CI with release zips,
  README and wiki (including the Memory Model page).
