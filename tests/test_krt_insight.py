from __future__ import annotations

import unittest

from keyword_workflow.krt_insight import task_id_from_url, task_url, validate_settings


class KrtInsightTests(unittest.TestCase):
    def test_maps_root_standard(self) -> None:
        self.assertEqual(
            validate_settings("us", "broad"),
            ("US", "宽泛覆盖"),
        )
        self.assertEqual(
            validate_settings("US", "balanced"),
            ("US", "通用均衡"),
        )

    def test_task_url_round_trip(self) -> None:
        task_id = "tag_task_20261207005035_007"
        self.assertEqual(task_id_from_url(task_url(task_id)), task_id)

    def test_rejects_missing_task_id(self) -> None:
        with self.assertRaisesRegex(ValueError, "任务 ID"):
            task_id_from_url("https://www.sellersprite.com/v3/ai-report")

    def test_rejects_unknown_standard(self) -> None:
        with self.assertRaisesRegex(ValueError, "不支持的词根筛选标准"):
            validate_settings("US", "unknown")


if __name__ == "__main__":
    unittest.main()
