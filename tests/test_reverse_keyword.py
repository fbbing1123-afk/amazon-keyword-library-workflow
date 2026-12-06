from __future__ import annotations

import unittest

from keyword_workflow.reverse_keyword import parse_asins


class ReverseKeywordTests(unittest.TestCase):
    def test_limits_to_five_asins(self) -> None:
        values = " ".join(f"B0000000{index:02d}" for index in range(5))
        self.assertEqual(len(parse_asins(values)), 5)

    def test_rejects_more_than_five(self) -> None:
        values = " ".join(f"B0000000{index:02d}" for index in range(6))
        with self.assertRaisesRegex(ValueError, "最多查询 5 个"):
            parse_asins(values)


if __name__ == "__main__":
    unittest.main()
