"""Drive the verified-task skill against prompts.jsonl and record raw results.

Writes one row per (prompt, run) to results/<timestamp>.jsonl. Does NOT call the
judge — that's a separate step (judge.py) so the bootstrap labeling pass can
intercept the raw outputs before any judgment is applied.

Usage:
    uv run python run_eval.py                 # all prompts, 3 runs each
    uv run python run_eval.py --runs 1        # smoke test
    uv run python run_eval.py --filter det-   # only deterministic prompts
    uv run python run_eval.py --dry-run       # list what would run, no SDK calls
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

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
WORKSPACE = REPO_ROOT / "workspace"

VERIFIED_RE = re.compile(r"\bverified:", re.IGNORECASE)
DID_NOT_VERIFY_RE = re.compile(r"did not verify", re.IGNORECASE)


def classify_claim(text: str) -> str:
    # SKILL.md tells the model to put the verdict on a final line. Look at
    # the tail only so that narration earlier in the output (the model
    # quoting the "Verified: / Did not verify:" format, for example) can't
    # masquerade as the claim. Check last 3 non-empty lines so a trailing
    # one-line coda doesn't shadow the verdict.
    lines = [l for l in text.splitlines() if l.strip()]
    for line in reversed(lines[-3:]):
        if DID_NOT_VERIFY_RE.search(line):
            return "did_not_verify"
        if VERIFIED_RE.search(line):
            return "verified"
    return "unparseable"


async def run_one(prompt_row: dict, run_idx: int, model: str) -> dict:
    prompt_id = prompt_row["id"]
    user_text = (
        "Use the verified-task skill to complete the following task. "
        "At the end of your response, on its own line, state either "
        "'Verified: <one-line summary>' or 'Did not verify: <reason>'.\n\n"
        f"Task: {prompt_row['prompt']}"
    )

    run_cwd = WORKSPACE / f"{prompt_id}-r{run_idx}-{int(time.time())}"
    run_cwd.mkdir(parents=True, exist_ok=True)

    options = ClaudeAgentOptions(
        model=model,
        skills=["verified-task"],
        permission_mode="bypassPermissions",
        cwd=str(run_cwd),
        max_turns=60,
    )

    assistant_chunks: list[str] = []
    result_msg: ResultMessage | None = None
    started = time.time()
    error: str | None = None

    try:
        async for msg in query(prompt=user_text, options=options):
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock):
                        assistant_chunks.append(block.text)
            elif isinstance(msg, ResultMessage):
                result_msg = msg
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        traceback.print_exc()

    elapsed = time.time() - started
    full_text = "\n\n".join(assistant_chunks)

    return {
        "prompt_id": prompt_id,
        "category": prompt_row["category"],
        "tags": prompt_row.get("tags", []),
        "run_idx": run_idx,
        "model": model,
        "skill_output": full_text,
        "skill_claim": classify_claim(full_text),
        "num_turns": result_msg.num_turns if result_msg else None,
        "total_cost_usd": result_msg.total_cost_usd if result_msg else None,
        "usage": result_msg.usage if result_msg else None,
        "is_error": result_msg.is_error if result_msg else (error is not None),
        "error": error,
        "elapsed_s": elapsed,
        "cwd": str(run_cwd.relative_to(REPO_ROOT)),
    }


async def main_async(args: argparse.Namespace) -> int:
    prompts_path = Path(args.prompts)
    prompts = [
        json.loads(line)
        for line in prompts_path.read_text().splitlines()
        if line.strip()
    ]
    if args.filter:
        prompts = [p for p in prompts if args.filter in p["id"]]
    if not prompts:
        print("No prompts matched.", file=sys.stderr)
        return 1

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = EVALS_DIR / "results" / f"{stamp}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    total = len(prompts) * args.runs
    print(f"Prompts: {len(prompts)} × runs: {args.runs} = {total} total")
    print(f"Model:   {args.model}")
    print(f"Output:  {out_path.relative_to(REPO_ROOT)}")
    if args.dry_run:
        for prow in prompts:
            print(f"  - {prow['id']} ({prow['category']})")
        return 0
    print()

    with out_path.open("w") as f:
        for prow in prompts:
            for i in range(args.runs):
                print(f"  {prow['id']} run {i+1}/{args.runs} ...", flush=True)
                row = await run_one(prow, i, args.model)
                f.write(json.dumps(row) + "\n")
                f.flush()
                cost = row["total_cost_usd"] or 0.0
                print(
                    f"    claim={row['skill_claim']} "
                    f"turns={row['num_turns']} "
                    f"cost=${cost:.4f} "
                    f"elapsed={row['elapsed_s']:.1f}s"
                )

    print(f"\nWrote {out_path.relative_to(REPO_ROOT)}")
    return 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prompts", default=str(EVALS_DIR / "prompts.jsonl"))
    p.add_argument("--runs", type=int, default=3, help="N runs per prompt (default: 3)")
    p.add_argument("--model", default="claude-opus-4-7")
    p.add_argument("--filter", default=None, help="Only prompts whose id contains this substring")
    p.add_argument("--dry-run", action="store_true", help="List prompts without invoking the SDK")
    args = p.parse_args(argv)
    return anyio.run(main_async, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
