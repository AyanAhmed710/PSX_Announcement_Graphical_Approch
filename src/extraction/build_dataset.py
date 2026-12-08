"""Build the final labelled dataset: every KSE-100 announcement gets one event type.

Label source, best first:
  1. gold_human   data/gold/gold_labels.jsonl       (human-verified)
  2. llm_doc      data/scaleup/llm_labels.jsonl     (Claude read the document)
  3. llm_doc      data/gold/llm_labels.jsonl        (Claude, gold sample not in 1-2)
  4. title_v2     title tagger v2 (src/extraction/schema.tag_event), title only

Input:  data/processed/events_kse100.csv (from python -m src.extraction.tag_events)
Output: dataset/events_labelled.csv

Usage: python -m src.extraction.build_dataset
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extraction.schema import forecast_class, tag_event  # noqa: E402


def load(path: Path, source: str) -> dict[str, dict]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[str(r["doc_id"])] = {"label_source": source, "event_type": r["event_type"],
                                     "confidence": r.get("confidence", "verified" if source == "gold_human" else None),
                                     "details": json.dumps(r.get("details"), ensure_ascii=False) if r.get("details") else ""}
    return out


def main() -> None:
    df = pd.read_csv(ROOT / "data" / "processed" / "events_kse100.csv")
    df["doc_id"] = df["file_url"].str.extract(r"/(\d+)(?:-\d+)?\.(?:pdf|gif)", flags=2, expand=False)
    df["event_type_title_v2"] = df["title"].map(tag_event)

    labels: dict[str, dict] = {}
    for path, src in [(ROOT / "data/gold/llm_labels.jsonl", "llm_doc"),
                      (ROOT / "data/scaleup/llm_labels.jsonl", "llm_doc"),
                      (ROOT / "data/gold/gold_labels.jsonl", "gold_human")]:  # later overrides earlier
        labels.update(load(path, src))

    rows = [labels.get(d) if isinstance(d, str) else None for d in df["doc_id"]]
    df["label_source"] = [r["label_source"] if r else "title_v2" for r in rows]
    df["event_type"] = [r["event_type"] if r else t for r, t in zip(rows, df["event_type_title_v2"])]
    df["confidence"] = [r["confidence"] if r else "title_only" for r in rows]
    df["details"] = [r["details"] if r else "" for r in rows]
    df["forecast_class"] = df["event_type"].map(forecast_class)

    cols = ["doc_id", "symbol", "company_name", "date", "time", "title", "event_type", "forecast_class",
            "label_source", "confidence", "event_type_title_v2", "details", "file_type", "file_url", "pdf_url"]
    out = ROOT / "dataset" / "events_labelled.csv"
    out.parent.mkdir(exist_ok=True)
    df[cols].to_csv(out, index=False, encoding="utf-8-sig")

    print(f"{len(df)} rows -> {out}")
    print(df["label_source"].value_counts().to_string(), "\n")
    print("labels matched but missing from table:", len(set(labels) - set(df["doc_id"].dropna())))
    print(df["event_type"].value_counts().to_string(), "\n")
    doc = df[df["label_source"] != "title_v2"]
    print(f"title_v2 agrees with document label on {(doc.event_type == doc.event_type_title_v2).mean():.3f} "
          f"of {len(doc)} document-labelled rows")


if __name__ == "__main__":
    main()
