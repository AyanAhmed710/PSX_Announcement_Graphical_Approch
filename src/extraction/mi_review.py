"""Review sheet for the 60-doc "Material Information" check (data/mi_check).

Same columns and rules as review_sample.csv, so the team reviews both the same
way. There are no sampling weights: the 60 docs are a simple random sample of
bare-"Material Information" titles.

Usage:
    python -m src.extraction.mi_review
Output: data/mi_check/mi_review.csv
After review:
    python -m src.extraction.apply_review --base data/mi_check --sheet mi_review.csv
    python -m src.eval.eval_mi
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extraction.review_sample import ENTITY_TYPES, readable  # noqa: E402

BASE = ROOT / "data" / "mi_check"


def main() -> None:
    s = pd.read_csv(BASE / "mi_sample.csv", dtype={"doc_id": str}, encoding="utf-8-sig")
    lab = pd.read_json(BASE / "llm_labels.jsonl", lines=True, dtype={"doc_id": str})
    df = s.merge(lab, on="doc_id", suffixes=("_title", ""))
    df["llm_entities"] = [readable(t, d if isinstance(d, dict) else None) for t, d in zip(df["event_type"], df["details"])]
    df["llm_details"] = df["details"].map(lambda d: json.dumps(d, ensure_ascii=False) if isinstance(d, dict) else "")
    df = df.rename(columns={"event_type": "llm_event_type", "confidence": "llm_confidence", "note": "llm_note"})
    df["is_entity"] = df["llm_event_type"].isin(ENTITY_TYPES).map({True: "yes", False: ""})
    for c in ["reviewer", "type_correct", "correct_event_type", "correct_details", "reviewer_notes"]:
        df[c] = ""
    cols = ["reviewer", "doc_id", "symbol", "date", "title", "pdf_url", "llm_event_type", "llm_confidence",
            "llm_entities", "llm_note", "llm_details", "type_correct", "correct_event_type",
            "correct_details", "reviewer_notes", "is_entity"]
    out = BASE / "mi_review.csv"
    df.sort_values(["is_entity", "llm_event_type", "date"], ascending=[False, True, True])[cols] \
        .to_csv(out, index=False, encoding="utf-8-sig")
    print(f"{len(df)} docs -> {out}")
    print(df["llm_event_type"].value_counts().to_string())


if __name__ == "__main__":
    main()
