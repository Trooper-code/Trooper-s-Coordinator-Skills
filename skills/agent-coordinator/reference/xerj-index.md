# XERJ index mode

For "Use agent-coordinator. Index `<repo>` with XERJ" / "Adopt `<repo>` for XERJ lookup". The goal: index an existing
local repository (either your own project or a cloned reference repo) into a local **XERJ** node so any MCP-connected
agent (LM Studio, Claude, Antigravity, Hermes, Cursor) can search its code and docs by `file:line` without burning
context on raw `grep` or full-file reads.

**Boundary rule:** XERJ is a **local search layer**, not the source of truth. Committed `docs/` (`HANDOFF.md`,
`MILESTONES.md`, `DECISIONS.md`, `docs/research/INDEX.md`) still own verified project truth, and XERJ's data directory
is never committed to git. **A XERJ hit is a lead, never evidence.** Always verify against the actual file on the branch
before citing `file:line` in a report or research doc.

1. **Get the repo path and pick a `--prefix`.**
   - Confirm the local folder path (if given a GitHub URL, clone it first outside any existing project tree).
   - Derive a short, lowercase, hyphenated `--prefix` slug from the repo name (e.g. `pokered`, `xenia-mod`,
     `coordinator-skills`). **Never** use the shared default `ax` for a named repo — a dedicated prefix keeps indices
     isolated and makes updates or removal safe.

2. **Check the XERJ node and safety first.**
   - Check that the local XERJ node is reachable (`xerj_status` over MCP, or `http://127.0.0.1:9200/`).
   - If it is not running, start it detached with `--data-dir` **outside** every repo you will index (e.g.
     `xerj --detach --insecure --embed-mode neural --data-dir ~/.xerj/data`). Putting `--data-dir` inside an indexed
     folder causes XERJ to index its own storage.
   - Run `xerj_index_budget` (or check the folder layout) before indexing large or mixed folders so you know the size
     and confirm private keys, `.env` files, or unwanted binaries are not swept in.

3. **Index (or cleanly refresh) the repo.**
   - First-time index or incremental refresh:
     ```sh
     xerj --url http://127.0.0.1:9200 autoindex "<repo-path>" --prefix <slug>
     ```
     Re-running `xerj --url http://127.0.0.1:9200 autoindex "<repo-path>" --prefix <slug>` reconciles added, changed,
     and deleted files incrementally using XERJ's resume journal. Pass `--fresh` if XERJ exits 3 with
     `stale-resume-plan` (for example, when a new file or dataset type appears). Keep
     `xerj autoindex remove --prefix <slug>` only for a full reset (read the plan before confirming — **never**
     wildcard-delete indices).
   - Optional live watch for fast-moving code repos:
     ```sh
     xerj --url http://127.0.0.1:9200 autoindex "<repo-path>" --prefix <slug> --no-graph --watch
     ```
     Uses the native OS filesystem watcher (no polling). Trade-off: `--watch` requires `--no-graph`, so knowledge-graph
     edges are not built while watching.

4. **Record an orientation memory so agents know it exists.**
   - Call `xerj_memory_store` (in namespace `default` and/or `<slug>`) with:
     - the repo name and local path,
     - its XERJ `--prefix <slug>` and live index names,
     - a 1–2 sentence summary of what the repo is,
     - the git branch and short commit hash it was indexed at (so agents can tell if the index may be stale).
   - If the repo already has `docs/HANDOFF.md`, optionally record `| XERJ index | <slug> @ <short-sha> |` under
     `## Setup` (or `## Tool versions`) — do not create coordinator scaffolding if the user only asked for XERJ lookup.
     `check-handoff.py` will then print a non-failing staleness note whenever `HEAD` moves past that commit.
   - Check the indexed commit against `git rev-parse --short HEAD` at session start or after a milestone merge, and
     refresh incrementally if code moved.

5. **Verify live lookup before reporting done.**
   - Run `xerj_map` (or `xerj autoindex map --url http://127.0.0.1:9200`) to confirm the `<slug>-*` indices are live.
   - Run at least one real `xerj_search`, `xerj_semantic_search`, or `xerj_def` query against `<slug>-*` and confirm
     it returns real `file:line` hits from the repo.

6. **Reply briefly:** the `--prefix <slug>`, live index names and doc count, git commit indexed, the verification query
   result, and a one-line example prompt the user can paste into LM Studio, Claude, Hermes, or Antigravity to query it.
