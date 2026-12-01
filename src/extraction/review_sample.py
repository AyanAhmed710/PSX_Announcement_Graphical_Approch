"""Human-review sheet for the gold TEST split (139 docs).

The test split was reduced on 2026-12-01 to a class-balanced sample of the
original 250: every doc the LLM labelled EXEC_CHANGE / DIVIDEND /
MERGER_ACQUISITION (entity F1 needs all of them) plus 8 random docs per other
class (seed 23). `sample_weight` in gold_sample.csv = original class size in
the 250 / docs kept, so event-type metrics still estimate the original split.
This script no longer samples; it lays out all remaining test docs.

Usage:
    python -m src.extraction.review_sample
Output: data/gold/review_sample.xlsx
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extraction import schema  # noqa: E402

GOLD = ROOT / "data" / "gold"
ENTITY_TYPES = {"EXEC_CHANGE", "DIVIDEND", "MERGER_ACQUISITION"}


def readable(event_type: str, d: dict | None) -> str:
    """One-line human-readable view of the LLM's template details."""
    if not d:
        return ""
    if event_type == "EXEC_CHANGE":
        return " | ".join(
            f"{c.get('person')} — {c.get('role')} — {c.get('action')}"
            + (f" (eff. {c['effective_date']})" if c.get("effective_date") else "")
            for c in d.get("changes") or [])
    if event_type == "DIVIDEND":
        amt = d.get("amount")
        unit = {"RS_PER_SHARE": "Rs/share", "PERCENT": "%"}.get(d.get("unit"), d.get("unit") or "")
        parts = [d.get("kind") or "?", f"{amt} {unit}" if amt is not None else "amount: none",
                 d.get("period") or "period: none"]
        if d.get("interim_number"):
            parts.append(f"interim #{d['interim_number']}")
        parts.append(f"FY {d.get('fiscal_year') or 'none'}")
        if d.get("book_closure_from"):
            parts.append(f"book closure {d['book_closure_from']} → {d.get('book_closure_to')}")
        return ", ".join(parts)
    if event_type == "MERGER_ACQUISITION":
        cp = d.get("counterparty") or "counterparty: none"
        if d.get("counterparty_symbol"):
            cp += f" ({d['counterparty_symbol']})"
        stake = f"{d['stake_pct']}%" if d.get("stake_pct") is not None else "stake: none"
        return f"{d.get('kind')} — {cp} — {d.get('direction') or 'direction: none'} — {stake} — {d.get('stage')}"
    return json.dumps(d, ensure_ascii=False)


def build() -> pd.DataFrame:
    sample = pd.read_csv(GOLD / "gold_sample.csv", dtype={"doc_id": str})
    labels = pd.read_json(GOLD / "llm_labels.jsonl", lines=True, dtype={"doc_id": str})
    df = sample.merge(labels, on="doc_id", suffixes=("_tagger_v1", ""))
    out = df[df["split"] == "test"].copy()
    out["title_tagger_v2"] = out["title"].map(schema.tag_event)
    out["llm_entities"] = [readable(t, d) for t, d in zip(out["event_type"], out["details"])]
    out["llm_details"] = out["details"].map(lambda d: json.dumps(d, ensure_ascii=False) if isinstance(d, dict) else "")
    out["local_pdf"] = out["doc_id"].map(lambda x: str((GOLD / "pdfs" / f"{x}.pdf").resolve()))
    out = out.rename(columns={"event_type": "llm_event_type", "confidence": "llm_confidence", "note": "llm_note"})
    for c in ["type_correct", "correct_event_type", "correct_details", "reviewer_notes"]:
        out[c] = ""
    out["is_entity"] = out["llm_event_type"].isin(ENTITY_TYPES).map({True: "yes", False: ""})
    return out.sort_values(["is_entity", "llm_event_type", "symbol"], ascending=[False, True, True])


def main() -> None:
    df = build()
    cols = ["doc_id", "symbol", "date", "title", "local_pdf", "pdf_url", "title_tagger_v2",
            "llm_event_type", "llm_confidence", "llm_entities", "llm_note", "llm_details",
            "type_correct", "correct_event_type", "correct_details", "reviewer_notes",
            "is_entity", "sample_weight"]
    out = GOLD / "review_sample.xlsx"
    with pd.ExcelWriter(out, engine="openpyxl") as xl:
        df[cols].to_excel(xl, sheet_name="review", index=False)
        pd.DataFrame({"How to review": [
            "1. Open the PDF (local_pdf after running make_gold_sample --download-only, or pdf_url).",
            "2. type_correct: pick Y if llm_event_type is right, N if wrong. If N, write the right type in correct_event_type.",
            "3. Entity rows (is_entity = yes): compare llm_entities with the PDF. If anything is wrong OR missing,",
            "   copy llm_details into correct_details and fix it: correct wrong values, ADD missed people/values, remove extra ones.",
            "   Leave correct_details empty when the entities are fully right.",
            "4. Name spelling variants are fine (Mr. Ghias Khan = Ghias Khan). Values not stated in the PDF stay null.",
            "5. Guidelines for ambiguous cases: data/gold/labeling_guidelines.md (G1-G8).",
            "6. Do not edit sample_weight. When done: python -m src.extraction.apply_review --sheet review_sample.xlsx",
            "Event types: " + ", ".join(schema.EVENT_TYPES),
        ]}).to_excel(xl, sheet_name="guide", index=False)
        ws = xl.sheets["review"]
        widths = {"title": 45, "llm_entities": 70, "llm_note": 35, "llm_details": 25, "local_pdf": 22,
                  "pdf_url": 22, "correct_details": 40, "reviewer_notes": 30, "correct_event_type": 22}
        for i, c in enumerate(cols, 1):
            ws.column_dimensions[get_column_letter(i)].width = widths.get(c, 14)
            ws.cell(1, i).font = Font(bold=True)
        fill = PatternFill("solid", fgColor="FFF4CC")
        n = len(df) + 1
        for c in ["type_correct", "correct_event_type", "correct_details", "reviewer_notes"]:
            col = cols.index(c) + 1
            for r in range(1, n + 1):
                ws.cell(r, col).fill = fill
        yn = DataValidation(type="list", formula1='"Y,N"', allow_blank=True)
        ws.add_data_validation(yn)
        yn.add(f"{get_column_letter(cols.index('type_correct') + 1)}2:{get_column_letter(cols.index('type_correct') + 1)}{n}")
        for r in range(2, n + 1):
            cell = ws.cell(r, cols.index("local_pdf") + 1)
            cell.hyperlink = cell.value
            cell.font = Font(color="2A78D6", underline="single")
            for c in range(1, len(cols) + 1):
                ws.cell(r, c).alignment = Alignment(vertical="top", wrap_text=cols[c - 1] == "llm_entities")
        ws.freeze_panes = "C2"
        xl.sheets["guide"].column_dimensions["A"].width = 130
    # shareable CSV: public PDF links instead of local paths, plus a reviewer column
    csv_cols = ["reviewer"] + [c for c in cols if c != "local_pdf"]
    csv_out = GOLD / "review_sample.csv"
    df.assign(reviewer="")[csv_cols].to_csv(csv_out, index=False, encoding="utf-8-sig")
    print(f"{len(df)} docs -> {out} and {csv_out}")
    print(df.groupby("llm_event_type").agg(n=("doc_id", "size"), weight=("sample_weight", "first")).to_string())


if __name__ == "__main__":
    main()
