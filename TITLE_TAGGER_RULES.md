# Title tagger: v1 rules, what went wrong, and why we wrote v2

The title tagger reads only an announcement's **title** and gives it one of 15 event types.
No machine learning: it is a list of keyword rules, and **the first rule that matches wins**.

- Rules: `src/extraction/schema.py` (`EVENT_PATTERNS` = v1, `PRIORITY_PATTERNS_V2` = the v2 additions)
- Run on all titles: `python -m src.extraction.tag_events`
- Scores: `python -m src.eval.eval_gold` → `data/gold/eval_results.json`

**In short:** v1 got 118 of 150 dev documents right. We read its 32 mistakes, saw that most came from one
cause (a broad word matched before the specific phrase), and added 7 specific rules that are checked first.
v2 gets 139 of 150 right on dev. On the verified test set, accuracy rose from 0.818 to **0.923**.

---

## 1. The v1 rules

Written by hand from common title wording, before we had a gold set. The title is lowercased and checked from
top to bottom. If nothing matches, the type is `OTHER`.

| Order | Type | Title contains any of |
|---|---|---|
| 1 | FINANCIAL_RESULT | financial result, quarterly report, annual report, half yearly, accounts for |
| 2 | BOARD_MEETING | board meeting |
| 3 | DIVIDEND | dividend |
| 4 | AGM_EGM | annual general meeting, extraordinary general meeting, agm, egm, general meeting |
| 5 | EXEC_CHANGE | appointment, resignation, casual vacancy, chief executive, director, company secretary, cfo, change of management, change of chairman |
| 6 | CORP_BRIEFING | corporate briefing, analyst briefing |
| 7 | MERGER_ACQUISITION | merger, amalgamation, acquisition, scheme of arrangement, takeover |
| 8 | RIGHTS_ISSUE | right issue, rights issue, right shares |
| 9 | BUYBACK | buy back, buyback, repurchase |
| 10 | CREDIT_RATING | credit rating, rating report, entity rating |
| 11 | DISCLOSURE_INTEREST | disclosure of interest, substantial shareholder, free float |
| 12 | BOOK_CLOSURE | book closure, closed period, register of members |
| 13 | MATERIAL_INFO | material information, price sensitive |
| 14 | TRANSMISSION_REPORT | transmission of |

---

## 2. What we saw when we tested v1

We compared v1 with the LLM's label, which comes from reading the document, on the **150 dev documents**.
v1 made **32 mistakes**:

| v1 said | Should be | Count | Word that misled it | Example (doc_id) |
|---|---|---|---|---|
| FINANCIAL_RESULT | TRANSMISSION_REPORT | 6 | "quarterly report", "annual report" | "Transmission of Quarterly Report for the Period Ended December 31, 2019" (143910) |
| EXEC_CHANGE | DISCLOSURE_INTEREST | 6 | "director" | "Disclosure of Interest by a Director CEO, or Executive…" (176999) |
| MATERIAL_INFO | MERGER_ACQUISITION | 4 | "material information" | "Material Information" (251220) |
| EXEC_CHANGE | AGM_EGM | 2 | "director" | "UPFL Notice of Election of Directors-Published" (205304) |
| DISCLOSURE_INTEREST | MERGER_ACQUISITION | 2 | "disclosure of interest" | "MATERIAL INFORMATION / DISCLOSURE OF INTEREST" (279323) |
| OTHER | EXEC_CHANGE | 2 | no keyword | "Corporate Announcement" (224401) |
| OTHER | MATERIAL_INFO | 2 | no keyword | "EXTENSION OF SHUT DOWN OF PLANT OF HONDA ATLAS CARS…" (219962) |
| FINANCIAL_RESULT | BOARD_MEETING | 1 | "financial result" | "BOARD MEETING OTHER THAN FINANCIAL RESULTS…" (158268) |
| MERGER_ACQUISITION | BOOK_CLOSURE | 1 | "acquisition" | "Book Closure Under Regulation 9 of the Listed Companies (Substantial Acquisition…)" (254828) |
| MERGER_ACQUISITION | DISCLOSURE_INTEREST | 1 | "acquisition" | "Disclosure under section 110 (3) of the Securities Act…" (131534) |
| MERGER_ACQUISITION | MATERIAL_INFO | 1 | "acquisition" | "Acquisition of Two New Exploration Blocks" (126154) |
| OTHER | BUYBACK | 1 | no keyword (hyphen) | "Purchase (Buy-Back) by Lucky Cement Limited of its own shares" (204358) |
| OTHER | DISCLOSURE_INTEREST | 1 | no keyword | "Intimation for Purchase of shares" (108502) |
| OTHER | MERGER_ACQUISITION | 1 | no keyword | "…Public Announcement of Offer of Sanofi Aventis Pakistan Limited" (191592) |
| RIGHTS_ISSUE | MATERIAL_INFO | 1 | "right shares" | "Injection of PKR 200 million… by way of Right S…" (268852) |

### The three causes

1. **A broad word wins before the specific phrase is checked.** "Disclosure of Interest by a **Director**" reaches
   the EXEC_CHANGE rule (order 5) before the DISCLOSURE_INTEREST rule (order 11). This is the biggest cause.
2. **A keyword is missing.** "Buy-Back" with a hyphen, "Public Announcement of Offer".
3. **The title doesn't say what happened.** "Material Information", "Corporate Announcement". No title rule can
   fix this.

---

## 3. How we decided on v2

- **Cause 1 → put the specific phrase first.** We kept the v1 list as it was and added a short list that is checked
  before it. This is safer than reordering all 14 rules, which could break titles that already worked.
- **Cause 2 → add the missing wording** to the same list.
- **Cause 3 → no title rule.** The LLM reads those documents instead (§6).
- **Use phrases, not single words.** "transmission of" has one meaning; "report" has many.
- **Don't write a rule for a one-off title.** "Acquisition of Two New Exploration Blocks" stays wrong, because a rule
  for it would only memorise one document.

---

## 4. The 7 v2 rules

Checked in this order, before the 14 v1 rules.
"Dev fixed" = dev mistakes corrected. "Titles changed" = how many of all 30,325 KSE-100 titles got a new type.

| # | Title contains | Type | Why we added it | Dev fixed | Titles changed |
|---|---|---|---|---|---|
| 1 | `transmission of` | TRANSMISSION_REPORT | These only send out a report that already exists. The result itself is a separate announcement | 6 | 3,013 |
| 2 | `other than financial result` | BOARD_MEETING | The title says it is **not** about financial results, but v1 saw "financial result" | 1 | 1,010 |
| 3 | `buy-back`, `purchase of (its) own shares` | BUYBACK | v1 only knew "buy back" and "buyback", not the hyphen | 1 | 320 |
| 4 | `disclosure of interest`, `section 110`, `intimation for purchase/sale of shares` | DISCLOSURE_INTEREST | A director **trading shares** is not a change of director | 8 | 4,267 |
| 5 | `book closure under regulation 9` | BOOK_CLOSURE | "Acquisition" here is part of the law's name, not a deal | 1 | 2 |
| 6 | `public announcement of offer`, `public announcement of intention` | MERGER_ACQUISITION | This is the formal wording of a takeover offer, and it has no merger keyword | 2 | 75 |
| 7 | `notice of election of directors`, `section 159` | AGM_EGM | A notice of an **upcoming** election: nobody's role has changed yet (guideline G2) | 2 | 135 |
| | **Total** | | | **21** | **8,822 (29%)** |

No rule broke a dev or test document that v1 had right.

**Biggest effect on the full data:**

| Type | v1 | v2 |
|---|---|---|
| EXEC_CHANGE | 6,705 | 2,354 |
| DISCLOSURE_INTEREST | 53 | 4,320 |
| FINANCIAL_RESULT | 7,755 | 3,734 |
| TRANSMISSION_REPORT | 217 | 3,230 |
| BOARD_MEETING | 3,901 | 4,911 |
| BUYBACK | 25 | 345 |
| MERGER_ACQUISITION | 63 | 130 |

---

## 5. Did v2 work?

| | Dev (150), LLM labels | | Test (138), verified labels | |
|---|---|---|---|---|
| | Accuracy | Macro-F1 | Accuracy | Macro-F1 |
| v1 | 0.787 | 0.762 | 0.818 | 0.812 |
| **v2** | **0.927** | **0.896** | **0.923** | **0.905** |

Test scores use `sample_weight`. Source: `data/gold/eval_results.json` → `type_test_v1`, `type_test_v2`. The dev
scores are not in that file; to recompute them, run `tag_event_v1` and `tag_event` on the dev titles in
`data/gold/gold_sample.csv` and compare with `data/gold/llm_labels.jsonl`.

**Test F1 of the types that improved**

| Type | v1 | v2 |
|---|---|---|
| EXEC_CHANGE | 0.45 | 0.94 |
| DISCLOSURE_INTEREST | 0.56 | 0.98 |
| FINANCIAL_RESULT | 0.69 | 1.00 |
| TRANSMISSION_REPORT | 0.86 | 0.98 |
| AGM_EGM | 0.91 | 0.94 |

**How independent is the test score?** The rules were written from the list of dev mistakes. However, v1's test
scores and mix-up counts had already been printed before v2 was written, so the test set was not completely unseen.
Also, on the test set only rules 1 and 4 changed any label; the other five have no test evidence of their own.

---

## 6. What v2 still gets wrong

11 of the 32 dev mistakes remain:

| Remaining mistake | Count | Why we left it |
|---|---|---|
| Merger titled only "Material Information" | 3 | Title says nothing → the LLM reads these documents |
| Merger titled "Material Information / Disclosure of Interest" | 2 | Title gives the wrong hint |
| Exec change titled "Corporate Announcement" or "Miscellaneous Information" | 2 | Title says nothing |
| Plant shutdown, sales data → MATERIAL_INFO | 2 | Wording differs every time |
| "Acquisition of Two New Exploration Blocks", "Injection of PKR 200 million… by way of Right Shares" | 2 | One-off titles |

This is why mergers have a test recall of only 0.58 from titles, and why all 1,324 "Material Information" titles go
to OCR + LLM.

### Found later: board meetings tagged as EXEC_CHANGE (3 Dec 2026)

v1's BOARD_MEETING rule needs the exact words "board meeting". Titles like **"Notice of Board of Directors Meeting"**
don't contain them, so they fall through to EXEC_CHANGE because of the word "director". It is cause 1 again.

- About **355 of the 2,354** EXEC_CHANGE titles (15%) look like this. Most are board meeting notices; a few are about
  directors' share trades.
- The gold set did not show it: the test set has only 9 EXEC_CHANGE documents and none has such a title. So the 0.94
  above is too optimistic for the full data.
- It was found while checking OCR on image notices (doc 125741, Abbott).
- **Status: not fixed yet.** Proposed v3: board meeting titles → BOARD_MEETING, directors' trades →
  DISCLOSURE_INTEREST. The 355 is a keyword count, not checked title by title.

---

## 7. How to explain it in one minute

> "Version 1 was a simple keyword list. We tested it on 150 documents and read every mistake. Most had the same cause:
> a general word such as *director* matched before the specific phrase *disclosure of interest*. So we added seven
> specific phrases that are checked first. Accuracy on the verified test documents went from 82% to 92%. Where the
> title says nothing, such as *Material Information*, no title rule can work, so the LLM reads the document."
