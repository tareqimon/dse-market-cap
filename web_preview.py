"""HTML preview writer for GitHub Pages.

GitHub does not render XLSX tables in its file view. These static pages
mirror the CSV/XLSX data with full wrapped column titles and narrow,
value-sized columns so the tables can be read directly in a browser.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

REPO_URL = "https://github.com/tareqimon/dse-market-cap"
RAW_URL = "https://raw.githubusercontent.com/tareqimon/dse-market-cap/main"

CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: Arial, Helvetica, sans-serif;
  color: #1f1f1f;
  background: #f6f8fb;
}
main { padding: 20px; }
h1 { margin: 0 0 8px; font-size: 24px; color: #1f3864; }
p { margin: 0 0 16px; color: #444; }
nav { display: flex; flex-wrap: wrap; gap: 10px; margin: 0 0 16px; }
a { color: #1756a9; }
nav a {
  padding: 7px 10px;
  border: 1px solid #b4c6e7;
  border-radius: 6px;
  background: #fff;
  text-decoration: none;
}
.table-wrap {
  overflow: auto;
  max-height: calc(100vh - 150px);
  border: 1px solid #b4c6e7;
  background: #fff;
}
table { border-collapse: collapse; table-layout: fixed; font-size: 13px; }
th, td {
  border: 1px solid #b4c6e7;
  padding: 6px 7px;
  white-space: nowrap;
}
th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: #d9e2f3;
  color: #1f3864;
  text-align: center;
  vertical-align: middle;
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: break-word;
}
td { text-align: right; font-variant-numeric: tabular-nums; }
td.ticker { text-align: center; }
tbody tr:nth-child(even) { background: #f2f6fc; }
ul { line-height: 1.9; }
"""


def _page(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{CSS}</style>
</head>
<body>
<main>
{body}
</main>
</body>
</html>
"""


def write_table_preview(
    *,
    rows: list[dict],
    columns: list[str],
    html_path: Path,
    title: str,
    widths: dict[str, float],
    download_links: list[tuple[str, str]],
    back_href: str,
) -> Path:
    """Write one static HTML table preview and return its path."""
    colgroup = "".join(
        f'<col style="width:{round(widths[column] * 7.2)}px">'
        for column in columns
    )
    header = "".join(f"<th>{html.escape(column)}</th>" for column in columns)
    body_rows = []
    for row in rows:
        cells = []
        for column in columns:
            value = "" if row.get(column) is None else str(row.get(column, ""))
            css_class = ' class="ticker"' if column == "ticker" else ""
            cells.append(f"<td{css_class}>{html.escape(value)}</td>")
        body_rows.append(f"<tr>{''.join(cells)}</tr>")

    links = [f'<a href="{html.escape(back_href, quote=True)}">All previews</a>']
    links.extend(
        f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>'
        for label, href in download_links
    )
    body = f"""
<h1>{html.escape(title)}</h1>
<p>{len(rows)} data rows. Full column titles are wrapped; columns are sized for the values.</p>
<nav>{''.join(links)}</nav>
<div class="table-wrap">
<table>
<colgroup>{colgroup}</colgroup>
<thead><tr>{header}</tr></thead>
<tbody>{''.join(body_rows)}</tbody>
</table>
</div>
"""
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(_page(title, body), encoding="utf-8")
    return html_path


def write_index(docs_dir: Path) -> Path:
    """Write the GitHub Pages index linking every DS30 preview."""
    preview_dir = docs_dir / "data"
    previews = sorted(preview_dir.glob("ds30-dominance-*.html"), reverse=True)
    items = []
    for preview in previews:
        match = re.search(r"(\d{4}-\d{2}-\d{2})", preview.name)
        label = match.group(1) if match else preview.stem
        items.append(
            f'<li><a href="data/{html.escape(preview.name, quote=True)}">'
            f"DS30 dominance {html.escape(label)}</a></li>"
        )
    latest = ""
    if previews:
        latest = (
            f'<p>Latest DS30 preview: <a href="data/{html.escape(previews[0].name, quote=True)}">'
            f"{html.escape(previews[0].stem)}</a></p>"
        )
    body = f"""
<h1>DSE market cap previews</h1>
<p>Browser-readable previews of the daily CSV/XLSX files.</p>
<nav>
<a href="dse_market_cap.html">DSE market capitalisation</a>
<a href="{REPO_URL}/blob/main/dse_market_cap.csv">Market cap CSV</a>
<a href="{RAW_URL}/dse_market_cap.xlsx">Market cap XLSX</a>
</nav>
{latest}
<h2>DS30 dominance by date</h2>
<ul>{''.join(items)}</ul>
"""
    index_path = docs_dir / "index.html"
    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(_page("DSE market cap previews", body), encoding="utf-8")
    return index_path
