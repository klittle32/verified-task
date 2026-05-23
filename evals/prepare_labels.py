"""Interactive label collector for hand-labeling eval outputs.

Walks through rows in one or more results/*.jsonl files, prints prompt +
artifact, asks for a meets/fails label, writes evals/labeled.jsonl.

Saves after every label so partial runs are recoverable. Re-running over the
same input resumes from where you left off (rows already in labeled.jsonl are
skipped by (prompt_id, run_idx, cwd)).

Usage:
    uv run python prepare_labels.py results/20260523T*.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
EVALS_DIR = REPO_ROOT / "evals"

PROMPT_HEADER = "=" * 72


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def row_key(row: dict) -> tuple:
    return (row["prompt_id"], row.get("run_idx"), row.get("cwd"))


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("results", nargs="+", help="Path(s) to results/<timestamp>.jsonl")
    p.add_argument("--out", default=str(EVALS_DIR / "labeled.jsonl"))
    p.add_argument("--prompts", default=str(EVALS_DIR / "prompts.jsonl"))
    p.add_argument("--max-output-chars", type=int, default=4000)
    args = p.parse_args(argv)

    prompts = {row["id"]: row for row in load_jsonl(Path(args.prompts))}

    rows: list[dict] = []
    for pat in args.results:
        for path in sorted(Path().glob(pat)) if "*" in pat else [Path(pat)]:
            rows.extend(load_jsonl(path))

    if not rows:
        print("No rows found.", file=sys.stderr)
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    existing = load_jsonl(out_path) if out_path.exists() else []
    already_labeled = {row_key(r) for r in existing}

    pending = [r for r in rows if row_key(r) not in already_labeled]
    print(f"Loaded {len(rows)} rows, {len(already_labeled)} already labeled, {len(pending)} pending.")
    if not pending:
        print("Nothing to do.")
        return 0
    print("Type: m = meets, f = fails, s = skip, q = quit (saves and exits).\n")

    labeled = list(existing)
    for i, row in enumerate(pending, 1):
        prow = prompts.get(row["prompt_id"], {})
        print()
        print(PROMPT_HEADER)
        print(
            f"[{i}/{len(pending)}] {row['prompt_id']} "
            f"run {row.get('run_idx')} category={row.get('category')}"
        )
        print(f"intent: {prow.get('intent', '?')}")
        print(f"tags:   {row.get('tags', [])}")
        print(f"skill claim: {row.get('skill_claim')}")
        print()
        print("--- prompt ---")
        print(prow.get("prompt", "(not found)"))
        print()
        print("--- skill_output ---")
        out = row.get("skill_output", "")
        if len(out) > args.max_output_chars:
            print(out[: args.max_output_chars])
            print(f"\n... [truncated, full length {len(out)} chars; "
                  f"see {row.get('cwd', '?')} for any files the skill wrote]")
        else:
            print(out)
        print()

        while True:
            try:
                choice = input("Label (m/f/s/q): ").strip().lower()
            except EOFError:
                choice = "q"
            if choice in {"m", "f", "s", "q"}:
                break
            print("Please type one of: m, f, s, q")

        if choice == "q":
            print("Quitting. Saved progress so far.")
            break
        if choice == "s":
            print("Skipped.")
            continue
        label = "meets" if choice == "m" else "fails"
        labeled.append({**row, "human_label": label})
        with out_path.open("w") as f:
            for r in labeled:
                f.write(json.dumps(r) + "\n")
        print(f"  -> {label}  ({len(labeled)} total in {out_path.name})")

    print(f"\nDone. {len(labeled)} rows in {out_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
