#!/usr/bin/env python3
"""Works out which agent-coordinator mode a repo needs, and which workflow files it's missing.

Run it from anywhere:

    python detect-mode.py path/to/repo
    python detect-mode.py path/to/repo --json

Modes (the same table as the agent-coordinator skill):
  continue - the repo has docs/HANDOFF.md: read it and do its "First thing to do"
  adopt    - the repo has code or docs but no HANDOFF.md: scan it and add only what's missing
  kickoff  - the repo is empty, or holds only the files GitHub creates (README, LICENSE, .gitignore)

It also finds the check scripts' folder (scripts/ at the repo root, or docs/scripts/), and lists the workflow files
that exist and the ones that are missing, plus any existing agent rules files and
planning notes it found. That's the inventory step of "adopt", done without spending tool calls on it.

Exit code 0 when it ran (it reports; it doesn't judge), 1 if the folder doesn't exist. Only uses the Python standard library.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

# Files a brand-new GitHub repo usually starts with. A repo with only these is still "empty".
STARTER_FILES = {"readme.md", "readme", "readme.txt", "license", "license.md", "license.txt",
                 ".gitignore", ".gitattributes"}
WORKFLOW_FILES = [
    "AGENTS.md",
    "docs/HANDOFF.md",
    "docs/MILESTONES.md",
    "docs/DECISIONS.md",
    "docs/research/INDEX.md",
    "docs/prompts/",
    "docs/reports/TEMPLATE.md",
    "scripts/check-handoff.py",
    "scripts/check-research.py",
    "scripts/check-report.py",
    "scripts/check-prompt.py",
    "scripts/check-safe-to-publish.py",
    "scripts/release-notes.py",
    "scripts/hooks/pre-commit",
    ".github/workflows/checks.yml",
    ".github/workflows/release.yml",
    "CHANGELOG.md",
]
SCRIPT_DIRS = ["scripts", "docs/scripts"]
RULES_FILES = ["AGENTS.md", "CLAUDE.md", "GEMINI.md", ".cursorrules", ".cursor/rules",
               ".github/copilot-instructions.md", ".agents/rules", ".agent/rules", ".windsurfrules"]
# Antigravity reads .agents/rules/ (see templates/agents/antigravity.md); .agent/rules/ is an older spelling.
NOTES_FILES = ["RESEARCH.md", "NOTES.md", "TODO.md", "ROADMAP.md", "CHANGELOG.md", "CONTRIBUTING.md", "docs"]


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess | None:
    """Run git in repo, returning None if git is unavailable."""
    try:
        return subprocess.run(
            ["git", *args],
            cwd=repo,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except (FileNotFoundError, OSError):
        return None


def _git_out(repo: Path, *args: str) -> str | None:
    r = _git(repo, *args)
    if r is None or r.returncode != 0:
        return None
    return r.stdout.strip()


def _is_strict_ancestor(repo: Path, commit: str, target: str) -> bool:
    if commit == target:
        return False
    r = _git(repo, "merge-base", "--is-ancestor", commit, target)
    return r is not None and r.returncode == 0


def check_merged_branch(repo: Path) -> str | None:
    """Return current branch name if it is already merged into origin/main, else None."""
    if _git_out(repo, "rev-parse", "--is-inside-work-tree") != "true":
        return None
    branch = _git_out(repo, "branch", "--show-current")
    if not branch or branch in {"main", "master"}:
        return None
    main_sha = _git_out(repo, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/main")
    if not main_sha:
        return None
    head_sha = _git_out(repo, "rev-parse", "--verify", "--quiet", "HEAD")
    if head_sha and _is_strict_ancestor(repo, head_sha, main_sha):
        return branch
    remote_sha = _git_out(repo, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{branch}")
    if remote_sha and _is_strict_ancestor(repo, remote_sha, main_sha):
        return branch
    return None


def check_untagged_done(repo: Path) -> list[dict]:
    """List docs/MILESTONES.md rows marked done whose Tag cell is empty or missing from git tag."""
    if _git_out(repo, "rev-parse", "--is-inside-work-tree") != "true":
        return []
    tags_out = _git_out(repo, "tag", "--list")
    if tags_out is None:
        return []
    tags = {line.strip() for line in tags_out.splitlines() if line.strip()}
    milestones = repo / "docs" / "MILESTONES.md"
    if not milestones.is_file():
        return []
    raw = milestones.read_text(encoding="utf-8", errors="replace")
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.S)

    untagged: list[dict] = []
    cols: dict[str, int] | None = None
    in_fence = False
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            cols = None
            continue
        if in_fence or not stripped.startswith("|"):
            cols = None
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if not cells:
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        lower = [c.lower().strip("`*_ ") for c in cells]
        if cols is None:
            if "status" in lower and "tag" in lower:
                id_idx = lower.index("#") if "#" in lower else (lower.index("id") if "id" in lower else 0)
                cols = {
                    "id": id_idx,
                    "status": lower.index("status"),
                    "tag": lower.index("tag"),
                }
            continue
        if len(cells) <= max(cols["status"], cols["tag"]):
            continue
        status = cells[cols["status"]].strip("`*_ ").lower()
        if status != "done":
            continue
        mid = cells[cols["id"]].strip("`*_ ") if cols["id"] < len(cells) else ""
        tag = cells[cols["tag"]].strip("`*_ ")
        if tag.lower() in {"", "-", "—", "–", "none", "n/a"}:
            untagged.append({"id": mid, "tag": None, "reason": "empty"})
        elif tag not in tags:
            untagged.append({"id": mid, "tag": tag, "reason": "missing"})
    return untagged


def user_files(repo: Path) -> list[Path]:
    """Every file in the repo except .git internals."""
    return [p for p in repo.rglob("*") if p.is_file() and ".git" not in p.relative_to(repo).parts]


def detect(repo: Path) -> dict:
    files = user_files(repo)
    meaningful = [p for p in files if p.relative_to(repo).as_posix().lower() not in STARTER_FILES]
    team_file = (repo / "docs" / "TEAM.md").exists()
    team_handoffs = (
        sorted(p.relative_to(repo).as_posix() for p in (repo / "docs" / "handoffs").glob("*.md"))
        if (repo / "docs" / "handoffs").is_dir()
        else []
    )
    team_mode = team_file or bool(team_handoffs)
    if (repo / "docs" / "HANDOFF.md").exists() or team_mode:
        mode = "continue"
    elif meaningful:
        mode = "adopt"
    else:
        mode = "kickoff"
    # The check scripts may live in scripts/ (repo root) or docs/scripts/. Use whichever the repo already has;
    # a repo with neither gets scripts/.
    scripts_dir = next((d for d in SCRIPT_DIRS if any((repo / d).glob("check-*.py"))),
                       next((d for d in SCRIPT_DIRS if (repo / d).is_dir()), SCRIPT_DIRS[0]))

    def exists(rel: str) -> bool:
        if rel == "docs/HANDOFF.md" and team_mode:
            return True
        if rel.startswith("scripts/"):
            rel = scripts_dir + rel[len("scripts"):]
        return (repo / rel.rstrip("/")).exists()

    def shown(rel: str) -> str:
        if rel == "docs/HANDOFF.md" and team_mode and not (repo / "docs" / "HANDOFF.md").exists():
            return "docs/TEAM.md" if team_file else "docs/handoffs/"
        return scripts_dir + rel[len("scripts"):] if rel.startswith("scripts/") else rel

    result = {
        "mode": mode,
        "team_mode": team_mode,
        "handoffs": team_handoffs,
        "files": len(files),
        "scripts_dir": scripts_dir,
        "have": [shown(f) for f in WORKFLOW_FILES if exists(f)],
        "missing": [shown(f) for f in WORKFLOW_FILES if not exists(f)],
        "rules_files": [f for f in RULES_FILES if exists(f)],
        "notes": [f for f in NOTES_FILES if exists(f)],
    }
    if team_mode:
        result["merged_branch"] = check_merged_branch(repo)
        result["untagged_done"] = check_untagged_done(repo)
    return result


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    repo = Path(args[0] if args else ".").resolve()
    if not repo.is_dir():
        msg = f"{repo} isn't a folder. Pass the path to the repo."
        print(json.dumps({"error": msg}) if "--json" in sys.argv else msg)
        return 1
    r = detect(repo)
    if "--json" in sys.argv:
        print(json.dumps(r, indent=2))
        return 0
    why = {"continue": "docs/TEAM.md / docs/handoffs/ exists (Team Mode)" if r["team_mode"] else "docs/HANDOFF.md exists",
           "adopt": "it has code or docs but no docs/HANDOFF.md",
           "kickoff": "it's empty apart from starter files"}[r["mode"]]
    print(f"Mode: {r['mode']} ({why})")
    if r["team_mode"]:
        listed = ", ".join(r["handoffs"]) if r["handoffs"] else "none yet"
        print(f"Team mode: yes (handoffs: {listed}; use 'Join this project as <handle>' if you don't have one yet)")
    print(f"Scripts folder: {r['scripts_dir']}/")
    print(f"Workflow files present: {', '.join(r['have']) or 'none'}")
    print(f"Workflow files missing: {', '.join(r['missing']) or 'none'}")
    if r["rules_files"]:
        print(f"Existing agent rules files: {', '.join(r['rules_files'])} (extend these, don't replace them)")
    if r["notes"]:
        print(f"Planning notes to read: {', '.join(r['notes'])}")
    if r["team_mode"]:
        if r.get("merged_branch"):
            print(
                f"Warning: current branch '{r['merged_branch']}' is already merged into origin/main. "
                "Don't commit your handoff here; use the next milestone branch or a <handle>/handoff branch from main."
            )
        if r.get("untagged_done"):
            print("Warning: done milestone(s) in docs/MILESTONES.md without a matching git tag:")
            for item in r["untagged_done"]:
                mid = item["id"] or "<milestone>"
                tag = item["tag"] or mid.lower()
                why_tag = "Tag cell is empty" if item["reason"] == "empty" else f"tag '{item['tag']}' not found in git tag"
                print(
                    f"  - {mid} ({why_tag}) -> "
                    f"git tag -a {tag} -m \"{mid}: <title>\" <merge-commit>  then  git push origin {tag}"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
