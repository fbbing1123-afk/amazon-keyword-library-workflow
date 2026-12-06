"""Filter SellerSprite competitor rows for the keyword-library workflow."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from openpyxl import load_workbook
from openpyxl.styles import PatternFill


DEFAULT_LIMIT = 20
DEFAULT_PRICE_PERCENT = 0.15
HIGHLIGHT_FILL = PatternFill("solid", fgColor="FFFFEB3B")


def parse_number(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    cleaned = re.sub(r"[$,\s]", "", text)
    try:
        number = float(cleaned)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


@dataclass(frozen=True)
class FilterResult:
    selected: list[dict[str, Any]]
    price_lower: float
    price_upper: float
    total_rows: int
    blank_sales: int
    missing_price: int
    non_empty_sales: int
    price_eligible: int


def select_top_competitors(
    rows: Iterable[Mapping[str, Any]],
    *,
    target_price: float,
    price_percent: float = DEFAULT_PRICE_PERCENT,
    limit: int = DEFAULT_LIMIT,
) -> FilterResult:
    if not math.isfinite(target_price) or target_price <= 0:
        raise ValueError("目标价格必须是大于 0 的有限数字")
    if not math.isfinite(price_percent) or not 0 <= price_percent < 1:
        raise ValueError("价格浮动比例必须位于 0（含）到 1（不含）之间")
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise ValueError("最多保留数量必须是正整数")

    lower = target_price * (1 - price_percent)
    upper = target_price * (1 + price_percent)
    normalized: list[dict[str, Any]] = []
    blank_sales = 0
    missing_price = 0

    for source in rows:
        item = dict(source)
        sales = parse_number(item.get("月销量"))
        price = parse_number(item.get("价格"))
        if sales is None:
            blank_sales += 1
            continue
        if price is None:
            missing_price += 1
            continue
        item["_sales"] = sales
        item["_price"] = price
        normalized.append(item)

    eligible = [
        item
        for item in normalized
        if lower <= float(item["_price"]) <= upper
    ]
    eligible.sort(
        key=lambda item: (
            -float(item["_sales"]),
            str(item.get("ASIN") or ""),
        )
    )

    # The target is at most 20. Small niches keep every eligible row instead
    # of failing, padding, or lowering the price/volume rules.
    selected = eligible[:limit]
    return FilterResult(
        selected=selected,
        price_lower=lower,
        price_upper=upper,
        total_rows=len(normalized) + blank_sales + missing_price,
        blank_sales=blank_sales,
        missing_price=missing_price,
        non_empty_sales=len(normalized),
        price_eligible=len(eligible),
    )


def read_competitor_rows(
    workbook_path: Path, sheet_name: str = "Competitor Analysis"
) -> list[dict[str, Any]]:
    workbook = load_workbook(workbook_path, read_only=True, data_only=True)
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"工作表不存在：{sheet_name}")
        sheet = workbook[sheet_name]
        iterator = sheet.iter_rows(values_only=True)
        headers = [str(value).strip() if value is not None else "" for value in next(iterator)]
        rows: list[dict[str, Any]] = []
        for source_row, values in enumerate(iterator, start=2):
            row = dict(zip(headers, values))
            row["_source_row"] = source_row
            rows.append(row)
        return rows
    finally:
        workbook.close()


def build_summary(
    result: FilterResult,
    *,
    target_asin: str,
    target_price: float,
    price_percent: float,
    limit: int,
) -> dict[str, Any]:
    return {
        "target_asin": target_asin,
        "target_price": target_price,
        "price_percent": price_percent,
        "price_lower": result.price_lower,
        "price_upper": result.price_upper,
        "target_limit": limit,
        "total_rows": result.total_rows,
        "blank_sales": result.blank_sales,
        "missing_price": result.missing_price,
        "non_empty_sales": result.non_empty_sales,
        "price_eligible": result.price_eligible,
        "selected_count": len(result.selected),
        "selected": result.selected,
    }


def write_highlighted_workbook(
    source_path: Path,
    destination_path: Path,
    source_rows: Iterable[Mapping[str, Any]],
    *,
    sheet_name: str = "Competitor Analysis",
) -> int:
    """Copy the source workbook and yellow-highlight selected source rows."""
    row_numbers = sorted(
        {
            int(row["_source_row"])
            for row in source_rows
            if str(row.get("_source_row", "")).isdigit()
        }
    )
    workbook = load_workbook(source_path)
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"工作表不存在：{sheet_name}")
        sheet = workbook[sheet_name]
        for row_number in row_numbers:
            for column in range(1, sheet.max_column + 1):
                sheet.cell(row_number, column).fill = HIGHLIGHT_FILL
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(destination_path)
    finally:
        workbook.close()
    return len(row_numbers)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="按销量和价格筛选卖家精灵竞品表"
    )
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--sheet", default="Competitor Analysis")
    parser.add_argument("--target-asin", required=True)
    parser.add_argument("--target-price", type=float, required=True)
    parser.add_argument("--price-percent", type=float, default=DEFAULT_PRICE_PERCENT)
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    parser.add_argument("--output-json", type=Path)
    parser.add_argument(
        "--output-xlsx",
        type=Path,
        help="复制原表并只把入选 ASIN 所在行标黄，不新增工作表",
    )
    args = parser.parse_args(argv)

    try:
        rows = read_competitor_rows(args.input, args.sheet)
        result = select_top_competitors(
            rows,
            target_price=args.target_price,
            price_percent=args.price_percent,
            limit=args.limit,
        )
        summary = build_summary(
            result,
            target_asin=args.target_asin,
            target_price=args.target_price,
            price_percent=args.price_percent,
            limit=args.limit,
        )
        if args.output_xlsx:
            summary["highlighted_rows"] = write_highlighted_workbook(
                args.input,
                args.output_xlsx,
                result.selected,
                sheet_name=args.sheet,
            )
            summary["highlighted_output"] = str(args.output_xlsx)
    except Exception as exc:
        print(f"竞品筛选失败：{exc}", file=sys.stderr)
        return 1

    text = json.dumps(summary, ensure_ascii=False, indent=2)
    if args.output_json:
        args.output_json.parent.mkdir(parents=True, exist_ok=True)
        args.output_json.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
