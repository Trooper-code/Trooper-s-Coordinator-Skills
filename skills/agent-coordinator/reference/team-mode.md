# Team / Multi-person mode

Use this mode when **2 or more humans** each run their own coordinator (e.g. Antigravity, Codex, Cursor) on the same
repository. Solo projects do not need this file — keep using a single `docs/HANDOFF.md`.

In Team Mode, the core rule is **zero shared mutable session state**: each person's coordinator owns only their own
handoff file, their own namespaced branches, and their own PRs.

## 1. File layout
Instead of one `docs/HANDOFF.md` that everyone overwrites:
- **`docs/TEAM.md`** (shared, rarely edited): team roster, file/area ownership, pinned **Tool versions** (the contract
  every machine must match), shared-contract files, high-level working state, and project-wide rules/lessons.
  Start from `templates/TEAM.md`.
- **`docs/handoffs/<handle>.md`** (one per person, e.g. `docs/handoffs/josh.md`, `docs/handoffs/mike.md`): personal
  session state — local paths, coding agent, reviewer sternness, active branch/prompt, "First thing to do", and
  personal lessons. Start from `templates/HANDOFF.md` (you can omit `## Tool versions` if `docs/TEAM.md` holds it;
  `check-handoff.py` accepts that automatically).
  - **Strict ownership:** a coordinator **only** edits its own user's `docs/handoffs/<handle>.md`. Never edit another
    teammate's handoff file.
- **`.gitattributes`** (from `templates/gitattributes`): sets `merge=union` on append-only logs
  (`docs/research/INDEX.md`, `CHANGELOG.md`) so Git auto-merges entries added on parallel branches.
- **`docs/MILESTONES.md`**: add `Owner`, `Owned files / area`, and `Branch` columns so teammates can claim work without
  overlapping:
  ```markdown
  | # | Milestone | Owner | Owned files / area | Status | Branch | Tag |
  |---|-----------|-------|--------------------|--------|--------|-----|
  | M2a | Player combat | josh | `src/combat/`, `scenes/player/` | in progress | `josh/m2a-combat` | |
  | M2b | Main menu & HUD | mike | `src/ui/`, `scenes/ui/` | in progress | `mike/m2b-hud` | |
  ```

## 2. Enabling Team Mode (Kickoff or converting a solo repo)
When the user asks to start a team project (or enable Team Mode on an existing repo):
1. Create `docs/TEAM.md` from `templates/TEAM.md` and fill in the roster, area ownership, and pinned **Tool versions**.
2. Create `docs/handoffs/<handle>.md` for the current user (if migrating from solo `docs/HANDOFF.md`, move shared tool
   versions/rules into `docs/TEAM.md` and move personal paths/in-progress state into `docs/handoffs/<handle>.md`, then
   remove `docs/HANDOFF.md` once migrated).
3. Copy `templates/gitattributes` to `.gitattributes` (or append its `merge=union` lines if `.gitattributes` already
   exists).
4. Add `Owner`, `Owned files / area`, and `Branch` columns to `docs/MILESTONES.md`.
5. Run `python scripts/check-handoff.py` (which checks every `docs/handoffs/*.md` automatically) and commit.
6. Remind the user to turn on **branch protection on `main`** in GitHub (require a Pull Request before merging, and
   require the `Checks` workflow to pass).

## 3. Join mode (onboarding a teammate)
Triggered by `"Join this project as <handle>"` (or when `detect-mode.py` reports Team Mode and the user has no file in
`docs/handoffs/` yet):
1. Run `git fetch origin` and check `git status` to make sure the clone is up to date with `origin/main`.
2. Read `docs/TEAM.md` and `docs/MILESTONES.md`.
3. **Check tool versions immediately.** Compare the teammate's locally installed tools/engine/SDK versions against the
   `## Tool versions` table in `docs/TEAM.md`. Flag any mismatch before writing code (an engine version mismatch can
   rewrite project files and break the other person's build).
4. **Install the pre-commit hook** (or give the exact one-line copy command):
   `cp <scripts-dir>/hooks/pre-commit .git/hooks/pre-commit` (and `chmod +x` on Linux/macOS).
5. **Create `docs/handoffs/<handle>.md`** from `templates/HANDOFF.md` with their local paths, coding agent, and
   preferred `Reviewer sternness`, and add their row to `docs/TEAM.md` if not already listed.
6. Run `python <scripts-dir>/check-handoff.py docs/handoffs/<handle>.md`.
7. **Reply briefly:** tool version check results, hook install status, their new handoff path, and the list of
   unclaimed milestones in `docs/MILESTONES.md` they can claim.

## 4. Day-to-day workflow (Preventing collisions)
1. **Fetch before planning.** Before writing a prompt or starting a session, ALWAYS run:
   ```sh
   git fetch origin
   git branch -r
   ```
   Check `origin/main` and active remote branches so you never assign files a teammate is actively editing.
2. **Namespace every branch:** `<handle>/<milestone>-<slug>` (e.g. `josh/m2a-combat`, `mike/m2b-hud`).
3. **Keep prompts on the feature branch.** In Team Mode, commit `docs/prompts/<MILESTONE>-<slug>.md` onto the feature
   branch (not directly to `main`), so teammates don't collide pushing prompts to `main`.
4. **PR-only merges to `main`.** In Team Mode, a coordinator **never** merges directly to `main` or pushes to `main`.
   After reviewing the worker's branch and confirming with its human tester:
   - Push the feature branch (`git push -u origin <handle>/<milestone>-<slug>`).
   - Open (or prepare) a Pull Request on GitHub into `main`.
   - Have the teammate (or repo owner) test/review and click Merge on GitHub.
   - Both teammates run `git pull origin main` before starting their next milestone.
5. **Two-person decisions.** In `docs/DECISIONS.md`, mark major architectural or design choices `**Status:** proposed`
   (with who proposed it) on a PR, and flip to `**Status:** agreed` once the team signs off. Neither coordinator should
   unilaterally lock in a breaking architecture change without the other human seeing it.

## 5. Game-dev and binary-asset guardrails
When building a game or asset-heavy project with multiple people:
- **One person per scene/level file.** Binary or serialized scene/prefab files (e.g. `.tscn`, `.unity`, `.prefab`,
  `.umap`, `.uasset`) rarely merge cleanly. Keep UI, characters, and levels in modular sub-scenes/prefabs so teammates
  edit separate files.
- **Shared-contract files** (e.g. `GameState`, event buses, input maps, project settings, main scene): list them in
  `docs/TEAM.md` under `## Shared-contract files`. Changes to them go in a small, dedicated PR first—never bundled into
  a big feature branch.
- **Original assets vs. copyrighted files.** `check-safe-to-publish.py` blocks large binaries by default to catch
  accidental ROMs/saves. If your team commits *your own* original art, audio, or 3D models, allowlist your original
  asset folder in `scripts/check-safe-to-publish.py` (or track large original assets with Git LFS in `.gitattributes`)
  while keeping copyrighted third-party files strictly out of the repo.
