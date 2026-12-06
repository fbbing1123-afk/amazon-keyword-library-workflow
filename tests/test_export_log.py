from __future__ import annotations

import unittest

from keyword_workflow.export_log import normalize_export_name


class ExportLogTests(unittest.TestCase):
    def test_removes_newest_marker(self) -> None:
        self.assertEqual(
            normalize_export_name(" AIKeywordsLabel-test-123 最新 "),
            "AIKeywordsLabel-test-123",
        )

    def test_keeps_plain_name(self) -> None:
        self.assertEqual(
            normalize_export_name("Traffic-Extend-US-batch20"),
            "Traffic-Extend-US-batch20",
        )


if __name__ == "__main__":
    unittest.main()
