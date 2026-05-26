# Cache calibrated rubrics across runs

> Builds on [[02-judge-calibration]] and [[05-subagent-cost]]. #2 says calibration is mandatory before trusting a judge; #5 says judges always cost ~14k tokens each. Together they make calibration the steepest part of the per-task cost curve. This plan amortizes it.

## Problem

[[02-judge-calibration]] requires 2 subagent calls (bad example + good example) before any judge can be trusted. At [[05-subagent-cost]]'s ~14k tokens/call, that's ~28k tokens spent before the first real iteration runs — even when the rubric is one the skill has already calibrated successfully in a prior run.

In practice, users invoke this skill on a small number of repeating task shapes: commit messages, PR descriptions, Discord replies, customer support drafts. Each shape generates a near-identical rubric every time it runs. Re-calibrating from scratch on every invocation is pure waste in steady-state use.

The fix is a content-addressed cache: hash the rubric text, store the calibration result, reuse on subsequent runs when the rubric and judge model both match.

## Proposed change

**Storage:**

```
~/.claude/skills/verified-task/rubric-cache/
  <sha256 of rubric text>.json
```

**Entry format:**

```json
{
  "rubric_text": "<full text>",
  "calibration_bad_example": "<text>",
  "calibration_good_example": "<text>",
  "calibration_bad_scores": {"clarity": 1, "tone": 2},
  "calibration_good_scores": {"clarity": 5, "tone": 4},
  "calibrated_at_iso": "2026-05-25T14:30:00Z",
  "model_id": "claude-sonnet-4-6"
}
```

**Read path (before calibrating):**

1. Compute `sha256(rubric_text)`.
2. Look up `<hash>.json` in cache dir.
3. If hit AND `model_id` matches current judge AND `calibrated_at_iso` < 30 days old AND scores satisfy `bad ≤ 2 AND good ≥ 4`: skip calibration, emit log line:

   ```
   Reusing rubric calibration from 2026-05-12 (model: claude-sonnet-4-6, bad: 1/2, good: 5/4).
   ```

4. Otherwise: calibrate normally, write result to cache on success.

**Write path:** only write on successful calibration (the divergence check from [[02-judge-calibration]] passes). Failed calibrations are not cached — the user is already surfaced to per #2's failure semantics.

## Resolved

- **Hash on text, not intent.** sha256 of the literal rubric string. Trivial rewording invalidates. Acceptable for v1; semantic dedup is a separate problem and probably the wrong one to solve early. If users complain that paraphrased rubrics re-calibrate, revisit.
- **TTL of 30 days.** Long enough to amortize across a project's lifetime, short enough that judge-model drift (Anthropic ships silent improvements within a model version) doesn't poison long-lived cache entries.
- **Model ID is part of the validity check, not the cache key.** Same rubric text → same hash → same file. The `model_id` field inside is checked at read time. Rationale: keeps the cache small and inspectable (one file per rubric text), and means a model upgrade invalidates one file per rubric rather than scattering entries.
- **Global cache, not per-project.** Rubrics for "commit message," "Discord reply," etc. are not project-specific. A global cache maximizes hit rate. Privacy note: rubric text is written to disk; user can purge by deleting the directory. Mention in `SKILL.md`.
- **Store full rubric + examples + scores, not just a "valid" boolean.** Debug value: when a cached calibration is reused and the run goes sideways, the user can `cat` the cache file and see exactly what calibration produced. Storage cost is negligible (~1KB per entry).
- **Failure semantics:** cache miss = calibrate normally. Cache file corrupted/unparseable = treat as miss, calibrate, overwrite. Cache never blocks; worst case is recalibration. Mirrors [[04-json-judge-output]]'s "broken mechanism → fall back, don't poison."
- **Interaction with [[02-judge-calibration]]:** doesn't change the invariant. Calibration still happens; it just happens less often. The judge is still independently validated against known-bad and known-good examples before being trusted on real work — just not re-validated when the same rubric+model has already passed.
- **Cost effect:** under [[05-subagent-cost]]'s accounting, a hybrid task with 1 rubric drops from `2 (calibration) + 3 (per-iteration judging) = 5 subagent calls` to `0 + 3 = 3 calls` on a cache hit. ~40% cost reduction in steady state.

## Open questions

- **Cache eviction.** TTL-only for v1. At 1KB/entry, even a power user with 10k unique rubrics is 10MB on disk — not a real problem. Add LRU only if observed.
- **Silent model drift inside a model_id.** Anthropic may ship behavioral changes within a single model version. TTL caps the damage to 30 days; if users see staleness sooner, shorten the TTL rather than building a more complex invalidation scheme.
- **Cross-machine sharing.** Out of scope. The cache is per-machine, which is fine — calibrations are cheap enough that one calibration per machine per rubric is acceptable.
- **Eval harness interaction.** [[00-eval-harness]] runs many invocations with overlapping rubrics. Cache will mask calibration cost in eval runs, which is desirable for cost measurement but distorts "cold-start cost per task" numbers. Eval harness should expose a `--no-cache` flag for cold measurements.
- **Phrasing in `SKILL.md`.** Decide during implementation. Likely a one-paragraph addition to the calibration section: "Before calibrating, check the cache (`~/.claude/skills/verified-task/rubric-cache/<hash>.json`). If a valid entry exists, skip calibration and log the reuse. Otherwise calibrate and persist on success."
