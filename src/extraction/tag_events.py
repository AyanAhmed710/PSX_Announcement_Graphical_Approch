"""Tag KSE-100 announcements with event types and forecast classes.

Usage:
    python -m src.extraction.tag_events

Outputs:
    data/processed/events_kse100.csv   KSE-100 subset, in true time order per company

Every row gets its source file: `file_url` is the PDF if there is one, otherwise the GIF scan
from data/image_links.csv ("|" between pages); `file_type` is pdf, image or none.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from src.extraction.schema import forecast_class, tag_event  # noqa: E402

OUT_DIR = ROOT / "data" / "processed"


def add_files(df: pd.DataFrame) -> pd.DataFrame:
    """Add file_url / file_type from the PDF link, falling back to the image link."""
    links = pd.read_csv(ROOT / "data" / "image_links.csv")
    key = ["symbol", "date", "time", "title"]
    # identical notices posted in the same minute keep the first one, like the title dedup
    df = df.merge(links.drop_duplicates(key)[key + ["image_url"]], on=key, how="left", validate="m:1")
    df["file_url"] = df["pdf_url"].fillna(df["image_url"])
    df["file_type"] = "none"
    df.loc[df["image_url"].notna(), "file_type"] = "image"
    df.loc[df["pdf_url"].notna(), "file_type"] = "pdf"
    return df.drop(columns="image_url")


def tag_file(src: Path, dst: Path) -> None:
    df = pd.read_csv(src)
    # clean known junk: parser artifact rows and exact repost duplicates
    df = df[df["title"].str.strip() != "View PDF"]
    df = df.drop_duplicates(["symbol", "date", "title"])
    df["event_type"] = df["title"].map(tag_event)
    df["forecast_class"] = df["event_type"].map(forecast_class)
    df = add_files(df)
    # "time" is text like "1:57 PM": sort on the parsed timestamp, not the string
    ts = pd.to_datetime(df["date"] + " " + df["time"], format="%Y-%m-%d %I:%M %p")
    df = df.assign(_ts=ts).sort_values(["symbol", "_ts"], kind="stable").drop(columns="_ts").reset_index(drop=True)
    df.to_csv(dst, index=False, encoding="utf-8-sig")
    print(f"{len(df)} rows -> {dst}")
    print(df["file_type"].value_counts().to_string(), "\n")
    print(df["event_type"].value_counts().to_string(), "\n")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tag_file(ROOT / "data" / "announcements_kse100.csv", OUT_DIR / "events_kse100.csv")


if __name__ == "__main__":
    main()
