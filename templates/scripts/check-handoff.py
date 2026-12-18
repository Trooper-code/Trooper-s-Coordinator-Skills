#!/usr/bin/env python3
"""Checks docs/HANDOFF.md (or docs/handoffs/*.md in Team Mode) before it's committed, so the next chat starts from a small, accurate file.

Copy this file to scripts/check-handoff.py in your project, then run:

    python scripts/check-handoff.py              # checks docs/HANDOFF.md and/or docs/handoffs/*.md
    python scripts/check-handoff.py path/to/HANDOFF.md

It checks that:
  1. the file is within its size budget (every new chat pays for every line);
  2. every required section is there;
  3. it ends with the agent-summary line (the placeholder, a pasted summary, or a report path);
  4. every repo path it mentions actually exists, so pointers to the research docs, prompts and reports aren't
     stale. Paths in `backticks` are read from the repo root; Markdown links are read from HANDOFF.md's own
     folder, the way GitHub follows them. Paths with <placeholders> or wildcards are skipped.
  5. (a note, not a failure) lessons marked "(x2)" or more have been hit twice, so they should become a rule in
     AGENTS.md or a check script instead of staying a lesson.
  6. (a note, not a failure) if Setup or Tool versions records a XERJ index commit hash and .git exists, warns when
     files outside docs/ changed since the indexed commit (docs-only commits, like the handoff itself, stay quiet),
     or when a `<slug> @ <sha>` commit isn't in this repo's history.

Exit code 0 = good, 1 = something to fix. Each problem says how to fix it.
Only uses the Python standard library.
"""
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

# ---- Settings: change these if your project needs different limits or sections. ----
MAX_LINES = 120          # the budget is ~100 lines; this leaves a little room
MAX_BYTES = 10 * 1024    # ~10 KB
REQUIRED_SECTIONS = [
    "Setup",
    "Tool versions",
    "How it works now",
    "Where it stops",
    "In progress",
    "Rules",
    "First thing to do",
    "Lessons",
]
# A path is only checked if it starts with one of these (so tool names and commands aren't mistaken for files).
PATH_PREFIXES = ("docs/", "scripts/", "src/", "tests/", "AGENTS.md", "README", "RESEARCH.md", "CHANGELOG.md")
STERN_LEVELS = ("gentle", "direct", "strict", "drill-sergeant")
# -------------------------------------------------------------------------------------


def find_repo_root(start: Path) -> Path:
    """Walks up from the handoff file until it finds the folder that contains .git."""
    for p in [start, *start.parents]:
        if (p / ".git").exists():
            return p
    if start.name == "handoffs" and start.parent.name == "docs":
        return start.parent.parent  # docs/handoffs/<handle>.md -> repo root
    if start.name == "docs":
        return start.parent  # docs/HANDOFF.md -> repo root
    return start.parent.parent


def _git_head(root: Path) -> Optional[Tuple[str, str]]:
    """Return (full_sha, short_sha) for HEAD in root, or None if not a valid git repo."""
    if not (root / ".git").exists():
        return None
    try:
        full = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=5
        )
        short = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if full.returncode != 0 or short.returncode != 0:
        return None
    head_full = full.stdout.strip()
    head_short = short.stdout.strip()
    if not head_full or not head_short:
        return None
    return head_full, head_short


def _git_ok(root: Path, args: List[str]) -> Optional[bool]:
    """Run a git command; True if it exits 0, False if it exits non-zero, None if git can't run."""
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.returncode == 0


def _xerj_staleness_notes(lines: List[str], root: Path) -> List[str]:
    """Check Setup and Tool versions tables for a XERJ commit hash that lags behind HEAD."""
    notes: List[str] = []
    section = ""
    head_info: Optional[Tuple[str, str]] = None
    checked_git = False

    for line in lines:
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue
        if section not in ("setup", "tool versions") or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or "xerj" not in cells[0].strip("*` ").lower():
            continue

        cleaned = re.sub(r"<[^>]*>", "", cells[1]).replace("`", "")
        slug: Optional[str] = None
        recorded: Optional[str] = None

        has_at = "@" in cleaned
        m_slug_at = re.search(
            r"(?:^|[\s(|])([A-Za-z0-9][A-Za-z0-9._-]*)\s*@\s*([0-9a-fA-F]{7,40})(?![A-Za-z0-9_-])",
            cleaned,
        )
        if m_slug_at:
            slug, recorded = m_slug_at.group(1), m_slug_at.group(2)
        else:
            m_at = re.search(r"@\s*([0-9a-fA-F]{7,40})(?![A-Za-z0-9_-])", cleaned)
            if m_at:
                recorded = m_at.group(1)
            else:
                m_hex = re.search(r"(?<![A-Za-z0-9_-])([0-9a-fA-F]{7,40})(?![A-Za-z0-9_-])", cleaned)
                if m_hex:
                    recorded = m_hex.group(1)

        if not recorded:
            continue

        if not checked_git:
            head_info = _git_head(root)
            checked_git = True
        if head_info is None:
            continue

        head_full, head_short = head_info
        if head_full.lower().startswith(recorded.lower()):
            continue
        # ASCII "--" stays safe on Windows `python -I` / cp1252 / cp437 consoles.
        known = _git_ok(root, ["cat-file", "-e", f"{recorded}^{{commit}}"])
        if known is None:
            continue
        if not known:
            # A bare hex-looking value (e.g. a date like 20261130) that isn't a commit is probably not a hash: skip it.
            # Only the explicit `<slug> @ <sha>` / `@ <sha>` form gets a "not found" note.
            if has_at:
                notes.append(f"Note: XERJ index commit {recorded} is not in this repo's history -- check the "
                             f"XERJ row in HANDOFF.md (typo, or indexed from another clone?)")
            continue
        # Only code changes make the index stale. Docs-only commits (the handoff itself) don't.
        same_code = _git_ok(root, ["diff", "--quiet", recorded, "HEAD", "--", ".", ":(exclude)docs"])
        if same_code is None or same_code:
            continue
        cmd = 'xerj --url http://127.0.0.1:9200 autoindex'
        cmd += f' "{root}" --prefix {slug}' if slug else ' "<repo-path>" --prefix <slug>'
        notes.append(f"Note: XERJ index is at {recorded}, but files outside docs/ changed since then "
                     f"(HEAD is {head_short}) -- refresh with: {cmd}")
    return notes


def check_one(handoff: Path) -> int:
    handoff = handoff.resolve()
    if not handoff.exists():
        print(f"Can't find {handoff}. Run this from the repo root, or pass the path to HANDOFF.md.")
        return 1

    raw = handoff.read_bytes()
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    root = find_repo_root(handoff.parent)
    problems = []

    # 1. Size budget
    if len(lines) > MAX_LINES:
        problems.append(
            f"{len(lines)} lines (budget {MAX_LINES}). Move history to MILESTONES.md and findings to the research "
            "docs, then shorten 'How it works now' and merge similar Lessons."
        )
    if len(raw) > MAX_BYTES:
        problems.append(f"{len(raw)} bytes (budget {MAX_BYTES}). Same fix as above.")

    # 2. Required sections (## headings, case-insensitive).
    #    In Team Mode (docs/handoffs/<handle>.md with docs/TEAM.md), Tool versions may live in docs/TEAM.md instead.
    is_team_handoff = handoff.parent.name == "handoffs" and (root / "docs" / "TEAM.md").exists()
    required_sections = [
        s for s in REQUIRED_SECTIONS if not (is_team_handoff and s.lower() == "tool versions")
    ]
    headings = {m.group(1).strip().lower() for m in re.finditer(r"^##\s+(.+?)\s*$", text, re.M)}
    for section in required_sections:
        if section.lower() not in headings:
            problems.append(f"missing section '## {section}'. Add it (see templates/HANDOFF.md).")

    # 3. Ends with the agent-summary line: it must come after the last required section (normally Lessons).
    #    A pasted summary may contain its own "## " headings, so look from the last *required* section onward.
    required = {s.lower() for s in required_sections}
    last_required = max(
        (i for i, l in enumerate(lines) if l.startswith("## ") and l[3:].strip().lower() in required), default=-1
    )
    # Only count lines that aren't list items, so a Lesson that mentions docs/reports/ can't pass for the summary.
    last_block = "\n".join(l for l in lines[last_required + 1:]
                           if not re.match(r"\s*([-*+]|\d+\.)\s", l)).lower()
    # Accepts "[Paste <any agent>'s latest summary here]", a pasted "... summary (unreviewed):", or a report path.
    if not (
        re.search(r"\[paste .{0,60}summary here", last_block)
        or "summary (unreviewed)" in last_block
        or "docs/reports/" in last_block
    ):
        problems.append(
            "doesn't end with the agent-summary line. Put "
            "\"[Paste the coding agent's latest summary here]\" back as the last line."
        )

    # 4. Referenced paths exist. `backticked` paths are written from the repo root; Markdown links are followed
    #    from HANDOFF.md's own folder (that's how GitHub resolves them), so [x](research/save.md) is right and
    #    [x](docs/research/save.md) from docs/HANDOFF.md is a broken link.
    checks = [(c, root / c.rstrip(".,:;"), c.rstrip(".,:;")) for c in set(re.findall(r"`([^`\s]+)`", text))
              if c.rstrip(".,:;").startswith(PATH_PREFIXES)]
    for c in set(re.findall(r"\]\(([^)\s#]+)", text)):
        if "://" in c or c.startswith("mailto:"):
            continue
        target = (handoff.parent / c).resolve()
        shown = target.relative_to(root.resolve()).as_posix() if target.is_relative_to(root.resolve()) else c
        checks.append((c, target, shown))
    for c, target, shown in sorted(checks, key=lambda x: x[0]):
        if re.search(r"[<>*?{}]", c) or "://" in c:
            continue
        if shown.startswith("docs/reports/") and shown != "docs/reports/TEMPLATE.md":
            continue  # agent reports live on the agent's branch until it's merged
        if not target.exists():
            problems.append(
                f"points to `{c}`, which doesn't exist. Fix the path, or write that file/section first."
            )

    # 5. If Setup includes a Reviewer sternness row, check that it names a valid preset.
    in_setup = False
    for line in lines:
        if line.startswith("## "):
            in_setup = line[3:].strip().lower() == "setup"
            continue
        if in_setup and line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 2 and cells[0].strip("* ").lower() == "reviewer sternness":
                val_cell = cells[1]
                m_bt = re.search(r"`([^`]+)`", val_cell)
                raw_val = (m_bt.group(1) if m_bt else val_cell.split()[0] if val_cell.split() else "").strip().lower()
                if raw_val not in STERN_LEVELS:
                    problems.append(
                        f"Reviewer sternness is '{raw_val or '(empty)'}'. Use one of: {', '.join(STERN_LEVELS)}."
                    )

    # 6. Lessons seen twice or more should become rules (a warning, not a failure).
    #    Mark a repeat by adding "(x2)", "(x3)"... to the end of the lesson's line.
    promote = []
    in_lessons = False
    for line in lines:
        if line.startswith("## "):
            in_lessons = line[3:].strip().lower() == "lessons"
            continue
        # Allows trailing punctuation or bold around the marker: "(x2)", "(x2).", "**(x2)**".
        m = re.search(r"\((?:x|×)\s*(\d+)\)[\s.*_]*$", line.strip(), re.I) if in_lessons else None
        if m and int(m.group(1)) >= 2:
            promote.append(line.strip().lstrip("-* ").strip())

    rel = handoff.relative_to(root) if handoff.is_relative_to(root) else handoff
    for lesson in promote:
        print(f"Note: lesson seen again, promote it to a rule in AGENTS.md or a check script: {lesson}")
    for note in _xerj_staleness_notes(lines, root):
        print(note)
    if problems:
        print(f"{rel}: {len(problems)} problem(s)")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"{rel}: OK ({len(lines)} lines, {len(raw)} bytes)")
    return 0


def main() -> int:
    if len(sys.argv) > 1:
        targets = [Path(arg) for arg in sys.argv[1:]]
    else:
        targets = []
        solo = Path("docs/HANDOFF.md")
        if solo.exists():
            targets.append(solo)
        team_dir = Path("docs/handoffs")
        if team_dir.is_dir():
            targets.extend(sorted(team_dir.glob("*.md")))
        if not targets:
            targets = [solo]  # prints the standard missing-file message
    rc = 0
    for target in targets:
        if check_one(target) != 0:
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
