from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from keyword_workflow.keyword_union import build_keyword_union


class KeywordUnionTests(unittest.TestCase):
    def test_combines_extension_first_and_counts_overlap(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            extension = root / "extension.xlsx"
            reverse = root / "reverse.xlsx"
            words = root / "words.txt"
            summary = root / "summary.json"

            workbook = Workbook()
            sheet = workbook.active
            sheet.append(("关键词", "月搜索量"))
            sheet.append(("starlink mount", 100))
            sheet.append(("wall mount", 90))
            workbook.save(extension)

            workbook = Workbook()
            sheet = workbook.active
            sheet.append(("来源ASIN", "关键词", "月搜索量"))
            sheet.append(("B000000001", "wall mount", 80))
            sheet.append(("B000000002", "roof mount", 70))
            workbook.save(reverse)

            result = build_keyword_union(
                extension_path=extension,
                reverse_path=reverse,
                extension_sheet=None,
                reverse_sheet=None,
                words_output=words,
                summary_output=summary,
            )

            self.assertEqual(
                words.read_text(encoding="utf-8").splitlines(),
                ["starlink mount", "wall mount", "roof mount"],
            )
            self.assertEqual(result["extension_unique"], 2)
            self.assertEqual(result["reverse_unique"], 2)
            self.assertEqual(result["overlap"], 1)
            self.assertEqual(result["reverse_only"], 1)
            self.assertEqual(result["combined_unique"], 3)
            self.assertEqual(result["recommended_library_name"], "starlink mount")

    def test_recommended_name_prefers_related_product_coverage(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            extension = root / "extension.xlsx"
            reverse = root / "reverse.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.append(("关键词", "月搜索量", "相关产品"))
            sheet.append(("monitor arm", 235775, 1))
            sheet.append(("starlink v5 mount", 13061, 25))
            workbook.save(extension)
            workbook = Workbook()
            workbook.active.append(("关键词",))
            workbook.active.append(("starlink v5 mount",))
            workbook.save(reverse)

            result = build_keyword_union(
                extension_path=extension,
                reverse_path=reverse,
                extension_sheet=None,
                reverse_sheet=None,
                words_output=root / "words.txt",
                summary_output=root / "summary.json",
            )

            self.assertEqual(
                result["recommended_library_name"],
                "starlink v5 mount",
            )


if __name__ == "__main__":
    unittest.main()
