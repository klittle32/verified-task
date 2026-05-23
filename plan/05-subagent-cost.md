# Acknowledge subagent cost (and remove the inline-judge escape hatch)

## Problem

The skill defaults to spawning a subagent for any LLM judge, which is load-bearing for the "independent judging" invariant. But:

1. The skill doesn't currently flag the cost (~14k tokens per grade), so the model reaches for a judge reflexively — even on tasks where the deterministic checks already carry the load.
2. The current `SKILL.md` allows inline self-judging "for trivial tasks only" as a soft fallback. In practice this becomes a vague escape hatch the model uses whenever convenient — the same rationalization failure mode the skill is designed to prevent in user work.

## Proposed change

Two changes to `SKILL.md`:

1. **Remove the inline-judge fallback entirely.** Any LLM judge runs in a subagent, full stop. No "trivial task" exception. The independence invariant is too important to soften with vague guidance.

2. **Reframe the cost lever from "subagent vs. inline" to "judge or no judge."** The right question is whether a subjective dimension exists that deterministic checks can't capture. If yes, subagent judge. If no, no judge at all — don't add a subjective layer just to feel thorough.

In practice this means the classifier step (deterministic / subjective / hybrid) becomes load-bearing for cost too: classifying *deterministic* must mean "no judge spawned," not "judge with a permissive rubric."

Add a one-line cost figure (replaced with a real measurement once [[00-eval-harness]] runs telemetry — `≈14k` is currently a memory).

## Resolved

- **"Real work" heuristic for inline judging:** N/A — inline judging removed.
- **Knob (`--inline-judge`):** rejected. Vague escape hatches become footguns.
- **Measurement of actual cost:** deferred to [[00-eval-harness]]; not blocking. Replace `≈14k` with the measured number once available.
- **Interaction with [[02-judge-calibration]]:** noted there — calibration likely obviates the separate verifier sanity check, bringing per-task overhead from ~6 subagent calls to ~5.

## Open questions

- **Migration of existing `SKILL.md` language.** The current file has "Inline self-judging is a fallback for trivial tasks only, and must be flagged explicitly in the output" in two places (steps section + rules section). Both come out. Also update [[CLAUDE.md]] which currently restates the fallback as an invariant — needs to change to "always subagent."
