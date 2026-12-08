# PSX Temporal Knowledge Graph: Project Handbook (Group 4)

**Who this is for:** a team member who wasn't in every session and needs to understand, and explain, the whole
project. It covers what we built, why, every number, every problem we hit and how we solved it, and what comes
next.

**Status as of 2026-12-01:**
- Data collection, EDA, event schema and title tagger: done.
- Gold set: OCR'd, labelled, verified, scored.
- Extraction F1: done.
- Next: scale-up extraction, then the knowledge graph and forecasting models.

Every number here can be traced to a file in the repository: `path → key` is given wherever it matters.
Repository: https://github.com/AyanAhmed710/PSX_Announcement_Graphical_Approch

---

## 0. The project in one page

1. **Collect the data.** We scraped every company announcement on the Pakistan Stock Exchange (PSX) data portal from
   2018 to today: 125,115 announcements from 667 companies. We narrowed the work to the **100 KSE-100 companies:
   30,325 announcements** after cleaning.
2. **Explore it (EDA).** Announcement types are very unbalanced. Titles mostly say what the announcement is. Each
   company has a dense event history (median 5 days between announcements). There is strong quarterly seasonality.
3. **Define the classes.** We use **15 event types** for extraction and the graph, and **11 forecast classes** for
   prediction: the 10 big categories, plus RARE_EVENT for the 5 small types.
4. **Classify cheaply first.** A rule-based **title tagger** (keyword rules on the title) labels every announcement
   for free. Version 2 fixes v1's mistakes using rules learned from a development set.
5. **Extract entities where they matter.** Three event types carry the information the graph needs:
   - **exec changes**: people, roles, actions;
   - **dividends**: amounts, periods;
   - **mergers/acquisitions**: counterparty, stake.

   For these an **LLM reads the PDF** (OCR'd if scanned) and fills a fixed template.
6. **Measure it (gold set).** We sampled documents, OCR'd them, had the LLM label them from the content only, and
   then had the labels checked: **ground truth = human + second-model verification, 138 test documents**.
7. **Result (extraction F1, LLM vs ground truth):**
   - event type: accuracy **0.955**, macro-F1 **0.944**;
   - entities: exec change **1.00**, dividend **1.00**, merger **0.95–0.97**.
8. **Key discovery:** a bare **"Material Information"** title often hides a merger or exec change. A random check of
   60 such documents found **30% hide an entity event**. So all 1,324 such documents are also routed to OCR + LLM.
9. **Scale-up workload:**
   - **5,680 documents** (5,142 PDFs + 538 image scans) go to OCR + LLM: 2,354 exec change, 1,872 dividend,
     130 merger and 1,324 "Material Information" titles;
   - the other ~24.6k announcements keep their title label.
10. **Next:** run the scale-up, resolve entities (link the same person across companies), build the temporal
    knowledge graph, train the forecasting model, and compare it against the frequency and text-only baselines.

---

## 1. The brief and how each requirement is met

**The brief (Group 4: PSX Temporal Knowledge Graph):**
- Extract companies, executives, dividends, mergers and other events from PSX filings into a time-aware knowledge
  graph.
- Train a temporal graph model to predict the next likely event for a company.
- Compare it with a frequency baseline and a text-only model.
- Split the data strictly by time.
- Report extraction F1, MRR, Hits@k and event-forecasting macro-F1, separately per event type.
- Stretch: test whether graph features improve a volatility model.

| Requirement | How we meet it | Status |
|---|---|---|
| Extract companies, executives, dividends, mergers, other events | Event type for every announcement (title tagger v2, or the LLM for routed documents). Entity templates for exec change, dividend and merger, filled by the LLM | Method validated on the gold set; scale-up next |
| Time-aware knowledge graph | Quadruples `(head, relation, tail, date)`; nodes for Company, Person, Sector, EventType | Designed (§16) |
| Temporal graph model predicting the next event | RE-GCN / TGN-style model over the quadruples | Next phase |
| Frequency baseline, text-only baseline | Per-company frequency + seasonality; classifier over recent titles | Naive baselines measured in EDA (§6.9) |
| Strict time split | train ≤ T1 < validation ≤ T2 < test, by announcement date; vocabularies and statistics from train only | Designed; EDA baselines already use train ≤ 2024, test 2025+ |
| Extraction F1 | Gold set: LLM vs ground truth, per event type and per entity field | **Done** (§13) |
| MRR, Hits@k | Time-aware filtered link prediction on held-out quadruples | Next phase |
| Forecasting macro-F1 per event type | 11 forecast classes, reported per class | Next phase |
| Stretch: volatility | Graph features added to a volatility model on daily prices | Optional |

---

## 2. Glossary

| Term | Meaning |
|---|---|
| **PSX** | Pakistan Stock Exchange. Listed companies must publish "announcements" (letters, usually PDFs) on its portal |
| **KSE-100** | The main PSX index: 100 large companies. Our working set |
| **Announcement / filing / document** | One item on the portal: date, time, company symbol, title, and usually a PDF link |
| **Title** | The subject line of the announcement as shown on the portal |
| **Material Information** | Price-sensitive news a company must disclose (PSX rule 5.6.1(a)). Many companies use "Material Information" as the *title* for any such news, so the title says nothing about the content |
| **Event type** | Our label for what an announcement is (15 types, §7) |
| **Forecast class** | The grouped label the forecasting model predicts (11 classes, §7) |
| **Entity / entity template** | Structured details we extract: people in exec changes, amounts in dividends, counterparties in mergers |
| **Title tagger** | Our rule-based classifier: keyword rules applied to the title. v1 = original rules, v2 = improved |
| **OCR** | Optical character recognition: reading text from scanned page images |
| **Embedded text** | Text already stored inside a PDF, as opposed to text in an image |
| **LLM** | Large language model. Here: Claude, reading document text and filling labels and templates |
| **Gold set** | Documents with verified labels, used to measure accuracy |
| **dev / test split** | dev = used to find mistakes and improve rules; test = never used for tuning, used for reported scores |
| **Ground truth** | The labels we trust as correct: here, LLM labels after verification by the team or a second model |
| **Precision** | Of the items predicted as X, the share that really are X |
| **Recall** | Of the items that really are X, the share that were found |
| **F1** | Harmonic mean of precision and recall: 2PR/(P+R) |
| **Macro-F1** | Average of the per-class F1 scores, each class counted equally |
| **Micro (summed) F1** | Add TP/FP/FN across all documents first, then compute F1. Used for entity fields |
| **TP / FP / FN** | True positive (correct), false positive (wrong or extra), false negative (missed) |
| **Sample weight** | How many original documents a sampled document stands for, used to make a class-balanced sample representative |
| **CER** | Character error rate: character-level difference between two texts |
| **Word recall (OCR)** | Share of the reference words that also appear in the OCR text (ignores order and spacing) |
| **MRR / Hits@k** | Ranking metrics for link prediction: mean reciprocal rank of the true answer; share where the true answer is in the top k |
| **Routing** | Deciding whether an announcement is labelled from its title only, or goes to OCR + LLM |

---

## 3. Timeline

| When | Phase | What happened |
|---|---|---|
| 16 Nov | Plan + scraping | Reverse-engineered the PSX portal API; full scrape of all companies, 2018+ |
| 16 Nov | Subset | Chose KSE-100 as the working set |
| 16–17 Nov | EDA v1 | Two notebooks (all companies, KSE-100); class imbalance, seasonality, title patterns |
| 17 Nov | Schema | 15 event types; first forecast grouping (later revised) |
| 17 Nov | Gold sample | 400 docs, stratified by title type; dev 150 / test 250; PDFs downloaded |
| 17 Nov | OCR + LLM labels | OCR of 400 PDFs (local); LLM labelled all 400 from content only |
| 17 Nov | Tagger v2 | 7 priority rules from dev errors; first gold-set report; GitHub push |
| 30 Nov | Review sample | Test split reduced to a 139-doc class-balanced sample with weights, for human review |
| 30 Nov–1 Dec | Cleanup + EDA v2 | Removed out-of-scope files; new EDA on the final classes; forecast classes revised to 11 |
| 1 Dec | Annexure fix | Found a merger hidden in an annexure (doc 272284); OCR rule added |
| 1 Dec | Material Information check | 60 random "Material Information" docs OCR'd and LLM-labelled |
| 1 Dec | Verification | Team verified 67 test docs; a second model verified 71; ground truth = combined (138) |
| 1 Dec | Extraction F1 | Final scores; notebooks and reports updated |

---

## 4. Data collection

### 4.1 Source: the PSX data portal (dps.psx.com.pk)
The portal has no public API. We reverse-engineered its internal one from the page's JavaScript
(`static/script.js`):

| Endpoint | Returns |
|---|---|
| `POST /announcements` (form: `type=C`, `symbol`, `query`, `count`, `offset`, `date_from`, `date_to`, `page=annc`) | An HTML table of announcements: date, time, symbol, name, title, PDF link |
| `GET /symbols` | JSON list of all 1,060 listed instruments |
| `GET /indices/KSE100` | HTML table of the current KSE-100 constituents with index weights |
| `GET /download/document/{id}.pdf` | The PDF of an announcement |

### 4.2 Problems we hit while scraping, and the fixes

| # | Problem | How we found it | Fix |
|---|---|---|---|
| 1 | Requests returned 403/404 | Every request failed | Every page embeds a token (`window.__ps._k`); it must be sent back as the `X-Req-Id` header, along with browser-like headers (Referer, Origin, X-Requested-With). `src/scraping/psx_client.py` fetches the token automatically and refreshes it |
| 2 | **The server returns at most 100 rows per request**, whatever `count` says. The first scrape only got the newest ~100 announcements per company | Counts looked too small (HBL had 86) | Paginate using the "Showing X to Y of **N** entries" total and step `offset` by the batch size. HBL went from 86 to **1,009** after the fix; we re-scraped everything |
| 3 | The server ignores `date_from` | Old announcements (back to ~2005) came back anyway | Keep the full history in raw files; apply the 2018+ cut at export |
| 4 | Junk rows ("View PDF" with no title) and exact duplicate reposts | EDA | Removed in cleaning (~100 junk rows, ~1.4k duplicates in the full set) |
| 5 | CSV export failed with `PermissionError` | The file was open in Excel | `_safe_write()` writes `name_1.csv` if the target is locked |
| 6 | The KSE-100 list parsed only 83 symbols | Symbols had status suffixes ("ABL XD") | Take the first token of the cell; all 100 now parse |
| 7 | Claude Code's auto-mode safety classifier blocked the scraper | Commands denied | You approved the scraper commands via `/permissions` |

Rate limit: 1 request/second, with automatic retries (tenacity). Code: `src/scraping/`
(`psx_client.py`, `scrape_announcements.py`, `export_csv.py`, `make_subset.py`).

### 4.3 Datasets

| Dataset | Size | File |
|---|---|---|
| Listed instruments | 1,060 (equities, bonds/TFCs, ETFs) | `data/companies.csv` |
| All announcements 2018+ (667 companies) | 125,115 raw; 123,641 cleaned | raw files in `data/raw/` (not in git). The full-company CSVs were removed on 1 Dec as out of scope; regenerate with `python -m src.scraping.export_csv` |
| KSE-100 constituents and weights | 100 symbols | `data/kse100_symbols.json`, `data/kse100_weights.csv` |
| **KSE-100 announcements** | 30,941 raw → **30,325 cleaned** | `data/announcements_kse100.csv` → `data/processed/events_kse100.csv` |
| KSE-100 announcements with a file | **30,323 (99.99%)**: 26,729 PDF + 3,594 image (GIF scan); 2 have none | same, columns `file_url`, `file_type`; image links in `data/image_links.csv` |
| Date range | 2018-01-01 → 2026-11-16 | same |

`data/processed/events_kse100.csv` is the working file. Each row has `event_type` (tagger v2), `forecast_class`, `file_url` and
`file_type` (pdf, image or none), in clock order within each company.
Build it with `python -m src.extraction.tag_events`.

### 4.4 Why KSE-100 only (decision)
- These are the most market-relevant companies, with the densest announcement histories (good for forecasting).
- PDF volume is manageable. All ~27k KSE-100 PDFs would be about 13 GB; across all companies, far more.
- The brief's metrics need per-type evaluation, not universe-wide coverage.
- The full 667-company data still exists in `data/raw/` if ever needed.

---

## 5. EDA (exploratory data analysis)

Notebook: **`EDA/kse100_eda.ipynb`**, run on `events_kse100.csv` with tagger v2 and the 11 forecast classes.
Section numbers (§) below refer to the notebook.

| § | Finding | Number |
|---|---|---|
| 0 | Size | 30,325 announcements, 100 companies, 2018-01-01 → 2026-11-16; all but 2 have a file (88.1% PDF, 11.9% image scan); 0 duplicates after cleaning |
| 1 | Volume | ~3.0k per year (2019–2022) rising to ~3.7–3.9k (2023–2025); 2026 partial |
| 2 | Uneven activity | 16 to 931 announcements per company (median 264); only weakly tied to index weight (r = 0.37). Most active: PSX 931, PKGS 739, BAFL 606, HBL 580 |
| 3 | Class shares | BOARD_MEETING 16.2%, DISCLOSURE_INTEREST 14.2%, FINANCIAL_RESULT 12.3%, TRANSMISSION_REPORT 10.7%, OTHER 10.6%, AGM_EGM 9.6%, EXEC_CHANGE 7.8%, DIVIDEND 6.2%, MATERIAL_INFO 5.3%, CORP_BRIEFING 4.3%, BUYBACK 1.1%, BOOK_CLOSURE 0.9%, MERGER_ACQUISITION 0.4%, RIGHTS_ISSUE 0.3%, CREDIT_RATING 0.1% |
| 4 | Forecast classes | RARE_EVENT = 2.8% (BUYBACK 345, BOOK_CLOSURE 275, MERGER 130, RIGHTS 94, CREDIT_RATING 18) |
| 5 | Mix over time | Stable 2019–2026. **2018 is anomalous**: 32.9% OTHER vs ~8% later, because titles were formatted differently. CORP_BRIEFING rises steadily (0.5% → 7.3%). RARE_EVENT spikes in 2023 (buy-back daily reports) |
| 6 | Seasonality | Results, transmission reports, AGMs and briefings cluster in reporting months; 25–33% of each such class falls in its peak month (October/November) |
| 7 | Dense streams | Median gap between a company's announcements: **5 days**; 14.8% are same-day; only 0.8% of gaps exceed 90 days; median 3 per active company-month |
| 8 | Transitions | P(next \| current): BOARD_MEETING → FINANCIAL_RESULT 45%; FINANCIAL_RESULT → TRANSMISSION_REPORT 42%; DISCLOSURE_INTEREST → DISCLOSURE_INTEREST 54%; RARE_EVENT → RARE_EVENT 42% |
| 9 | Naive forecasting baselines (train ≤ 2024, test 2025+, 22,931 train / 7,294 test pairs) | Global majority: acc 0.154, macro-F1 0.024. Repeat last class: 0.225 / 0.227. Company majority: 0.214 / 0.128. Transition majority: 0.335 / 0.263. **Company × transition: 0.344 / 0.292, the floor the graph model must beat** |
| 10 | OCR routing pool | 2,354 + 1,872 + 130 + 1,324 = **5,680 documents** (§15) |
| 11 | Data quality | 6–16% of files per year are image scans instead of PDFs (47% of DISCLOSURE_INTEREST); title length median 54 characters |

**Implications:**
- Training should start in 2019, or treat 2018 carefully.
- Calendar features make a strong baseline.
- Transition history is the main predictive signal.
- There is enough history per company for sequence and graph models.

---

## 7. Event schema: 15 types and 11 forecast classes

Defined in `src/extraction/schema.py` (`EVENT_TYPES`, `FORECAST_CLASSES`, `RARE_TYPES`).

### 7.1 The 15 event types (extraction and graph)

| Event type | Meaning | Entity template? |
|---|---|---|
| FINANCIAL_RESULT | Results announcement (quarterly, half-year, annual, Form-3) | – |
| BOARD_MEETING | Notice of an upcoming board meeting (with or without a closed period) | – |
| DIVIDEND | Cash/bonus/specie dividend declared, approved, credited or dispatched | ★ |
| AGM_EGM | General meeting notices and results | – |
| EXEC_CHANGE | Actual change of role (appointment, resignation, retirement, election result, death) | ★ |
| CORP_BRIEFING | Corporate or analyst briefing | – |
| MATERIAL_INFO | Price-sensitive news that fits no specific type (shutdown, contract, discovery, lawsuit, licence) | – |
| MERGER_ACQUISITION | Merger, acquisition, disposal, takeover offer, scheme of arrangement, oil/gas working-interest purchase | ★ |
| RIGHTS_ISSUE | Rights-share issue and its steps | – |
| BUYBACK | Company buying back its own shares | – |
| CREDIT_RATING | Credit rating announcement | – |
| DISCLOSURE_INTEREST | Share dealings by directors, executives, substantial shareholders, associated companies | – |
| BOOK_CLOSURE | Book closure not tied to a dividend (e.g. for a takeover offer) | – |
| TRANSMISSION_REPORT | Cover letter sending, or placing online, a quarterly or annual report | – |
| OTHER | Regulatory correspondence, clarifications of news items, anything else | – |

### 7.2 The 11 forecast classes (prediction target)
The 10 big categories stay individual: BOARD_MEETING, DISCLOSURE_INTEREST, FINANCIAL_RESULT, TRANSMISSION_REPORT,
OTHER, AGM_EGM, EXEC_CHANGE, DIVIDEND, MATERIAL_INFO, CORP_BRIEFING (each ≥ 4% of announcements).

**RARE_EVENT** groups BUYBACK, BOOK_CLOSURE, MERGER_ACQUISITION, RIGHTS_ISSUE and CREDIT_RATING: each ≤ ~1%,
2.8% together.

**Why group:** the forecasting test window holds only a handful of each rare type. Macro-F1 weighs every class
equally, so near-zero scores on tiny classes would be noise.

**What grouping doesn't affect:** the graph keeps all 15 types distinct (a merger edge is one of the few direct
company-to-company links), and extraction F1 is reported for all 15.

**History of this decision:** the first grouping (9 classes, 17 Nov) was based on v1 tagger counts. Tagger v2
showed that DISCLOSURE_INTEREST (14.2%) and TRANSMISSION_REPORT (10.7%) aren't rare; v1 had been miscounting them
as EXEC_CHANGE and FINANCIAL_RESULT. So on 30 Nov the grouping was revised to 11 classes.

**Open question:** should MERGER_ACQUISITION become its own forecast class (12 classes), or stay in RARE_EVENT with
merger scores reported separately? Option A, the recommendation, is to keep it in RARE_EVENT.

---

## 8. The title tagger (v1 → v2)

Code: `src/extraction/schema.py`. `tag_event()` is v2 and `tag_event_v1()` is v1 (frozen so its score stays
reproducible).

**How it works:**
1. Lowercase the title.
2. Check the rules in order.
3. The **first match wins**. No match means OTHER.

**v1** is 14 keyword rules, checked in this order:

| # | Rule |
|---|---|
| 1 | FINANCIAL_RESULT (financial result, quarterly report, annual report, half yearly, accounts for) |
| 2 | BOARD_MEETING (board meeting) |
| 3 | DIVIDEND (dividend) |
| 4 | AGM_EGM (general meeting, agm, egm) |
| 5 | EXEC_CHANGE (appointment, resignation, casual vacancy, chief executive, director, company secretary, cfo, change of management/chairman) |
| 6 | CORP_BRIEFING |
| 7 | MERGER_ACQUISITION (merger, amalgamation, acquisition, scheme of arrangement, takeover) |
| 8 | RIGHTS_ISSUE |
| 9 | BUYBACK |
| 10 | CREDIT_RATING |
| 11 | DISCLOSURE_INTEREST (disclosure of interest, substantial shareholder, free float) |
| 12 | BOOK_CLOSURE |
| 13 | MATERIAL_INFO (material information, price sensitive) |
| 14 | TRANSMISSION_REPORT (transmission of) |

**v1's problem:** a broad word inside a title grabbed it before the specific meaning was checked. For example,
"Disclosure of Interest by a **Director**" matched EXEC_CHANGE (rule 5) before DISCLOSURE_INTEREST (rule 11).

**v2** adds 7 priority rules, checked before the v1 list. All 7 were derived from **dev-split errors only**:

| # | If the title contains | Label | Fixes |
|---|---|---|---|
| 1 | `transmission of` | TRANSMISSION_REPORT | "Transmission of Quarterly Report" → was FINANCIAL_RESULT |
| 2 | `other than financial result` | BOARD_MEETING | "Board Meeting Other Than Financial Results" → was FINANCIAL_RESULT |
| 3 | `buy-back`, `purchase of (its) own shares` | BUYBACK | hyphenated buy-backs → were OTHER |
| 4 | `disclosure of interest`, `section 110`, `intimation for purchase/sale of shares` | DISCLOSURE_INTEREST | "…by a Director" → was EXEC_CHANGE |
| 5 | `book closure under regulation 9` | BOOK_CLOSURE | takeover book closures → were MERGER_ACQUISITION |
| 6 | `public announcement of offer/intention` | MERGER_ACQUISITION | takeover offers → were OTHER |
| 7 | `notice of election of directors`, `section 159` | AGM_EGM | election notices → were EXEC_CHANGE |

**Scores** (event type from the title alone, 15 types):

| Reference | v1 accuracy / macro-F1 | v2 accuracy / macro-F1 |
|---|---|---|
| Dev split, LLM labels (rules tuned here) | 0.787 / 0.762 | 0.927 / 0.896 |
| Original 250-doc test split, LLM labels (17 Nov) | 0.796 / 0.788 | 0.896 / 0.884 |
| **Final ground truth, 138 test docs (weighted)** | **0.818 / 0.812** | **0.923 / 0.905** |

The improvement holds on documents never used for tuning, so the rules generalise rather than memorise.

**Where the title fails** (v2 vs ground truth, per-class recall):
- MERGER_ACQUISITION **0.58**: deals hidden under "Material Information" (§14);
- DIVIDEND 0.72;
- OTHER 0.75;
- MATERIAL_INFO 0.83.

These are limits of title-only classification, not missing keywords.

Try any title:
`python -c "import sys;sys.path.insert(0,'.');from src.extraction.schema import tag_event,tag_event_v1;t='Disclosure of Interest by a Director';print(tag_event_v1(t),'->',tag_event(t))"`

---

## 9. Entities: what we extract, and why only 3 types

**Why:** the graph needs more than event types. Without person names there are no Person nodes; without merger
counterparties there are no company-to-company links. Then the "graph" model collapses into a per-company sequence
model. The three entity types map directly to the brief's "executives, dividends, mergers". All other types need
only company + date, which the portal provides.

**Templates** (`src/extraction/templates.py`):

| Type | Fields |
|---|---|
| EXEC_CHANGE | list of `{person, role, action, effective_date}`. role ∈ CEO, CFO, CHAIRMAN, DIRECTOR, INDEPENDENT_DIRECTOR, COMPANY_SECRETARY, COO, HEAD_OF_INTERNAL_AUDIT, OTHER. action ∈ APPOINTED, RESIGNED, RETIRED, REMOVED, DECEASED |
| DIVIDEND | kind (CASH/BONUS/SPECIE), amount, unit (RS_PER_SHARE/PERCENT), period (INTERIM/FINAL), interim_number, fiscal_year, book_closure_from, book_closure_to |
| MERGER_ACQUISITION | counterparty, counterparty_symbol, kind (MERGER/ACQUISITION/DISPOSAL/SCHEME_OF_ARRANGEMENT), direction (ACQUIRER/TARGET/null), stake_pct, stage (INTENT → BOARD_APPROVED → SHAREHOLDER_APPROVED → COURT_SANCTIONED → COMPLETED) |

**Rules for the traps in PSX letters:**
- The signatory (usually the Company Secretary) is never an entity, unless their own role changed.
- Attendee and director lists are ignored; only people whose role *changed* count.
- "X in place of Y" = two facts: Y resigned, X appointed.
- A board meeting that will only *consider* a dividend is BOARD_MEETING.
- Bonus shares = DIVIDEND (kind BONUS).
- Values not stated are `null`. **Never guess.**

**Who extracts:** the **LLM**. We first measured regex field rules (`src/extraction/rules_extract.py`) on the gold
set: dividends worked (F1 ≈ 0.83–1.00), but executive names reached only 0.53–0.65 and merger counterparties
0.36. So the team decided the LLM extracts all entity details; the regex rules remain only as an appendix baseline
(`eval_results.json` → `details_test`).

---

## 10. The gold set: how we measure extraction

### 10.1 Purpose
A set of documents with trusted labels, so we can say how accurate the extraction is (the brief's "extraction F1")
and decide what is safe at scale.

### 10.2 Sampling (17 Nov)
- **400 KSE-100 documents**, stratified by the v1 title tag: up to 30 per type; rare types take all they have
  (seed 42).
- Strata:

  | Type | Docs |
  |---|---|
  | AGM_EGM | 30 |
  | CORP_BRIEFING | 30 |
  | DIVIDEND | 30 |
  | TRANSMISSION_REPORT | 29 |
  | BOOK_CLOSURE | 29 |
  | DISCLOSURE_INTEREST | 28 |
  | FINANCIAL_RESULT | 28 |
  | MATERIAL_INFO | 28 |
  | EXEC_CHANGE | 28 |
  | BOARD_MEETING | 27 |
  | MERGER_ACQUISITION | 25 |
  | OTHER | 24 |
  | BUYBACK | 23 |
  | RIGHTS_ISSUE | 23 |
  | CREDIT_RATING | 18 |

- **Split:** dev 150 / test 250 (stratified, seed 7).
- **Finding:** of the 28 documents sampled as EXEC_CHANGE by title, only **13** really were. Most were "Disclosure of
  Interest by a Director" share dealings. Titles mislead.

### 10.3 LLM labelling protocol
- The LLM (Claude, working in this project's sessions) read the **content** of each document: OCR or embedded text,
  first 2,500 characters, 4,000 for mergers.
- It **never saw the title** or the tagger's guess, so its label is independent of the title.
- It assigned one of the 15 types and, for the 3 entity types, filled the template.
- Every label has `confidence` (high/medium) and a `note`. Medium labels name the arguable alternative.
- Written **guidelines G1–G8** (`data/gold/labeling_guidelines.md`) settle ambiguous cases:

  | Guideline | Rule |
  |---|---|
  | G1 | One label = the document's primary purpose |
  | G2 | AGM/EGM notices are AGM_EGM even with a dividend on the agenda. If the meeting's only business is a merger → MERGER_ACQUISITION. A director-election *result* → EXEC_CHANGE (a *notice* of an upcoming election stays AGM_EGM) |
  | G2b | A merger/amalgamation via a scheme → kind MERGER. Non-merger schemes (demergers) → SCHEME_OF_ARRANGEMENT |
  | G3 | A board-meeting notice is BOARD_MEETING |
  | G4 | DIVIDEND needs an actual payout. Results that also declare a dividend → FINANCIAL_RESULT. Notices to claim *unclaimed* dividends → OTHER |
  | G5 | Share dealings by directors → DISCLOSURE_INTEREST, not EXEC_CHANGE |
  | G6 | Transmission cover letter vs results announcement |
  | G7 | "Material information" that clearly describes a specific event takes that type |
  | G8 | Clarifications of news and regulatory correspondence → OTHER |

- Tools: `src/extraction/next_batch.py` prints documents without titles; `src/extraction/add_labels.py` validates
  and saves labels.
- **Note for the report:** these labels were produced by the LLM in chat, not by an API script (an API costs money).
  The scale-up uses the same protocol.

### 10.4 Changes to the gold set over time

| Date | Change | Why |
|---|---|---|
| 17 Nov | 400 docs (dev 150 / test 250), all OCR'd and labelled | Initial design |
| 30 Nov | **Test reduced to 139 docs**: all 43 LLM-labelled entity docs + 8 random per other class (seed 23). 111 test docs removed (rows, OCR, PDFs, labels). **Gold set = 289 docs (dev 150 + test 139)** | Make human review feasible. Every entity doc is kept, so entity F1 uses the complete set |
| 30 Nov | `sample_weight` stored per doc (`gold_sample.csv`): class size in the original 250 ÷ docs kept (e.g. DISCLOSURE_INTEREST 30/8 = 3.75; entity docs 1.0). Test weights sum to 250 | Event-type metrics on the balanced sample still estimate the original split |
| 1 Dec | **Doc 272284 (LOTCHEM) relabelled MATERIAL_INFO → MERGER_ACQUISITION.** Page 1 was a cover letter pointing to "Annexure A"; page 2 held a non-binding offer for 56.19% of Engro Polymer & Chemicals | Page 2 had never been read; see the OCR fix in §11.3 |

**Final LLM label mix (289 docs, `data/gold/llm_labels.jsonl`):**

| Split | Docs per type |
|---|---|
| dev 150 | AGM_EGM 13, BOARD_MEETING 11, BOOK_CLOSURE 12, BUYBACK 10, CORP_BRIEFING 11, CREDIT_RATING 7, DISCLOSURE_INTEREST 17, DIVIDEND 11, EXEC_CHANGE 4, FINANCIAL_RESULT 3, MATERIAL_INFO 11, MERGER_ACQUISITION 13, OTHER 2, RIGHTS_ISSUE 8, TRANSMISSION_REPORT 17 |
| test 139 | DIVIDEND 19, MERGER_ACQUISITION 16, EXEC_CHANGE 9, and 7–8 of every other type |

Confidence: 243 high, 46 medium.

### 10.5 Verification → ground truth (1 Dec)
Review sheet: `data/gold/review_sample.csv` / `.xlsx`, 139 rows.

**Columns the reviewer reads:**
- the PDF link;
- the title-tagger label;
- the LLM type and confidence;
- `llm_entities` (a readable one-liner) and `llm_details` (JSON);
- the LLM note.

**Columns the reviewer fills:**
- `type_correct`: Y or N;
- `correct_event_type`: only if N;
- `correct_details`: only if details are wrong **or missing**; reviewers must *add* anything missed, so recall can
  be measured;
- `reviewer_notes`;
- `reviewer`.

**Who verified:**

| Verifier | Rows | Exec change | Dividend | Merger | Other types |
|---|---|---|---|---|---|
| Team (human) | 67 | 8 | 19 | 0 | 40 |
| Second model (independent LLM, same classes/rules/text, prompt in §20) | 71 | 1 | 0 | 16 | 54 |
| Not checked | 1 (doc 285088, CPHL) | | | | 1 |

**Ground truth = human + second model = 138 documents** (team decision). Each row keeps its `reviewer` tag for
transparency.

**Corrections made by the verifiers (7 type changes, 2 detail changes):**

| doc_id | Company | LLM said | Corrected to | By | Why |
|---|---|---|---|---|---|
| 117651 | MARI | MATERIAL_INFO | MERGER_ACQUISITION | team | Buying a 41.18% oil-block working interest = acquisition (settles the working-interest policy question) |
| 251217 | ATRL | OTHER | MATERIAL_INFO | team | News clarification about a refinery unit |
| 242988 | KEL | OTHER | MATERIAL_INFO | team | |
| 130651 | MCB | OTHER | BOOK_CLOSURE | team | |
| 241299 | PPL | OTHER | DISCLOSURE_INTEREST | team | |
| 155307 | NATF | BOOK_CLOSURE | DIVIDEND | second model | Book closure for dividend entitlement |
| 169175 | SNGP | BOOK_CLOSURE | DIVIDEND | second model | Same |
| 217391 | TGL | (merger details) | stage → COMPLETED | second model | |
| 142643 | BOP | OTHER | stays OTHER | team confirmed | Clarification that a news item about the CEO is incorrect; no role change |

**Ground-truth distribution (138):** DIVIDEND 21, MERGER_ACQUISITION 17, EXEC_CHANGE 9, DISCLOSURE_INTEREST 9,
7–8 of each other type, OTHER 4.

**Process detail that tripped us up:**
- The team reviewed an **older copy** of the sheet, from before the 272284 fix, so its row order differed.
- We rebuilt the old order to map the reviewed Excel rows (2–28 and 84–124) to doc_ids.
- 272284 was then re-checked separately; the second model confirmed the merger.

Pipeline:
```
python -m src.extraction.apply_review     # review_sample.csv → data/gold/gold_labels.jsonl (verified rows only)
python -m src.eval.eval_gold              # → data/gold/eval_results.json
```

---

## 11. OCR: getting text out of the PDFs

### 11.1 Tooling
- PyMuPDF renders each page at 200 dpi; RapidOCR (ONNX runtime, CPU, local, free) reads the text.
- Code: `src/extraction/ocr.py`. Output: `<folder>/ocr/<doc_id>.json`, holding per page: embedded text, OCR text,
  mean and minimum line confidence, number of lines.
- **"Best text" rule** (`src/extraction/gold_text.py`): use a page's embedded text if it has ≥ 200 characters,
  otherwise use OCR. Result: `data/gold/gold_text.jsonl`.

### 11.2 Which pages are read (adaptive, a disclosed change from the original flat 3/5-page cap)
- Page 1 always.
- Pages 2–3 (up to 5 for mergers) only if:
  - the title suggests an entity type, **or**
  - page 1 has < 800 characters (a short cover letter), **or**
  - page 1 points to an enclosure ("annex", "disclosure form", "enclosed herewith/as"). This last rule was added on
    1 Dec.
- Gold set (289 docs): **426 pages read out of 2,152 pages in the PDFs.**

  | Pages read | Docs |
  |---|---|
  | 1 | 215 |
  | 2 | 21 |
  | 3 | 46 |
  | 4 | 4 |
  | 5 | 3 |

- Text source: OCR 201, embedded 52, mixed 36. About 73% of the gold PDFs are scanned images.

### 11.3 Problems we hit with OCR, and the fixes

| # | Problem | Fix |
|---|---|---|
| 1 | `pip install rapidocr` failed (WinError 5): a numpy DLL was locked by open Jupyter kernels | Installed `rapidocr_onnxruntime` and `rapidfuzz` with `--no-deps` |
| 2 | Very slow: multi-threaded OCR took ~80 s per dense page | Single-threaded was faster (~45 s). We used a **pool of single-threaded workers** plus adaptive page reading |
| 3 | The background OCR job was killed for low memory (laptop with 7.5 GB RAM, 1.8 GB free) | Restarted with 4 workers and closed Jupyter kernels. The 400 docs took ~46 min in total |
| 4 | pdfplumber reported 0 pages for 3 valid PDFs | Use PyMuPDF |
| 5 | Console crashed printing Urdu text | Run with `PYTHONIOENCODING=utf-8` |
| 6 | **Content hidden in an annexure:** doc 272284's page 1 (803 characters, just over the 800 cutoff) only said "see Annexure A"; page 2 held a merger | Added `POINTS_TO_ENCLOSURE` in `ocr.py`; re-OCR'd and relabelled. Checked the other gold docs: no other case |
| 7 | Some PDFs carry a **garbage embedded text layer** (e.g. 137831 ISL, 272025 EFERT: scrambled glyphs). The "best text" rule used it because it was over 200 characters | Labels for those two were still right (report transmissions). Possible improvement: prefer OCR when embedded text is mostly non-words |
| 8 | OCR reads English only | Urdu sections are ignored; the English part is normally present |

### 11.4 OCR quality

**Method:** on page-1s that have both embedded text and OCR, measure **word recall**: the share of embedded words
(≥ 4 letters) found in the OCR text.

| Metric | Value |
|---|---|
| Pages compared (gold, original 400) | 66 |
| Median word recall | **97.2%** |
| 10th-percentile word recall | 88.0% |
| Pages with ≥ 95% word recall | 68% |
| Raw CER median | 0.258 |
| CER median with whitespace removed | 0.231 |

Source: `eval_results.json` → `ocr`. Recomputed on the current 289 docs in the extraction notebook: median 97.4%.

**Why raw CER (0.26) is misleading:**
- OCR reads lines top to bottom, while embedded text follows the PDF's internal order.
- OCR glues words together ("PakistanStockExchange").
- Same words, so the LLM doesn't care, but CER counts them as errors.

**Surprise:** on the lowest-scoring pages, the **embedded layer was the bad copy** (an old scanner OCR), and our OCR
was right:
- 279234: "Altied Bank … Buitding" vs our "Allied Bank … Building".
- 128821: "Newsoaoer cllooinqs … crsh dividend" vs our "Newspaper clippings … cash dividend".

So 97% is a lower bound.

**Scanned docs** (no reference to compare against): median OCR confidence 0.974; only 1 doc below 0.85 (213851,
which still extracted correctly).

---

## 12. Evaluation method (exactly how scores are computed)

Code: `src/eval/eval_gold.py`. Output: `data/gold/eval_results.json`.

### 12.1 Event type
- Per-class precision, recall and F1 (scikit-learn), plus macro-F1 over the classes present.
- **Weighted** by `sample_weight`, so the class-balanced 139-doc sample estimates the original 250-doc test split.
- Scored:
  - the LLM vs ground truth (`llm_type_test`): **this is the event-type extraction F1**;
  - the title tagger v1/v2 vs ground truth (`type_test_v1`, `type_test_v2`).

### 12.2 Entities (field by field, summed over documents)
For each entity document, compare the LLM's template with the verified one:
- **TP:** value present and correct.
- **FP:** wrong or extra value.
- **FN:** value missed or wrong.

TP, FP and FN are **summed over all documents of a type**, then precision, recall and F1 are computed (micro).

| Field kind | Fields | Correct when |
|---|---|---|
| Names | person, counterparty | Equal after normalisation: lowercase, accents removed, honorifics stripped (Mr/Mrs/Ms/Dr/Syed/Mian/Haji/Engr/Prof), punctuation removed; or Levenshtein similarity ≥ **0.85**. So "Mr. Ghias Khan" = "Ghias Khan"; "Nassir" vs "Nasir" (0.95) matches; "Muhammad Ali" vs "Muhammad Aurangzeb" (0.56) doesn't |
| Numbers | amount, fiscal_year, stake_pct | Numerically equal (9 = 9.0 = "9.00") |
| Categories | kind, unit, period | Same label, case ignored |

**Executive changes:** gold and LLM lists are matched **one to one** by name. Two scores: `person` (found the right
person) and `person+role+action` (all three right).

Entity metrics are **not weighted**: every entity doc in the test split is included.

### 12.3 Agreement
Per document, compare title (v2), LLM and ground truth: title = LLM, LLM = truth, title = truth, all three agree.

---

## 13. Results: extraction F1 (final)

**Ground truth = human + second model, 138 test docs.** Source: `data/gold/eval_results.json`.
Charts: `EDA/extraction_and_routing.ipynb` §8.

### 13.1 Event type (LLM vs ground truth)

| Metric | Value |
|---|---|
| **Accuracy** | **0.955** |
| **Macro-F1** | **0.944** |
| Title tagger v2, same docs | 0.923 / 0.905 |
| Title tagger v1, same docs | 0.818 / 0.812 |
| Title = LLM = ground truth (all three agree) | 87.0% |
| LLM = ground truth (unweighted) | 94.9% |

Per class (LLM; support is weighted):

| Class | Precision | Recall | F1 |
|---|---|---|---|
| AGM_EGM | 1.00 | 1.00 | **1.00** |
| BOARD_MEETING | 1.00 | 1.00 | **1.00** |
| BUYBACK | 1.00 | 1.00 | **1.00** |
| CORP_BRIEFING | 1.00 | 1.00 | **1.00** |
| CREDIT_RATING | 1.00 | 1.00 | **1.00** |
| EXEC_CHANGE ★ | 1.00 | 1.00 | **1.00** |
| FINANCIAL_RESULT | 1.00 | 1.00 | **1.00** |
| RIGHTS_ISSUE | 1.00 | 1.00 | **1.00** |
| TRANSMISSION_REPORT | 1.00 | 1.00 | **1.00** |
| DISCLOSURE_INTEREST | 1.00 | 0.96 | **0.98** |
| MERGER_ACQUISITION ★ | 1.00 | 0.90 | **0.95** |
| DIVIDEND ★ | 1.00 | 0.80 | **0.89** |
| MATERIAL_INFO | 0.86 | 0.83 | **0.85** |
| BOOK_CLOSURE | 0.75 | 0.93 | **0.83** |
| OTHER | 0.50 | 1.00 | **0.67** |

**All 7 LLM type errors were "too generic" or "too specific" calls:**
- 5 were OTHER or MATERIAL_INFO where a specific type was right (§10.5);
- 2 were BOOK_CLOSURE where the closure was for a dividend.

**By verifier (transparency):**

| Verifier | Docs | Accuracy | Macro-F1 |
|---|---|---|---|
| Team | 67 | 0.937 | 0.749 |
| Second model | 71 | 0.968 | 0.886 |

The team subset's macro-F1 is low only because two classes had about 1 doc each there.

### 13.2 Entities (LLM vs ground truth)

| Type | Docs | Field | Precision | Recall | F1 | TP / FP / FN |
|---|---|---|---|---|---|---|
| EXEC_CHANGE | 9 (21 people) | person | 1.00 | 1.00 | **1.00** | 21 / 0 / 0 |
| | | person + role + action | 1.00 | 1.00 | **1.00** | 21 / 0 / 0 |
| DIVIDEND | 19* | kind | 1.00 | 1.00 | **1.00** | 19 / 0 / 0 |
| | | amount | 1.00 | 1.00 | **1.00** | 18 / 0 / 0 |
| | | unit | 1.00 | 1.00 | **1.00** | 18 / 0 / 0 |
| | | period | 1.00 | 1.00 | **1.00** | 18 / 0 / 0 |
| | | fiscal_year | 1.00 | 1.00 | **1.00** | 14 / 0 / 0 |
| MERGER_ACQUISITION | 17 | counterparty | 1.00 | 0.94 | **0.97** | 16 / 0 / 1 |
| | | kind | 1.00 | 0.94 | **0.97** | 16 / 0 / 1 |
| | | stake_pct | 1.00 | 0.91 | **0.95** | 10 / 0 / 1 |

\* Two more documents were reclassified to DIVIDEND by the second model without dividend details, so they count in
the event-type score but not in the dividend fields.

The single merger miss is doc 117651 (MARI). The LLM called it MATERIAL_INFO, so it extracted nothing.

**Honest caveats for the report:**
- Merger entity scores rest on the **second model's** check (none of the 16 merger rows were in the team's batch).
- Executive and dividend scores rest on the **team's** check.
- The 0.955 event-type accuracy is weighted to the original split. With only 8 docs kept for each common class,
  there is some sampling noise. For example, the title tagger scored 0.896 on all 250 docs vs 0.939 on the
  139-doc sample, both against LLM labels.

### 13.3 Earlier, provisional numbers (for the record)
On the original 250-doc test split, scored against the unverified LLM labels (17 Nov):
- title tagger v2: 0.896 / 0.884;
- regex field rules: dividend amount F1 0.91, fiscal year 0.83, exec person 0.65, person + role + action 0.53,
  merger counterparty 0.36.

These numbers drove the decision to use the LLM for entities.

---

## 14. The "Material Information" problem

**What it is:**
- Under PSX rule 5.6.1(a) companies must disclose price-sensitive news. Many send *all* of it with the same title:
  "Material Information".
- The title is an envelope, not an event.
- Across KSE-100, **1,324 of 30,325 announcements (4.4%)** are titled only "Material Information" or
  "Disclosure of Material Information"; 1,312 are PDFs and 12 are image scans.
- 96 of the 100 companies use this title. The heaviest users are HUBC (48), MARI (47), KEL (46), KAPCO (43),
  FFC (37), SAZEW (37), MTL (34) and EFERT (34). Usage is growing every year (91 in 2018 → ~195 a year in
  2024–2026).

**Why it matters:**
- The title tagger labels them all MATERIAL_INFO, so a merger inside is never OCR'd and never reaches the graph.
- Title recall for mergers was only **0.58–0.60**.
- In the gold set, only 14 of 39 documents whose title mentions "material information" were plain material info;
  25 hid a merger, credit rating or exec change.
- The gold sample over-weights rare types, so it can't measure the true rate. Hence the random check below.

**Regex can't fix it:** of 11 merger misses in the gold set, only ~3 had any useful word in the title
("due diligence", "privatisation"). The rest were bare "Material Information".

**Decision (recorded in `APPROACH.md`):**
1. OCR page 1 of every bare "Material Information" PDF (plus enclosure pages if page 1 points to an annexure).
2. The LLM decides the real type.
3. If it's an exec change, dividend or merger, read on to page 5 and extract the entities.

### 14.1 The random check: 60 documents (`data/mi_check/`)
- **Sample:** a simple random draw of 60 bare-MI PDFs from the 1,249 outside the gold set (seed 2026).
  Code: `src/extraction/make_mi_sample.py`.
- OCR'd with the enclosure rule, labelled with the same protocol, entity docs re-read to page 5.
- Labels: `data/mi_check/llm_labels.jsonl` (42 high, 18 medium confidence).

| Content behind the title | Docs |
|---|---|
| Plain material info (shutdowns, discoveries, contracts, launches) | 35 (58%) |
| **MERGER_ACQUISITION** | **16 (27%)** |
| OTHER (news clarifications) | 4 (7%) |
| DISCLOSURE_INTEREST | 3 (5%) |
| **EXEC_CHANGE** (director elections) | **2 (3%)** |

**Result:**
- **18 of 60 = 30%** hide an entity event (95% Wilson interval 20–42%).
- That is ≈ **394 of the 1,312** pool PDFs (range 261–558) that title-only routing would lose.
- Source: `data/mi_check/eval_mi.json`. Charts: `EDA/extraction_and_routing.ipynb` §4b.

**Status:** these 60 labels have **not yet been verified**. Review sheet: `data/mi_check/mi_review.csv`, same format
as the gold review. After review:
```
python -m src.extraction.apply_review --base data/mi_check --sheet mi_review.csv
python -m src.eval.eval_mi
```
This prints LLM accuracy on MI documents with a 95% interval, and applies the decision rule: **≥ 85% accuracy →
run all 1,324 through the LLM**; otherwise fix the protocol and re-test on a new sample.

---

## 15. Scale-up plan (next step)

**Routing** (source: `data/processed/events_kse100.csv`; chart: `EDA/extraction_and_routing.ipynb` §1 and §5):

```
30,325 KSE-100 announcements
 ├─ clear non-entity title (results, AGM, board meeting, …)  → event type from title (tagger v2)   ~24.6k (81%)
 ├─ title = EXEC_CHANGE / DIVIDEND / MERGER                   → OCR (pages 1–3, 5 for mergers) + LLM entities
 └─ title = bare "Material Information"                       → OCR page 1 (+ enclosure) → LLM type
                                                                → if entity type: read to page 5 + extract
```

| Group | Documents → OCR + LLM | PDF | Image (GIF scan) |
|---|---|---|---|
| EXEC_CHANGE (title) | 2,354 | 2,074 | 280 |
| DIVIDEND (title) | 1,872 | 1,626 | 246 |
| MERGER_ACQUISITION (title) | 130 | 130 | 0 |
| Bare "Material Information" | 1,324 | 1,312 | 12 |
| **Total** | **5,680** | **5,142** | **538** |

**Effort:**
- OCR: ~7k pages, about 3–4 hours locally with 4 workers.
- The 538 image scans are one page each and go through the same steps.
- LLM: ~5.7k documents, plus a second pass for the ~30% of MI documents that turn out to be entity types.

The team prefers the LLM in chat (Claude) over a paid API for cost. An API script (`src/extraction/llm_extract.py`)
is not built; it would be needed for a fully automated, re-runnable run.

**Safeguards:**
- the enclosure rule;
- confidence and notes on every label;
- consistency checks (EXEC_CHANGE with no person, DIVIDEND with no amount);
- a random spot-check of ~2% after the run.

---

## 16. Knowledge graph and models (design, next phase)

**Quadruples** `(head, relation, tail, date)`, for example:
- `(HBL, declares, CASH_DIVIDEND, 2024-02-10)`
- `(Person: Muhammad Nassir Salim, appointed_CEO, HBL, 2024-03-11)`
- `(Cnergyico, acquires, Puma Energy Pakistan, 2022-01-13)`

**Nodes:** Company, Person, Sector, EventType. All 15 event types stay distinct in the graph.

**Entity resolution** (linking documents):
- Names are normalised (honorifics stripped, fuzzy match ≥ 0.85, the same rule as the evaluation).
- The same person at two companies makes the companies connected. This is common in Pakistani business groups;
  in the gold set, for example, the Mansha family appears across Nishat companies.
- Common names (e.g. "Muhammad Ali") are merged only with supporting context: same company, same group, or a
  consistent role history.
- Unlisted counterparties become Company nodes without a symbol.

**Two dates per event:**
- **announcement date**, used for the time split; prevents leakage;
- **effective date**, stored as an attribute.

**Models:**

| Model | Description |
|---|---|
| Temporal graph model | RE-GCN / TGN-style over the quadruples; predicts each company's next event (11 forecast classes) |
| Frequency baseline | Per-company event frequency + quarterly seasonality |
| Text-only baseline | Classifier over the titles of a company's recent announcements |
| Naive floors (EDA §9) | Company × transition majority: accuracy 0.344, macro-F1 0.292 |

**Metrics:**
- forecasting macro-F1, **per class**;
- MRR and Hits@1/3/10 for time-aware filtered link prediction;
- extraction F1 (done, §13).

**Strict time split:** train ≤ T1 < validation ≤ T2 < test, by announcement date. Vocabularies, normalisation
statistics and baselines are fitted on train only.

**Stretch:** add graph features (event counts, embedding changes) to a volatility model (GARCH/HAR) on daily prices
from the portal. Research only.

---

## 17. Every problem we hit, and how we solved it

| # | Area | Problem | Resolution |
|---|---|---|---|
| 1 | Scraping | Portal refused requests | Token (`X-Req-Id`) + browser headers |
| 2 | Scraping | 100-row page cap; first scrape incomplete (HBL 86 rows) | Paginate on the "of N entries" total; full re-scrape (HBL 1,009) |
| 3 | Scraping | `date_from` ignored | Filter to 2018+ at export |
| 4 | Scraping | Duplicates and junk rows | Cleaning in `tag_events` |
| 4b | Scraping | 3,596 announcements looked like they had no document | They are GIF scans behind a "View" button. `fetch_image_links.py` found 3,594 of them |
| 4c | Data | Same-day announcements sorted by time as text ("1:57 PM" before "10:52 AM") | `tag_events` and the EDA sort by clock time; baselines recomputed |
| 5 | Scraping | CSV locked by Excel | `_safe_write` fallback filename |
| 6 | Scraping | KSE-100 parse found 83 of 100 (status suffix "XD") | First token of the symbol cell |
| 7 | Tooling | Auto-mode classifier blocked scraper commands | Approved via `/permissions` |
| 8 | Gold | An old download process wrote stale PDFs | Killed it; cleaned 51 stale files; exactly 400 PDFs |
| 9 | OCR | pdfplumber read 0 pages on 3 PDFs | PyMuPDF |
| 10 | OCR | rapidocr install failed (locked numpy DLL) | `--no-deps` install |
| 11 | OCR | Slow (45–80 s per dense page) | Single-thread worker pool + adaptive page reading |
| 12 | OCR | Job killed for low memory | 4 workers, closed kernels |
| 13 | OCR | Urdu text crashed the console | `PYTHONIOENCODING=utf-8` |
| 14 | OCR | CER looked terrible (0.26) | Shown to be order/spacing artefacts; switched to word recall (97%) |
| 15 | OCR | Embedded text layers sometimes worse than OCR | Documented; word recall is a lower bound |
| 16 | OCR | Merger hidden in an annexure page never read (272284) | Enclosure rule; relabelled |
| 16b | OCR | RapidOCR dropped whole lines on GIF scans (e.g. the new secretary's name in 234265) | Its upside-down-line check flipped good lines; switched off for images. Text read on 15 test images rose from 9,210 to 9,995 characters at 2x size |
| 17 | Schema | Titles saying "Director" were share dealings, not exec changes | Guideline G5; tagger v2 rule 4 |
| 18 | Tagger | v1 rule order caused systematic errors | v2: 7 priority rules from dev errors; test macro-F1 0.81 → 0.91 |
| 19 | Tagger | Mergers invisible behind "Material Information" | Route bare-MI documents to OCR + LLM; 60-doc random check |
| 20 | Classes | The first rare grouping was based on miscounted v1 tags | Re-grouped to 11 classes with v2 counts |
| 21 | Entities | Regex field rules weak for names/counterparties | LLM extracts all entities |
| 22 | Labels | Gold labels made by the LLM in chat, not an API (cost) | Documented; same protocol at scale |
| 23 | Review | Reviewing 250 test docs too much work | Class-balanced 139-doc test sample with weights |
| 24 | Review | Team reviewed an old copy of the sheet (different row order) | Rebuilt the old order to map rows; re-checked 272284 |
| 25 | Review | Team couldn't finish all rows | An independent second model checked the rest; ground truth = human + second model, with `reviewer` tags |
| 26 | Eval | Scores on the small sample differ from the full split (0.939 vs 0.896) | Disclosed as sampling noise; weights used |
| 27 | Eval | Fields with nothing to score showed as F1 = 0 | Hidden in charts when TP + FP + FN = 0 |
| 28 | Repo | Out-of-scope files and old notebooks | Cleanup on 1 Dec; PDFs kept out of git (re-downloadable) |

---

## 18. Decisions log

| Decision | Reason |
|---|---|
| Scrape 2018 onward, all companies, then subset | Complete history; scope chosen after seeing the data |
| Work on KSE-100 only | Dense histories, manageable PDFs, market relevance |
| 15 event types for extraction/graph; group only for forecasting | The brief asks for per-type reporting; mergers are named explicitly |
| 11 forecast classes (10 big + RARE_EVENT) | RARE_EVENT types each ≤ ~1%; tiny classes make macro-F1 noise |
| Entities for exec change, dividend, merger only | Those carry people, amounts and company links; the others need only company + date |
| LLM extracts entities (no regex fields) | Measured: regex too weak on names and counterparties |
| Title tagger for non-entity types | Title tagger v2 is accurate enough there (F1 ≈ 0.94–1.00 for most non-entity types) and free |
| Route bare "Material Information" docs to OCR + LLM | 30% hide entity events; titles carry no signal |
| Adaptive page reading + enclosure rule | Speed without missing content |
| Word recall, not CER, for OCR quality | CER is inflated by order/spacing |
| Dev/test split; tune on dev only | Honest test scores |
| Test reduced to 139 with weights | Feasible review; entity docs complete |
| Ground truth = human + second model | Team decision; provenance kept per row |
| Working interest in an oil/gas block = MERGER_ACQUISITION | Settled by the human reviewer (doc 117651) |
| No paid API for labelling | Cost; Claude in chat used instead |

---

## 19. Repository map and how to reproduce

```
PSX_Announcement_Graphical_Approch/
├── PROJECT_HANDBOOK.md      ← this document
├── TEAM_BRIEFING.md         short team summary
├── APPROACH.md              design decisions and reasons
├── GOLD_SET_REPORT.md       gold-set results (final F1 box at the top)
├── PROGRESS.md              dated log
├── PLAN.md                  original phase plan (APPROACH.md is current)
├── README.md                setup and review steps
├── requirements.txt
├── EDA/
│   ├── kse100_eda.ipynb             EDA of the working set (§5)
│   └── extraction_and_routing.ipynb title tagger, MI problem, MI check, LLM workload, OCR, final extraction F1
├── src/
│   ├── scraping/    psx_client.py, scrape_announcements.py, export_csv.py, make_subset.py
│   ├── extraction/  schema.py (types, tagger v1/v2, forecast classes), tag_events.py, templates.py,
│   │                make_gold_sample.py, ocr.py, gold_text.py, next_batch.py, add_labels.py,
│   │                review_sample.py, apply_review.py, make_mi_sample.py, mi_review.py, rules_extract.py
│   └── eval/        eval_gold.py, eval_mi.py
└── data/
    ├── announcements_kse100.csv, companies.csv, kse100_symbols.json, kse100_weights.csv
    ├── processed/events_kse100.csv            (not in git; rebuild with tag_events)
    ├── raw/                                   (not in git; scraper output)
    ├── gold/
    │   ├── gold_sample.csv          289 docs: split, sample_weight
    │   ├── ocr/*.json, gold_text.jsonl
    │   ├── llm_labels.jsonl         LLM labels (type, details, confidence, note)
    │   ├── labeling_guidelines.md   G1–G8
    │   ├── review_sample.csv/.xlsx  verified review sheet (reviewer tag per row)
    │   ├── gold_labels.jsonl        ground truth (138 docs)
    │   ├── eval_results.json        all scores
    │   ├── pdfs/                    (not in git)
    │   └── to_review/               to_review.csv (+ pdfs, not in git)
    └── mi_check/                    60-doc Material Information check
        ├── mi_sample.csv, ocr/, llm_labels.jsonl, mi_review.csv, eval_mi.json, pdfs/ (not in git)
```

**Commands:**

| Step | Command |
|---|---|
| Install | `pip install -r requirements.txt` |
| Scrape (slow) | `python -m src.scraping.scrape_announcements --full` |
| KSE-100 subset | `python -m src.scraping.make_subset` |
| Tag events | `python -m src.extraction.tag_events` |
| Download gold PDFs | `python -m src.extraction.make_gold_sample --download-only` |
| OCR (gold) | `python -m src.extraction.ocr --workers 4` |
| Best text | `python -m src.extraction.gold_text` |
| Review sheet | `python -m src.extraction.review_sample` |
| Import review | `python -m src.extraction.apply_review` |
| Score | `python -m src.eval.eval_gold` |
| MI check sample + OCR | `python -m src.extraction.make_mi_sample` then `python -m src.extraction.ocr --base data/mi_check --sample mi_sample.csv` |
| MI check score | `python -m src.extraction.apply_review --base data/mi_check --sheet mi_review.csv` then `python -m src.eval.eval_mi` |

On Windows, prefix commands that print document text with `PYTHONIOENCODING=utf-8`.

---

## 20. Second-model verification prompt (as used)

The second model received the review CSV with document text and these instructions (summarised):
- Check each row's `llm_event_type` and `llm_details` against the document text, not the title; read annexures.
- The 15 types with definitions (§7.1) and the tie-break rules G1–G8 (§10.3), plus: oil/gas working interest =
  MERGER_ACQUISITION.
- The entity templates and rules (§9): the signatory is not an entity; "in place of" = two changes; `null` if not
  stated; never guess; spelling variants are fine.
- Fill `type_correct` (Y/N), `correct_event_type` (if N), `correct_details` (if wrong or **missing**; add missed
  values), `reviewer = second_model`, and `reviewer_notes`.
- Return the same rows and columns.

---

## 21. Open items and next steps

1. **Review the 60 Material Information labels** (`data/mi_check/mi_review.csv`), then run `eval_mi` and apply the
   85% decision rule.
2. **Optional:** have a person check the 16 merger rows (`data/gold/to_review/pdfs/row029…row044`), so merger F1 is
   human-verified too. Also check doc 285088.
3. **Scale-up:** OCR + LLM on 5,680 documents, 5,142 PDFs + 538 image scans (§15).
4. **Entity resolution**, then knowledge-graph quadruples.
5. **Models:** temporal graph model vs frequency and text baselines; MRR, Hits@k, macro-F1 per class.
6. **Decide:** merger as its own forecast class, or RARE_EVENT with separate reporting.
7. **Optional improvement:** prefer OCR over a garbage embedded text layer.

---

## 22. Questions an evaluator may ask, and short answers

- **Why KSE-100 only?** Densest histories, most market-relevant, and a PDF volume we can process. The full data is
  kept.
- **Why not OCR every PDF?** ~27k PDFs; titles already identify most types (tagger v2 F1 ≈ 0.94–1.00 for most
  non-entity types). The gold set measured where the title fails (mergers, dividends, vague titles), and only those
  go to OCR + LLM.
- **Isn't LLM labelling circular?** The LLM only *proposes*. Every reported score is against verified labels (team
  or second model). The LLM never saw the title or the tagger's guess.
- **Is a second model a valid verifier?** It's an independent check with identical instructions. We report it
  separately, alongside the human checks: team 0.937 vs second model 0.968 accuracy, and they agree in direction.
- **Why group rare events?** Too few test examples for a stable per-class F1. They stay distinct in the graph and in
  extraction F1.
- **How do you avoid tuning on the test set?** Fixed dev/test split. Tagger rules came from dev errors only; test
  scores are reported.
- **How is time leakage prevented?** Split by announcement date; everything fitted on train only.
- **How accurate is OCR?** Median 97% word recall against embedded text; low scores were mostly the embedded layer's
  fault.
- **Why is the merger title recall so low?** "Material Information" titles hide deals. A random check found 30% of
  such titles hide entity events, so they are routed to the LLM.
- **What's the extraction F1?** Event type: accuracy 0.955, macro-F1 0.944. Entities: exec change 1.00, dividend
  1.00, merger 0.95–0.97 (§13).
