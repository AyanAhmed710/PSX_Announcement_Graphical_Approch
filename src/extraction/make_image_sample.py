"""Random sample of image-only (GIF) notices, to measure OCR on images.

Images have no embedded text, so a transcription read directly from the picture by an LLM
(image_truth.jsonl) is the reference. Transcribe before running OCR.

Usage:
    python -m src.extraction.make_image_sample     # sample + download
Output: data/image_check/image_sample.csv, data/image_check/pdfs/<doc_id>-1.gif
Then:   python -m src.extraction.ocr --base data/image_check --sample image_sample.csv
        python -m src.eval.eval_image_ocr
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.scraping.psx_client import BASE_URL, PsxClient  # noqa: E402

OUT = ROOT / "data" / "image_check"
PER_TYPE = {"EXEC_CHANGE": 10, "DIVIDEND": 10}
SEED = 2026
# images used while choosing the OCR settings: not allowed in the test sample
TUNING_IDS = {"177679", "185420", "187653", "202603", "209081", "211247", "231589", "235600",
              "235601", "235603", "237007", "246339", "256156", "234265", "289352"}


def main() -> None:
    ev = pd.read_csv(ROOT / "data" / "processed" / "events_kse100.csv")
    ev = ev[ev["file_type"] == "image"].copy()
    ev["doc_id"] = ev["file_url"].str.extract(r"/(\d+)-\d+\.gif")
    ev = ev[ev["doc_id"].notna() & ~ev["doc_id"].isin(TUNING_IDS)].sort_values("doc_id")
    sample = pd.concat([ev[ev["event_type"] == t].sample(n, random_state=SEED) for t, n in PER_TYPE.items()])
    img_dir = OUT / "pdfs"
    img_dir.mkdir(parents=True, exist_ok=True)
    cols = ["doc_id", "symbol", "company_name", "date", "time", "title", "event_type", "file_url"]
    sample[cols].to_csv(OUT / "image_sample.csv", index=False, encoding="utf-8-sig")
    client = PsxClient()
    for r in sample.itertuples():
        for url in r.file_url.split("|"):
            f = img_dir / url.rsplit("/", 1)[1]
            if not f.exists():
                f.write_bytes(client._request("GET", url.removeprefix(BASE_URL)).content)
    print(f"{len(sample)} images -> {OUT}")


if __name__ == "__main__":
    main()
