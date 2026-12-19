#!/usr/bin/env python3
"""Tests for every script in templates/scripts/ (except check-handoff.py, see test_check_handoff.py).

Run locally with:  python tests/test_scripts.py
CI runs it on every push. Each test builds a throwaway repo in a temp folder, runs a script against it, and checks
the exit code and the message. Only uses the Python standard library (plus git, for the publish check).
"""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "templates" / "scripts"
INSTALLER = ROOT / "scripts" / "install.py"


def run(script: str, *args: str, cwd: Path, env: dict | None = None) -> tuple[int, str]:
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(SCRIPTS / script), *args], cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8", env={**os.environ, **(env or {})})
    return r.returncode, r.stdout + r.stderr


def run_repo_script(script_path: Path, *args: str, cwd: Path, env: dict | None = None) -> tuple[int, str]:
    r = subprocess.run([sys.executable, "-I", "-X", "utf8", str(script_path), *args], cwd=cwd,
                       capture_output=True, text=True, encoding="utf-8", env={**os.environ, **(env or {})})
    return r.returncode, r.stdout + r.stderr


def write(base: Path, rel: str, content: str | bytes = "x") -> Path:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        p.write_bytes(content)
    else:
        p.write_text(textwrap.dedent(content).lstrip("\n"))
    return p


class Temp(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True,
                       env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})


# ---------------------------------------------------------------- release-notes.py
CHANGELOG = """
# Changelog

## Unreleased
- not yet

## v1.4.0
- Release mode
- Copyright guard

## v1.3.0
- AGENTS.md
"""


class ReleaseNotes(Temp):
    def test_prints_section_with_compare_link(self):
        write(self.repo, "CHANGELOG.md", CHANGELOG)
        code, out = run("release-notes.py", "v1.4.0", cwd=self.repo, env={"GITHUB_REPOSITORY": "me/repo"})
        self.assertEqual(code, 0, out)
        self.assertIn("- Release mode", out)
        self.assertNotIn("AGENTS.md", out)
        self.assertNotIn("not yet", out)
        self.assertIn("compare/v1.3.0...v1.4.0", out)

    def test_oldest_release_has_no_compare_link(self):
        write(self.repo, "CHANGELOG.md", CHANGELOG)
        code, out = run("release-notes.py", "v1.3.0", cwd=self.repo, env={"GITHUB_REPOSITORY": "me/repo"})
        self.assertEqual(code, 0, out)
        self.assertIn("AGENTS.md", out)
        self.assertNotIn("compare", out)

    def test_missing_version_explains_fix(self):
        write(self.repo, "CHANGELOG.md", CHANGELOG)
        code, out = run("release-notes.py", "v9.9.9", cwd=self.repo)
        self.assertEqual(code, 1)
        self.assertIn("Add a heading like '## v9.9.9'", out)

    def test_bracket_style_headings(self):
        write(self.repo, "CHANGELOG.md", "## [2.0.0] - 2026-11-17\n- big\n\n## [1.0.0] - 2026-01-01\n- first\n")
        code, out = run("release-notes.py", "2.0.0", cwd=self.repo)
        self.assertEqual(code, 0, out)
        self.assertIn("- big", out)


# ---------------------------------------------------------------- check-safe-to-publish.py
class SafeToPublish(Temp):
    def setUp(self):
        super().setUp()
        self.git("init", "-q")

    def test_clean_repo_passes(self):
        write(self.repo, "src/main.c", "int main(){}")
        self.git("add", "-A")
        code, out = run("check-safe-to-publish.py", cwd=self.repo)
        self.assertEqual(code, 0, out)

    def test_rom_and_save_blocked(self):
        write(self.repo, "roms/pokered.gb", b"\x00rom")
        write(self.repo, "saves/game.sav", b"\x00save")
        self.git("add", "-A")
        code, out = run("check-safe-to-publish.py", cwd=self.repo)
        self.assertEqual(code, 1)
        self.assertIn("pokered.gb: looks like a Game Boy ROM", out)
        self.assertIn("game.sav: looks like a save file", out)
        self.assertIn("git rm --cached", out)

    def test_large_binary_blocked_large_text_allowed(self):
        write(self.repo, "big.bin", b"\x00" * (6 * 1024 * 1024))
        write(self.repo, "big.txt", "a" * (6 * 1024 * 1024))
        self.git("add", "-A")
        code, out = run("check-safe-to-publish.py", cwd=self.repo)
        self.assertEqual(code, 1)
        self.assertIn("big.bin: a 6.0 MB binary", out)
        self.assertNotIn("big.txt", out)

    def test_allowlist(self):
        write(self.repo, "tests/fixtures/tiny.sav", b"\x00")
        write(self.repo, ".publish-allowlist", "tests/fixtures/*.sav  # made from scratch\n")
        self.git("add", "-A")
        code, out = run("check-safe-to-publish.py", cwd=self.repo)
        self.assertEqual(code, 0, out)

    def test_staged_only_checks_staged_files(self):
        write(self.repo, "ok.c", "x")
        self.git("add", "-A")
        self.git("commit", "-qm", "init")
        write(self.repo, "new.iso", b"\x00")  # not staged
        code, out = run("check-safe-to-publish.py", "--staged", cwd=self.repo)
        self.assertEqual(code, 0, out)
        self.git("add", "new.iso")
        code, out = run("check-safe-to-publish.py", "--staged", cwd=self.repo)
        self.assertEqual(code, 1)
        self.assertIn("new.iso", out)

    def test_non_ascii_name_is_checked(self):
        write(self.repo, "roms/Pokémon.gb", b"\x00rom")
        self.git("add", "-A")
        code, out = run("check-safe-to-publish.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn("Pokémon.gb: looks like a Game Boy ROM", out)
        code, out = run("check-safe-to-publish.py", "--staged", cwd=self.repo)
        self.assertEqual(code, 1, out)

    def test_staged_checks_the_staged_copy_not_the_disk(self):
        write(self.repo, "blob.dat", b"\x00" * (6 * 1024 * 1024))
        self.git("add", "blob.dat")
        write(self.repo, "blob.dat", "small now")  # edited after git add; the big copy is what gets committed
        code, out = run("check-safe-to-publish.py", "--staged", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn("blob.dat: a 6.0 MB binary", out)

    def test_secrets_blocked(self):
        write(self.repo, ".env", "TOKEN=abc")
        write(self.repo, "keys/server.pem", "-----BEGIN PRIVATE KEY-----")
        self.git("add", "-A")
        code, out = run("check-safe-to-publish.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn(".env: looks like a secrets file", out)
        self.assertIn("server.pem: looks like a private key", out)


class Hook(Temp):
    """The pre-commit hook finds the scripts in scripts/ or docs/scripts/."""

    def setUp(self):
        super().setUp()
        self.git("init", "-q")

    def install(self, scripts_dir):
        (self.repo / scripts_dir).mkdir(parents=True, exist_ok=True)
        (self.repo / scripts_dir / "check-safe-to-publish.py").write_bytes(
            (SCRIPTS / "check-safe-to-publish.py").read_bytes())
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        hook.write_bytes((ROOT / "templates" / "hooks" / "pre-commit").read_bytes())
        hook.chmod(0o755)

    def commit(self):
        return subprocess.run(["git", "commit", "-qm", "t"], cwd=self.repo, capture_output=True, text=True,
                              env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})

    def test_blocks_rom_with_scripts_at_root(self):
        self.install("scripts")
        write(self.repo, "game.gb", b"\x00")
        self.git("add", "-A")
        r = self.commit()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Game Boy ROM", r.stdout + r.stderr)

    def test_blocks_rom_with_scripts_under_docs(self):
        self.install("docs/scripts")
        write(self.repo, "game.gb", b"\x00")
        self.git("add", "-A")
        r = self.commit()
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Game Boy ROM", r.stdout + r.stderr)

    def test_clean_commit_passes(self):
        self.install("docs/scripts")
        write(self.repo, "main.c", "x")
        self.git("add", "-A")
        self.assertEqual(self.commit().returncode, 0)

    @unittest.skipIf(os.name == "nt", "fakes python3 with a shell script")
    def test_broken_python3_falls_back(self):
        """Like the Windows Store 'python3' shortcut: on PATH, but fails when run."""
        fake = self.repo / ".fakebin"
        write(self.repo, ".fakebin/python3", "#!/bin/sh\necho 'Python was not found' >&2\nexit 9\n").chmod(0o755)
        (fake / "python").symlink_to(sys.executable)
        self.install("scripts")
        write(self.repo, "game.gb", b"\x00")
        self.git("add", "game.gb")
        r = subprocess.run(["git", "commit", "-qm", "t"], cwd=self.repo, capture_output=True, text=True,
                           env={**os.environ, "PATH": f"{fake}{os.pathsep}{os.environ['PATH']}",
                                "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Game Boy ROM", r.stdout + r.stderr)


# ---------------------------------------------------------------- check-research.py
HANDOFF_VERSIONS = """
# Handoff
## Tool versions
| Tool | Version |
|------|---------|
| xenia-canary | 1.3.0 |
| dotnet | 8.0.1 |
## Lessons
- x
"""


class Research(Temp):
    def test_drift_found(self):
        write(self.repo, "docs/HANDOFF.md", HANDOFF_VERSIONS)
        write(self.repo, "docs/research/save.md", """
            # Save format
            ## Header
            Header is 0x40 bytes. [confirmed @ m3-p1 | xenia-canary=1.2.3, dotnet=8.0.1]
            Checksum is CRC32. [confirmed @ m4 | dotnet=8.0.1]
            """)
        write(self.repo, "docs/research/INDEX.md", "| Header | [save.md § Header](save.md#header) |\n")
        code, out = run("check-research.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn("save.md:3: proven on m3-p1 with xenia-canary 1.2.3; now 1.3.0", out)
        self.assertNotIn("CRC32", out)

    def test_no_drift_and_index_ok(self):
        write(self.repo, "docs/HANDOFF.md", HANDOFF_VERSIONS)
        write(self.repo, "docs/research/save.md", "# Save\n## Header (0x00–0x3F)\nok [confirmed @ m4 | dotnet=8.0.1]\n")
        write(self.repo, "docs/research/INDEX.md",
              "| Header | [save.md § Header](save.md#header-0x000x3f) |\n")
        code, out = run("check-research.py", cwd=self.repo)
        self.assertEqual(code, 0, out)
        self.assertIn("Version drift: none (1 stamped", out)
        self.assertIn("every entry resolves", out)

    def test_broken_index_entries(self):
        write(self.repo, "docs/HANDOFF.md", HANDOFF_VERSIONS)
        write(self.repo, "docs/research/save.md", "# Save\n## Header\n")
        write(self.repo, "docs/research/net.md", "# Net\n")
        write(self.repo, "docs/research/INDEX.md",
              "| a | [save.md](save.md#footer) |\n| b | [gone.md](gone.md) |\n")
        code, out = run("check-research.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn("no heading for #footer", out)
        self.assertIn("gone.md, which doesn't exist", out)
        self.assertIn("docs/research/net.md", out)  # unlisted

    def test_warn_only(self):
        write(self.repo, "docs/HANDOFF.md", HANDOFF_VERSIONS)
        write(self.repo, "docs/research/a.md", "x [confirmed @ t | dotnet=7.0]\n")
        code, _ = run("check-research.py", "--warn-only", cwd=self.repo)
        self.assertEqual(code, 0)

    def test_unlisted_doc_fails(self):
        write(self.repo, "docs/research/save.md", "# Save\n")
        write(self.repo, "docs/research/net.md", "# Net\n")
        write(self.repo, "docs/research/INDEX.md", "| a | [save.md](save.md) |\n")
        code, out = run("check-research.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn("  - docs/research/net.md", out)

    def test_runs_from_a_subfolder(self):
        (self.repo / ".git").mkdir()
        write(self.repo, "docs/HANDOFF.md", HANDOFF_VERSIONS)
        write(self.repo, "docs/research/a.md", "x [confirmed @ t | dotnet=7.0]\n")
        write(self.repo, "src/x.c", "x")
        code, out = run("check-research.py", cwd=self.repo / "src")
        self.assertEqual(code, 1, out)
        self.assertIn("docs/research/a.md:1: proven on t with dotnet 7.0; now 8.0.1", out)

    def test_comments_and_code_blocks_ignored(self):
        write(self.repo, "docs/research/save.md", "# Save\n```\n# not a heading\n```\n")
        write(self.repo, "docs/research/INDEX.md",
              "<!-- example: [x](example.md) -->\n| a | [save.md](save.md) |\n| b | [s](save.md#not-a-heading) |\n")
        code, out = run("check-research.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertNotIn("example.md", out)
        self.assertIn("no heading for #not-a-heading", out)

    def test_unknown_tool_in_stamp(self):
        write(self.repo, "docs/HANDOFF.md", HANDOFF_VERSIONS)
        write(self.repo, "docs/research/a.md", "x [confirmed @ t | xenia=1.2.3]\n")
        write(self.repo, "docs/research/INDEX.md", "| a | [a.md](a.md) |\n")
        code, out = run("check-research.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn("docs/research/a.md:1: 'xenia'", out)

    def test_team_md_tool_versions_used_in_team_mode(self):
        write(self.repo, "docs/TEAM.md", HANDOFF_VERSIONS)
        write(self.repo, "docs/research/save.md", "# Save\n## Header\nok [confirmed @ m1 | dotnet=7.0.0]\n")
        write(self.repo, "docs/research/INDEX.md", "| Header | [save.md § Header](save.md#header) |\n")
        code, out = run("check-research.py", cwd=self.repo)
        self.assertEqual(code, 1, out)
        self.assertIn("dotnet 7.0.0; now 8.0.1", out)


# ---------------------------------------------------------------- check-report.py
GOOD_REPORT = """
# Report: M2-save-format

**Prompt:** `docs/prompts/M2-save-format.md`
**Branch:** `m2-save-format` (from tag `m1`) · **Last commit:** `abc1234`
**Status:** done

## Tool versions
| Tool | Version used | Matches HANDOFF.md? |
|------|--------------|---------------------|
| dotnet | 8.0.1 | yes |

## What changed
- SaveIO.cs: header parser (`abc1234`)

## Findings
| Finding | Status | Evidence |
|---------|--------|----------|
| Header is 0x40 bytes | confirmed | test HeaderSize passes on fixture a.sav |
| Checksum is CRC32 | unverified | read from decompiled loader at 0x8012A4C0 |

## Tests
```
dotnet test
Passed: 12, Failed: 0
```

## Open questions
- None.
"""


class Report(Temp):
    def check(self, text):
        write(self.repo, "r.md", text)
        return run("check-report.py", "r.md", cwd=self.repo)

    def test_good(self):
        code, out = self.check(GOOD_REPORT)
        self.assertEqual(code, 0, out)

    def test_bad_label_and_missing_evidence(self):
        bad = GOOD_REPORT.replace("| confirmed | test HeaderSize", "| probably | test HeaderSize") \
                         .replace("read from decompiled loader at 0x8012A4C0", "")
        code, out = self.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("labeled 'probably'", out)
        self.assertIn("has no evidence", out)

    def test_stopped_needs_reason(self):
        code, out = self.check(GOOD_REPORT.replace("**Status:** done", "**Status:** stopped"))
        self.assertEqual(code, 1)
        self.assertIn("Stopped because", out)

    def test_template_itself_fails(self):
        code, out = run("check-report.py", str(ROOT / "templates" / "REPORT.md"), cwd=self.repo)
        self.assertEqual(code, 1)
        self.assertIn("placeholders", out)

    def test_stopped_with_template_heading_passes(self):
        stopped = GOOD_REPORT.replace("**Status:** done", "**Status:** stopped").replace(
            "## Open questions", '## Stopped because (only if status is "stopped")\nFailed 3 times.\n\n## Open questions')
        code, out = self.check(stopped)
        self.assertEqual(code, 0, out)

    def test_unfilled_status_line(self):
        code, out = self.check(GOOD_REPORT.replace("**Status:** done", "**Status:** done | stopped | partial"))
        self.assertEqual(code, 1)
        self.assertIn("Status", out)

    def test_empty_sections_and_test_block(self):
        bad = GOOD_REPORT.replace("- SaveIO.cs: header parser (`abc1234`)", "") \
                         .replace("dotnet test\nPassed: 12, Failed: 0\n", "")
        code, out = self.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("'## What changed' is empty", out)
        self.assertIn("no filled-in code block", out)


# ---------------------------------------------------------------- check-prompt.py
GOOD_PROMPT = """
# M2-save-format: parse the save header

## Read first
- `AGENTS.md`
- `docs/HANDOFF.md`

## Goal
Parse the 0x40-byte save header.

## Branch
`m2-save-format`, branched from tag `m1`.

## Known facts
| Fact | Status | Evidence |
|------|--------|----------|
| Header is 0x40 bytes | confirmed | capture a.sav |

## Tasks
1. Write the parser.

## Stop and report if
- The AGENTS.md stop conditions are met.

## Acceptance checks
- `dotnet test` passes.

## Report
Write `docs/reports/M2-save-format.md`.
"""


class Prompt(Temp):
    def check(self, text):
        write(self.repo, "p.md", text)
        return run("check-prompt.py", "p.md", cwd=self.repo)

    def test_good(self):
        code, out = self.check(GOOD_PROMPT)
        self.assertEqual(code, 0, out)

    def test_agents_md_must_be_first(self):
        code, out = self.check(GOOD_PROMPT.replace("- `AGENTS.md`\n- `docs/HANDOFF.md`",
                                                   "- `docs/HANDOFF.md`\n- `AGENTS.md`"))
        self.assertEqual(code, 1)
        self.assertIn("AGENTS.md first", out)

    def test_unlabeled_fact_and_missing_section(self):
        bad = GOOD_PROMPT.replace("| confirmed | capture", "| maybe | capture").replace("## Stop and report if", "## Stops")
        code, out = self.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("labeled confirmed or unverified", out)
        self.assertIn("missing section '## Stop and report if'", out)

    def test_template_itself_fails(self):
        code, out = run("check-prompt.py", str(ROOT / "templates" / "PROMPT.md"), cwd=self.repo)
        self.assertEqual(code, 1)
        self.assertIn("placeholders", out)

    def test_bullet_facts_flagged(self):
        bad = GOOD_PROMPT.replace("| Header is 0x40 bytes | confirmed | capture a.sav |",
                                  "| Header is 0x40 bytes | confirmed | capture a.sav |\n\n- Checksum is CRC32")
        code, out = self.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("'Checksum is CRC32' is a bullet", out)

    def test_facts_none_allowed(self):
        ok = re.sub(r"\| Fact .*?capture a\.sav \|", "None.", GOOD_PROMPT, flags=re.S)
        code, out = self.check(ok)
        self.assertEqual(code, 0, out)

    def test_empty_goal_and_weak_branch(self):
        bad = GOOD_PROMPT.replace("Parse the 0x40-byte save header.", "") \
                         .replace("`m2-save-format`, branched from tag `m1`.", "Not a tag, work on `main`.")
        code, out = self.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("'## Goal' is empty", out)
        self.assertIn("tag to branch from", out)

    def test_m1_branch_from_main_allowed(self):
        ok = GOOD_PROMPT.replace("`m2-save-format`, branched from tag `m1`.",
                                 "`m1-cli-skeleton`, branched from `main`.")
        code, out = self.check(ok)
        self.assertEqual(code, 0, out)

    def test_branch_from_main_still_needs_feature_branch_name(self):
        bad = GOOD_PROMPT.replace("`m2-save-format`, branched from tag `m1`.",
                                  "Branched from `main`.")
        code, out = self.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("tag to branch from", out)

    def test_branch_from_arbitrary_branch_rejected(self):
        bad = GOOD_PROMPT.replace("`m2-save-format`, branched from tag `m1`.",
                                  "`m2-save-format`, branched from `feature-wip`.")
        code, out = self.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("tag to branch from", out)


# ---------------------------------------------------------------- placeholder lists stay in step with the templates
class Placeholders(unittest.TestCase):
    """Each checker keeps a list of its template's <placeholders>. If a template gains a new one, this fails."""

    def caught(self, script, template):
        src = (SCRIPTS / script).read_text(encoding="utf-8")
        pattern = re.search(r'PLACEHOLDER = (re\.compile\(.*?\))\n', src, re.S).group(1)
        rx = eval(pattern, {"re": re})
        text = re.sub(r"<!--.*?-->", "", (ROOT / "templates" / template).read_text(encoding="utf-8"), flags=re.S)
        missed = [m for m in re.findall(r"<[^<>\n]+>", text) if not rx.fullmatch(m)]
        self.assertEqual(missed, [], f"{script} doesn't catch these placeholders from templates/{template}")

    def test_prompt(self):
        self.caught("check-prompt.py", "PROMPT.md")

    def test_report(self):
        self.caught("check-report.py", "REPORT.md")


# ---------------------------------------------------------------- detect-mode.py (the skill's mode table)
class DetectMode(Temp):
    def mode(self):
        code, out = run("detect-mode.py", str(self.repo), "--json", cwd=self.repo)
        self.assertEqual(code, 0, out)
        return json.loads(out)

    def test_empty_repo_is_kickoff(self):
        self.assertEqual(self.mode()["mode"], "kickoff")

    def test_github_starter_files_still_kickoff(self):
        write(self.repo, "README.md", "# x")
        write(self.repo, "LICENSE", "MIT")
        write(self.repo, ".gitignore", "bin/")
        self.assertEqual(self.mode()["mode"], "kickoff")

    def test_code_without_handoff_is_adopt(self):
        write(self.repo, "src/Program.cs", "class P{}")
        write(self.repo, "CLAUDE.md", "rules")
        write(self.repo, "TODO.md", "- x")
        r = self.mode()
        self.assertEqual(r["mode"], "adopt")
        self.assertIn("CLAUDE.md", r["rules_files"])
        self.assertIn("TODO.md", r["notes"])
        self.assertIn("AGENTS.md", r["missing"])

    def test_scripts_under_docs_are_found(self):
        write(self.repo, "src/a.c", "x")
        write(self.repo, "docs/scripts/check-handoff.py", "x")
        write(self.repo, "docs/scripts/check-safe-to-publish.py", "x")
        r = self.mode()
        self.assertEqual(r["scripts_dir"], "docs/scripts")
        self.assertIn("docs/scripts/check-handoff.py", r["have"])
        self.assertIn("docs/scripts/check-report.py", r["missing"])
        self.assertNotIn("scripts/check-handoff.py", r["missing"])

    def test_team_mode_detected(self):
        write(self.repo, "docs/TEAM.md", "# Team\n")
        write(self.repo, "docs/handoffs/josh.md", "# Josh\n")
        r = self.mode()
        self.assertEqual(r["mode"], "continue")
        self.assertTrue(r["team_mode"])
        self.assertEqual(r["handoffs"], ["docs/handoffs/josh.md"])
        self.assertIn("docs/TEAM.md", r["have"])
        self.assertNotIn("docs/HANDOFF.md", r["missing"])

    def test_scripts_default_to_repo_root(self):
        write(self.repo, "src/a.c", "x")
        r = self.mode()
        self.assertEqual(r["scripts_dir"], "scripts")
        self.assertIn("scripts/check-handoff.py", r["missing"])

    def test_handoff_is_continue(self):
        write(self.repo, "src/a.c", "x")
        write(self.repo, "docs/HANDOFF.md", "# h")
        self.assertEqual(self.mode()["mode"], "continue")

    def test_antigravity_rules_folder_found(self):
        write(self.repo, "src/a.c", "x")
        write(self.repo, ".agents/rules/style.md", "---\ntrigger: always_on\n---\n")
        self.assertIn(".agents/rules", self.mode()["rules_files"])

    def test_missing_folder_json_error(self):
        code, out = run("detect-mode.py", str(self.repo / "nope"), "--json", cwd=self.repo)
        self.assertEqual(code, 1)
        self.assertIn("error", json.loads(out))


class DetectModeTeamWarnings(Temp):
    """Team Mode git warnings: merged current branch and untagged done milestones."""

    def git_env(self) -> dict:
        home = self.repo / ".fake-home"
        home.mkdir(exist_ok=True)
        return {
            **os.environ,
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        }

    def g(self, cwd: Path, *args: str) -> str:
        r = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True,
                           encoding="utf-8", env=self.git_env())
        return r.stdout.strip()

    def init_with_origin(self) -> tuple[Path, Path]:
        origin = self.repo / "origin.git"
        work = self.repo / "work"
        origin.mkdir()
        work.mkdir()
        self.g(origin, "init", "--bare", "-b", "main")
        self.g(work, "init", "-b", "main")
        self.g(work, "config", "user.name", "Test")
        self.g(work, "config", "user.email", "test@example.com")
        write(work, "docs/TEAM.md", "# Team\n")
        write(work, "docs/handoffs/alice.md", "# Alice\n")
        write(work, "docs/MILESTONES.md", """
            # Milestones
            | # | Milestone | Depends on | Owner | Owned files / area | Status | Branch | Tag |
            |---|-----------|------------|-------|--------------------|--------|--------|-----|
            | M1 | Setup | — | `alice` | `src/` | done | `alice/m1-setup` | `m1` |
        """)
        self.g(work, "add", "-A")
        self.g(work, "commit", "-qm", "init")
        self.g(work, "tag", "-a", "m1", "-m", "M1: Setup")
        self.g(work, "remote", "add", "origin", str(origin))
        self.g(work, "push", "-u", "origin", "main", "--tags")
        return work, origin

    def run_json(self, repo: Path) -> dict:
        code, out = run("detect-mode.py", str(repo), "--json", cwd=repo, env=self.git_env())
        self.assertEqual(code, 0, out)
        return json.loads(out)

    def run_text(self, repo: Path) -> str:
        code, out = run("detect-mode.py", str(repo), cwd=repo, env=self.git_env())
        self.assertEqual(code, 0, out)
        return out

    def test_merged_branch_warning_fires(self):
        work, _ = self.init_with_origin()
        self.g(work, "checkout", "-b", "alice/m2-feature")
        write(work, "src/feature.txt", "hi\n")
        self.g(work, "add", "-A")
        self.g(work, "commit", "-qm", "feature")
        self.g(work, "push", "-u", "origin", "alice/m2-feature")
        # Simulate PR merge on main
        self.g(work, "checkout", "main")
        self.g(work, "merge", "--no-ff", "-qm", "Merge PR #1", "alice/m2-feature")
        self.g(work, "push", "origin", "main")
        # Switch back to the merged branch
        self.g(work, "checkout", "alice/m2-feature")

        r = self.run_json(work)
        self.assertEqual(r["merged_branch"], "alice/m2-feature")
        txt = self.run_text(work)
        self.assertIn("alice/m2-feature", txt)
        self.assertIn("handoff", txt.lower())

    def test_merged_branch_warning_fires_after_extra_local_commit(self):
        work, _ = self.init_with_origin()
        self.g(work, "checkout", "-b", "alice/m2-feature")
        write(work, "src/feature.txt", "hi\n")
        self.g(work, "add", "-A")
        self.g(work, "commit", "-qm", "feature")
        self.g(work, "push", "-u", "origin", "alice/m2-feature")
        self.g(work, "checkout", "main")
        self.g(work, "merge", "--no-ff", "-qm", "Merge PR #1", "alice/m2-feature")
        self.g(work, "push", "origin", "main")
        self.g(work, "checkout", "alice/m2-feature")
        write(work, "docs/handoffs/alice.md", "# Stray post-merge handoff\n")
        self.g(work, "add", "-A")
        self.g(work, "commit", "-qm", "stray handoff")

        r = self.run_json(work)
        self.assertEqual(r["merged_branch"], "alice/m2-feature")

    def test_unmerged_and_fresh_branch_and_main_do_not_warn(self):
        work, _ = self.init_with_origin()
        self.assertIsNone(self.run_json(work)["merged_branch"])
        self.assertNotIn("already merged", self.run_text(work).lower())

        # Fresh branch at origin/main (no commits yet)
        self.g(work, "checkout", "-b", "alice/m2-fresh")
        self.assertIsNone(self.run_json(work)["merged_branch"])

        # Active branch with unmerged commit
        write(work, "src/wip.txt", "wip\n")
        self.g(work, "add", "-A")
        self.g(work, "commit", "-qm", "wip")
        self.g(work, "push", "-u", "origin", "alice/m2-fresh")
        self.assertIsNone(self.run_json(work)["merged_branch"])

    def test_untagged_and_missing_tag_done_milestones(self):
        work, _ = self.init_with_origin()
        write(work, "docs/MILESTONES.md", """
            # Milestones
            <!-- Commented template table should be ignored:
            | # | Milestone | Owner | Owned files / area | Status | Branch | Tag |
            | M0 | Ignored | `bob` | `x/` | done | `bob/m0` | |
            -->
            | # | Milestone | Depends on | Owner | Owned files / area | Status | Branch | Tag |
            |---|-----------|------------|-------|--------------------|--------|--------|-----|
            | M1 | Setup | — | `alice` | `src/` | done | `alice/m1-setup` | `m1` |
            | M2 | Core loop | M1 | `bob` | `src/core/` | done | `bob/m2-core` | |
            | M3 | Menus | M1 | `alice` | `src/ui/` | done | `alice/m3-ui` | `m3` |
            | M4 | Polish | M2 | `bob` | `src/vfx/` | in progress | `bob/m4-vfx` | |
            | M5 | Release | M4 | `alice` | `docs/` | planned | | |
        """)
        r = self.run_json(work)
        ids = [item["id"] for item in r["untagged_done"]]
        self.assertEqual(ids, ["M2", "M3"])
        self.assertEqual(r["untagged_done"][0]["reason"], "empty")
        self.assertIsNone(r["untagged_done"][0]["tag"])
        self.assertEqual(r["untagged_done"][1]["reason"], "missing")
        self.assertEqual(r["untagged_done"][1]["tag"], "m3")

        txt = self.run_text(work)
        self.assertIn("M2", txt)
        self.assertIn("M3", txt)
        self.assertNotIn("M1", txt)
        self.assertNotIn("M4", txt)
        self.assertNotIn("M5", txt)
        self.assertNotIn("M0", txt)
        self.assertIn("git tag -a", txt)

    def test_non_git_team_folder_has_no_crash_or_warnings(self):
        write(self.repo, "docs/TEAM.md", "# Team\n")
        write(self.repo, "docs/handoffs/alice.md", "# Alice\n")
        write(self.repo, "docs/MILESTONES.md", """
            # Milestones
            | # | Milestone | Owner | Owned files / area | Status | Branch | Tag |
            |---|-----------|-------|--------------------|--------|--------|-----|
            | M1 | Setup | `alice` | `src/` | done | `alice/m1` | |
        """)
        r = self.run_json(self.repo)
        self.assertTrue(r["team_mode"])
        self.assertIsNone(r["merged_branch"])
        self.assertEqual(r["untagged_done"], [])
        txt = self.run_text(self.repo)
        self.assertNotIn("Warning:", txt)

    def test_solo_mode_output_unchanged(self):
        work = self.repo / "solo"
        work.mkdir()
        write(work, "docs/HANDOFF.md", "# Handoff\n")
        r = self.run_json(work)
        self.assertFalse(r["team_mode"])
        self.assertNotIn("merged_branch", r)
        self.assertNotIn("untagged_done", r)


# ---------------------------------------------------------------- scripts/install.py
class Installer(Temp):
    def test_local_install_bundles_templates(self):
        dest = self.repo / "skills-out"
        code, out = run_repo_script(INSTALLER, "--dest", str(dest), cwd=ROOT)
        self.assertEqual(code, 0, out)
        for skill in ("agent-coordinator", "project-handoff"):
            self.assertTrue((dest / skill / "SKILL.md").is_file())
            self.assertTrue((dest / skill / "templates" / "AGENTS.md").is_file())
            self.assertTrue((dest / skill / "templates" / "scripts" / "check-handoff.py").is_file())
        self.assertTrue((dest / "agent-coordinator" / "reference" / "upgrade.md").is_file())
        self.assertTrue((dest / "agent-coordinator" / "reference" / "parallel-workers.md").is_file())

    def test_project_flag_and_single_skill(self):
        proj = self.repo / "my-proj"
        proj.mkdir()
        code, out = run_repo_script(INSTALLER, "--project", str(proj), "--skill", "agent-coordinator", cwd=ROOT)
        self.assertEqual(code, 0, out)
        self.assertTrue((proj / ".agents" / "skills" / "agent-coordinator" / "SKILL.md").is_file())
        self.assertFalse((proj / ".agents" / "skills" / "project-handoff").exists())

    def test_dry_run_writes_nothing(self):
        dest = self.repo / "dry-out"
        code, out = run_repo_script(INSTALLER, "--dest", str(dest), "--dry-run", cwd=ROOT)
        self.assertEqual(code, 0, out)
        self.assertIn("Would install", out)
        self.assertFalse(dest.exists())

    def test_zip_install_and_blocks_zip_slip(self):
        good_zip = self.repo / "good.zip"
        with zipfile.ZipFile(good_zip, "w") as zf:
            zf.writestr("agent-coordinator/SKILL.md", "---\nname: agent-coordinator\n---\n")
            zf.writestr("agent-coordinator/templates/AGENTS.md", "# rules\n")
        dest = self.repo / "from-zip"
        code, out = run_repo_script(
            INSTALLER, "--dest", str(dest), "--skill", "agent-coordinator", "--zip-file", str(good_zip), cwd=ROOT
        )
        self.assertEqual(code, 0, out)
        self.assertTrue((dest / "agent-coordinator" / "templates" / "AGENTS.md").is_file())

        bad_zip = self.repo / "bad.zip"
        with zipfile.ZipFile(bad_zip, "w") as zf:
            zf.writestr("../escape.txt", "nope")
        code, out = run_repo_script(
            INSTALLER, "--dest", str(dest), "--skill", "agent-coordinator", "--zip-file", str(bad_zip), cwd=ROOT
        )
        self.assertEqual(code, 1, out)
        self.assertIn("Unsafe zip entry", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
