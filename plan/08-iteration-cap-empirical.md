# Justify (or change) the 3-iteration cap with eval data

> Builds on [[00-eval-harness]] (the measurement tool) and [[06-best-attempt-definition]] (the cap-hit path that fires when this cap is reached). [[03-non-convergence-escalation]] is unaffected — escalation still fires after attempt 2, regardless of cap.

## Problem

The 3-attempt cap is presented as a load-bearing invariant in `SKILL.md` ("Cap at 3 iterations. No exceptions.") and `CLAUDE.md`. It has no empirical justification — it was chosen by designer intuition early in the skill's life and never re-examined.

This could be right, conservative, or wrong:

- **Right:** verified-rate plateaus by attempt 3; attempts 4+ add cost without adding pass rate. Cap is well-placed.
- **Conservative:** verified-rate keeps climbing meaningfully through attempt 5 or 6. We're shipping "did not verify" outputs that another 1-2 attempts would have converted.
- **Wrong shape:** verified-rate depends on classification (deterministic vs. subjective vs. hybrid). A single cap is the wrong abstraction — some shapes plateau at 2, others at 6.

We can't tell which without running the eval harness at varying caps and looking at the curve.

## Proposed change

**Run the existing eval harness at `cap ∈ {3, 5, 7}` against the current 10-prompt set, N=3 runs each.** Measure:

1. **Verified rate by cap.** Per-classification and pooled. Does the curve plateau, keep climbing, or diverge by classification?
2. **Cost per verified output by cap.** `total_tokens / count_verified`. At what point does the marginal cost of one more attempt exceed its marginal conversion value?
3. **Attempt-N differentiation.** Pick 5 cap-hit runs from cap=7 and inspect attempts 4-7 by hand. Are they materially different from attempt 3, or just rewording? If the latter, the cap isn't the bottleneck — revision-prompt quality is.

**Decide based on the curve shape:**

- **Plateau at 3** → keep cap=3, add a one-line citation in the README ("3 chosen empirically; verified-rate plateaus at attempt 3 across [corpus]").
- **Plateau at 5** → bump default to 5. Update `SKILL.md`, `CLAUDE.md`, and README. Cite the data.
- **Climbing but cost balloons** → keep default at 3, expose `--cap N` override for hard cases. Most likely outcome.
- **Divergent by classification** → per-classification defaults (e.g., deterministic=3, hybrid=5, subjective=5). Higher complexity; only adopt if the data is clear.

## Resolved

- **Test corpus:** existing `evals/prompts.jsonl` (10 prompts × 3 runs). Small but adequate for plateau detection on a single skill change. If results are ambiguous, expand the corpus before drawing conclusions.
- **Judge:** same validated Sonnet-4.6 judge from [[00-eval-harness]]. No new judge work needed; the existing `labeled.jsonl` corpus still validates it.
- **Cost budget:** full pass at cap=7 ≈ 2.3× the cap=3 baseline. ~$23 for the skill side + $0.50 for the judge. One-time spend; acceptable.
- **Interaction with [[06-best-attempt-definition]]:** unaffected. Best-attempt ranking is `(deterministic DESC, judge DESC, most_recent)` at any cap.
- **Interaction with [[03-non-convergence-escalation]]:** unaffected. Escalation still fires after attempt 2. At higher caps, the user's "(a) keep trying" choice consumes attempts 3 through N rather than just attempt 3 — phrasing in the escalation prompt may need a minor tweak ("consume remaining attempts" rather than "consume attempt 3").
- **Interaction with [[07-rubric-cache]]:** the cache masks calibration cost in repeated runs, so cost measurements at varying caps should be taken with `--no-cache` to avoid biasing toward "more attempts looks cheap because calibration is reused."
- **Don't ship a number change off one eval pass.** If the data suggests cap=5 is better, ship the `--cap` flag with the default still at 3 and let real usage validate before changing the default. The risk of regressing existing users on an unmeasured corpus is higher than the cost of leaving them on cap=3 a bit longer.

## Open questions

- **Does the 10-prompt corpus generalize?** Small sample, narrow categories. Mitigation: ship the empirical work as "data on this corpus" rather than "true plateau for all tasks." Users with different task distributions can re-run.
- **Per-classification cap.** Worth doing if the data is clear, not worth doing if it's noisy. Defer the call to post-eval inspection.
- **Diff-aware revision prompt.** Adjacent improvement: between attempts, give the model a more structured "here's what failed and why, by your own rubric anchors" prompt instead of a generic "fix it." If attempt-N differentiation analysis (step 3 above) shows attempts 4-7 are mostly rewording, the bottleneck isn't iteration count — it's revision quality. That becomes its own plan item.
- **Whether to drop the "no exceptions" framing.** Currently `SKILL.md` says "Cap at 3 iterations. No exceptions." If the cap becomes tunable, that phrasing changes to "Cap at N iterations (default 3, override with --cap)." The invariant is no longer "3" — it's "some finite cap, surfaced honestly when hit." That's the actual load-bearing rule; 3 was always just a parameter.
- **Phrasing in `SKILL.md`.** Decide during implementation. If tunable, add `--cap N` flag parsing; if not, add the empirical citation.
