"""Score the LLM on the 60-doc "Material Information" check (data/mi_check).

Answers: when the title says only "Material Information", how often does the
LLM find the right event type, and what share of these documents actually hide
an entity event (exec change / dividend / merger)?

Reference = data/mi_check/gold_labels.jsonl (human-reviewed, from apply_review)
when it exists, otherwise the LLM labels themselves (provisional: accuracy is
then undefined and only the content mix is reported).

Usage:
    python -m src.eval.eval_mi
Output: data/mi_check/eval_mi.json
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.eval.eval_gold import _load_jsonl, llm_detail_metrics, type_metrics  # noqa: E402

BASE = ROOT / "data" / "mi_check"
ENTITY = ["EXEC_CHANGE", "DIVIDEND", "MERGER_ACQUISITION"]
POOL = 1312  # bare-"Material Information" KSE-100 announcements with a PDF


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson interval for a proportion k/n."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 3), round(c + h, 3))


def main() -> None:
    llm = _load_jsonl(BASE / "llm_labels.jsonl")
    human_f = BASE / "gold_labels.jsonl"
    has_human = human_f.exists()
    ref = _load_jsonl(human_f) if has_human else llm
    df = ref[["doc_id", "event_type"]].rename(columns={"event_type": "true_type"}).merge(
        llm[["doc_id", "event_type"]].rename(columns={"event_type": "llm_type"}), on="doc_id")
    n = len(df)
    hidden = int(df["true_type"].isin(ENTITY).sum())
    lo, hi = wilson(hidden, n)
    res = {
        "reference": "human-verified" if has_human else "LLM labels (not yet human-verified)",
        "n_docs": n,
        "content_mix": df["true_type"].value_counts().to_dict(),
        "hidden_entity_share": {"k": hidden, "n": n, "share": round(hidden / n, 3), "ci95": [lo, hi],
                                "estimated_docs_in_pool": [round(lo * POOL), round(hidden / n * POOL), round(hi * POOL)],
                                "pool": POOL},
    }
    if has_human:
        k = int((df["true_type"] == df["llm_type"]).sum())
        res["llm_type_accuracy"] = {"k": k, "n": n, "accuracy": round(k / n, 3), "ci95": list(wilson(k, n))}
        res["llm_type"] = type_metrics(df["true_type"], df["llm_type"])
        res["llm_details"] = llm_detail_metrics(ref, llm)
        res["llm_errors"] = df[df["true_type"] != df["llm_type"]].to_dict("records")
        res["decision"] = ("run all bare-MI docs through the LLM" if k / n >= 0.85
                           else "below 0.85: inspect errors, fix, re-test on a NEW sample")
    out = BASE / "eval_mi.json"
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"reference: {res['reference']} | n={n} -> {out}")
    h = res["hidden_entity_share"]
    print(f"hidden entity events: {h['k']}/{n} = {h['share']:.0%} (95% CI {h['ci95'][0]:.0%}-{h['ci95'][1]:.0%}) "
          f"-> ~{h['estimated_docs_in_pool'][1]} of {POOL} pool docs")
    if has_human:
        a = res["llm_type_accuracy"]
        print(f"LLM type accuracy {a['accuracy']:.1%} (95% CI {a['ci95'][0]:.0%}-{a['ci95'][1]:.0%}) | {res['decision']}")


if __name__ == "__main__":
    main()
