"""Strong-model judge for verified-task eval outputs.

The judge sees only the original prompt and the worker's artifact — never the
skill's own pass/fail claim, never its reasoning. CoT scaffolding before the
JSON verdict so the model thinks before deciding; structured output on the
final line so the result is machine-parseable.

Two modes:

  --judge <results.jsonl>
      Produces judge.<results>.jsonl alongside the input. One judgment per row.

  --validate
      Runs the judge over labeled.jsonl and reports agreement %. Exits non-zero
      if agreement < --threshold (default 0.9). Use this as a gate on real eval
      passes — if the judge can't reproduce hand labels, eval results aren't
      trustworthy.

Model: defaults to claude-sonnet-5 (one step down from the skill's opus-5,
per the plan's "strong but independent" requirement). Override with --model.
Upgrading either model invalidates prior agreement results — re-run `validate`
before trusting any `judge` output on a new judge model.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import anyio
from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    query,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
EVALS_DIR = REPO_ROOT / "evals"
LABELED_PATH = EVALS_DIR / "labeled.jsonl"

JUDGE_SYSTEM_PROMPT = """\
You are an independent evaluator. You will be shown:
  1. A task description (the prompt a worker was asked to complete).
  2. The worker's full response, which contains both process narration \
(classification, verifier design, sanity-checks, iteration notes, \
self-verification claims) AND the actual deliverable (the code, text, JSON, \
or other artifact the worker produced).

Your job is to decide whether the **deliverable** meets the stated intent of \
the task. Ignore the process narration. The worker may format their response \
with sections like "## Result", "## Final solution", "**Final tweet:**", or \
embed the deliverable in a code block or quote — find the actual artifact and \
judge it. Do not penalize the response for containing narration around the \
deliverable; that is the worker's workflow, not the artifact.

Rules:
- "meets" = a reasonable human who issued this prompt would accept the \
deliverable as a satisfactory answer. Minor stylistic differences are fine.
- "fails" = the deliverable has a clear, specific defect — missing requirement, \
factually wrong, off-topic, malformed, contradicts the prompt, or substantively \
unfit for the stated purpose.
- Ignore the worker's own "verified" or "did not verify" claim. Judge the \
artifact independently.
- Do not invent requirements the task did not state. If the prompt did not ask \
for X, the absence of X is not a defect.

Think briefly, then on the FINAL LINE of your response output exactly one JSON \
object on a single line, with no other text after it:

{"verdict": "meets" | "fails", "reasoning": "<one short sentence>"}
"""

# Accept either ordering of fields; ".*?" is non-greedy so we stop at the first
# closing brace. We grab the last match because the model sometimes echoes the
# template in its reasoning.
VERDICT_RE = re.compile(
    r'\{\s*"verdict"\s*:\s*"(meets|fails)"\s*,\s*"reasoning"\s*:\s*"([^"]*)"\s*\}'
)


async def judge_one(prompt_text: str, artifact_text: str, model: str) -> dict[str, Any]:
    user_msg = (
        "# Task\n\n"
        f"{prompt_text}\n\n"
        "# Artifact\n\n"
        f"{artifact_text}"
    )

    options = ClaudeAgentOptions(
        model=model,
        system_prompt=JUDGE_SYSTEM_PROMPT,
        tools=[],
        permission_mode="bypassPermissions",
        max_turns=1,
    )

    chunks: list[str] = []
    result_msg: ResultMessage | None = None
    async for msg in query(prompt=user_msg, options=options):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    chunks.append(block.text)
        elif isinstance(msg, ResultMessage):
            result_msg = msg

    full = "\n".join(chunks)
    matches = list(VERDICT_RE.finditer(full))
    if matches:
        last = matches[-1]
        verdict, reasoning = last.group(1), last.group(2)
        parseable = True
    else:
        verdict, reasoning = None, None
        parseable = False

    return {
        "judge_text": full,
        "verdict": verdict,
        "reasoning": reasoning,
        "parseable": parseable,
        "judge_cost_usd": result_msg.total_cost_usd if result_msg else None,
        "judge_model": model,
    }


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def load_prompts(path: Path) -> dict[str, dict]:
    return {row["id"]: row for row in load_jsonl(path)}


async def cmd_judge(args: argparse.Namespace) -> int:
    results = load_jsonl(Path(args.results))
    prompts = load_prompts(Path(args.prompts))

    out_path = Path(args.results).with_suffix(".judged.jsonl")
    print(f"Judging {len(results)} rows with {args.model}")
    print(f"Output: {out_path.relative_to(REPO_ROOT) if out_path.is_relative_to(REPO_ROOT) else out_path}\n")

    total_cost = 0.0
    parse_failures = 0
    with out_path.open("w") as f:
        for i, row in enumerate(results, 1):
            prompt_row = prompts.get(row["prompt_id"])
            if not prompt_row:
                print(f"  [{i}] {row['prompt_id']}: SKIP (prompt not found)")
                continue
            print(f"  [{i}/{len(results)}] {row['prompt_id']} run {row['run_idx']} ...", flush=True)
            j = await judge_one(prompt_row["prompt"], row["skill_output"], args.model)
            if not j["parseable"]:
                parse_failures += 1
            total_cost += j["judge_cost_usd"] or 0.0
            merged = {**row, **j}
            f.write(json.dumps(merged) + "\n")
            f.flush()
            print(f"    verdict={j['verdict']} parseable={j['parseable']} cost=${j['judge_cost_usd'] or 0:.4f}")

    print(f"\nTotal judge cost: ${total_cost:.4f}")
    print(f"Parse failures:   {parse_failures}/{len(results)}")
    return 0


async def cmd_validate(args: argparse.Namespace) -> int:
    if not LABELED_PATH.exists():
        print(f"ERROR: {LABELED_PATH} not found. Hand-label first.", file=sys.stderr)
        return 2
    labeled = load_jsonl(LABELED_PATH)
    prompts = load_prompts(Path(args.prompts))

    print(f"Validating judge against {len(labeled)} hand-labeled rows with {args.model}")
    print(f"Threshold: {args.threshold:.0%}\n")

    agree = 0
    disagree = 0
    parse_failures = 0
    disagreements = []
    total_cost = 0.0

    for i, row in enumerate(labeled, 1):
        prompt_row = prompts.get(row["prompt_id"])
        if not prompt_row:
            print(f"  [{i}] {row['prompt_id']}: SKIP (prompt not found)")
            continue
        print(f"  [{i}/{len(labeled)}] {row['prompt_id']} run {row.get('run_idx', '?')} ...", flush=True)
        j = await judge_one(prompt_row["prompt"], row["skill_output"], args.model)
        total_cost += j["judge_cost_usd"] or 0.0
        if not j["parseable"]:
            parse_failures += 1
            print("    parse_failure")
            continue
        human = row["human_label"]  # "meets" or "fails"
        if j["verdict"] == human:
            agree += 1
            print(f"    agree ({human})")
        else:
            disagree += 1
            disagreements.append({
                "prompt_id": row["prompt_id"],
                "run_idx": row.get("run_idx"),
                "human": human,
                "judge": j["verdict"],
                "judge_reasoning": j["reasoning"],
            })
            print(f"    DISAGREE: human={human} judge={j['verdict']}")

    scored = agree + disagree
    agreement = agree / scored if scored else 0.0
    print(f"\nAgreement: {agree}/{scored} = {agreement:.1%}")
    print(f"Parse failures: {parse_failures}/{len(labeled)}")
    print(f"Total cost: ${total_cost:.4f}")

    if disagreements:
        print("\nDisagreements:")
        for d in disagreements:
            print(f"  - {d['prompt_id']} run {d['run_idx']}: human={d['human']} judge={d['judge']}")
            print(f"      judge said: {d['judge_reasoning']}")

    if agreement < args.threshold:
        print(f"\nFAIL: agreement {agreement:.1%} < threshold {args.threshold:.0%}", file=sys.stderr)
        return 1
    print(f"\nPASS: agreement ≥ threshold")
    return 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default="claude-sonnet-5")
    p.add_argument("--prompts", default=str(EVALS_DIR / "prompts.jsonl"))
    sub = p.add_subparsers(dest="cmd", required=True)

    pj = sub.add_parser("judge", help="Judge a results.jsonl file")
    pj.add_argument("results", help="Path to results/<timestamp>.jsonl")

    pv = sub.add_parser("validate", help="Validate judge against labeled.jsonl")
    pv.add_argument("--threshold", type=float, default=0.9, help="Min agreement (default 0.9)")

    args = p.parse_args(argv)
    if args.cmd == "judge":
        return anyio.run(cmd_judge, args)
    if args.cmd == "validate":
        return anyio.run(cmd_validate, args)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
