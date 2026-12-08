# Scale-up: OCR + LLM labels for the 5,680 routed documents

Everything here is saved as it happens. If a session stops, nothing already written is lost;
re-run the same command and it continues where it stopped.

| File | What it holds |
|---|---|
| `pool.csv` | The 5,680 documents (`routed_by` = why it is here; `title_type` = title tagger v2; `event_type` = page-cap type for OCR) |
| `pdfs/` | Downloaded PDFs / GIF scans (not in git) |
| `ocr/<doc_id>.json` | OCR output, same format as `data/gold/ocr/` |
| `llm_labels.jsonl` | One label per line, appended batch by batch. `source` set = reused from gold / MI check; no `source` = labelled in the scale-up |
| `progress.json` | Counts, written by the status command |
| `logs/` | Download and OCR logs |

## Commands (run from the project root)

```
python -m src.extraction.make_pool                                   # pool + download (resumable)
python -m src.extraction.ocr --base data/scaleup --sample pool.csv --only-downloaded --skip-embedded --workers 6   # OCR (skips done files)
python -m src.extraction.scaleup_status                              # progress
python -m src.extraction.next_batch 15 --base data/scaleup --sample pool.csv   # next docs to label
python -m src.extraction.add_labels --out data/scaleup/llm_labels.jsonl < batch.jsonl   # save labels
```

## OCR setting

PDF pages are read **without** RapidOCR's upside-down-line check (`use_cls`), as images already were. With the check
on, scale-up doc 281942 lost 11 of 42 lines, including the deal itself. On 30 earlier test pages, off was better on 11 and worse on 0.
If a page's confidence is below 0.85, it is read again with the check on and the better reading is kept.
Pages that already have embedded PDF text (200+ characters) are not OCR'd in the scale-up (`--skip-embedded`): the labeller reads the embedded text anyway. 6 workers, because 10 ran out of memory on this 7.5 GB machine.
Files carry `"ocr_version": 2`. Files copied from the gold set / MI check are version 1 (they already have labels).

## Labelling method (same as the validated gold-set method)

- Claude reads the OCR/embedded text **without the title or tagger label** (`next_batch` hides them), in a fixed random order (seed 11), so any finished part is a random sample of the pool.
- Rules: `data/gold/labeling_guidelines.md` (G1–G8). Detail templates: `src/extraction/schema.py`.
- Validated on the gold test set: event type accuracy 0.955 / macro-F1 0.944; entity fields 0.95–1.00 (`data/gold/eval_results.json`).
- Each batch is appended to `llm_labels.jsonl` right after it is read; `add_labels` skips doc_ids already there.

## Labelling conventions used in the scale-up (on top of G1–G8)

- `fiscal_year` = year of the "year ended / ending" date; null for quarter or half-year dividends with no year-end stated.
- Book-closure notices for a declared dividend → DIVIDEND, with the closure dates.
- Newspaper clippings or notices that report a dividend credit → DIVIDEND. Clippings about withheld dividends or unclaimed shares → OTHER.
- Re-appointments (chairman, CEO) → EXEC_CHANGE, APPOINTED, confidence medium.
- "Ceased to be" → RESIGNED. "Completion of term" / "retiring" → RETIRED.
- Section 159(4) candidate lists and "number of directors fixed" → AGM_EGM (G2). An election *result* → EXEC_CHANGE, listing every elected person.
- A death or resignation that was only announced earlier and is mentioned in passing is not an entity.
- Honorifics and ranks are dropped from names: Mr/Ms/Dr/Syed/Mian/Capt (Retd)/Lt Gen/Maj Gen/Brig.
- Section 110 or substantial-acquisition disclosures → DISCLOSURE_INTEREST (v2 rule 4, gold 131534), even when a company buys a stake.
- Takeover Regulation 9 book closure → BOOK_CLOSURE.
- MERGER_ACQUISITION `direction`: ACQUIRER when the company buys; TARGET when the company itself is being bought; null for a disposal of a subsidiary. For a disposal, `counterparty` = the company being sold.
- New wholly owned subsidiaries, plant shutdowns, licences, drilling results, asset sales (not of a company) → MATERIAL_INFO.
- Share-registrar changes → OTHER.
