"""Consistency check of scale-up labels against their OCR text.

For each label in data/scaleup/llm_labels.jsonl, check that the key facts can be found in the
doc's OCR text (data/scaleup/ocr/<doc_id>.json). OCR often drops spaces, so the text is compared
with spaces removed and lower-cased.

Checks:
  schema    event_type / role / action / kind / stage / direction / period values are allowed
  amount    DIVIDEND amount appears in the text (e.g. 4.0 -> "4.00", "4/-", "4.0", "4")
  fy        DIVIDEND fiscal_year appears in the text
  person    each EXEC_CHANGE person's surname (last word) appears in the text
  date      each EXEC_CHANGE effective_date year appears in the text
  dup       doc_id labelled more than once

Writes flagged rows to data/scaleup/label_check.csv and prints counts per check.

Usage: python -m src.eval.check_scaleup_labels
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path("data/scaleup")
EVENTS = {"EXEC_CHANGE", "DIVIDEND", "MERGER_ACQUISITION", "MATERIAL_INFO", "BOARD_MEETING", "AGM_EGM",
          "DISCLOSURE_INTEREST", "BUYBACK", "RIGHTS_ISSUE", "CREDIT_RATING", "OTHER",
          "BOOK_CLOSURE", "FINANCIAL_RESULT"}  # last two allowed by data/gold/labeling_guidelines.md
ROLES = {"DIRECTOR", "INDEPENDENT_DIRECTOR", "CHAIRMAN", "CEO", "CFO", "COO", "COMPANY_SECRETARY",
         "HEAD_OF_INTERNAL_AUDIT"}
ACTIONS = {"APPOINTED", "RESIGNED", "RETIRED", "DECEASED", "REMOVED"}
KINDS_MA = {"ACQUISITION", "MERGER", "DISPOSAL", "SCHEME_OF_ARRANGEMENT"}
STAGES = {"INTENT", "BOARD_APPROVED", "COURT_SANCTIONED", "COMPLETED", None}
DIRS = {"ACQUIRER", "TARGET", None}
PERIODS = {"FINAL", "INTERIM", None}


def ocr_text(doc_id: str) -> str:
    p = BASE / "ocr" / f"{doc_id}.json"
    if not p.exists():
        return ""
    d = json.loads(p.read_text(encoding="utf-8"))
    parts = []
    for pg in d.get("pages", []):
        parts.append(pg.get("embedded_text") or "")
        parts.append(pg.get("ocr_text") or "")
    return re.sub(r"\s+", "", " ".join(parts)).lower()


def letters(s: str) -> str:
    """Letters only, with OCR look-alikes l/i folded together (lqbal == iqbal)."""
    return re.sub(r"[^a-z]", "", s.lower()).replace("l", "i")


def amount_forms(a: float) -> list[str]:
    forms = {f"{a:.2f}", f"{a:.1f}", f"{a:g}"}
    if a == int(a):
        forms |= {f"{int(a)}/", f"{int(a)}.", f"{int(a)}%", f"{int(a)}"}
    return [f.lower() for f in forms]


def main() -> None:
    labels = [json.loads(l) for l in (BASE / "llm_labels.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    seen = Counter(r["doc_id"] for r in labels)
    flags, counts, checked = [], Counter(), Counter()

    def flag(r, check, detail):
        counts[check] += 1
        flags.append({"doc_id": r["doc_id"], "event_type": r["event_type"], "check": check,
                      "detail": detail, "confidence": r.get("confidence"), "note": r.get("note", "")})

    for r in labels:
        ev, det, doc = r["event_type"], r.get("details") or {}, r["doc_id"]
        text = ocr_text(doc)
        text_l = letters(text)
        checked["labels"] += 1
        if seen[doc] > 1:
            flag(r, "dup", f"labelled {seen[doc]} times")
        if ev not in EVENTS:
            flag(r, "schema", f"event_type {ev}")
        if ev == "EXEC_CHANGE":
            for c in det.get("changes", []):
                checked["person"] += 1
                if c["role"] not in ROLES or c["action"] not in ACTIONS:
                    flag(r, "schema", f"{c['role']}/{c['action']}")
                sur = letters(c["person"].split()[-1]) if c["person"] else ""
                if sur and sur not in text_l:
                    flag(r, "person", c["person"])
                if c.get("effective_date"):
                    checked["date"] += 1
                    if c["effective_date"][:4] not in text:
                        flag(r, "date", c["effective_date"])
        elif ev == "DIVIDEND":
            if det.get("period") not in PERIODS:
                flag(r, "schema", f"period {det.get('period')}")
            if det.get("amount") is not None:
                checked["amount"] += 1
                if not any(f in text for f in amount_forms(det["amount"])):
                    flag(r, "amount", det["amount"])
            if det.get("fiscal_year"):
                checked["fy"] += 1
                if str(det["fiscal_year"]) not in text:
                    flag(r, "fy", det["fiscal_year"])
        elif ev == "MERGER_ACQUISITION":
            if det.get("kind") not in KINDS_MA or det.get("stage") not in STAGES or det.get("direction") not in DIRS:
                flag(r, "schema", f"{det.get('kind')}/{det.get('stage')}/{det.get('direction')}")

    out = BASE / "label_check.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["doc_id", "event_type", "check", "detail", "confidence", "note"])
        w.writeheader()
        w.writerows(flags)
    print("checked:", dict(checked))
    print("flagged:", dict(counts))
    print("labels by event:", dict(Counter(r["event_type"] for r in labels)))
    print("labels by confidence:", dict(Counter(r.get("confidence") for r in labels)))
    print(f"wrote {len(flags)} rows to {out}")


if __name__ == "__main__":
    main()
