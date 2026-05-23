# Per-assertion sanity checks (deterministic half of "verifier is also verified")

> Shared design with [[02-judge-calibration]]. This file owns the unified principle and the deterministic side; #2 owns the judge side.

## Principle: the verifier is also verified

Before the verifier is locked, each of its parts must demonstrably discriminate. The current "sanity-check the verifier" step (one bad input, see if anything fails) is the weak version — it can't distinguish "verifier works" from "verifier has a broken assertion hidden behind working ones." The unified version checks each piece, not just the whole.

Two flavors, same principle:

- **Deterministic (this file):** per-assertion counterexample. Run it, confirm *that specific* assertion fires.
- **Subjective ([[02-judge-calibration]]):** known-bad + known-good per rubric. Run the judge, confirm score divergence.

## Problem (deterministic side)

If the verifier has 4 assertions and one is silently always-passing, a single deliberately-wrong output still fails (caught by the other 3), so the bug never surfaces. It only shows up when a real attempt happens to satisfy the other 3 but violate the broken one — exactly when we needed the broken assertion to fire.

## Proposed change

When writing the verifier, the model also writes one counterexample per assertion, in the same planning step. For each (assertion, counterexample) pair, run the verifier and confirm *that assertion* is the one that fires.

If any assertion can't be made to fire under a targeted counterexample, the verifier is broken — stop, surface to user with the specific assertion ("I can't think of an output that violates X without also violating Y — is X well-formed?"). Don't silently skip.

## Resolved

- **Who writes counterexamples:** model, in the same step that writes the verifier. One planning block, no new tool.
- **Cost:** free on the deterministic side (just running code against synthetic input). Subjective side has its own cost — see [[02-judge-calibration]] and [[05-subagent-cost]].
- **Failure semantics:** "verifier broken, can't proceed." Mirrors [[04-json-judge-output]]'s "broken judge mechanism → stop, surface, don't recover."
- **Interacting assertions** (counterexample for X trivially satisfies Y): fine, we only need each assertion to fire *once* under *some* counterexample. Overlap doesn't matter.

## Open questions

- **Phrasing in `SKILL.md`.** Decide during implementation.
- **Bias acknowledgment.** Same model writes verifier and counterexamples → shared blind spots. Acceptable on the deterministic side because code-checked: bias can't help a counterexample pass an assertion that should fail.
