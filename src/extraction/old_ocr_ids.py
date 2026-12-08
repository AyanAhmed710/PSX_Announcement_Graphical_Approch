"""Print scale-up doc_ids whose PDF was OCR'd before ocr_version 2 (use_cls on), so they can be redone.

Documents copied from the gold set / MI check / image check are left out: they already have labels.

Usage:
    python -m src.extraction.ocr --base data/scaleup --sample pool.csv --redo --ids $(python -m src.extraction.old_ocr_ids)
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "data" / "scaleup"
copied = {f.stem for d in ("gold", "mi_check", "image_check") for f in (ROOT / "data" / d / "ocr").glob("*.json")}
old = [f.stem for f in sorted((BASE / "ocr").glob("*.json"))
       if f.stem not in copied and (BASE / "pdfs" / f"{f.stem}.pdf").exists()
       and "ocr_version" not in json.loads(f.read_text(encoding="utf-8"))]
print(" ".join(old))
