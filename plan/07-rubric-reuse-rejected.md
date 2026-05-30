# Rubric / calibration reuse across runs — considered and REJECTED

**Status: rejected.** Unlike [[00-eval-harness]]–[[06-best-attempt-definition]] (all shipped), this doc records a design that was evaluated and deliberately *not* built. It exists so the next person who hears the same plausible-sounding feedback doesn't have to re-derive why.

## The feedback

> "Cache the rubrics to improve efficiency" — i.e. instead of writing and calibrating a fresh rubric on every run, keep validated rubrics around and reuse them for recurring task shapes (email tone, tweet voice, commit message, haiku), skipping the calibration step.

## Two reuses, opposite risk profiles

The feedback conflates two things:

1. **Reusing rubric *text*** — a library of well-worded rubric drafts you start from. This is reuse of *authoring effort*. Harmless; the skill still calibrates fresh each run. Mildly useful for consistency.
2. **Reusing the *calibration result*** — "this rubric was validated before, skip the bad/good check." This is reuse of *trust*. It is the only version that actually saves cost, and it is the one that must not be built.

The rest of this doc is about #2.

## Why reusing calibration defeats the purpose

1. **It reintroduces "it passed before" — the exact rationalization the skill exists to kill, moved up one level.** The verifier is written fresh and locked per-run precisely because "this looked fine last time" is the failure mode (see [[02-judge-calibration]], which already states calibration is *per-task at runtime, not amortized, because the rubric is fresh per task*). A calibration cache says "trust this judge because a past run trusted it." Same blind spot, one layer up.

2. **Calibration is a property of (rubric × judge model × this specific task), not of the rubric alone.** It drifts on all three axes:
   - *Judge model changes.* A rubric calibrated against one model's reading of the 1–5 anchors scores differently on another. The runtime judge model isn't even pinned (`subagent_type: "general-purpose"` inherits the session model), so this drifts silently between sessions.
   - *The skill evolves.* If `SKILL.md` changes how rubrics are written, how the artifact is presented to the judge, or how thresholds work, a cached rubric is an artifact of a different system — stale in a way that's invisible at runtime.
   - *Task false-match.* The nastiest. "Decline politely" and "decline firmly" look like the same shape to a matcher but want opposite tone scores. A cached rubric on a subtly-different task yields a confident, calibrated-*looking* score that measures the wrong thing — strictly worse than no cache, because the calibration badge is now false assurance.

3. **The cost/benefit is lopsided the wrong way.** Run telemetry (`evals/results/`) shows the calibration calls' *input* is already cached to near-zero by Claude Code's automatic prompt caching (one observed worker row: `cache_read_input_tokens` 216k vs `input_tokens` 20). Caching never discounts *output* tokens or removes a *call*. So reusing calibration saves only a couple of judge *generations* — rounding error — while risking the skill's core guarantee. (The "cache the rubric text to save tokens" reading is therefore already satisfied automatically and is a no-op to "add.")

## The precedent already in the repo

`evals/README.md`'s "when to re-label" rules freeze `labeled.jsonl` and re-validate whenever prompts change, `SKILL.md` changes radically, or the judge model is upgraded. That's the identical staleness problem, solved conservatively. At runtime the skill can't cheaply know "has the skill or judge model changed since this rubric was cached," and the only safe invalidation rule — *recalibrate on any change* — is just calibrating again, which erases the savings. The eval-corpus precedent argues **against** a runtime calibration cache, not for it.

## Decision

- **Do NOT cache or reuse calibration results across runs.** Calibration stays per-run, always. This is recorded as a conceptual invariant in [[CLAUDE.md]].
- **A rubric-*text* template library is the only reuse worth keeping** — and only if inconsistent rubric authoring becomes an observed pain point, not a speculative one. If built, it reuses wording only; the skill must still calibrate fresh every run.

## Revisit if

- Calibration cost becomes a measured bottleneck (it currently isn't — see the telemetry above), **and**
- A safe, cheap staleness-invalidation signal exists (skill version + pinned judge model + exact task-signature match), **and**
- Reuse is gated on a fresh, cheap re-confirmation rather than blind trust.

Absent all three, this stays rejected.
