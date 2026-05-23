# JSON output for the judge

## Problem

Judge output is currently a single digit or `key=value` pairs. Multi-dimension rubrics are fragile to parse: a judge that adds a prose preamble, uses different separators, or shifts key names by one word breaks the parser silently. Seen on smoke tests.

## Proposed change

Judges return JSON, parsed with `json.loads`. Format:

- Single-dimension: `{"score": 4}`
- Multi-dimension: `{"clarity": 4, "tone": 5}`

Always JSON, even when there's only one dimension — the cost of consistency is a few characters; the cost of maintaining two parser paths is recurring bugs.

**Skill judge vs. eval judge:**

- *Skill judge* (the subagent the skill spawns at runtime): emits JSON scores only. No chain-of-thought, no `reasoning` field. Speed and cost matter here — see [[05-subagent-cost]].
- *Eval judge* (the strong-model judge in [[00-eval-harness]]): uses chain-of-thought before emitting JSON. Fidelity matters; runs periodically, not in real workflows.

**Template scope:**

The skill enforces *output shape* — JSON, integer 1-5, threshold language. It does **not** prescribe the rubric content; the 1-5 anchors stay per-task and freeform. Consistent parsing, no restriction on expressiveness.

**Failure handling:**

On parse failure, retry the judge **once** with a stricter reminder. If the second attempt also fails, surface the raw output to the user — don't guess. This mirrors the "verifier is locked" rule: a broken judge mechanism is the user's signal that the rubric needs work, not a transient bug to paper over.

**Eval harness:** track bad-JSON parse failures as a distinct metric, not lumped in with "low score." >5% of runs is a sign the rubric scaffold is broken and needs rework.

## Open questions

- **Versioning.** If we change the template later (key names, scale range, etc.), older eval results aren't directly comparable. Note in a comment near the template; re-baseline when the template changes.
