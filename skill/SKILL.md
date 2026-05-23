---
name: verified-task
description: |
  Execute a task with automated verification. Classifies the goal, builds the cheapest possible verifier (deterministic test, regex/command check, LLM judge, or a hybrid of these), runs the work, and iterates until the verifier passes or a hard cap is hit. Use when a task has a checkable success criterion and you want confidence the output actually meets it — e.g. "write a function that does X", "draft a 3-sentence email", "summarize this in under 100 words and keep a warm tone", "produce JSON matching this schema".
---

# verified-task

Do a task with built-in verification. Classify how the goal should be checked, write the verifier *before* doing the work, then iterate until it passes.

## Steps (in order)

### 1. Classify the verifier type

Read the user's goal. Pick one:

- **deterministic** — exact outputs, structured data, function behavior, file contents, regex-checkable patterns, length/count limits, schema validation, command exit codes
- **subjective** — tone, clarity, conciseness, aesthetic judgment, "is this good", "does this explain X well"
- **hybrid** — both apply (most real goals are this)

State the classification briefly so the user can correct you if it's wrong.

### 2. Write the verifier BEFORE doing the work

**Deterministic verifier:** write the check as code or a one-line command (`pytest`, `grep`, `jq`, `wc`, `jsonschema`, etc.). Then **sanity-check every assertion**, not just the verifier as a whole: for *each* assertion, write a targeted counterexample — an output that should make *that specific* assertion fire — and run the verifier against it to confirm the right assertion is what fails. Overlap is fine; each assertion only needs to fire *once* under *some* counterexample. If you can't construct a counterexample that targets a given assertion, that assertion is probably vacuous or redundant — stop and surface to the user (`"I can't think of an output that violates assertion X — is it well-formed?"`). Do not silently skip. A whole-verifier check (one bad input, see if anything fails) is the weak version: a silently always-passing assertion will hide behind the working ones until the trap springs on a real attempt — exactly when you needed it to fire.

**LLM judge:** write a rubric prompt with explicit 1-5 anchors (what does a 1 look like, what does a 5 look like). The judge must return only a JSON object — `{"score": N}` for a single dimension, or `{"dim1": N1, "dim2": N2}` (one key per rubric dimension) for multi-dimension rubrics — with no surrounding text. Parse it back with `json.loads` or equivalent; do not regex out digits. If parsing fails, retry the subagent once with the same input; if the second attempt also fails, do NOT assume pass — surface the raw output to the user with a "judge output unparseable" note. Default threshold: 4+.

**Spawn a separate subagent to grade — always, no exceptions.** Use the Agent tool (typically `subagent_type: "general-purpose"`) and pass the judge ONLY:
  - the artifact to be graded
  - the rubric and required output format

Do NOT pass the original goal in a leading way, your reasoning, or your prior attempts. The judge should grade the artifact, not the journey. A fresh context is what makes the judge honest — self-judging in the worker's context is consistently lenient, because the same blind spot that produced a flaw also hides it.

**Calibrate the rubric** before using it on real work. Write one *obviously-bad* and one *obviously-good* example for the rubric as a whole. Spawn the judge on each (two subagent calls, same protocol as above). Require coordinated divergence: **all dimensions ≤ 2 on the bad example AND all dimensions ≥ 4 on the good example.** If the scores collide (bad scored 3, good scored 4, etc.), the rubric is broken — stop and surface the raw scores to the user. Don't proceed with an uncalibrated judge. A plausible-looking digit from a vague rubric is not evidence the judge is doing useful work.

A subagent grade burns ~14k tokens. A hybrid task with one rubric across 3 iterations spends ~5 subagent calls per rubric (2 calibration + up to 3 per-iteration grading). That's the real cost lever — not "subagent vs. inline" (inline is gone) but **judge or no judge.** If a subjective dimension exists that deterministic checks can't capture, spawn the judge. If not, no judge — don't add a permissive subjective layer just to feel thorough. Classifying a task as `deterministic` means *no judge spawned*, not "judge with a permissive rubric."

**Hybrid:** write both. Require both to pass.

State the verifier explicitly to the user so they can see what "done" means before you start working.

### 3. Iterate

Up to 3 attempts:

1. Produce output (or revise based on the previous failure)
2. Run the verifier(s)
3. All pass → return
4. Any fail → record this attempt's score (deterministic assertions passed, judge score per dimension, names of any missing assertions), note the failure mode, revise, retry

Keep the per-attempt records — they're the input to the cap-hit ranking below.

**Escalate after attempt 2 if the same check failed both times.** Before producing attempt 3, check whether any specific assertion (by ID, e.g. `A4`) or rubric dimension (by name, e.g. `clarity`) appears as a failure in *both* attempt 1 and attempt 2. Matching is cause-independent — it's the same check that fired, not necessarily the same cause. If found, do NOT silently consume attempt 3. Pause and ask the user:

```
After 2 attempts, the same check failed both times:
  - Attempt 1: <check> failed (<specific cause>)
  - Attempt 2: <check> failed (<specific cause>)

Options:
  (a) keep trying (consume attempt 3)
  (b) relax the verifier — propose: <specific change you'd recommend>
  (c) abort and return the best attempt so far
```

End your turn after asking and wait for the user's response. If they pick (a), proceed with attempt 3 normally. If (c), skip to step 4 (Return) with the cap-hit path. If (b), apply their relaxation, **re-grade every prior attempt under the new verifier** (deterministic re-runs are free; subjective re-grades cost subagent calls per attempt — the user's authorization implicitly covers that cost), then continue to attempt 3.

### 4. Return

- **Pass:** the result plus a one-line note ("verified: 3/3 tests pass + judge 4/5")
- **Cap hit:** return the *best attempt* with an explicit "did not verify: <reason>" caveat — never silently return unverified output as if it were verified. Best is defined lexicographically: `(deterministic assertions passed DESC, judge score DESC, most_recent)`. Deterministic count dominates because it's objective; judge score breaks subjective ties (especially after rubric calibration); most-recent is the final tiebreaker, encoding the assumption that later attempts incorporate earlier feedback.

  Output a per-attempt summary so the user can see the comparison at a glance:

  ```
  Did not verify (3 attempts). Returning attempt 2.

  Attempt 1: 1/3 deterministic pass, judge 3/5 [missing: word_count, no_buzzwords]
  Attempt 2: 2/3 deterministic pass, judge 4/5 [missing: word_count]
  Attempt 3: 2/3 deterministic pass, judge 2/5 [missing: word_count]
  ```

  The caveat is the contract — surface the best attempt even in strict mode. Never hide the output; the user decides whether to use it.

## Rules

- The verifier is **locked for the model** once written — never edit it to make the output pass. If the verifier is wrong, stop and tell the user; don't quietly fix it mid-loop. The user *can* authorize a relaxation via the escalation question above; if they do, acknowledge it explicitly in the final output ("verified after user relaxed assertion X") and re-grade prior attempts under the new verifier so the best-attempt ranking stays fair.
- Cap at 3 iterations. No exceptions. If 3 isn't enough, the goal probably needs human input.
- Prefer deterministic verifiers when possible — they're free, fast, and don't drift between runs.
- If no verifier can reasonably be written (truly subjective goal with no rubric), say so explicitly and proceed with a clear caveat. Don't fake verification.
- LLM judges always run in a separate subagent. There is no inline-judge fallback — the cost lever is "judge or no judge," not "subagent vs. inline."

## Example walkthrough

Goal: *"write a Python function that returns the median of a list, with a docstring under 30 words explaining the algorithm"*

**Classify:** hybrid — correctness + word count are deterministic; "explains the algorithm" is subjective.

**Verifier:**

```python
# test_median.py
from solution import median
assert median([1,2,3]) == 2
assert median([1,2,3,4]) == 2.5
assert median([5]) == 5
doc = median.__doc__ or ""
assert len(doc.split()) <= 30, f"docstring too long: {len(doc.split())} words"
```

Plus judge — spawned as a separate subagent via the Agent tool, passed only the function code and this rubric:

> *"You are grading a Python docstring. Rate 1-5: does this docstring clearly explain how the median is computed? 1 = missing or misleading, 3 = vague but not wrong, 5 = clear and accurate. Respond with exactly `{"score": N}` where N is an integer 1-5. No other text."*

Threshold 4.

**Sanity-check (per assertion):** for each of the 4 assertions, write a targeted counterexample — a broken `lst[0]` stub trips the behavior assertions one by one; a 40-word docstring trips the length assertion (with a correct function so the behavior assertions pass). Run each; confirm the *right* assertion fails. ✓ all 4 assertions discriminate.

**Calibrate the rubric:** spawn the judge on a known-bad docstring (`"Returns thing."`) → `{"score": 1}` ✓; and on a known-good one (`"Sorts the input and returns the middle value, averaging the two middle values when the length is even."`) → `{"score": 5}` ✓. Divergence good; rubric locked.

**Iterate:**
- Attempt 1: 38-word docstring → fails word count
- Attempt 2: 27-word docstring → all tests pass, judge returns `{"score": 4}` → ✓

**Return:** *"Verified: 3/3 behavior tests pass, docstring 27 words, clarity 4/5."* + the code.
