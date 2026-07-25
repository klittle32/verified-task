# Eval harness for the verified-task skill

A scripted harness that runs the skill against a fixed prompt set, captures
per-run outcomes, and judges them with a stronger model whose own agreement
with hand labels is checked on every run. See `../plan/00-eval-harness.md`
for the design rationale.

## Files

- `prompts.jsonl` — the prompt set. Each row: `id`, `category`, `tags`,
  `intent`, `prompt`. Edit deliberately; changes invalidate prior runs.
- `labeled.jsonl` — hand-labeled outputs used to validate the judge. Each row
  is a result row plus `human_label` (`"meets"` | `"fails"`) and a
  `label_reasoning` string. The corpus is the ground-truth anchor — change
  carefully and re-validate.
- `run_eval.py` — runs the skill against `prompts.jsonl` and writes
  `results/<timestamp>.jsonl`.
- `judge.py` — strong-model judge (Sonnet 5) with two subcommands: `judge`
  (verdict every row in a results file) and `validate` (agreement vs.
  `labeled.jsonl`, gated on `--threshold`).
- `prepare_labels.py` — interactive labeler. Walks through result rows,
  prints prompt + artifact, captures `m`/`f`/`s`/`q`, appends to
  `labeled.jsonl`.

## Typical workflow

```bash
# One full eval pass against the current SKILL.md
uv run python run_eval.py --runs 3

# Judge the results
uv run python judge.py judge results/<timestamp>.jsonl

# Validate the judge against the labeled corpus (gate before trusting results)
uv run python judge.py validate --threshold 0.9
```

Validation is the gate. If `validate` exits non-zero, do not trust any
`judge` output from this run — fix the judge prompt (or refresh the labeled
corpus) and re-validate before comparing skill changes.

## When to re-label

`labeled.jsonl` is frozen by default. Refresh it when:

- The prompt set in `prompts.jsonl` changes (any add/edit invalidates the
  corresponding labels).
- `SKILL.md` changes radically enough that output distributions shift (the
  corpus is bootstrapped from a specific skill behavior; large skill changes
  may need a refreshed corpus).
- The judge model is upgraded (re-validate; the threshold gates this).

Day-to-day skill use (`/verified-task` in normal Claude Code sessions) never
involves the labeled corpus. Labeling is a one-time dev-time activity per
prompt-set revision.

## Cost notes

Both scripts drive the skill through `claude-agent-sdk`, which spawns the
Claude Code CLI and inherits its credentials. With a Claude subscription login
and no `ANTHROPIC_API_KEY` set, runs draw on the subscription's rate limits
rather than metered API billing — so the `total_cost_usd` recorded in results
is the SDK's **cost-equivalent estimate**, not money charged. Budget these runs
against plan throughput and wall-clock, not dollars.

An exported `ANTHROPIC_API_KEY` (or a logged-in `ant` CLI profile) outranks the
subscription credential and *would* bill the API. Check with `ant auth status`
before a long pass if you're unsure which credential is active.

Observed magnitudes (cost-equivalent):

- Skill run: dominated by the worker model plus any subagent judge spawns the
  skill itself makes. Opus 4.7 averaged ~$0.46 / 105s / 11.7 turns over 30 runs;
  one Opus 5 smoke run measured ~$0.61 / 108s / 18 turns.
- Strong-model judge: ~$0.02 per row on Sonnet 5 (31-row `validate` pass
  measured $0.69 total, ~90s).
- Full pass at N=3 runs × 10 prompts: roughly 50–60 min wall-clock for the
  skill, plus ~1 min for the judge.

## Layout

```
evals/
├── prompts.jsonl        # input prompts
├── labeled.jsonl        # ground-truth labels for judge validation
├── run_eval.py          # skill driver
├── judge.py             # judge + validation
├── prepare_labels.py    # interactive labeler
├── pyproject.toml       # uv project (claude-agent-sdk)
└── results/             # per-run output, timestamped
```

Per-run skill workspaces (where the skill writes test files, scratch code,
etc.) land under `../workspace/<prompt-id>-r<n>-<unix>/`. Workspace is
gitignored; results are not.
