# Why the iteration cap is 3 — origin, rationale, and what the data says

**Status: decision held (cap stays at 3), now consciously rather than by inheritance.** This doc records *how* we arrived at 3, what actually justifies it, and the honest limits of that justification — so the number is a held decision, not an unexamined constant. Companion to [[03-non-convergence-escalation]] (which governs *when* an attempt is spent) and [[06-best-attempt-definition]] (which governs *what* is returned when the cap is hit).

## The question

How did we decide the skill gets 3 attempts before it returns a best-effort "did not verify"? Why 3 and not 2 or 5?

## Honest origin: inherited, not derived

`3` was present in the **first scaffold commit** (`38badaa`), with wording nearly identical to today's: *"Cap at 3 iterations. No exceptions. If 3 isn't enough, the goal probably needs human input."* No plan doc ever argued for 3 specifically — `#3` and `#6` both take it as given and build around it. There is no "we tested 2 vs 3 vs 5 and 3 won" history.

The likely anchor is in `README.md`'s own comparison table: **Anthropic's Managed Agents Outcomes API defaults to 3 iterations** ("3 default"), and the README frames verified-task as "the Claude Code-native version of the same idea" ("3 hard"). So 3 was almost certainly **matched to the Outcomes convention** — a reasonable default to inherit, but a convention, not a measured optimum.

## Reconstructable rationale (why 3 holds up)

Even though it wasn't derived, the logic is coherent:

1. **It's a circuit-breaker, not a budget to spend.** The stated philosophy — "if 3 isn't enough, the goal probably needs human input" — makes the cap's job to stop the model grinding indefinitely and hand back to a human, not to be exhausted. 3 buys: attempt 1 (first try), attempt 2 (one revision against feedback), attempt 3 (one more).

2. **It interacts with escalation ([[03-non-convergence-escalation]]), which is the real story.** Escalation fires after attempt 2 *only if the same check failed both times*. So:
   - Stuck on the same check twice → the user is asked before attempt 3 is spent. **Effective autonomous budget is 2.**
   - Different checks failing each round (progress on a moving target) → no escalation, attempt 3 proceeds. **This is the actual justification for a 3rd autonomous attempt** rather than capping at 2: it exists for the "improving but not done" case, not the "banging on the same wall" case.

3. **Cost ceiling.** Per [[02-judge-calibration]]/[[05-subagent-cost]], each iteration on a hybrid task adds a subagent judge call (~14k tokens). 3 bounds worst-case spend linearly. Supporting reason, not the origin.

## What the data says

Last full eval pass (`evals/results/20260524T001543Z.judged.jsonl` — 30 runs, 10 prompts × 3):

- **29/30 verified on attempt 1.** Exactly **1 run reached attempt 2.** **Nothing reached attempt 3.**
- The independent judge scored all 30 deliverables "meets."
- The lone `did_not_verify` was `det-primes-json` — an easy task, likely a claim-classifier artifact (commit `113a881` fixed exactly that bug), so not load-bearing evidence.

**Reading:** in this corpus the cap of 3 was *never the binding constraint* — it is slack, not a limit. This cuts both ways and is the key caveat: we have **zero** cases where attempt 3 was the one that succeeded, so the data **cannot** claim 3 is "tuned." It is equally consistent with "2 would have sufficed for these prompts" and "3 is a harmless ceiling." The corpus is small and sits in the skill's sweet spot; it does not stress the iteration loop and cannot speak to whether genuinely hard tasks would benefit from 4–5.

## Decision

**Keep the cap at 3**, now as a consciously-held default:
- It is defensible as a circuit-breaker, and the effective autonomous budget is really ~2 (escalation handles the stuck case), with the 3rd attempt reserved for the still-making-progress case.
- It is **explicitly acknowledged as untested as a tuning parameter.** We are not claiming 3 is optimal — only that it is a sound default and the data shows no pressure to change it.

## How to turn 3 into a data-backed number (if/when we want to)

Add prompts to `evals/prompts.jsonl` that genuinely **force multiple revisions** (conflicting constraints, tight tolerances, drafts that reliably miss on the first pass), then inspect the *verified-at-attempt-N* distribution:

- Most successes by attempt 2 → 3 is fine as slack; consider lowering to 2 and leaning harder on escalation.
- A real tail succeeding at attempt 3 → 3 is justified; check whether 4 would catch more.
- Anything succeeding only at 4+ → the cap is too low for that task class.

The current corpus literally cannot exercise this question — it never reaches the loop's later attempts. Until iteration-forcing prompts exist, 3 remains a held default, not a measured one.
