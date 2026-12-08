"""OCR announcement files: PDFs (PyMuPDF + RapidOCR) and GIF scans (PIL + RapidOCR).

Page 1 is always OCR'd, even when the PDF has embedded text, so OCR accuracy
can be measured against the embedded text. Later pages that already carry
substantial embedded text are not OCR'd.

RapidOCR's recognizer is faster single-threaded than multi-threaded on this
machine, so documents are processed by a pool of single-threaded workers.

Usage:
    python -m src.extraction.ocr                 # gold sample
    python -m src.extraction.ocr --ids 277230 274976
    python -m src.extraction.ocr --base data/mi_check --sample mi_sample.csv
    python -m src.extraction.ocr --base data/mi_check --sample mi_sample.csv         --ids 123 456 --as-type MERGER_ACQUISITION --redo   # read on to page 5

Output: <base>/ocr/<doc_id>.json  (files read from <base>/pdfs/)

A document is either <doc_id>.pdf or, for notices the portal publishes as scans only,
<doc_id>-1.gif, <doc_id>-2.gif, ... (one image per page). Both give the same JSON output.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "data" / "gold"
PDF_DIR = GOLD / "pdfs"
OUT_DIR = GOLD / "ocr"

PAGE_CAP = 3
PAGE_CAP_MERGER = 5
DPI = 200
IMAGE_SCALE = 2  # the portal's GIFs are ~800 px wide; enlarge before OCR
MIN_EMBEDDED_CHARS = 200
SHORT_COVER_CHARS = 800
ENTITY_CANDIDATES = {"EXEC_CHANGE", "DIVIDEND", "MERGER_ACQUISITION"}
# cover letters that only point to the real content ("enclosed as Annexure A",
# "disclosure form attached"): the event is on the next page
POINTS_TO_ENCLOSURE = re.compile(r"annex|disclosure form|enclosed (?:herewith|as)", re.I)
WORKERS = 10
LOW_CONF = 0.85  # below this, a PDF page is also read with use_cls on
OCR_VERSION = 2  # 2 = PDFs read without use_cls (2026-12-05); missing = version 1

_engine: RapidOCR | None = None
# Scale-up: also skip page 1 when it has embedded text. The labeller reads embedded text whenever it
# is substantial (gold_text.best_text), so OCR of such a page is only needed to measure OCR accuracy.
SKIP_EMBEDDED = False


def _init_worker(skip_embedded: bool = False) -> None:
    global _engine, SKIP_EMBEDDED
    SKIP_EMBEDDED = skip_embedded
    _engine = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)


def page_cap(event_type: str) -> int:
    return PAGE_CAP_MERGER if event_type == "MERGER_ACQUISITION" else PAGE_CAP


def needs_more_pages(first_page: dict, event_type: str) -> bool:
    """Read past page 1 only for entity-type candidates, a short cover page, or a
    cover letter whose content is in an enclosure (found on gold doc 272284:
    "Disclosure of Material Information" whose merger was only in Annexure A).

    Pages 2-3 of financial reports are dense statements (150+ OCR lines each)
    that never decide the event type; the cover letter on page 1 does.
    """
    if event_type in ENTITY_CANDIDATES:
        return True
    text = first_page["embedded_text"] if len(first_page["embedded_text"]) >= MIN_EMBEDDED_CHARS \
        else first_page["ocr_text"]
    return len(text) < SHORT_COVER_CHARS or bool(POINTS_TO_ENCLOSURE.search(text))


def ocr_pdf_page(engine: RapidOCR, page: pymupdf.Page) -> dict:
    """OCR one PDF page without RapidOCR's upside-down-line check (use_cls).

    That check flips good lines, which are then dropped: on scale-up doc 281942 it lost 11 of 42
    lines, including the deal itself; on 30 earlier test pages, turning it off gave 11 better and
    0 worse. A truly upside-down scan does need it, so when confidence is low the page is read
    again with the check on, and the reading with more confident text is kept.
    """
    png = page.get_pixmap(dpi=DPI).tobytes("png")
    out = read_picture(engine, png, use_cls=False)
    if out["ocr_conf_mean"] < LOW_CONF:
        alt = read_picture(engine, png, use_cls=True)
        score = lambda r: len(r["ocr_text"]) * r["ocr_conf_mean"]
        if score(alt) > score(out):
            out = alt | {"used_cls": True}
    return out


def ocr_image(engine: RapidOCR, path: Path) -> dict:
    """OCR one GIF scan opened with PIL."""
    with Image.open(path) as im:
        rgb = im.convert("RGB")
    rgb = rgb.resize((rgb.width * IMAGE_SCALE, rgb.height * IMAGE_SCALE), Image.LANCZOS)
    bgr = np.array(rgb)[:, :, ::-1]  # RapidOCR expects OpenCV channel order
    # RapidOCR's upside-down-line check flips good lines on these scans, and the garbled
    # result is then dropped. The GIFs are always upright, so skip it.
    return read_picture(engine, bgr, use_cls=False)


def read_picture(engine: RapidOCR, picture: bytes | np.ndarray, use_cls: bool = True) -> dict:
    result, _ = engine(picture, use_cls=use_cls)
    lines = result or []
    # sort top-to-bottom, then left-to-right, using each box's top-left corner
    lines = sorted(lines, key=lambda r: (round(r[0][0][1] / 12), r[0][0][0]))
    confs = [float(r[2]) for r in lines]
    return {
        "ocr_text": "\n".join(r[1] for r in lines),
        "ocr_conf_mean": round(sum(confs) / len(confs), 4) if confs else 0.0,
        "ocr_conf_min": round(min(confs), 4) if confs else 0.0,
        "n_lines": len(lines),
    }


def process_images(engine: RapidOCR, doc_id: str, event_type: str, folder: Path) -> dict:
    """Same output as process(), for a document published as GIF scans."""
    files = sorted(folder.glob(f"{doc_id}-*.gif"), key=lambda f: int(f.stem.rsplit("-", 1)[1]))
    if not files:
        raise FileNotFoundError(f"no PDF or GIF for {doc_id} in {folder}")
    pages: list[dict] = []
    for i, f in enumerate(files[:page_cap(event_type)]):
        if i > 0 and not needs_more_pages(pages[0], event_type):
            break
        pages.append({"page": i + 1, "embedded_text": "", **ocr_image(engine, f)})
    return {"doc_id": doc_id, "ocr_version": OCR_VERSION, "n_pages_total": len(files),
            "n_pages_read": len(pages), "pages": pages}


def process(engine: RapidOCR, doc_id: str, event_type: str, pdf_dir: Path = PDF_DIR) -> dict:
    pdf = pdf_dir / f"{doc_id}.pdf"
    if not pdf.exists():
        pdf = pdf_dir / f"{doc_id}-1.pdf"  # some portal PDFs are named <doc_id>-1.pdf
    if not pdf.exists():
        return process_images(engine, doc_id, event_type, pdf_dir)
    doc = pymupdf.open(pdf)
    n_total = doc.page_count
    pages = []
    for i in range(min(n_total, page_cap(event_type))):
        if i > 0 and not needs_more_pages(pages[0], event_type):
            break
        page = doc[i]
        rec = {"page": i + 1, "embedded_text": page.get_text().strip()}
        if (i > 0 or SKIP_EMBEDDED) and len(rec["embedded_text"]) >= MIN_EMBEDDED_CHARS:
            rec.update({"ocr_text": "", "ocr_conf_mean": 0.0, "ocr_conf_min": 0.0,
                        "n_lines": 0, "ocr_skipped": True})
        else:
            rec.update(ocr_pdf_page(engine, page))
        pages.append(rec)
    return {"doc_id": doc_id, "ocr_version": OCR_VERSION, "n_pages_total": n_total,
            "n_pages_read": len(pages), "pages": pages}


def _work(args: tuple[str, str, Path, Path]) -> tuple[str, str | None]:
    doc_id, event_type, pdf_dir, out_dir = args
    try:
        out = process(_engine, doc_id, event_type, pdf_dir)
        (out_dir / f"{doc_id}.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        return doc_id, None
    except Exception as e:
        return doc_id, str(e)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--ids", nargs="*")
    p.add_argument("--workers", type=int, default=WORKERS)
    p.add_argument("--base", default=str(GOLD), help="folder holding the sample csv, pdfs/ and ocr/")
    p.add_argument("--sample", default="gold_sample.csv")
    p.add_argument("--as-type", help="treat every doc as this event type (sets the page cap)")
    p.add_argument("--redo", action="store_true", help="overwrite existing OCR output")
    p.add_argument("--skip-embedded", action="store_true",
                   help="do not OCR pages that already carry embedded text, page 1 included (scale-up)")
    p.add_argument("--only-downloaded", action="store_true",
                   help="skip documents whose file is not on disk yet (OCR while a download runs)")
    args = p.parse_args()

    base = Path(args.base) if Path(args.base).is_absolute() else ROOT / args.base
    pdf_dir, out_dir = base / "pdfs", base / "ocr"
    sample = pd.read_csv(base / args.sample, dtype={"doc_id": str}, encoding="utf-8-sig")
    if args.ids:
        sample = sample[sample["doc_id"].isin(args.ids)]
    out_dir.mkdir(parents=True, exist_ok=True)
    if args.only_downloaded:
        sample = sample[[(pdf_dir / f"{d}.pdf").exists() or (pdf_dir / f"{d}-1.pdf").exists()
                         or (pdf_dir / f"{d}-1.gif").exists()
                         for d in sample["doc_id"]]]

    todo = [(r.doc_id, args.as_type or r.event_type, pdf_dir, out_dir) for r in sample.itertuples()
            if args.redo or not (out_dir / f"{r.doc_id}.json").exists()]
    print(f"{len(sample) - len(todo)} already done, {len(todo)} to OCR "
          f"with {args.workers} workers", flush=True)
    t0 = time.time()
    with Pool(args.workers, initializer=_init_worker, initargs=(args.skip_embedded,)) as pool:
        for i, (doc_id, err) in enumerate(pool.imap_unordered(_work, todo), 1):
            if err:
                print(f"{doc_id}: FAILED {err}", file=sys.stderr, flush=True)
            if i % 20 == 0:
                rate = (time.time() - t0) / i
                print(f"--- {i}/{len(todo)} docs, ~{rate * (len(todo) - i) / 60:.0f} min left", flush=True)
    print(f"done in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
