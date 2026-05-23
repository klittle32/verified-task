# verified-task

A Claude Code skill that wraps any task with built-in verification: classify the goal, write the cheapest possible verifier first, run the work, and iterate until the verifier passes or a hard cap is hit.

## Why this exists

In normal LLM use, you ask for something and get an answer. Verification — whether the answer actually meets the requirements — is something the human does (or doesn't) after the fact. This skill flips the order: it makes verification the spine of the work, not an afterthought.

The conceptual root is **evals**. An eval is a structured way to measure whether an AI output is good. Most people first meet evals as a development-time tool: you change a prompt, rerun the eval, see if the score went up. But the same machinery works at *runtime* — the agent's "am I done yet?" signal can be the eval itself. That's what this skill operationalizes.

Two patterns do most of the work, both encoded in the skill:

1. **Routed evaluation.** Before doing the work, classify how it will be checked. Some criteria are deterministic (does the function return the right value? does the tweet contain a digit?) and can be verified by code. Others are subjective (is the tone warm? is the docstring clear?) and need an LLM judge. Many real goals are hybrid — the skill runs both and gates on both. Deterministic checks are free, fast, and don't drift; reserve the more expensive judge for the parts code can't capture.

2. **Independent judging.** When an LLM judge is needed, it runs in a *separate subagent* with fresh context. A model grading its own work in the same context is consistently lenient — the same blind spot that caused a flaw will hide it. A fresh subagent that sees only the artifact and the rubric (not the goal, not the reasoning, not the prior attempts) is the cheapest way to get honest scores.

## The loop

1. **Classify** the verification approach: deterministic, subjective, or hybrid.
2. **Write the verifier first** — and sanity-check it by running it against a deliberately-wrong output. If the verifier doesn't reject obvious failures, it's broken; fix it before doing any real work.
3. **Iterate** up to 3 attempts. Each attempt: do the work, run the verifier(s), pass → return, fail → note the specific failure mode, revise, retry.
4. **Return** the verified output with a note on what passed. If the cap was hit without verification, return the best attempt with an explicit "did not verify: <reason>" — never silently ship unverified output as if it were verified.

Key design constraints:

- The verifier is **locked** once written. The work is what changes; never edit the verifier to make output pass.
- Cap at 3 iterations. Past that, the goal probably needs human input.
- For LLM judges, default to a separate subagent. Inline self-judging is a fallback for trivial tasks only, and must be flagged explicitly in the output.

## Project layout

```
verified-task/
├── README.md           # this file
├── skill/              # symlinked to ~/.claude/skills/verified-task/
│   └── SKILL.md        # the skill itself
├── evals/              # test prompts and assertions (created when first eval runs)
└── workspace/          # eval run outputs, by iteration (gitignored)
```

The `skill/` directory is symlinked from `~/.claude/skills/verified-task/`, so edits in this project are live for new Claude Code sessions.

## Using the skill

In any Claude Code session, invoke `/verified-task <prompt>`. Examples that exercise different paths through the loop:

- `/verified-task draft a 3-sentence email declining a Friday meeting, polite but not apologetic`
  *(hybrid: sentence count + Friday mention + tone judge)*
- `/verified-task write a Python function that returns the median of a list, with a docstring under 30 words explaining the algorithm`
  *(hybrid: behavior tests + word count + docstring quality judge)*
- `/verified-task write a tweet under 280 chars announcing a fictional product called "Cloudlift", including a specific number, no marketing buzzwords`
  *(hybrid: length + content rules + voice judge)*

The skill states its classification, shows the verifier before doing any work, and reports scores at the end. Existing Claude Code sessions cache the skill list at startup, so edits to `SKILL.md` are picked up by new sessions.

## Status and roadmap

The skill works end-to-end and has been smoke-tested on email, poem, and tweet tasks. Improvements identified but not yet implemented:

1. **Per-assertion sanity checks** — currently the verifier is sanity-checked with one bad input; each assertion should get its own counterexample so silently-broken sub-checks can't hide behind other failures.
2. **Calibrate the judge** — before trusting a judge's score, probe it with one obvious-bad and one obvious-good example and confirm the scores diverge. Catches broken rubrics before they affect real results.
3. **Escalation on non-convergence** — if two consecutive attempts fail the same assertion, surface the question to the user (is the verifier wrong? is the goal unsatisfiable?) rather than reflexively burning attempt 3.
4. **JSON for judge output** — replace `key=value` with `{"dim": N, ...}` so multi-dimension rubrics can be parsed reliably.
5. **Acknowledge subagent cost** — a subagent grade burns ~14k tokens; one sentence in the skill so the model uses it deliberately, not reflexively.
6. **Define "best attempt"** for the cap-hit return path — currently undefined; should be the one with highest sub-scores or that passed the most assertions.

Once those land, the natural next step is a proper eval loop comparing the current and improved skill versions on 8–10 realistic prompts. That's the only way to tell whether changes actually move the needle or just sound smart.
