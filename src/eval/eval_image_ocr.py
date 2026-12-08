"""OCR quality on image-only (GIF) notices, against an LLM transcription.

Images have no embedded text to compare with, so the reference is data/image_check/image_truth.jsonl:
the text Claude read directly from each picture before any OCR was run.

- word_recall: same definition as the PDF score in eval_gold (words of 4+ letters found
  anywhere in the OCR text, spaces ignored), so the two are comparable.
- word_recall_strict: every word and number counts, as many times as it occurs, and must match as a whole
  chunk of text: a repeated word that OCR missed once is a miss.
- key_facts: names, roles, dates, amounts and percentages that the graph needs. Exact match,
  punctuation included ("Rs. 1.75" is not "Rs. 175"); only spaces and letter case are ignored.

Usage:
    python -m src.eval.eval_image_ocr
Output: data/image_check/eval_image_ocr.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

BASE = ROOT / "data" / "image_check"


def squash(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def no_space(s: str) -> str:
    return re.sub(r"\s+", "", s.lower())


def loose_recall(truth: str, ocr: str) -> tuple[int, int]:
    words = re.findall(r"[a-z]{4,}", truth.lower())
    text = no_space(ocr)
    return sum(w in text for w in words), len(words)


def strict_recall(truth: str, ocr: str) -> tuple[int, int, list[str]]:
    """Use up each piece of OCR text once, longest words first."""
    words = sorted((w for w in (squash(x) for x in truth.split()) if w), key=len, reverse=True)
    text, missed = squash(ocr), []
    for w in words:
        if w in text:
            text = text.replace(w, "|", 1)
        else:
            missed.append(w)
    return len(words) - len(missed), len(words), missed


def main() -> None:
    sample = pd.read_csv(BASE / "image_sample.csv", dtype={"doc_id": str}).set_index("doc_id")
    rows, wrong = [], []
    for line in (BASE / "image_truth.jsonl").read_text(encoding="utf-8").splitlines():
        t = json.loads(line)
        rec = json.loads((BASE / "ocr" / f"{t['doc_id']}.json").read_text(encoding="utf-8"))
        ocr = "\n".join(p["ocr_text"] for p in rec["pages"])
        k1, n1 = loose_recall(t["text"], ocr)
        k2, n2, missed = strict_recall(t["text"], ocr)
        bad = {k: v for k, v in t["key_facts"].items() if no_space(v) not in no_space(ocr)}
        wrong += [{"doc_id": t["doc_id"], "fact": k, "truth": v} for k, v in bad.items()]
        rows.append({"doc_id": t["doc_id"], "symbol": sample.loc[t["doc_id"], "symbol"],
                     "title_type": sample.loc[t["doc_id"], "event_type"],
                     "word_recall": k1 / n1, "k1": k1, "n1": n1, "word_recall_strict": k2 / n2, "k2": k2, "n2": n2,
                     "facts_ok": len(t["key_facts"]) - len(bad), "facts": len(t["key_facts"]),
                     "ocr_conf": rec["pages"][0]["ocr_conf_mean"], "missed_words": missed})
    d = pd.DataFrame(rows)
    out = {
        "reference": "LLM (Claude) transcription of the pictures, made before OCR; not human-verified",
        "n_images": len(d),
        "word_recall_median": round(float(d["word_recall"].median()), 4),
        "word_recall_mean": round(float(d["word_recall"].mean()), 4),
        "word_recall_min": round(float(d["word_recall"].min()), 4),
        "words_found": f"{d.k1.sum()}/{d.n1.sum()}",
        "word_recall_strict_mean": round(float(d["word_recall_strict"].mean()), 4),
        "words_found_strict": f"{d.k2.sum()}/{d.n2.sum()}",
        "key_facts_correct": f"{d.facts_ok.sum()}/{d.facts.sum()}",
        "key_facts_wrong": wrong,
        "ocr_conf_mean": round(float(d["ocr_conf"].mean()), 4),
        "per_image": d.drop(columns=["k1", "n1", "k2", "n2"]).round(4).to_dict("records"),
    }
    (BASE / "eval_image_ocr.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(d.drop(columns=["k1", "n1", "k2", "n2"]).round(3).to_string(index=False))
    print(json.dumps({k: v for k, v in out.items() if k != "per_image"}, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
