"""Build one ordered, deduplicated keyword library from two export sources."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


KEYWORD_HEADERS = {"关键词", "keyword", "keywords"}
SEARCH_VOLUME_HEADERS = {"月搜索量", "搜索量", "monthly search volume"}
RELATED_PRODUCT_HEADERS = {"相关产品", "相关产品数", "related products"}


class KeywordUnionError(RuntimeError):
    """The extension and reverse-keyword workbooks cannot be combined."""


@dataclass(frozen=True)
class SourceWords:
    ordered: list[str]
    unique: set[str]
    recommended_library_name: str


def normalize_keyword(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _find_header(
    rows: list[tuple[Any, ...]],
    accepted: set[str],
) -> tuple[int, int]:
    for row_index, row in enumerate(rows[:15]):
        for column_index, value in enumerate(row):
            if normalize_keyword(value).casefold() in accepted:
                return row_index, column_index
    raise KeywordUnionError(f"找不到表头：{sorted(accepted)}")


def read_source_words(path: Path, *, sheet_name: str | None = None) -> SourceWords:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet_name:
            if sheet_name not in workbook.sheetnames:
                raise KeywordUnionError(f"工作表不存在：{sheet_name}")
            sheet = workbook[sheet_name]
        else:
            sheet = workbook.worksheets[0]
        raw_rows = [tuple(row) for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()

    keyword_row, keyword_column = _find_header(raw_rows, KEYWORD_HEADERS)
    try:
        _, volume_column = _find_header(raw_rows, SEARCH_VOLUME_HEADERS)
    except KeywordUnionError:
        volume_column = -1
    try:
        _, product_column = _find_header(raw_rows, RELATED_PRODUCT_HEADERS)
    except KeywordUnionError:
        product_column = -1

    ordered: list[str] = []
    unique: set[str] = set()
    scores: list[tuple[float, float, int, str]] = []
    for row_index, row in enumerate(raw_rows[keyword_row + 1 :], start=keyword_row + 2):
        if keyword_column >= len(row):
            continue
        keyword = normalize_keyword(row[keyword_column])
        if not keyword:
            continue
        key = keyword.casefold()
        if key not in unique:
            unique.add(key)
            ordered.append(keyword)
        volume = 0.0
        if 0 <= volume_column < len(row):
            try:
                volume = float(str(row[volume_column]).replace(",", "").strip())
            except (TypeError, ValueError):
                volume = 0.0
        product_count = 0.0
        if 0 <= product_column < len(row):
            try:
                product_count = float(str(row[product_column]).replace(",", "").strip())
            except (TypeError, ValueError):
                product_count = 0.0
        if volume > 0 or product_count > 0:
            scores.append((product_count, volume, -row_index, keyword))

    if not ordered:
        raise KeywordUnionError(f"文件中没有关键词：{path}")
    # Prefer the keyword supported by the largest number of related products,
    # then break ties with monthly search volume. This avoids generic but noisy
    # high-volume phrases such as unrelated "monitor arm" results.
    recommended_name = max(scores)[3] if scores else ordered[0]
    return SourceWords(
        ordered=ordered,
        unique=unique,
        recommended_library_name=recommended_name,
    )


def combine_sources(
    extension: SourceWords,
    reverse: SourceWords,
) -> tuple[list[str], dict[str, object]]:
    combined = list(extension.ordered)
    seen = set(extension.unique)
    reverse_only: list[str] = []
    for keyword in reverse.ordered:
        key = keyword.casefold()
        if key in seen:
            continue
        seen.add(key)
        combined.append(keyword)
        reverse_only.append(keyword)

    overlap = len(extension.unique & reverse.unique)
    summary: dict[str, object] = {
        "extension_unique": len(extension.unique),
        "reverse_unique": len(reverse.unique),
        "overlap": overlap,
        "reverse_only": len(reverse_only),
        "combined_unique": len(combined),
        "recommended_library_name": extension.recommended_library_name,
        "reverse_only_keywords": reverse_only,
    }
    return combined, summary


def build_keyword_union(
    *,
    extension_path: Path,
    reverse_path: Path,
    extension_sheet: str | None,
    reverse_sheet: str | None,
    words_output: Path,
    summary_output: Path,
) -> dict[str, object]:
    extension = read_source_words(extension_path, sheet_name=extension_sheet)
    reverse = read_source_words(reverse_path, sheet_name=reverse_sheet)
    words, summary = combine_sources(extension, reverse)
    words_output.parent.mkdir(parents=True, exist_ok=True)
    summary_output.parent.mkdir(parents=True, exist_ok=True)
    words_output.write_text("\n".join(words) + "\n", encoding="utf-8")
    summary["extension_file"] = str(extension_path)
    summary["reverse_file"] = str(reverse_path)
    summary["words_output"] = str(words_output)
    summary_output.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="合并拓展流量词和反查关键词，生成去重词库文本"
    )
    parser.add_argument("--extension", type=Path, required=True)
    parser.add_argument("--reverse", type=Path, required=True)
    parser.add_argument("--extension-sheet")
    parser.add_argument("--reverse-sheet")
    parser.add_argument("--words-output", type=Path, required=True)
    parser.add_argument("--summary-output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        summary = build_keyword_union(
            extension_path=args.extension,
            reverse_path=args.reverse,
            extension_sheet=args.extension_sheet,
            reverse_sheet=args.reverse_sheet,
            words_output=args.words_output,
            summary_output=args.summary_output,
        )
    except Exception as exc:
        print(f"关键词合并失败：{exc}", file=__import__("sys").stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
