from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from keyword_workflow.competitor_filter import write_highlighted_workbook


class HighlightCompetitorTests(unittest.TestCase):
    def test_highlights_selected_source_rows_without_adding_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.xlsx"
            output = root / "highlighted.xlsx"
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Competitor Analysis"
            sheet.append(("ASIN", "月销量", "价格"))
            sheet.append(("B000000001", 10, 40))
            sheet.append(("B000000002", 20, 41))
            workbook.save(source)

            count = write_highlighted_workbook(
                source,
                output,
                [{"_source_row": 3}],
            )

            self.assertEqual(count, 1)
            workbook = load_workbook(output)
            sheet = workbook["Competitor Analysis"]
            self.assertEqual(workbook.sheetnames, ["Competitor Analysis"])
            self.assertEqual(sheet.cell(2, 1).fill.fill_type, None)
            self.assertEqual(sheet.cell(3, 1).fill.fgColor.rgb, "FFFFEB3B")
            workbook.close()


if __name__ == "__main__":
    unittest.main()
