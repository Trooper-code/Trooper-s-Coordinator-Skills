# Upgrade / sync project mode

For "Use agent-coordinator. Upgrade coordinator files." (or "sync coordinator files", "update coordinator scripts").
Use this on a project that **already** has `docs/HANDOFF.md` when you want to pull in newer check scripts, hook fixes,
or new template sections from a newer version of this skill without overwriting project content.

1. **Locate the project's scripts folder.**
   - Run `python templates/scripts/detect-mode.py <repo>` (or check both `scripts/` and `docs/scripts/`).
   - Keep whichever folder the project already uses. Never move a project's scripts.

2. **Sync the check scripts and hook template.**
   - Compare the project's copies against this skill's `templates/scripts/` and `templates/hooks/pre-commit`:
     - `check-handoff.py`
     - `check-prompt.py`
     - `check-report.py`
     - `check-research.py`
     - `check-safe-to-publish.py`
     - `detect-mode.py`
     - `release-notes.py`
     - `<scripts-dir>/hooks/pre-commit`
   - Copy updated or missing files from `templates/` into the project's scripts folder.
   - Keep each script's line endings clean (and keep `pre-commit` on LF line endings so Git Bash runs it cleanly on
     Windows).
   - Note which files were **added**, **updated**, or **unchanged**. If the project customized a script (e.g.
     changed `MAX_LINES` in `check-handoff.py`), preserve those custom settings and mention them.

3. **Audit project docs against current templates (never overwrite project content).**
   - `AGENTS.md`: check that it has `## Role gate (Coordinator vs. Worker)`, `## Tool versions`, `## Stop and report`,
     `## Your report`, and `## Agent-specific constraints: <agent>`. Add only missing sections without altering existing
     rules.
   - `docs/HANDOFF.md`: check that `## Setup` includes the `Reviewer sternness` row (default `direct`) if missing, and
     that every required section in `templates/HANDOFF.md` exists. Keep its existing line endings.
   - `docs/reports/TEMPLATE.md`: update if it's behind `templates/REPORT.md` (and not custom-edited).
   - `.github/workflows/checks.yml` and `.github/workflows/release.yml`: report if missing or behind the templates;
     only update them if the user agrees (projects often customize CI).

4. **Verify after syncing.**
   - Run the updated scripts against the project:
     - `python <scripts-dir>/check-handoff.py`
     - `python <scripts-dir>/check-research.py` (if `docs/research/` or `RESEARCH.md` exists)
     - `python <scripts-dir>/check-safe-to-publish.py`
   - Fix any new issues surfaced by the upgraded checks, or list them clearly for the user if they need a judgment call.

5. **Commit** the upgrade in one clear commit (e.g. `Upgrade coordinator scripts and templates`).

6. **Reply briefly:**
   - scripts and templates added/updated;
   - any doc sections added or flagged;
   - if `<scripts-dir>/hooks/pre-commit` changed, remind the user to refresh their local git hook:
     ```sh
     cp <scripts-dir>/hooks/pre-commit .git/hooks/pre-commit
     ```
     (on Linux/macOS also `chmod +x .git/hooks/pre-commit`).
