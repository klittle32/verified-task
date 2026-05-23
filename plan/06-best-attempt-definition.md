# Define "best attempt" for the cap-hit path

## Problem

The skill says: if 3 attempts fail to verify, return the *best attempt* with an explicit "did not verify" note. "Best" is undefined today — the model picks arbitrarily, usually the last attempt, on the implicit (and not always true) assumption that attempts improve monotonically.

## Proposed change

**Ranking rule:** lexicographic — `(deterministic_assertions_passed DESC, judge_score DESC, most_recent)`.

- Deterministic count dominates because it's objective.
- Judge score breaks subjective ties because it's the next-most-trustworthy signal (especially after [[02-judge-calibration]]).
- Most-recent is the final tiebreaker — simplest defensible default; encodes the assumption that later attempts incorporate feedback from earlier failures. If eval shows non-monotonic improvement is common, revisit.

**Cap-hit output format:** per-attempt summary, not per-assertion grid.

```
Did not verify (3 attempts). Returning attempt 2.

Attempt 1: 1/3 deterministic pass, judge 3/5 [missing: word_count, no_buzzwords]
Attempt 2: 2/3 deterministic pass, judge 4/5 [missing: word_count]
Attempt 3: 2/3 deterministic pass, judge 2/5 [missing: word_count]
```

Scales to any number of assertions; reader sees the comparison at a glance.

**Strict mode / "all checks must pass":** always surface the best attempt with the `did not verify: <reason>` caveat. The caveat is the contract. Never hide the output — surfacing costs nothing and lets the user decide whether to use it.

## Resolved

- **Tiebreak on both axes:** most-recent.
- **Output format:** per-attempt one-liner with missing-assertion names.
- **Strict mode:** always surface best attempt + caveat.

## Open questions

None blocking implementation. The mid-loop verifier-change semantics ("what if escalation in [[03-non-convergence-escalation]] causes the verifier to relax — do we re-grade prior attempts under the new verifier?") belong to #3 and will be settled there.
