from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from keyword_workflow.merge_reverse_keywords import extract_asin, merge_files


class MergeReverseKeywordTests(unittest.TestCase):
    def test_extract_asin_from_seller_sprite_filename(self) -> None:
        path = Path("ReverseASIN-US-B0HHRF9Y19-All-192870.xlsx")
        self.assertEqual(extract_asin(path), "B0HHRF9Y19")

    def test_merge_adds_source_asin_and_preserves_order(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            headers = ("关键词", "月搜索量")
            paths = [
                root / "ReverseASIN-US-B000000001-All-1.xlsx",
                root / "ReverseASIN-US-B000000002-All-2.xlsx",
            ]
            for path, keyword, sales in zip(
                paths, ("mount", "wall"), (100, 50)
            ):
                workbook = Workbook()
                sheet = workbook.active
                sheet.title = path.stem
                sheet.append(headers)
                sheet.append((keyword, sales))
                workbook.save(path)

            output = root / "merged.xlsx"
            summary = merge_files(paths, output)
            workbook = load_workbook(output, data_only=True)
            sheet = workbook["关键词合并"]
            self.assertEqual(summary["total_rows"], 2)
            self.assertEqual(
                [sheet.cell(row, 2).value for row in range(5, 8)],
                ["来源ASIN", "B000000001", "B000000002"],
            )
            self.assertEqual(
                [sheet.cell(row, 3).value for row in range(6, 8)],
                ["mount", "wall"],
            )
            workbook.close()

    def test_rejects_mismatched_headers(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [
                root / "ReverseASIN-US-B000000001-All-1.xlsx",
                root / "ReverseASIN-US-B000000002-All-2.xlsx",
            ]
            for path, header in zip(paths, ("关键词", "不同字段")):
                workbook = Workbook()
                workbook.active.append((header,))
                workbook.save(path)
            with self.assertRaisesRegex(ValueError, "列结构不一致"):
                merge_files(paths, root / "merged.xlsx")


if __name__ == "__main__":
    unittest.main()
