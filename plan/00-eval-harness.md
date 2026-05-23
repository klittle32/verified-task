# Eval harness (prerequisite for #1–#6)

## Problem

The skill has been smoke-tested on email, poem, and tweet tasks. That's enough to know it runs end-to-end; it's not enough to tell whether any change to the loop makes the skill better or worse. Every improvement in [[01-per-assertion-sanity]] through [[06-best-attempt-definition]] is a hypothesis ("this will catch more silent failures", "this will save tokens", "this will produce more honest cap-hit reports") that needs a before/after measurement to be worth shipping.

Without that, we're choosing changes by how plausible they sound. That's the failure mode the skill itself is designed to prevent — judging quality by vibes instead of by a check.

The README puts the eval loop *after* the six improvements. That's backwards: it means we'd ship six changes with no way to tell which helped, then build the measurement that would have told us. Build the measurement first.

## Proposed change

A small scripted harness that runs the skill against a fixed prompt set and records, per run: the skill's verified/did-not-verify claim, whether that claim agrees with a ground-truth label, token cost, and iteration count.

**Ground truth comes from a strong-model judge**, validated *once* against a corpus of ~30 hand-labeled outputs. After validation, eval passes are fully scripted — no labeling burden on subsequent runs. Runtime use of the skill (`/verified-task` in normal workflows) involves zero human labeling; this section is dev-time only.

**Architecture:**

- `evals/prompts.jsonl` — ~10 prompts across deterministic / subjective / hybrid branches, including deliberately-tricky cases (cheap verifier passes but output is bad; strict verifier wrongly rejects; escalation-required).
- `evals/labeled.jsonl` — ~30 outputs hand-labeled once, used to validate the strong judge.
- `evals/judge.py` — the strong-model judge. Runs on **Sonnet 4.6** (while the skill itself runs on Opus 4.7) with a chain-of-thought scaffold that sees only the artifact + rubric, not the original goal as stated. On every eval run, re-checks itself against `labeled.jsonl`; aborts if agreement drops below threshold.
- `evals/run_eval.py` — drives the skill via the Claude Agent SDK against `prompts.jsonl`, calls the judge on each output, writes results.
- `evals/results/<timestamp>.jsonl` — one row per (prompt, run) tuple.

**Metric.** Headline: verifier-accuracy % (skill's pass/fail call agrees with strong judge). Breakdown: false-pass rate, false-fail rate, mean tokens, mean iterations.

**Stability.** N=3 runs per prompt → ~30 runs per pass.

**Sequencing.** Each of [[01-per-assertion-sanity]] through [[06-best-attempt-definition]] ships with a before/after result from this harness. That's the load-bearing reason for #0.

## Open questions

- **Validation threshold.** What % agreement against hand labels qualifies the judge as "calibrated enough"? 90% feels reasonable for binary labels, but pick deliberately, not by feel. Escalate to cross-family judge if Sonnet can't hit threshold.
- **Re-validation cadence.** Definitely re-run validation when the strong model is upgraded or the prompt set changes. Open: do we re-validate when SKILL.md changes radically enough to shift output distributions? Probably yes, but the trigger is fuzzy.
- **Label granularity.** Binary ("did the output meet the prompt's intent") for v1. Per-assertion would be more diagnostic but ~doubles labeling cost.
- **Bootstrap.** The ~30 hand-labeled outputs come from running the *current* SKILL.md against the prompt set three times. That fixes the labeled corpus to today's skill behavior — fine for now, but if SKILL.md drifts a lot we may want to refresh.
