"""Formatted XLSX writer for the DSE market-cap collectors.

The workbooks keep the full CSV column titles, wrap those titles in a
taller header row, and size columns for the values rather than for the
long titles. Percentages display with a trailing % sign; ranks display
as integers; other numeric values display with two decimal places.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEADER_FILL = PatternFill("solid", fgColor="D9E2F3")
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="1F3864")
BODY_FONT = Font(name="Calibri", color="1F1F1F")
THIN_BORDER = Border(
    left=Side(style="thin", color="B4C6E7"),
    right=Side(style="thin", color="B4C6E7"),
    top=Side(style="thin", color="B4C6E7"),
    bottom=Side(style="thin", color="B4C6E7"),
)

OLD_WIDTHS = {
    "session_date": 12,
    "equity": 22,
    "equity_%": 10,
    "mutual_fund": 20,
    "mutual_fund_%": 12,
    "debt": 22,
    "debt_%": 10,
    "total": 22,
    "total_%": 10,
}

DS30_WIDTHS = {
    "session_date": 12,
    "equity": 22,
    "mutual_fund": 20,
    "debt": 22,
    "total": 22,
    "ticker": 12,
    "total_market_cap_bdt_crore": 13,
    "total_market_cap_rank": 9,
    "share_of_total_equity_market_cap_%": 12,
    "cumulative_share_of_total_equity_market_cap_%": 12,
    "free_float_market_cap_bdt_crore": 13,
    "free_float_rank": 9,
    "share_of_ds30_free_float_market_cap_%": 12,
    "cumulative_share_of_ds30_free_float_market_cap_%": 12,
    "free_float_share_of_total_equity_market_cap_%": 12,
}


def _cell_value(column: str, value):
    if value is None or value == "":
        return None
    if column == "session_date":
        if isinstance(value, (date, datetime)):
            return value
        return date.fromisoformat(str(value))
    if column == "ticker":
        return str(value)
    if column.endswith("_rank"):
        return int(float(str(value).replace(",", "")))
    if column.endswith("_%"):
        text = str(value).strip()
        if text.endswith("%"):
            return float(Decimal(text.removesuffix("%")) / Decimal(100))
        return float(Decimal(text.replace(",", "")))
    return float(Decimal(str(value).replace(",", "")))


def _number_format(column: str) -> str | None:
    if column == "session_date":
        return "yyyy-mm-dd"
    if column == "ticker":
        return None
    if column.endswith("_%"):
        return "0.00%"
    if column.endswith("_rank"):
        return "0"
    return "#,##0.00"


def write_formatted_xlsx(
    *,
    rows: list[dict],
    columns: list[str],
    xlsx_path: Path,
    sheet_name: str,
    title: str,
    widths: dict[str, float],
    header_height: float,
) -> Path:
    """Write rows to a formatted XLSX workbook and return its path."""
    workbook = Workbook()
    workbook.properties.title = title
    workbook.properties.creator = "dse-market-cap collector"
    sheet = workbook.active
    sheet.title = sheet_name[:31]
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.print_title_rows = "1:1"
    sheet.freeze_panes = "A2"

    for index, column in enumerate(columns, start=1):
        cell = sheet.cell(row=1, column=index, value=column)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.border = THIN_BORDER
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        sheet.column_dimensions[get_column_letter(index)].width = widths[column]
    sheet.row_dimensions[1].height = header_height
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{len(rows) + 1}"

    for row_index, row in enumerate(rows, start=2):
        for column_index, column in enumerate(columns, start=1):
            cell = sheet.cell(
                row=row_index,
                column=column_index,
                value=_cell_value(column, row.get(column, "")),
            )
            cell.font = BODY_FONT
            cell.border = THIN_BORDER
            cell.alignment = Alignment(
                horizontal="center" if column == "ticker" else "right",
                vertical="center",
            )
            fmt = _number_format(column)
            if fmt:
                cell.number_format = fmt

    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(xlsx_path)
    return xlsx_path
