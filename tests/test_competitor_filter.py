from __future__ import annotations

import unittest

from keyword_workflow.competitor_filter import (
    parse_number,
    select_top_competitors,
)


def row(asin: str, sales: object, price: object) -> dict[str, object]:
    return {"ASIN": asin, "月销量": sales, "价格": price}


class CompetitorFilterTests(unittest.TestCase):
    def test_returns_all_when_fewer_than_limit(self) -> None:
        rows = [
            row("B000000003", 30, "$42.00"),
            row("B000000001", 20, "$40.00"),
            row("B000000002", 10, "$41.00"),
        ]
        result = select_top_competitors(rows, target_price=42.99, limit=20)

        self.assertEqual([item["ASIN"] for item in result.selected], [
            "B000000003",
            "B000000001",
            "B000000002",
        ])
        self.assertEqual(result.price_eligible, 3)

    def test_returns_empty_without_failing(self) -> None:
        result = select_top_competitors(
            [row("B000000001", 20, "$80.00")],
            target_price=42.99,
            limit=20,
        )
        self.assertEqual(result.selected, [])
        self.assertEqual(result.price_eligible, 0)

    def test_limit_caps_large_result_sets(self) -> None:
        rows = [
            row(f"B0000000{i:02d}", i, "$42.00")
            for i in range(1, 26)
        ]
        result = select_top_competitors(rows, target_price=42.99, limit=20)

        self.assertEqual(len(result.selected), 20)
        self.assertEqual(result.price_eligible, 25)
        self.assertEqual(result.selected[0]["ASIN"], "B000000025")

    def test_excludes_blank_sales_and_missing_price(self) -> None:
        result = select_top_competitors(
            [
                row("B000000001", "", "$42.00"),
                row("B000000002", None, "$42.00"),
                row("B000000003", 10, ""),
                row("B000000004", 8, "$42.00"),
            ],
            target_price=42.99,
            limit=20,
        )

        self.assertEqual(result.blank_sales, 2)
        self.assertEqual(result.missing_price, 1)
        self.assertEqual([item["ASIN"] for item in result.selected], ["B000000004"])

    def test_inclusive_price_boundaries(self) -> None:
        result = select_top_competitors(
            [
                row("B000000001", 10, 36.5415),
                row("B000000002", 9, 49.4385),
                row("B000000003", 8, 36.5414),
                row("B000000004", 7, 49.4386),
            ],
            target_price=42.99,
            price_percent=0.15,
            limit=20,
        )

        self.assertEqual(
            [item["ASIN"] for item in result.selected],
            ["B000000001", "B000000002"],
        )

    def test_ties_break_by_asin(self) -> None:
        result = select_top_competitors(
            [
                row("B000000002", 10, "$42.00"),
                row("B000000001", 10, "$42.00"),
            ],
            target_price=42.99,
            limit=20,
        )
        self.assertEqual(
            [item["ASIN"] for item in result.selected],
            ["B000000001", "B000000002"],
        )

    def test_parse_number_handles_currency(self) -> None:
        self.assertEqual(parse_number("$1,234.50"), 1234.5)
        self.assertIsNone(parse_number(""))
        self.assertIsNone(parse_number("n/a"))


if __name__ == "__main__":
    unittest.main()
