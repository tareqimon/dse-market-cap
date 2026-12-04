"""DSE Market Capitalisation collector.

Fetches day-end MARKET CAPITALISATION from DSE's public JSON API and
appends one row per trading session to dse_market_cap.csv. It also
writes dse_market_cap.xlsx with wrapped headers and value-sized columns,
plus docs/dse_market_cap.html for browser preview on GitHub Pages.
Safe to run multiple times a day: same session_date is recorded once
(existing row for that date is updated, not duplicated).

API: https://www.dse.com.bd/api/live/market-statistics
Schedule suggestion (Windows Task Scheduler): Sun-Thu 15:00 Dhaka time
(DSE closes 14:00, Thu = last trading day of week).
"""
import csv
import json
import urllib.request
from pathlib import Path

API_URL = "https://www.dse.com.bd/api/live/market-statistics"
CSV_FILE = Path(__file__).with_name("dse_market_cap.csv")
XLSX_FILE = CSV_FILE.with_suffix(".xlsx")
PREVIEW_FILE = Path(__file__).parent / "docs" / "dse_market_cap.html"
COLUMNS = [
    "session_date",
    "equity",
    "equity_%",
    "mutual_fund",
    "mutual_fund_%",
    "debt",
    "debt_%",
    "total",
    "total_%",
]
VALUE_COLUMNS = ["equity", "mutual_fund", "debt", "total"]


def fetch() -> dict:
    req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    cap = data.get("marketCap", {})
    return {
        "session_date": str(cap.get("date", "")),
        "equity": int(cap.get("equity") or 0),
        "mutual_fund": int(cap.get("mutualFund") or 0),
        "debt": int(cap.get("debt") or 0),
        "total": int(cap.get("total") or 0),
    }


def add_change_percentages(rows: list[dict]) -> None:
    """Add each value's percent change from the previous recorded session."""
    dated_rows = [row for row in rows if row.get("session_date")]
    dated_rows.sort(key=lambda row: row["session_date"])

    previous = None
    for row in dated_rows:
        for column in VALUE_COLUMNS:
            change_column = f"{column}_%"
            if previous is None:
                row[change_column] = ""
                continue
            current_value = float(str(row[column]).replace(",", ""))
            previous_value = float(str(previous[column]).replace(",", ""))
            row[change_column] = (
                f"{(current_value / previous_value - 1) * 100:.2f}%"
                if previous_value
                else ""
            )
        previous = row


def format_money_values(rows: list[dict]) -> None:
    """Comma-group large money values and show two decimal places."""
    for row in rows:
        if not row.get("session_date"):
            continue
        for column in VALUE_COLUMNS:
            value = int(float(str(row[column]).replace(",", "")))
            row[column] = f"{value:,}.00"


def save(row: dict) -> str:
    rows: list[dict] = []
    if CSV_FILE.exists():
        with CSV_FILE.open("r", newline="", encoding="utf-8-sig") as f:
            rows = [row for row in csv.DictReader(f) if row.get("session_date")]
    new_row = dict(row)
    for r in rows:
        if r.get("session_date") == row["session_date"]:
            r.update(new_row)
            action = "updated"
            break
    else:
        rows.append(new_row)
        action = "added"
    add_change_percentages(rows)
    format_money_values(rows)
    output_rows = [{c: r.get(c, "") for c in COLUMNS} for r in rows]
    with CSV_FILE.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(output_rows)

    from formatted_xlsx import OLD_WIDTHS, write_formatted_xlsx

    write_formatted_xlsx(
        rows=output_rows,
        columns=COLUMNS,
        xlsx_path=XLSX_FILE,
        sheet_name="dse_market_cap",
        title="DSE market capitalisation",
        widths=OLD_WIDTHS,
        header_height=42,
    )

    from web_preview import RAW_URL, REPO_URL, write_table_preview

    write_table_preview(
        rows=output_rows,
        columns=COLUMNS,
        html_path=PREVIEW_FILE,
        title="DSE market capitalisation",
        widths=OLD_WIDTHS,
        download_links=[
            ("CSV", f"{REPO_URL}/blob/main/dse_market_cap.csv"),
            ("XLSX", f"{RAW_URL}/dse_market_cap.xlsx"),
        ],
        back_href="index.html",
    )
    return action


if __name__ == "__main__":
    row = fetch()
    assert row["session_date"] and row["total"] > 0, f"Bad API data: {row}"
    action = save(row)
    print(
        f"{action}: {row} -> {CSV_FILE.resolve()}, "
        f"{XLSX_FILE.resolve()} and {PREVIEW_FILE.resolve()}"
    )
