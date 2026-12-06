"""Merge SellerSprite reverse-keyword exports into one source-tagged sheet."""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


ASIN_PATTERN = re.compile(r"ReverseASIN-[A-Z]{2}-(B0[A-Z0-9]{8})-", re.IGNORECASE)
FONT_NAME = "Helvetica Neue"
HEADER_FILL = "F4A300"
SOURCE_FILL = "FFF9E0"
LINE = "E6E6E6"


@dataclass
class KeywordSource:
    path: Path
    asin: str
    sheet_name: str
    headers: tuple[Any, ...]
    rows: list[tuple[Any, ...]]
    number_formats: tuple[str, ...]
    widths: tuple[float | None, ...]


def extract_asin(path: Path) -> str:
    match = ASIN_PATTERN.search(path.name)
    if not match:
        raise ValueError(f"无法从文件名识别 ASIN：{path.name}")
    return match.group(1).upper()


def load_keyword_source(path: Path) -> KeywordSource:
    workbook = load_workbook(path, data_only=True)
    try:
        sheet = workbook.worksheets[0]
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            raise ValueError(f"工作表为空：{path.name}")
        headers = tuple(rows[0])
        if not all(isinstance(header, str) and header.strip() for header in headers):
            raise ValueError(f"表头不完整：{path.name}")
        number_formats = tuple(
            sheet.cell(2, index).number_format for index in range(1, len(headers) + 1)
        )
        widths = tuple(
            sheet.column_dimensions[get_column_letter(index)].width
            for index in range(1, len(headers) + 1)
        )
        return KeywordSource(
            path=path,
            asin=extract_asin(path),
            sheet_name=sheet.title,
            headers=headers,
            rows=[tuple(row) for row in rows[1:]],
            number_formats=number_formats,
            widths=widths,
        )
    finally:
        workbook.close()


def merge_files(paths: list[Path], output_path: Path) -> dict[str, Any]:
    if not paths:
        raise ValueError("至少提供一个关键词反查文件")
    sources = [load_keyword_source(path) for path in paths]
    headers = sources[0].headers
    if any(source.headers != headers for source in sources[1:]):
        raise ValueError("输入文件的主表列结构不一致")

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "关键词合并"
    sheet.sheet_view.showGridLines = False
    last_column = len(headers) + 2  # Source ASIN is an extra leading column.
    last_letter = get_column_letter(last_column)

    sheet.merge_cells(f"B2:{last_letter}2")
    sheet["B2"] = "关键词反查合并总表"
    sheet["B2"].font = Font(name=FONT_NAME, size=14, bold=True, color="233B50")
    sheet["B3"] = "关键词合并"
    sheet["B3"].font = Font(name=FONT_NAME, size=9, color="666666")

    output_headers = ["来源ASIN", *headers]
    for column, value in enumerate(output_headers, start=2):
        cell = sheet.cell(5, column, value)
        cell.fill = PatternFill("solid", fgColor=HEADER_FILL)
        cell.font = Font(name=FONT_NAME, size=10, bold=True, color="222222")
        cell.alignment = Alignment(horizontal="center", vertical="center")

    output_row = 6
    source_counts: dict[str, int] = {}
    body_font = Font(name=FONT_NAME, size=10, color="333333")
    for source in sources:
        source_counts[source.asin] = len(source.rows)
        for row in source.rows:
            sheet.cell(output_row, 2, source.asin)
            for index, value in enumerate(row, start=3):
                cell = sheet.cell(output_row, index, value)
                cell.font = body_font
            sheet.row_dimensions[output_row].height = 14
            output_row += 1

    last_row = output_row - 1
    thin = Side(style="thin", color=LINE)
    header_border = Border(
        left=thin, right=thin, top=thin, bottom=thin
    )
    for column in range(2, last_column + 1):
        sheet.cell(5, column).border = header_border

    for column, source_format in enumerate(sources[0].number_formats, start=3):
        if source_format:
            sheet.column_dimensions[get_column_letter(column)].width = (
                sources[0].widths[column - 3] or 12
            )
            for row in range(6, last_row + 1):
                sheet.cell(row, column).number_format = source_format

    for row in range(6, last_row + 1):
        source_cell = sheet.cell(row, 2)
        source_cell.fill = PatternFill("solid", fgColor=SOURCE_FILL)
        source_cell.font = Font(name=FONT_NAME, size=10, bold=True, color="233B50")
        source_cell.alignment = Alignment(horizontal="center", vertical="center")

    sheet.column_dimensions["A"].width = 2.83203125
    sheet.column_dimensions["B"].width = 16
    sheet.auto_filter.ref = f"B5:{last_letter}{last_row}"
    sheet.freeze_panes = "D6"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = "landscape"
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.print_title_rows = "5:5"

    sheet["B2"].border = Border(bottom=thin)
    for column in range(3, last_column + 1):
        sheet.cell(2, column).border = Border(bottom=thin)

    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    workbook.calculation.calcMode = "auto"
    workbook.calculation.iterate = True
    workbook.calculation.iterateCount = 100
    workbook.calculation.iterateDelta = 0.001
    workbook.properties.title = "关键词反查合并总表"
    workbook.properties.creator = "Codex"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
    return {
        "output": str(output_path),
        "sources": source_counts,
        "total_rows": last_row - 5,
        "columns": last_column - 1,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="合并关键词反查 Excel 主表")
    parser.add_argument("--input", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    summary = merge_files(args.input, args.output)
    for key, value in summary.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
