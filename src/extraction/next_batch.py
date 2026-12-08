"""Print the next batch of OCR'd, not-yet-labeled gold docs for LLM labeling.

No title and no tagger label are shown, so the label is an independent
judgement from the document content. Order is a fixed shuffle.

Usage:
    python -m src.extraction.next_batch [N] [--base data/mi_check --sample mi_sample.csv]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extraction.gold_text import CHAR_CAP, CHAR_CAP_MERGER, best_text, condense  # noqa: E402

GOLD = ROOT / "data" / "gold"


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("n", nargs="?", type=int, default=20)
    ap.add_argument("--base", default=str(GOLD))
    ap.add_argument("--sample", default="gold_sample.csv")
    ap.add_argument("--shard", default="", help="K/M: only docs at positions i with i %% M == K (for parallel labellers)")
    ap.add_argument("--reverse", action="store_true", help="walk the (sharded) order from the end, to help another labeller without overlap")
    a = ap.parse_args()
    n, base = a.n, (Path(a.base) if Path(a.base).is_absolute() else ROOT / a.base)
    sample = pd.read_csv(base / a.sample, dtype={"doc_id": str}, encoding="utf-8-sig")
    sample = sample.sample(frac=1, random_state=11).reset_index(drop=True)
    if a.shard:
        k, m = map(int, a.shard.split("/"))
        sample = sample[sample.index % m == k]
    if a.reverse:
        sample = sample.iloc[::-1]
    labels_f = base / "llm_labels.jsonl"
    done = set()
    if labels_f.exists():
        done = {json.loads(l)["doc_id"] for l in labels_f.read_text(encoding="utf-8").splitlines() if l.strip()}
    shown = 0
    for r in sample.itertuples():
        f = base / "ocr" / f"{r.doc_id}.json"
        if r.doc_id in done or not f.exists():
            continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        text, _ = best_text(rec)
        cap = CHAR_CAP_MERGER if r.event_type == "MERGER_ACQUISITION" else CHAR_CAP
        print(f"=== DOC {r.doc_id} | {r.symbol} | {r.date} | pages {rec['n_pages_read']}/{rec['n_pages_total']} ===")
        print(condense(text)[:cap] or "[NO TEXT EXTRACTED]")
        print()
        shown += 1
        if shown >= n:
            break
    print(f"### shown {shown} | labeled so far {len(done)}")


if __name__ == "__main__":
    main()
