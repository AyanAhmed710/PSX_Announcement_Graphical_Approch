"""Short helpers for writing scale-up label records (one JSON line each).

    from src.extraction.label_helpers import *
    out([dv("123", 4.0, "FINAL", 2024, note="credit of final dividend"),
         ex("124", [A("Ali Khan", "2024-05-01", "CEO")], "CEO appointed")])

Pipe the printed lines into: python -m src.extraction.add_labels --out data/scaleup/llm_labels.jsonl
"""

import json


def A(n, d, role="DIRECTOR"):  # appointed
    return {"person": n, "role": role, "action": "APPOINTED", "effective_date": d}


def D(n, d):  # director appointed
    return A(n, d)


def R(n, d, role="DIRECTOR"):  # resigned
    return {"person": n, "role": role, "action": "RESIGNED", "effective_date": d}


def X(n, d, role="DIRECTOR", act="DECEASED"):  # any other action: DECEASED, RETIRED, REMOVED ...
    return {"person": n, "role": role, "action": act, "effective_date": d}


def ex(i, ch, note, conf="high"):
    return {"doc_id": i, "event_type": "EXEC_CHANGE", "details": {"changes": ch}, "confidence": conf, "note": note}


def dv(i, amt, per, fy, num=None, note="", unit="RS_PER_SHARE", bc=(None, None), conf="high", kind="CASH"):
    return {"doc_id": i, "event_type": "DIVIDEND",
            "details": {"kind": kind, "amount": amt, "unit": unit if amt is not None else None, "period": per,
                        "interim_number": num, "fiscal_year": fy, "book_closure_from": bc[0],
                        "book_closure_to": bc[1]},
            "confidence": conf, "note": note}


def t(i, e, note, conf="high"):  # types with no details: MATERIAL_INFO, BOARD_MEETING, AGM_EGM, OTHER ...
    return {"doc_id": i, "event_type": e, "confidence": conf, "note": note}


def ma(i, cp, sym, kind, dirn, stake, stage, note, conf="medium"):
    return {"doc_id": i, "event_type": "MERGER_ACQUISITION",
            "details": {"counterparty": cp, "counterparty_symbol": sym, "kind": kind, "direction": dirn,
                        "stake_pct": stake, "stage": stage},
            "confidence": conf, "note": note}


def out(recs):
    for r in recs:
        print(json.dumps(r, ensure_ascii=False))
