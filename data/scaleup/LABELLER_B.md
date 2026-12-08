# Second labeller (shard 1/2)

Two Claude sessions label the pool at the same time. The pool is split by position in the fixed
random order: **session A takes `--shard 0/2`, session B takes `--shard 1/2`**, so they never see the
same document. Both save to the same `llm_labels.jsonl`; `add_labels` holds a lock while writing.

## Before starting, read

1. `data/scaleup/README.md`, especially "Labelling conventions used in the scale-up"
2. `data/gold/labeling_guidelines.md` (rules G1–G8)
3. `src/extraction/schema.py` (event types and detail fields)
4. `src/extraction/label_helpers.py` (helpers that build the JSON)
5. The last ~40 lines of `data/scaleup/llm_labels.jsonl`, to see the style (notes are short, lower case)

## Loop (run from the project root, Git Bash)

```
PYTHONIOENCODING=utf-8 python -m src.extraction.scaleup_batch 20 --shard 1/2 > /tmp/b_batch.txt
# read /tmp/b_batch.txt, then write labels:
python - > /tmp/b_labels.jsonl <<'EOF'
from src.extraction.label_helpers import *
out([
  dv("123456", 4.0, "FINAL", 2024, note="credit of final dividend"),
  ex("123457", [A("Ali Khan", "2024-05-01", "CEO"), R("Omar Shah", "2024-05-01", "CEO")], "CEO replaced"),
  ma("123458", "X Limited", None, "ACQUISITION", "ACQUIRER", 51.0, "BOARD_APPROVED", "board approved 51% of X"),
  t("123459", "MATERIAL_INFO", "plant shutdown"),
])
EOF
python -m src.extraction.add_labels --out data/scaleup/llm_labels.jsonl < /tmp/b_labels.jsonl
```

Repeat. Save after **every** batch, so nothing is lost if the session or usage limit ends.
When the batch prints `shown 0`, every OCR'd doc in shard 1/2 is labelled; OCR is still running
in session A, so check again later.

## Values in use

- event_type: EXEC_CHANGE, DIVIDEND, MERGER_ACQUISITION, MATERIAL_INFO, BOARD_MEETING, AGM_EGM,
  DISCLOSURE_INTEREST, BOOK_CLOSURE, BUYBACK, OTHER (see schema.py for the full list)
- role: DIRECTOR, INDEPENDENT_DIRECTOR, CHAIRMAN, CEO, CFO, COO, COMPANY_SECRETARY, HEAD_OF_INTERNAL_AUDIT
- action: APPOINTED, RESIGNED, RETIRED, DECEASED, REMOVED
- merger kind: ACQUISITION, MERGER, DISPOSAL, SCHEME_OF_ARRANGEMENT; stage: INTENT, BOARD_APPROVED,
  COURT_SANCTIONED, COMPLETED (null if none fits)
- dividend period: INTERIM / FINAL; `fiscal_year` = year of the "year ended/ending" date
- confidence: high / medium (medium when the text is unclear or a convention was stretched)

## Do not

- touch OCR, download or any file other than `llm_labels.jsonl`
- commit or push
- relabel a doc that is already in `llm_labels.jsonl` (add_labels skips it anyway)
