# Profile: Google Antigravity

Status of these facts as of 2026-11: rules loading, skill discovery, and subagent/workspace orchestration are
**confirmed** against [Antigravity's rules docs](https://antigravity.google/docs/rules) and Antigravity's built-in
customization/orchestration specs; items explicitly marked **unverified** remain unverified.

---

## Agent-specific constraints: Antigravity

**How it loads rules and skills.**
- Antigravity reads `AGENTS.md` and `GEMINI.md` from the workspace folder and every parent up to the repo root, plus
  `.agents/rules/*.md` (confirmed). This file is loaded automatically, and no pointer file is needed.
- Skills are discovered from `<project>/.agents/skills/<name>/SKILL.md` (workspace) and
  `~/.gemini/config/skills/<name>/SKILL.md` (global) (confirmed).
- If a `GEMINI.md` exists too, keep it from contradicting this file. Reported (unverified): `GEMINI.md` wins when
  the two conflict.
- Rule files in `.agents/rules/` need YAML frontmatter with a `trigger` (confirmed). `AGENTS.md` doesn't.
- Reported (unverified): a 12,000-character limit per rule file. Keep this file well under it.

**Coordinator + Worker orchestration (same app).**
- Antigravity can act as **both** the coordinator (main chat) and the worker (via `invoke_subagent` with
  `Workspace: "share"` or `"branch"` for isolated git worktrees/clones, and `Model: "flash"` by default for grunt
  work).
- **Single worker is the default.** Spawn **one** worker subagent per task unless the user explicitly asks to tackle it
  with a swarm or parallel workers (e.g. invokes `/swarm` or says "use a swarm" / "run parallel workers"). Never
  auto-spawn a swarm or multiple subagents on your own.
- Because Antigravity auto-loads `AGENTS.md` and global skills in every conversation:
  - A **coordinator** chat follows the Role gate at the top of `AGENTS.md` and ignores worker-only restrictions.
  - A **worker** subagent must stay in worker mode and **must not** load `agent-coordinator` or `project-handoff`.

**Tools.** Use these when they fit, and say which one you used in your report:
- Process skills (e.g. superpowers): `systematic-debugging` before any fix, `test-driven-development` for new
  code, `verification-before-completion` before reporting done.
- Reverse-engineering or analysis MCP toolkits (decompilers, static analysis): for disassembly, xrefs, struct
  layouts. Their output is **unverified** until proven by emulation, a test or a real run.
- Multi-agent / `/swarm` / `run_workflow` modes: **explicit opt-in only** — use only when the user explicitly asks to
  tackle the task with a swarm or parallel workers (or invoked `/swarm`). Never auto-spawn them for a normal milestone,
  linear trace, or small fix; they burn quota fast.

**Permission limits.**
- High-privilege tools (debuggers, process attach, shell): read-only on game files, and never attach to the user's
  real runtime install. Work on copies.
- No network calls to live game or online services.

**Quirks.**
- Long runs can drift from the prompt. Re-read your prompt's Goal and Stop conditions before writing the report.
- Commit the report on your branch (and push if a remote is configured). Don't only paste it in chat: the
  coordinator reads it from the branch.
