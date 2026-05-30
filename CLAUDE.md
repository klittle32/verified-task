# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A single Claude Code skill (`verified-task`) plus its design doc. There is no application, no build, no test runner. The "code" is `skill/SKILL.md` — a markdown prompt that the Claude Code harness loads as an invocable skill.

## How to test a change

Edits to `skill/SKILL.md` need to reach `~/.claude/skills/verified-task/SKILL.md` before testing. Open a fresh Claude Code session and run `/verified-task <prompt>` from any directory. Existing sessions cache the skill list at startup and need a restart.

## Conceptual invariants

These are load-bearing for the skill's behavior — preserve them when editing `SKILL.md`:

- **Verifier-first, then locked.** The verifier is written *before* the work and never edited mid-loop to make output pass. If the verifier is wrong, the skill must stop and surface that to the user, not silently patch it.
- **Sanity-check the verifier** by running it against a deliberately-wrong output before the first real attempt. A verifier that always passes is worse than no verifier.
- **Independent judging.** LLM judges always run in a *separate subagent* (via the Agent tool) with fresh context, given only the artifact and the rubric — not the goal, the reasoning, or prior attempts. There is no inline-judge fallback; the cost lever is whether to spawn a judge at all (purely deterministic tasks don't get one).
- **3-iteration cap.** Past that, return the best attempt with an explicit "did not verify: <reason>" — never ship unverified output as if it were verified.
- **Routed evaluation.** Classify deterministic vs. subjective vs. hybrid up front; deterministic checks (code/regex/exit codes) are preferred where they apply because they're free, fast, and don't drift.
- **Calibration is per-run, never cached.** Rubric *calibration results* are never reused across runs — calibration is a property of (rubric × judge model × this specific task) and drifts when any changes. Reusing it reintroduces "it passed before," the exact rationalization the skill exists to defeat. Reusing rubric *text* as a template is fine; reusing the validation that it works is not. Rationale in `plan/07-rubric-reuse-rejected.md`.

## Repo layout

```
README.md          # design rationale + roadmap (the long-form "why")
skill/SKILL.md     # the skill prompt itself — this is the product
evals/             # created when the first eval runs (not yet present)
workspace/         # eval run outputs, gitignored
```

All seven planned improvements from the original roadmap (`#0`–`#6`) have shipped: `#0` (eval harness), `#1` (per-assertion sanity), `#2` (judge calibration), `#3` (escalation on non-convergence), `#4` (JSON judge output), `#5` (drop inline-judge fallback), `#6` (best-attempt definition). Per-item design docs are under `plan/`. Future improvements should be designed as new plan items. `plan/07-rubric-reuse-rejected.md` is the first *rejected*-decision doc (rubric/calibration reuse) — not a shipped improvement; it records why the idea was declined.
