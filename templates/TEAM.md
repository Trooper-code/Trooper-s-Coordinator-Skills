# <Project> team & shared state

<!-- Copy to docs/TEAM.md for multi-person projects (Team Mode).
     Shared facts live here; per-person session state lives in docs/handoffs/<handle>.md.
     Keep this file short and current. See skills/agent-coordinator/reference/team-mode.md. -->

## Team & area ownership
| Handle | Name | Owned areas / folders | Notes |
|--------|------|-----------------------|-------|
| `<handle1>` | <Name> | `src/<area>/` | Repo owner / merges releases |
| `<handle2>` | <Name> | `src/<area>/` | |

## Tool versions
<!-- Shared contract: every teammate's machine must match these exact versions.
     check-research.py reads this table automatically when docs/HANDOFF.md isn't used. -->
| Tool | Version |
|------|---------|
| <engine / compiler / SDK> | <exact version> |

## Shared-contract files
<!-- Files that touch everyone's work (e.g. GameState, main scene, input map, project settings).
     Coordinate first and change these in a small, dedicated PR — never bundled into a feature branch. -->
- `<path/to/shared/file>`

## How it works now
<Short summary of the current working state on `main` (what's confirmed, and which tag holds it).
Full details: `docs/research/INDEX.md`. Key decisions: `docs/DECISIONS.md`.>

## Shared rules
- Branch naming: `<handle>/<milestone>-<slug>`. Never push or merge directly to `main`; use Pull Requests.
- Run `git fetch origin` and check `git branch -r` before claiming a milestone or writing a prompt.
- Only edit your own handoff file (`docs/handoffs/<handle>.md`).
- Never commit to a branch whose PR is already merged; put post-merge handoffs on the next milestone's branch or a fresh `<handle>/handoff` branch from `main`.
- Behind `main`? Merge `origin/main` into the branch; don't rebase a pushed branch.
- Tag every milestone after its PR merges (`git tag -a <milestone-id> -m "<M>: <title>" <merge-commit>` and `git push origin <milestone-id>`), whoever owns it.

## Shared lessons
- <Project-wide traps every teammate's coordinator should know.>
