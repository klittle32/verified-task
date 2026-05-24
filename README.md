# verified-task

A Claude Code skill that does a task **and verifies its own output**: classify the goal, write a checker *before* writing the answer, then iterate until the checker passes — or hit a hard cap and say so honestly.

Use it when you care whether the output actually meets the requirements — not just that it looks plausible. Good fits: code with behavior requirements, text with length or content rules, structured outputs (JSON, CSV), anything where "did this work" has a definable answer. Bad fit: open-ended creative tasks with no checkable criterion (the skill will tell you so and proceed with a clear caveat).

## How to use it

In any Claude Code session, invoke `/verified-task <prompt>`. The skill states its classification, shows its verifier before doing any work, and reports scores at the end.

Examples (each exercises a different path through the loop):

- `/verified-task write a Python function that returns the median of a list, with a docstring under 30 words explaining the algorithm`
  *hybrid — behavior tests + word count + docstring clarity judge*

- `/verified-task draft a 3-sentence email declining a Friday meeting, polite but not apologetic`
  *hybrid — sentence count + no-apology check + tone judge*

- `/verified-task write a tweet under 280 chars announcing a fictional product called "Cloudlift", including a specific number, no marketing buzzwords`
  *hybrid — length + content rules + voice judge*

- `/verified-task output a JSON array of the first 10 prime numbers`
  *deterministic only — parse and compare; no judge spawned*

- `/verified-task write a haiku about a quiet morning`
  *subjective only — judge with 5-7-5 + atmosphere rubric, calibrated before use*

A run ends with one of:

```
Verified: 3/3 behavior tests pass, docstring 27 words, clarity 4/5.
```

…meaning every check fired and passed. Or:

```
Did not verify (3 attempts). Returning attempt 2.

Attempt 1: 1/3 deterministic pass, judge 3/5 [missing: word_count, no_buzzwords]
Attempt 2: 2/3 deterministic pass, judge 4/5 [missing: word_count]
Attempt 3: 2/3 deterministic pass, judge 2/5 [missing: word_count]
```

…meaning the cap was hit; the best attempt (ranked by deterministic count, then judge score, then most-recent) is returned with an honest caveat.

When two consecutive attempts fail the same check, the skill **pauses before burning attempt 3** and asks whether to keep trying, relax the verifier (with a proposed specific change), or abort.

## Why this exists

In normal LLM use, you ask for something and get an answer. Verification — whether the answer actually meets the requirements — is something the human does (or doesn't) after the fact. This skill flips the order: it makes verification the spine of the work, not an afterthought.

The conceptual root is **evals**. An eval is a structured way to measure whether an AI output is good. Most people first meet evals as a development-time tool: you change a prompt, rerun the eval, see if the score went up. But the same machinery works at *runtime* — the agent's "am I done yet?" signal can be the eval itself. That's what this skill operationalizes.

Two patterns do most of the work:

1. **Routed evaluation.** Before doing the work, classify how it will be checked. Some criteria are deterministic (does the function return the right value? does the tweet contain a digit?) and can be verified by code. Others are subjective (is the tone warm? is the docstring clear?) and need an LLM judge. Many real goals are hybrid — the skill runs both and gates on both. Deterministic checks are free, fast, and don't drift; reserve the more expensive judge for the parts code can't capture.

2. **Independent judging.** When an LLM judge is needed, it runs in a *separate subagent* with fresh context. A model grading its own work in the same context is consistently lenient — the same blind spot that caused a flaw will hide it. A fresh subagent that sees only the artifact and the rubric (not the goal, not the reasoning, not the prior attempts) is the cheapest way to get honest scores.

## The loop

1. **Classify** the verification approach: deterministic, subjective, or hybrid.
2. **Write the verifier first** — and verify the verifier. For each deterministic assertion, write a targeted counterexample and confirm *that* assertion fires (a silently-passing assertion is worse than no verifier). For each subjective rubric, calibrate by judging one known-bad and one known-good example, requiring coordinated divergence, before trusting it on real work.
3. **Iterate** up to 3 attempts. Each attempt: do the work, run the verifier(s), record what passed/failed. If the same check fails on attempts 1 and 2, escalate to the user with options (keep trying, relax the verifier, abort) instead of silently burning attempt 3.
4. **Return** the verified output, or — if the cap was hit — the best attempt with an explicit "did not verify: <reason>" caveat. Best is `(deterministic passed DESC, judge score DESC, most_recent)`; the output is a per-attempt summary so the comparison is visible at a glance.

Key invariants:

- The verifier is **locked for the model** once written — it can't quietly fix it mid-loop to paper over a failure. The user *can* authorize a relaxation via the escalation question, but never silently.
- LLM judges always run in a separate subagent. No inline self-judging.
- Cap at 3 iterations. Past that, the goal probably needs human input.

## Project layout

```
verified-task/
├── README.md           # this file — design rationale + how to use
├── CLAUDE.md           # invariants and live-edit notes for Claude Code
├── skill/              # symlinked to ~/.claude/skills/verified-task/
│   └── SKILL.md        # the skill itself (the product)
├── plan/               # per-improvement design docs (#0–#6)
├── evals/              # eval harness — prompts, judge, runner, labeled corpus
│   └── README.md       # how the eval harness works
└── workspace/          # per-run skill workspaces, gitignored
```

The `skill/` directory is symlinked from `~/.claude/skills/verified-task/`, so edits in this project are live for new Claude Code sessions (existing sessions cache the skill list at startup).

## Status

The skill works end-to-end. An eval harness (`evals/`) measures it against 10 prompts × 3 runs and validates a Sonnet 4.6 judge against hand labels; see `evals/README.md`. The seven planned improvements from the original roadmap have all landed — per-item design docs are preserved under `plan/`, and individual commits carry their before/after notes. Future work happens in new plan items rather than this section.
