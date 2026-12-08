"""Find the file behind KSE-100 announcements that have no PDF link.

On the portal, short form notices (board meeting dates, disclosures of interest, credit of
dividend, change of director) are published as GIF scans behind a "View" button, so they have
no PDF link. This script re-reads the announcement lists and records those image links.
It adds no announcements: the dataset stays frozen at its scrape date.

Usage:
    python -m src.scraping.fetch_image_links      # ~300 list requests, 1 per second

Output:
    data/image_links.csv    symbol, date, time, title, image_url ("|" between pages)
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.scraping.psx_client import BASE_URL, PsxClient, parse_announcements  # noqa: E402

PAGE_SIZE = 100
KEY = ["symbol", "date", "time", "title"]


def page_rows(html: str, symbol: str) -> list[dict]:
    """One record per announcement row: key fields, pdf_url and image_url."""
    rows = [r for r in BeautifulSoup(html, "lxml").select("table tbody tr") if len(r.find_all("td")) >= 3]
    anns = parse_announcements(html, fallback_symbol=symbol)
    assert len(rows) == len(anns), "row filter out of step with parse_announcements"
    out = []
    for row, ann in zip(rows, anns):
        names = [n.strip() for a in row.select("a[data-images]") for n in a["data-images"].split(",") if n.strip()]
        out.append({"symbol": symbol, "date": ann.date, "time": ann.time, "title": ann.title,
                    "pdf_url": ann.pdf_url,
                    "image_url": "|".join(f"{BASE_URL}/download/image/{n}" for n in names)})
    return out


def main() -> None:
    ann = pd.read_csv(ROOT / "data" / "announcements_kse100.csv")
    missing = ann[ann["pdf_url"].isna()]
    client = PsxClient()
    found: list[dict] = []
    symbols = sorted(missing["symbol"].unique())
    for i, sym in enumerate(symbols, 1):
        first_needed = missing.loc[missing["symbol"] == sym, "date"].min()
        offset = 0
        while True:
            html = client.announcements_html(sym, count=PAGE_SIZE, offset=offset)
            rows = page_rows(html, sym)
            if not rows:
                break
            found += [r for r in rows if not r["pdf_url"] and r["image_url"]]
            offset += len(rows)
            m = re.search(r"of\s+([\d,]+)\s+entries", html)
            if rows[-1]["date"] < first_needed or (m and offset >= int(m.group(1).replace(",", ""))):
                break
        print(f"[{i}/{len(symbols)}] {sym}: {offset} rows read", flush=True)

    links = pd.DataFrame(found).drop(columns="pdf_url").drop_duplicates()
    wanted = missing[KEY].drop_duplicates()
    links = wanted.merge(links, on=KEY, how="inner").sort_values(KEY + ["image_url"])
    out = ROOT / "data" / "image_links.csv"
    links.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"{len(links)} image links for {len(links[KEY].drop_duplicates())} of {len(wanted)} "
          f"announcements without a PDF -> {out}")


if __name__ == "__main__":
    main()
