"""Random check sample of bare "Material Information" announcements.

At scale-up every announcement titled only "Material Information" is OCR'd and
the LLM decides its real event type from the content. This sample measures how
well that works on the real population: a simple random draw (not stratified)
from KSE-100 bare-MI titles with a PDF, excluding docs already in the gold set.

Usage:
    python -m src.extraction.make_mi_sample            # sample + download
Output: data/mi_check/mi_sample.csv, data/mi_check/pdfs/
Then:   python -m src.extraction.ocr --base data/mi_check --sample mi_sample.csv
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.scraping.psx_client import PsxClient  # noqa: E402

OUT = ROOT / "data" / "mi_check"
N = 60
SEED = 2026
BARE_MI = r"(?:disclosure of )?material information[\s\.\-:]*"


def main() -> None:
    ev = pd.read_csv(ROOT / "data" / "processed" / "events_kse100.csv")
    ev = ev.sort_values(["symbol", "date", "time"])  # row order the frozen sample was drawn from
    ev["doc_id"] = ev["pdf_url"].str.extract(r"/(\d+)\.pdf")
    gold = set(pd.read_csv(ROOT / "data" / "gold" / "gold_sample.csv", dtype={"doc_id": str},
                           encoding="utf-8-sig")["doc_id"])
    pool = ev[ev["title"].str.lower().str.strip().str.fullmatch(BARE_MI)
              & ev["doc_id"].notna() & ~ev["doc_id"].isin(gold)].drop_duplicates("doc_id")
    sample = pool.sample(N, random_state=SEED).sort_values(["date", "symbol"])
    OUT.mkdir(parents=True, exist_ok=True)
    sample.to_csv(OUT / "mi_sample.csv", index=False, encoding="utf-8-sig")
    print(f"pool {len(pool):,} bare-MI PDFs outside gold -> sample {len(sample)} -> {OUT / 'mi_sample.csv'}")

    pdf_dir = OUT / "pdfs"
    pdf_dir.mkdir(exist_ok=True)
    client = PsxClient(delay_s=0.5)
    done = fail = 0
    for r in sample.itertuples():
        f = pdf_dir / f"{r.doc_id}.pdf"
        if f.exists():
            continue
        try:
            f.write_bytes(client._request("GET", f"/download/document/{r.doc_id}.pdf").content)
            done += 1
        except Exception as e:  # noqa: BLE001
            fail += 1
            print(f"{r.doc_id}: FAILED {e}", file=sys.stderr)
    print(f"downloaded {done}, failed {fail}")


if __name__ == "__main__":
    main()
