"""Scale-up: build the OCR + LLM pool and download its files.

Pool = every KSE-100 announcement with a file whose title tags as EXEC_CHANGE, DIVIDEND or
MERGER_ACQUISITION, plus every bare "Material Information" title (same rule as EDA §10).

Files already downloaded for the gold set, the MI check or the image check are copied, not
fetched again. Safe to stop and re-run: files on disk are skipped.

Usage:
    python -m src.extraction.make_pool              # write pool.csv + download
    python -m src.extraction.make_pool --no-download
Output: data/scaleup/pool.csv, data/scaleup/pdfs/<doc_id>.pdf or <doc_id>-N.gif
Next:   python -m src.extraction.ocr --base data/scaleup --sample pool.csv
"""

from __future__ import annotations

import argparse
import re
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.scraping.psx_client import BASE_URL, PsxClient  # noqa: E402

OUT = ROOT / "data" / "scaleup"
ENTITY_TYPES = ["EXEC_CHANGE", "DIVIDEND", "MERGER_ACQUISITION"]
THREADS = 4
_local = threading.local()
OLD_FOLDERS = [ROOT / "data" / f / "pdfs" for f in ("gold", "mi_check", "image_check")]


def build_pool() -> pd.DataFrame:
    df = pd.read_csv(ROOT / "data" / "processed" / "events_kse100.csv")
    t = df["title"].str.lower().str.strip()
    bare_mi = t.str.fullmatch(r"(?:disclosure of )?material information[\s\.\-:]*")
    has_file = df["file_url"].notna()
    df["routed_by"] = df["event_type"].where(df["event_type"].isin(ENTITY_TYPES))
    df.loc[bare_mi & df["routed_by"].isna(), "routed_by"] = "BARE_MATERIAL_INFO"
    first = df["routed_by"].notna()  # the original pool (labelled 2026-12-05..07)
    # Added 2026-12-07: material-information titles with extra words (company name, rule number,
    # a short topic) and generic book closures (not sukuk / TFC debt), which can hide dividends.
    debt = t.str.contains(r"sukuk|tfc|term finance|profit payment|redemption|certificate")
    df.loc[df["routed_by"].isna() & (df["event_type"] == "MATERIAL_INFO"), "routed_by"] = "OTHER_MATERIAL_INFO"
    df.loc[df["routed_by"].isna() & (df["event_type"] == "BOOK_CLOSURE") & ~debt, "routed_by"] = "GENERIC_BOOK_CLOSURE"
    df["_first"] = first
    # Added 2026-12-07: random check of tagger v2 on the docs it keeps for itself. Stratified by
    # v2 type (25 each, 50 of OTHER where missed events most likely hide), seed 11. Use the
    # population counts per v2 type as weights when estimating recall / precision from it.
    rest = df[has_file & df["routed_by"].isna()]
    picks = [g.sample(min(len(g), 50 if typ == "OTHER" else 25), random_state=11)
             for typ, g in rest.groupby("event_type")]
    df.loc[pd.concat(picks).index, "routed_by"] = "RANDOM_CHECK"
    # Added 2026-12-08 (user approved): the random check found v2 OTHER is right only ~20% of the
    # time and hides material information, mergers and dividends, so route all remaining OTHER docs.
    # Done after the random check so its sample stays exactly the same.
    df.loc[df["routed_by"].isna() & (df["event_type"] == "OTHER"), "routed_by"] = "OTHER_TITLE"
    df["_order"] = (df["routed_by"].map({"RANDOM_CHECK": 2, "OTHER_TITLE": 3})
                    .fillna(df["_first"].map({True: 0, False: 1})))
    pool = df[has_file & df["routed_by"].notna()].copy()
    pool["doc_id"] = pool["file_url"].str.extract(r"/(\d+)(?:-\d+)?\.(?:pdf|gif)", flags=re.I, expand=False)
    assert pool["doc_id"].notna().all() and pool["doc_id"].is_unique
    # ocr.py reads more pages for entity types; bare MI documents are treated like mergers
    # (5 pages), since that is what they most often hide
    pool["ocr_type"] = pool["routed_by"].replace({"BARE_MATERIAL_INFO": "MERGER_ACQUISITION",
                                                  "OTHER_MATERIAL_INFO": "MERGER_ACQUISITION",
                                                  "GENERIC_BOOK_CLOSURE": "DIVIDEND",
                                                  "RANDOM_CHECK": "MERGER_ACQUISITION",
                                                  "OTHER_TITLE": "MERGER_ACQUISITION"})
    cols = ["doc_id", "symbol", "company_name", "date", "time", "title", "event_type", "routed_by",
            "ocr_type", "file_type", "file_url"]
    # ocr.py and next_batch.py read the column "event_type" for the page cap; give them ocr_type
    out = pool[cols + ["_order"]].rename(columns={"event_type": "title_type", "ocr_type": "event_type"})
    # fixed random order (seed 11): download, OCR and labelling all follow it, so if the work
    # stops early, the finished part is a random sample of the pool, not the first symbols A-Z.
    # The original pool keeps its exact order; the 2026-12-07 additions follow it, then the random check.
    parts = [out[out["_order"] == k].sample(frac=1, random_state=11) for k in (0, 1, 2, 3)]
    return pd.concat(parts).drop(columns="_order").reset_index(drop=True)


def _fetch_one(job: tuple[str, str, Path]) -> tuple[str, str]:
    """Download one file with this thread's own client (each client keeps 1 s between requests)."""
    doc_id, url, f = job
    client = getattr(_local, "client", None)
    if client is None:
        client = _local.client = PsxClient()
    try:
        data = client._request("GET", url.removeprefix(BASE_URL)).content
        tmp = f.with_suffix(f.suffix + ".part")
        tmp.write_bytes(data)
        tmp.replace(f)  # never leave a half-written file under the real name
        return doc_id, ""
    except Exception as e:  # keep going; a re-run retries it
        return doc_id, str(e)


def download(pool: pd.DataFrame, threads: int = THREADS) -> None:
    folder = OUT / "pdfs"
    folder.mkdir(parents=True, exist_ok=True)
    jobs, copied = [], 0
    for r in pool.itertuples():
        if (OUT / "ocr" / f"{r.doc_id}.json").exists():
            continue  # already OCR'd: the file is not needed again
        for url in r.file_url.split("|"):
            name = url.rsplit("/", 1)[1]
            name = name[:-4] + name[-4:].lower()  # some URLs end in .PDF
            f = folder / name
            if f.exists() and f.stat().st_size > 0:
                continue
            old = next((d / name for d in OLD_FOLDERS if (d / name).exists()), None)
            if old:
                shutil.copy2(old, f)
                copied += 1
            else:
                jobs.append((r.doc_id, url, f))
    print(f"copied {copied}, {len(jobs)} files to fetch with {threads} threads", flush=True)
    failed, t0 = [], time.time()
    with ThreadPoolExecutor(threads) as ex:
        for i, (doc_id, err) in enumerate(ex.map(_fetch_one, jobs), 1):
            if err:
                failed.append(doc_id)
                print(f"{doc_id}: FAILED {err}", file=sys.stderr, flush=True)
            if i % 100 == 0:
                rate = (time.time() - t0) / i
                print(f"--- {i}/{len(jobs)} files | failed {len(failed)} | ~{rate * (len(jobs) - i) / 60:.0f} min left",
                      flush=True)
    print(f"download done: fetched {len(jobs) - len(failed)}, failed {len(failed)} {failed[:20]}", flush=True)


def reuse_earlier_work(pool: pd.DataFrame) -> None:
    """Copy OCR already made for the gold set / MI check / image check, and their labels:
    verified gold labels first, then LLM labels. Labelled records are tagged with their source."""
    import json
    ids = set(pool["doc_id"])
    (OUT / "ocr").mkdir(parents=True, exist_ok=True)
    n_ocr = 0
    for d in ("gold", "mi_check", "image_check"):
        for f in (ROOT / "data" / d / "ocr").glob("*.json"):
            dst = OUT / "ocr" / f.name
            if f.stem in ids and not dst.exists():
                shutil.copy2(f, dst)
                n_ocr += 1
    labels_f = OUT / "llm_labels.jsonl"
    done = set()
    if labels_f.exists():
        done = {json.loads(x)["doc_id"] for x in labels_f.read_text(encoding="utf-8").splitlines() if x.strip()}
    n_lab = 0
    with labels_f.open("a", encoding="utf-8") as fh:
        for src in ("data/gold/gold_labels.jsonl", "data/gold/llm_labels.jsonl", "data/mi_check/llm_labels.jsonl"):
            for line in (ROOT / src).read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                if rec["doc_id"] in ids and rec["doc_id"] not in done:
                    fh.write(json.dumps({"doc_id": rec["doc_id"], "event_type": rec["event_type"],
                                         "details": rec.get("details"), "confidence": rec.get("confidence", "high"),
                                         "note": rec.get("note", rec.get("reviewer_notes", "")),
                                         "source": src}, ensure_ascii=False) + "\n")
                    done.add(rec["doc_id"])
                    n_lab += 1
    print(f"reused {n_ocr} OCR files and {n_lab} labels")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-download", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    pool = build_pool()
    pool.to_csv(OUT / "pool.csv", index=False, encoding="utf-8-sig")
    print(f"pool {len(pool)} -> {OUT / 'pool.csv'}")
    print(pool.groupby(["routed_by", "file_type"]).size().unstack(fill_value=0))
    reuse_earlier_work(pool)
    if not a.no_download:
        download(pool)


if __name__ == "__main__":
    main()
