# Escalate on non-convergence

## Problem

The skill burns all 3 attempts even when attempts 1 and 2 fail the same assertion the same way. In that pattern, attempt 3 is unlikely to help — and the user could probably unstick the loop in seconds ("oh, drop the buzzword check, 'innovative' is fine") if asked. We're using attempts as a substitute for asking a question we should be asking.

## Proposed change

After attempt 2, if any check (deterministic assertion or rubric dimension below threshold) failed in both attempts, pause and surface a structured question to the user before consuming attempt 3.

**Same-failure definition:** exact assertion ID (deterministic) or exact rubric dimension below threshold (subjective). The *cause* doesn't need to match — just the failing check. Coarser matching is intentional; we want escalation to fire on stuck patterns, not require careful matching.

**Question template:**

```
After 2 attempts, the same check failed both times:
  - Attempt 1: <assertion / dimension> failed (<specific cause>)
  - Attempt 2: <assertion / dimension> failed (<specific cause>)

Options:
  (a) keep trying (consume attempt 3)
  (b) relax the verifier: <propose specific change>
  (c) abort and return best attempt
```

**Verifier locking rule, refined:** the invariant ("verifier is locked once written") was always about the *model* — preventing it from quietly rewriting to paper over its own failures. The user explicitly authorizing a relaxation is a different action.

- **Rule: the model cannot edit the verifier mid-loop. The user can, via option (b), with explicit acknowledgment in the output** ("Returning attempt 3; verified after user relaxed assertion X").
- When the user relaxes mid-loop, **re-grade all prior attempts under the new verifier.** Deterministic re-grading is free (re-run the code). Subjective relaxation requires re-judging prior artifacts via subagent calls under [[05-subagent-cost]]'s always-subagent rule — the user's authorization of the relaxation implicitly authorizes that cost.
- After re-grading, the best-attempt ranking from [[06-best-attempt-definition]] applies normally.

## Resolved

- **Same-failure matching:** exact assertion ID / rubric dimension. Cause-independent.
- **Headless / autonomous concern:** dropped. The skill always runs inside a Claude Code conversation; escalation = ask, wait for next turn. Subagent contexts pass the question to the calling agent.
- **Verifier-locking refinement:** model can't, user can with acknowledgment.
- **Mid-loop verifier-change semantics:** re-grade prior attempts under the new verifier.

## Open questions

- **Phrasing in `SKILL.md`.** Decide during implementation.
