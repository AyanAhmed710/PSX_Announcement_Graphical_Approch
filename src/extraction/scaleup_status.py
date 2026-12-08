"""Scale-up progress: how many pool documents are downloaded, OCR'd and labelled.

Usage:
    python -m src.extraction.scaleup_status
Output: printed table + data/scaleup/progress.json
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "data" / "scaleup"


def main() -> None:
    pool = pd.read_csv(BASE / "pool.csv", dtype={"doc_id": str}, encoding="utf-8-sig")
    files = {f.name.split("-")[0].split(".")[0] for f in (BASE / "pdfs").glob("*") if not f.name.endswith(".part")} \
        if (BASE / "pdfs").exists() else set()
    ocr = {f.stem for f in (BASE / "ocr").glob("*.json")}
    labels_f = BASE / "llm_labels.jsonl"
    labels = [json.loads(x) for x in labels_f.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if labels_f.exists() else []
    lab = {r["doc_id"]: r["event_type"] for r in labels}
    pool["downloaded"] = pool["doc_id"].isin(files)
    pool["ocr_done"] = pool["doc_id"].isin(ocr)
    pool["labelled"] = pool["doc_id"].isin(lab)
    by = pool.groupby("routed_by")[["downloaded", "ocr_done", "labelled"]].sum()
    by.insert(0, "pool", pool.groupby("routed_by").size())
    by.loc["TOTAL"] = by.sum()
    llm_type = pd.Series(lab).value_counts()
    out = {
        "updated": datetime.now().isoformat(timespec="seconds"),
        "pool": len(pool),
        "downloaded": int(pool["downloaded"].sum()),
        "ocr_done": int(pool["ocr_done"].sum()),
        "labelled": len(lab),
        "labelled_new_this_scaleup": sum(r.get("source") is None for r in labels),
        "ready_to_label": int((pool["ocr_done"] & ~pool["labelled"]).sum()),
        "by_routed_by": by.astype(int).to_dict("index"),
        "llm_event_types": llm_type.to_dict(),
    }
    (BASE / "progress.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(by.astype(int).to_string())
    print({k: v for k, v in out.items() if k not in ("by_routed_by", "llm_event_types")})


if __name__ == "__main__":
    main()
