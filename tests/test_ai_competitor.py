from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from keyword_workflow.ai_competitor import (
    DEFAULT_COMPETITOR_COUNT,
    DEFAULT_SITE,
    normalize_asin,
    output_path,
    validate_settings,
)


class AiCompetitorHelpersTests(unittest.TestCase):
    def test_defaults_match_requested_flow(self) -> None:
        self.assertEqual(DEFAULT_SITE, "US")
        self.assertEqual(DEFAULT_COMPETITOR_COUNT, 50)

    def test_normalizes_valid_asin(self) -> None:
        self.assertEqual(normalize_asin(" b0hc74bbhl "), "B0HC74BBHL")

    def test_rejects_slash_delimited_asins(self) -> None:
        with self.assertRaisesRegex(ValueError, "单个"):
            normalize_asin("B0HC74BBHL/B0FH9MPX1T")

    def test_validates_site_and_count(self) -> None:
        self.assertEqual(validate_settings("us", 50), ("US", 50))
        with self.assertRaisesRegex(ValueError, "不支持的站点"):
            validate_settings("ZZ", 50)
        with self.assertRaisesRegex(ValueError, "不支持的竞品数量"):
            validate_settings("US", 25)

    def test_output_path_uses_main_asin_and_avoids_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = output_path(root, "US", "B0HC74BBHL", datetime(2026, 12, 6))
            self.assertEqual(first.name, "AI-Competitor-US-B0HC74BBHL-20261206.xlsx")
            first.touch()
            second = output_path(root, "US", "B0HC74BBHL", datetime(2026, 12, 6))
            self.assertEqual(
                second.name, "AI-Competitor-US-B0HC74BBHL-20261206-2.xlsx"
            )


if __name__ == "__main__":
    unittest.main()
