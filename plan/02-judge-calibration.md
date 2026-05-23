# Calibrate the judge (subjective half of "verifier is also verified")

> Shared design with [[01-per-assertion-sanity]]. See #1 for the unified principle ("the verifier is also verified"). This file owns the judge side.

## Problem

The skill writes a rubric, spawns a subagent, and trusts the score. But a vague or broken rubric returns plausible-looking numbers that don't actually discriminate good from bad output. No evidence the judge is doing useful work — we just assume it because it returned a digit.

This is the judge-side analogue of the per-assertion sanity check in #1.

## Proposed change

When writing the rubric, the model also writes one obviously-bad example and one obviously-good example for the rubric as a whole. Run the judge on both. Require coordinated score divergence: `all dims bad ≤ 2 AND all dims good ≥ 4`.

If divergence is insufficient, the rubric is broken — stop, surface raw diagnostics ("bad example scored 3, good example scored 4, divergence insufficient"). Don't proceed to do the work.

## Resolved

- **Per-axis vs. whole-rubric calibration:** whole-rubric for v1. One bad example, one good example, scored across all dimensions, single divergence check. Per-axis is more rigorous but multiplies subagent cost linearly with dimension count. If whole-rubric misses broken axes in practice, add per-axis as v2.
- **Where calibration examples come from:** model-generated in the same step that writes the rubric. Same step, no new tool.
- **Divergence threshold:** hardcoded `bad ≤ 2 AND good ≥ 4`. Adaptive thresholds are a knob nobody trusts.
- **Failure semantics:** "judge mechanism broken, can't proceed." Mirrors [[04-json-judge-output]].
- **Subsumption:** calibration replaces the per-rubric verifier sanity check on the subjective side. The deterministic per-assertion sanity check in [[01-per-assertion-sanity]] is unaffected — both layers stay.
- **Cost:** 2 extra subagent calls per rubric per task. Under [[05-subagent-cost]]'s always-subagent rule, a hybrid task with 1 rubric across 3 iterations is `2 (calibration) + 3 (per-iteration judging)` = 5 subagent calls. Calibration is per-task at runtime (not amortized) because the rubric is fresh per task.

## Open questions

- **Bias acknowledgment.** Same model writes rubric and calibration examples → shared blind spots. Risk: model thinks an example is "obviously bad" but it doesn't actually violate the rubric. Mitigation: the judge subagent has fresh context (only sees artifact + rubric, not the writer's reasoning), so the writer's bias can't leak through the score directly. Remaining failure mode is "imperfect calibration examples cause false-fail," which surfaces to user — safe-failure. Accept for v1.
- **Phrasing in `SKILL.md`.** Decide during implementation.
