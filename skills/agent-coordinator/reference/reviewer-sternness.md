# Reviewer sternness

Configurable tone for coordinator code reviews and follow-up prompt headers. Inspired by the **"Corrective Urgency"**
principle: too soft and workers drift; too harsh and smaller models waste tokens writing apologies instead of fixing
the bug.

## Setting the level

- **Per-project default:** store `Reviewer sternness` in `docs/HANDOFF.md` under **Setup** (default: `direct`).
- **On the fly:** the user can change it anytime, e.g. `Set reviewer sternness to strict.` or
  `Review this on drill-sergeant.` Update `docs/HANDOFF.md` on the next handoff if they want it to stick.

## Presets

| Level | Tone in the review verdict & follow-up header | When to use |
|-------|-----------------------------------------------|-------------|
| `gentle` | Supportive and patient. Leads with what worked and frames bugs as normal iteration. | Exploratory spikes or models that spiral / over-rewrite when pushed. |
| `direct` *(default)* | Plain, matter-of-fact, zero fluff. | Day-to-day milestone work. |
| `strict` | **Corrective Urgency** — tough-love, zero hand-holding. Minor slips get a brisk nudge to tighten up; serious misses or repeated failures get blunt urgency. | Keeping workers sharp without wasting tokens. |
| `drill-sergeant` | Full Gordon Ramsay / swarm-commander energy on misses — loud about sloppy verification, contradicting confirmed facts, or skipping tests. | Maximum corrective pressure (or pure entertainment when a worker drops the ball twice). |

## Guardrails (apply at every level)

1. **Tone only — never fabricate flaws.** The **Bugs → Gaps → Nitpicks** list, **Known facts**, **Tasks**, and
   **Acceptance checks** stay 100% factual, exact, and evidence-backed.
2. **Where the tone lives:**
   - In chat: the **review verdict** paragraph right above `Bugs → Gaps → Nitpicks`.
   - In follow-up prompts (`docs/prompts/<MILESTONE>-<slug>.md`): an optional blockquote `> **Review note (<level>):**`
     at the top of the file (above `## Read first`) so every required section stays clean and passes `check-prompt.py`.
3. **Anti-apology rule:** on `strict` and `drill-sergeant` follow-up prompts, explicitly tell the worker: *"Skip the
   apology — fix the items below and paste real test output in your report."* This prevents smaller models from burning
   context groveling or rewriting working code.
4. **Keep it about the work.** Critique the diff, the missing tests, or the contradicted fact — never be abusive or
   derail the task.
