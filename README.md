# verified-task

A Claude Code skill that executes tasks with built-in verification: classifies the goal, builds the cheapest possible verifier (deterministic checks, an LLM-as-judge subagent, or both), runs the work, and iterates until the verifier passes or a hard cap is hit.

## Layout

- `skill/` — the skill itself. Symlinked to `~/.claude/skills/verified-task/`, so edits here are live in new Claude Code sessions.
- `evals/` — test prompts and assertions for benchmarking changes to the skill. (Created when first eval run is set up.)
- `workspace/` — eval run outputs, organized by iteration. (Created when first run executes.)

## Working on the skill

Edit `skill/SKILL.md` directly. Changes take effect in new sessions; existing sessions cache the skill list at startup.

## Pending improvements

Captured from design discussion — not yet implemented:

1. **Per-assertion sanity checks** — each assertion gets its own counterexample, so silently-broken sub-checks are caught.
2. **Calibrate the judge** — probe with known-bad and known-good before trusting its score on the real output.
3. **Escalation on non-convergence** — if two consecutive attempts fail the same assertion, surface the question to the user rather than burning attempt 3.
4. **JSON for judge output** — replace `key=value` with `{"dim": N, ...}` for reliable parsing.
5. **Acknowledge subagent cost** — ~14k tokens per grade; mention so model uses it deliberately.
6. **Define "best attempt"** for the cap-hit return path.
