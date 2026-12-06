from __future__ import annotations

import unittest

from keyword_workflow.traffic_extend import parse_asins


class TrafficExtendTests(unittest.TestCase):
    def test_accepts_common_separators_and_deduplicates(self) -> None:
        self.assertEqual(
            parse_asins(
                "B000000001, B000000002/B000000001\nB000000003"
            ),
            ["B000000001", "B000000002", "B000000003"],
        )

    def test_rejects_invalid_asin(self) -> None:
        with self.assertRaisesRegex(ValueError, "格式不正确"):
            parse_asins("B000000001 not-an-asin")

    def test_rejects_more_than_twenty(self) -> None:
        values = " ".join(f"B0000000{index:02d}" for index in range(21))
        with self.assertRaisesRegex(ValueError, "最多输入 20 个"):
            parse_asins(values)


if __name__ == "__main__":
    unittest.main()
