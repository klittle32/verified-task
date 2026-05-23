# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A single Claude Code skill (`verified-task`) plus its design doc. There is no application, no build, no test runner. The "code" is `skill/SKILL.md` — a markdown prompt that the Claude Code harness loads as an invocable skill.

## How edits become live

`skill/` is symlinked from `~/.claude/skills/verified-task/`, so saving `skill/SKILL.md` makes the change available to any **new** Claude Code session. Existing sessions cache the skill list at startup and will not see edits until restarted. There is nothing to compile, install, or reload.

To test a change: open a fresh Claude Code session and run `/verified-task <prompt>` from any directory.

## Conceptual invariants

These are load-bearing for the skill's behavior — preserve them when editing `SKILL.md`:

- **Verifier-first, then locked.** The verifier is written *before* the work and never edited mid-loop to make output pass. If the verifier is wrong, the skill must stop and surface that to the user, not silently patch it.
- **Sanity-check the verifier** by running it against a deliberately-wrong output before the first real attempt. A verifier that always passes is worse than no verifier.
- **Independent judging.** LLM judges always run in a *separate subagent* (via the Agent tool) with fresh context, given only the artifact and the rubric — not the goal, the reasoning, or prior attempts. There is no inline-judge fallback; the cost lever is whether to spawn a judge at all (purely deterministic tasks don't get one).
- **3-iteration cap.** Past that, return the best attempt with an explicit "did not verify: <reason>" — never ship unverified output as if it were verified.
- **Routed evaluation.** Classify deterministic vs. subjective vs. hybrid up front; deterministic checks (code/regex/exit codes) are preferred where they apply because they're free, fast, and don't drift.

## Repo layout

```
README.md          # design rationale + roadmap (the long-form "why")
skill/SKILL.md     # the skill prompt itself — this is the product
evals/             # created when the first eval runs (not yet present)
workspace/         # eval run outputs, gitignored
```

`README.md` documents known-but-unimplemented improvements in its "Status and roadmap" section (only `#3` escalation on non-convergence remains). When working on an improvement, check that section first and update it as items land. Per-item design docs live under `plan/`. Shipped items: `#0` (eval harness), `#1` (per-assertion sanity), `#2` (judge calibration), `#4` (JSON judge output), `#5` (drop inline-judge fallback), `#6` (best-attempt definition).
