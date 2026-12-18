#!/usr/bin/env python3
"""Tests for templates/scripts/check-handoff.py. Runs in CI; run locally with: python tests/test_check_handoff.py

Builds throwaway repos in a temp folder and checks that a good handoff passes and each kind of problem is caught.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "templates" / "scripts" / "check-handoff.py"

GOOD = """# Test handoff
## Setup
Rules: `AGENTS.md`
## Tool versions
| dotnet | 8.0.1 |
## How it works now
See `docs/research/save.md`. Pattern: `docs/prompts/<x>.md`.
## Where it stops
ok
## In progress
- agent on `docs/prompts/M1-a.md`, report `docs/reports/M1-a.md` on its branch
## Rules
- x
## First thing to do
1. run tests
## Lessons
- x

[Paste Antigravity's latest summary here]

---
"""


def run(handoff_text, make_files=True):
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        (repo / ".git").mkdir()
        (repo / "docs" / "research").mkdir(parents=True)
        (repo / "docs" / "prompts").mkdir()
        if make_files:
            (repo / "AGENTS.md").write_text("x")
            (repo / "docs" / "research" / "save.md").write_text("x")
            (repo / "docs" / "prompts" / "M1-a.md").write_text("x")
        (repo / "docs" / "HANDOFF.md").write_text(handoff_text)
        r = subprocess.run([sys.executable, "-I", str(CHECKER), str(repo / "docs" / "HANDOFF.md")],
                           capture_output=True, text=True)
        return r.returncode, r.stdout


cases = [
    ("good handoff passes", GOOD, True, 0, "OK"),
    ("missing referenced file", GOOD, False, 1, "doesn't exist"),
    ("over line budget", GOOD.replace("- x\n", "- x\n" * 130, 1), True, 1, "budget"),
    ("missing section", GOOD.replace("## Tool versions", "## Versions"), True, 1, "missing section '## Tool versions'"),
    ("pasted summary with its own headings passes",
     GOOD.replace("[Paste Antigravity's latest summary here]",
                  "**Antigravity's M1 summary (unreviewed):**\n## What changed\n- stuff"), True, 0, "OK"),
    ("repeated lesson prints a promote note", GOOD.replace("## Lessons\n- x", "## Lessons\n- tests wrote real logs (x2)"),
     True, 0, "promote it to a rule"),
    ("no summary line", GOOD.replace("[Paste Antigravity's latest summary here]", ""), True, 1, "agent-summary line"),
    ("a lesson mentioning docs/reports/ doesn't count as the summary line",
     GOOD.replace("## Lessons\n- x", "## Lessons\n- read docs/reports/ from the branch")
         .replace("[Paste Antigravity's latest summary here]", ""), True, 1, "agent-summary line"),
    ("markdown links are followed from HANDOFF.md's folder",
     GOOD.replace("## Rules\n- x", "## Rules\n- [save](research/save.md)"), True, 0, "OK"),
    ("markdown link written from the repo root is broken on GitHub",
     GOOD.replace("## Rules\n- x", "## Rules\n- [save](docs/research/save.md)"), True, 1, "doesn't exist"),
    ("repeat marker with trailing punctuation", GOOD.replace("## Lessons\n- x", "## Lessons\n- tests wrote real logs (x2)."),
     True, 0, "promote it to a rule"),
    ("valid reviewer sternness preset passes",
     GOOD.replace("Rules: `AGENTS.md`", "| What | Where |\n|------|-------|\n| Coding agent | Antigravity (rules: `AGENTS.md`) |\n| Reviewer sternness | `strict` (`gentle` | `direct` | `strict` | `drill-sergeant`) |"),
     True, 0, "OK"),
    ("invalid reviewer sternness preset fails",
     GOOD.replace("Rules: `AGENTS.md`", "| What | Where |\n|------|-------|\n| Coding agent | Antigravity (rules: `AGENTS.md`) |\n| Reviewer sternness | `brutal` |"),
     True, 1, "Reviewer sternness is 'brutal'"),
    ("xerj row with empty fake .git dir does not crash",
     GOOD.replace("Rules: `AGENTS.md`", "| What | Where |\n|------|-------|\n| XERJ index | `my-repo @ deadbeef` |"),
     True, 0, "OK"),
]
failed = 0
for name, text, files, want_code, want_text in cases:
    code, out = run(text, files)
    ok = code == want_code and want_text in out
    print(("PASS" if ok else "FAIL") + f": {name}")
    if not ok:
        failed += 1
        print(f"  exit {code}, output:\n{out}")


def run_git_xerj_tests():
    failures = 0
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        (repo / "docs" / "research").mkdir(parents=True)
        (repo / "docs" / "prompts").mkdir()
        (repo / "AGENTS.md").write_text("x")
        (repo / "docs" / "research" / "save.md").write_text("x")
        (repo / "docs" / "prompts" / "M1-a.md").write_text("x")

        def git(*args):
            return subprocess.run(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "-c", "commit.gpgsign=false", *args],
                cwd=repo, check=True, capture_output=True, text=True,
            ).stdout.strip()

        # History: A (code) -> B (code change) -> C (docs-only change). HEAD = C.
        git("init")
        (repo / "src").mkdir()
        (repo / "src" / "a.c").write_text("v1")
        git("add", "AGENTS.md", "src")
        git("commit", "-m", "A: code")
        sha_a = git("rev-parse", "--short", "HEAD")
        (repo / "src" / "a.c").write_text("v2")
        git("add", "src")
        git("commit", "-m", "B: code change")
        sha_b = git("rev-parse", "--short", "HEAD")
        git("add", "docs/research/save.md")
        git("commit", "-m", "C: docs only")
        head_short = git("rev-parse", "--short", "HEAD")
        missing = next(x for x in ("1234567", "7654321")
                       if subprocess.run(["git", "cat-file", "-e", x + "^{commit}"], cwd=repo,
                                         capture_output=True).returncode != 0)

        def check_case(name, handoff_text, want_code, must_contain, must_not_contain):
            nonlocal failures
            (repo / "docs" / "HANDOFF.md").write_text(handoff_text)
            r = subprocess.run([sys.executable, "-I", str(CHECKER), str(repo / "docs" / "HANDOFF.md")],
                               capture_output=True, text=True)
            ok = (
                r.returncode == want_code
                and all(s in r.stdout for s in must_contain)
                and all(s not in r.stdout for s in must_not_contain)
            )
            print(("PASS" if ok else "FAIL") + f": {name}")
            if not ok:
                failures += 1
                print(f"  exit {r.returncode}, output:\n{r.stdout}")

        def setup_row(value):
            return GOOD.replace(
                "Rules: `AGENTS.md`",
                f"| What | Where |\n|------|-------|\n| XERJ index | `{value}` |",
            )

        check_case("xerj index matching HEAD prints no staleness note",
                   setup_row(f"demo-repo @ {head_short}"), 0, ["OK"], ["XERJ index"])
        check_case("xerj index behind HEAD by docs-only commits prints no staleness note",
                   setup_row(f"demo-repo @ {sha_b}"), 0, ["OK"], ["XERJ index"])
        check_case("xerj index behind a code change prints staleness note with slug and url",
                   setup_row(f"demo-repo @ {sha_a}"), 0,
                   ["Note: XERJ index is at", sha_a, head_short, "--prefix demo-repo",
                    "--url http://127.0.0.1:9200", "OK"], [])
        check_case("xerj row in Tool versions without slug prints staleness note without fake slug",
                   GOOD.replace("| dotnet | 8.0.1 |", f"| dotnet | 8.0.1 |\n| xerj-index | {sha_a} |"), 0,
                   ["Note: XERJ index is at", sha_a, "xerj --url", "OK"], ["--prefix demo"])
        check_case("xerj commit not in history prints not-found note, not a refresh note",
                   setup_row(f"demo-repo @ {missing}"), 0,
                   ["not in this repo's history", missing, "OK"], ["refresh with"])
        check_case("date-like xerj value prints no note",
                   setup_row("indexed 20261130"), 0, ["OK"], ["XERJ index"])
        check_case("xerj placeholder prints no staleness note",
                   setup_row("<slug> @ <short-sha>"), 0, ["OK"], ["XERJ index"])

    return failures


def run_team_mode_tests():
    """Tests per-person handoffs under docs/handoffs/<handle>.md with docs/TEAM.md."""
    failures = 0
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        (repo / ".git").mkdir()
        (repo / "docs" / "handoffs").mkdir(parents=True)
        (repo / "docs" / "research").mkdir(parents=True)
        (repo / "docs" / "prompts").mkdir()
        (repo / "AGENTS.md").write_text("x")
        (repo / "docs" / "research" / "save.md").write_text("x")
        (repo / "docs" / "prompts" / "M1-a.md").write_text("x")
        (repo / "docs" / "TEAM.md").write_text("# Team\n## Tool versions\n| godot | 4.3 |\n")

        # Team handoff without ## Tool versions passes because docs/TEAM.md owns it
        team_handoff = GOOD.replace("## Tool versions\n| dotnet | 8.0.1 |\n", "")
        (repo / "docs" / "handoffs" / "josh.md").write_text(team_handoff)
        (repo / "docs" / "handoffs" / "mike.md").write_text(team_handoff)

        # Running with no args from repo root checks every file in docs/handoffs/
        r = subprocess.run([sys.executable, "-I", str(CHECKER)], cwd=repo, capture_output=True, text=True)
        ok = r.returncode == 0 and "josh.md" in r.stdout and "mike.md" in r.stdout and "OK" in r.stdout
        print(f"{'PASS' if ok else 'FAIL'}: team mode checks all docs/handoffs/*.md without Tool versions")
        if not ok:
            failures += 1
            print(f"  exit {r.returncode}, output:\n{r.stdout}")

        # One broken team handoff fails the whole run
        (repo / "docs" / "handoffs" / "mike.md").write_text(team_handoff.replace("## Lessons\n- x\n", ""))
        r = subprocess.run([sys.executable, "-I", str(CHECKER)], cwd=repo, capture_output=True, text=True)
        ok = r.returncode == 1 and "missing section '## Lessons'" in r.stdout
        print(f"{'PASS' if ok else 'FAIL'}: broken team handoff fails no-arg run")
        if not ok:
            failures += 1
            print(f"  exit {r.returncode}, output:\n{r.stdout}")
    return failures


failed += run_git_xerj_tests()
failed += run_team_mode_tests()
sys.exit(1 if failed else 0)
