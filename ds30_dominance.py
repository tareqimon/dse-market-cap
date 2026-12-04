"""DS30 total/free-float dominance collector.

Fetches the current DS30 constituents and each company's total and
free-float market capitalisation from DSE, combines them with the
market-wide capitalisation figures already collected by dse_cap.py, and
writes one CSV, one formatted XLSX workbook and one HTML preview per
trading session:

    data/ds30-dominance-YYYY-MM-DD.csv
    data/ds30-dominance-YYYY-MM-DD.xlsx
    docs/data/ds30-dominance-YYYY-MM-DD.html

The market-wide fields are session_date, equity, mutual_fund, debt and
total (raw BDT, as in dse_market_cap.csv). Large money values are
comma-grouped for readability. Percentages show two decimal places and
a trailing % sign; ranks are integers; other numeric values show two
decimal places. Company market caps are in BDT crore. The XLSX and HTML
header rows use wrapped titles and value-sized columns.
"""
import csv
import json
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

BASE_URL = "https://www.dse.com.bd"
MARKET_STATISTICS_URL = f"{BASE_URL}/api/live/market-statistics"
CONSTITUENTS_URL = f"{BASE_URL}/api/live/index-constituents?code=DS30"
OUTPUT_DIR = Path(__file__).resolve().parent / "data"

COLUMNS = [
    "session_date",
    "equity",
    "mutual_fund",
    "debt",
    "total",
    "ticker",
    "total_market_cap_bdt_crore",
    "total_market_cap_rank",
    "share_of_total_equity_market_cap_%",
    "cumulative_share_of_total_equity_market_cap_%",
    "free_float_market_cap_bdt_crore",
    "free_float_rank",
    "share_of_ds30_free_float_market_cap_%",
    "cumulative_share_of_ds30_free_float_market_cap_%",
    "free_float_share_of_total_equity_market_cap_%",
]

HEADERS = {"User-Agent": "Mozilla/5.0"}


def fetch_text(url: str, *, accept: str) -> str:
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url, headers={**HEADERS, "Accept": accept}
            )
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", errors="replace")
        except Exception as exc:  # retry transient network/HTTP failures
            last_error = exc
            if attempt < 2:
                time.sleep(2**attempt)
    raise RuntimeError(f"Failed to fetch {url}: {last_error}") from last_error


def fetch_json(url: str) -> dict:
    return json.loads(fetch_text(url, accept="application/json"))


def fetch_market_wide() -> dict:
    data = fetch_json(MARKET_STATISTICS_URL)
    cap = data.get("marketCap", {})
    market = {
        "session_date": str(cap.get("date", "")).strip(),
        "equity": int(cap.get("equity") or 0),
        "mutual_fund": int(cap.get("mutualFund") or 0),
        "debt": int(cap.get("debt") or 0),
        "total": int(cap.get("total") or 0),
    }
    if not market["session_date"] or market["equity"] <= 0 or market["total"] <= 0:
        raise ValueError(f"Bad market-wide DSE data: {market}")
    return market


def fetch_constituents() -> list[str]:
    data = fetch_json(CONSTITUENTS_URL)
    rows = None
    if isinstance(data, dict):
        for key in ("rows", "constituents", "data", "items"):
            if isinstance(data.get(key), list):
                rows = data[key]
                break
    elif isinstance(data, list):
        rows = data
    if rows is None:
        raise ValueError(f"Unexpected DS30 constituents response: {str(data)[:500]}")

    tickers = []
    for row in rows:
        if isinstance(row, dict):
            ticker = row.get("code") or row.get("symbol") or row.get("ticker")
        else:
            ticker = row
        if ticker:
            tickers.append(str(ticker).strip().upper())

    tickers = list(dict.fromkeys(tickers))
    if len(tickers) != 30:
        raise ValueError(
            f"Expected 30 DS30 constituents, got {len(tickers)}: {tickers}"
        )
    return tickers


def _rsc_payload(html: str) -> str:
    chunks = []
    pattern = r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)'
    for match in re.finditer(pattern, html):
        try:
            chunks.append(json.loads(f'"{match.group(1)}"'))
        except json.JSONDecodeError:
            continue
    return "".join(chunks)


def _object_around(text: str, index: int) -> dict | None:
    if index < 0:
        return None

    start = index
    depth = 0
    while start >= 0:
        char = text[start]
        if char == "}":
            depth += 1
        elif char == "{":
            if depth == 0:
                break
            depth -= 1
        start -= 1
    if start < 0:
        return None

    depth = 0
    in_string = False
    escaped = False
    for end in range(start, len(text)):
        char = text[end]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                try:
                    value = json.loads(text[start : end + 1])
                except json.JSONDecodeError:
                    return None
                return value if isinstance(value, dict) else None
    return None


def _number(value) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.replace(",", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _field_from_payload(payload: str, field: str):
    match = re.search(rf'"{re.escape(field)}"\s*:\s*("[^"]*"|-?\d+(?:\.\d+)?)', payload)
    if not match:
        return None
    raw = match.group(1)
    if raw.startswith('"'):
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return raw.strip('"')
    return float(raw)


def parse_company_page(html: str, ticker: str) -> dict:
    payload = _rsc_payload(html)
    company = _object_around(payload, payload.find('"scripCode"')) or {}

    code = str(company.get("code") or ticker).strip().upper()
    if code != ticker:
        raise ValueError(f"Company page mismatch: expected {ticker}, got {code}")

    market_cap = _number(company.get("marketCap"))
    if market_cap is None:
        market_cap = _number(_field_from_payload(payload, "marketCap"))

    free_float_market_cap = _number(company.get("freeFloatMarketCap"))
    if free_float_market_cap is None:
        free_float_market_cap = _number(
            _field_from_payload(payload, "freeFloatMarketCap")
        )

    as_of_date = company.get("asOfDate") or _field_from_payload(payload, "asOfDate")

    if market_cap is None or market_cap <= 0:
        raise ValueError(f"Missing total market cap for {ticker}")
    if free_float_market_cap is None or free_float_market_cap < 0:
        raise ValueError(f"Missing free-float market cap for {ticker}")
    if free_float_market_cap > market_cap * 1.000001:
        raise ValueError(
            f"Free-float market cap exceeds total market cap for {ticker}: "
            f"{free_float_market_cap} > {market_cap}"
        )
    if not as_of_date:
        raise ValueError(f"Missing as-of date for {ticker}")

    return {
        "ticker": ticker,
        "as_of_date": normalize_date(str(as_of_date)),
        "total_market_cap_bdt": market_cap,
        "free_float_market_cap_bdt": free_float_market_cap,
    }


def normalize_date(value: str) -> str:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    # ISO timestamps and similar values: keep the leading date if present.
    match = re.match(r"(\d{4}-\d{2}-\d{2})", value)
    if match:
        return match.group(1)
    raise ValueError(f"Unrecognised DSE date: {value!r}")


def fetch_company(ticker: str) -> dict:
    url = f"{BASE_URL}/company/{urllib.parse.quote(ticker)}"
    return parse_company_page(fetch_text(url, accept="text/html"), ticker)


def build_rows(market: dict, companies: list[dict]) -> list[dict]:
    if len(companies) != 30:
        raise ValueError(f"Expected 30 companies, got {len(companies)}")

    session_date = market["session_date"]
    mismatched = [
        f"{company['ticker']}={company['as_of_date']}"
        for company in companies
        if company["as_of_date"] != session_date
    ]
    if mismatched:
        raise ValueError(
            f"Company data date does not match session_date {session_date}: "
            + ", ".join(mismatched)
        )

    equity = float(market["equity"])
    ds30_free_float = sum(
        company["free_float_market_cap_bdt"] for company in companies
    )
    if ds30_free_float <= 0:
        raise ValueError("DS30 free-float market cap is not positive")

    by_total = sorted(
        companies,
        key=lambda company: (-company["total_market_cap_bdt"], company["ticker"]),
    )
    by_free_float = sorted(
        companies,
        key=lambda company: (
            -company["free_float_market_cap_bdt"],
            company["ticker"],
        ),
    )

    free_float_rank = {}
    free_float_cumulative = {}
    running = 0.0
    for rank, company in enumerate(by_free_float, start=1):
        share = company["free_float_market_cap_bdt"] / ds30_free_float * 100
        running += share
        free_float_rank[company["ticker"]] = rank
        free_float_cumulative[company["ticker"]] = running

    rows = []
    running_total_share = 0.0
    for rank, company in enumerate(by_total, start=1):
        total_share = company["total_market_cap_bdt"] / equity * 100
        running_total_share += total_share
        rows.append(
            {
                "session_date": session_date,
                "equity": f"{market['equity']:,.2f}",
                "mutual_fund": f"{market['mutual_fund']:,.2f}",
                "debt": f"{market['debt']:,.2f}",
                "total": f"{market['total']:,.2f}",
                "ticker": company["ticker"],
                "total_market_cap_bdt_crore": (
                    f"{company['total_market_cap_bdt'] / 10_000_000:,.2f}"
                ),
                "total_market_cap_rank": str(rank),
                "share_of_total_equity_market_cap_%": f"{total_share:.2f}%",
                "cumulative_share_of_total_equity_market_cap_%": (
                    f"{running_total_share:.2f}%"
                ),
                "free_float_market_cap_bdt_crore": (
                    f"{company['free_float_market_cap_bdt'] / 10_000_000:,.2f}"
                ),
                "free_float_rank": str(free_float_rank[company["ticker"]]),
                "share_of_ds30_free_float_market_cap_%": (
                    f"{company['free_float_market_cap_bdt'] / ds30_free_float * 100:.2f}%"
                ),
                "cumulative_share_of_ds30_free_float_market_cap_%": (
                    f"{free_float_cumulative[company['ticker']]:.2f}%"
                ),
                "free_float_share_of_total_equity_market_cap_%": (
                    f"{company['free_float_market_cap_bdt'] / equity * 100:.2f}%"
                ),
            }
        )
    return rows


def write_rows(rows: list[dict], output_dir: Path = OUTPUT_DIR) -> Path:
    if not rows:
        raise ValueError("No DS30 rows to write")
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"ds30-dominance-{rows[0]['session_date']}.csv"
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    from formatted_xlsx import DS30_WIDTHS, write_formatted_xlsx

    write_formatted_xlsx(
        rows=rows,
        columns=COLUMNS,
        xlsx_path=path.with_suffix(".xlsx"),
        sheet_name=f"ds30_{rows[0]['session_date']}",
        title=(
            "DS30 total and free-float dominance "
            f"{rows[0]['session_date']}"
        ),
        widths=DS30_WIDTHS,
        header_height=84,
    )

    from web_preview import RAW_URL, REPO_URL, write_index, write_table_preview

    docs_dir = output_dir.parent / "docs"
    preview_path = docs_dir / "data" / path.with_suffix(".html").name
    write_table_preview(
        rows=rows,
        columns=COLUMNS,
        html_path=preview_path,
        title=(
            "DS30 total and free-float dominance "
            f"{rows[0]['session_date']}"
        ),
        widths=DS30_WIDTHS,
        download_links=[
            ("CSV", f"{REPO_URL}/blob/main/data/{path.name}"),
            ("XLSX", f"{RAW_URL}/data/{path.with_suffix('.xlsx').name}"),
        ],
        back_href="../index.html",
    )
    write_index(docs_dir)
    return path


def main() -> None:
    market = fetch_market_wide()
    tickers = fetch_constituents()
    companies = []
    for ticker in tickers:
        companies.append(fetch_company(ticker))
        time.sleep(0.1)

    rows = build_rows(market, companies)
    path = write_rows(rows)
    print(
        f"Wrote {len(rows)} DS30 rows for {market['session_date']} "
        f"to {path}, {path.with_suffix('.xlsx')} and "
        f"{path.parent.parent / 'docs' / 'data' / path.with_suffix('.html').name}"
    )


if __name__ == "__main__":
    main()
