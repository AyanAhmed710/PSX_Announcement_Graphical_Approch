"""Turn a human-reviewed sheet into the gold set.

Reads the 139-doc class-balanced test sample, data/gold/review_sample.csv
(or .xlsx): sample_weight plus a Y/N `type_correct` column.

Gold label = the reviewer's correction when given, otherwise the LLM proposal.
In the sample sheet, rows whose `type_correct` is still empty are treated as
not yet reviewed and skipped.

Usage:
    python -m src.extraction.apply_review [--sheet review_sample.xlsx]  # default: review_sample.csv
Output: data/gold/gold_labels.jsonl (picked up automatically by eval_gold)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extraction.schema import EVENT_TYPES  # noqa: E402

GOLD = ROOT / "data" / "gold"


def _blank(x) -> bool:
    return x is None or (isinstance(x, float) and pd.isna(x)) or str(x).strip() == ""


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--sheet", default="review_sample.csv")
    p.add_argument("--base", default=str(GOLD), help="folder holding the sheet; gold_labels.jsonl is written there")
    args = p.parse_args()

    base = Path(args.base) if Path(args.base).is_absolute() else ROOT / args.base
    path = base / args.sheet
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, dtype={"doc_id": str}, encoding="utf-8-sig")
    else:
        df = pd.read_excel(path, sheet_name="review", dtype={"doc_id": str})
    has_flag = "type_correct" in df.columns
    out, corrected_type, corrected_details, skipped = [], 0, 0, 0
    for r in df.itertuples():
        if has_flag and _blank(r.type_correct):
            skipped += 1
            continue
        etype = r.llm_event_type
        wrong = has_flag and str(r.type_correct).strip().upper() == "N"
        if not _blank(r.correct_event_type) or wrong:
            assert not _blank(r.correct_event_type), f"{r.doc_id}: marked N but no correct_event_type"
            etype = str(r.correct_event_type).strip().upper()
            corrected_type += etype != r.llm_event_type
        assert etype in EVENT_TYPES, f"{r.doc_id}: unknown type {etype}"
        details = None if _blank(r.llm_details) else json.loads(r.llm_details)
        if not _blank(r.correct_details):
            details = json.loads(r.correct_details)
            corrected_details += 1
        rec = {"doc_id": r.doc_id, "event_type": etype, "details": details,
               "reviewer_notes": "" if _blank(r.reviewer_notes) else str(r.reviewer_notes)}
        if "reviewer" in df.columns and not _blank(r.reviewer):
            rec["reviewer"] = str(r.reviewer)  # human vs second_model, reported separately
        if "sample_weight" in df.columns:
            rec["sample_weight"] = float(r.sample_weight)
        out.append(rec)
    dest = base / "gold_labels.jsonl"
    dest.write_text("\n".join(json.dumps(o, ensure_ascii=False) for o in out) + "\n", encoding="utf-8")
    print(f"{len(out)} gold labels -> {dest} | types corrected: {corrected_type} | "
          f"details corrected: {corrected_details} | not yet reviewed (skipped): {skipped}")


if __name__ == "__main__":
    main()
