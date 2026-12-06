from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from keyword_workflow.browser import BrowserConfig
from keyword_workflow.browser_use_cli import DAEMON_NAME, build_environment
from keyword_workflow.playwright_browser import choose_page


class BrowserUseEnvironmentTests(unittest.TestCase):
    def test_forces_project_cdp_and_disables_cloud_key(self) -> None:
        config = BrowserConfig(
            profile_dir=Path("C:/profile"),
            browser_path=Path("C:/chrome.exe"),
            port=9223,
            cdp_url="http://127.0.0.1:9223",
        )
        with patch.dict(
            os.environ,
            {
                "BU_CDP_URL": "http://127.0.0.1:9333",
                "BROWSER_USE_API_KEY": "should-not-be-used",
            },
            clear=False,
        ):
            environment = build_environment(config)

        self.assertEqual(environment["BU_NAME"], DAEMON_NAME)
        self.assertEqual(environment["BU_CDP_URL"], "http://127.0.0.1:9223")
        self.assertEqual(environment["ANONYMIZED_TELEMETRY"], "false")
        self.assertNotIn("BROWSER_USE_API_KEY", environment)


class PlaywrightPageSelectionTests(unittest.TestCase):
    def test_chooses_matching_page_across_contexts(self) -> None:
        first = type("Page", (), {"url": "https://www.amazon.com/"})()
        second = type(
            "Page",
            (),
            {"url": "https://www.sellersprite.com/cn/w/user/login"},
        )()
        browser = type(
            "Browser",
            (),
            {"contexts": [type("Context", (), {"pages": [first, second]})()]},
        )()

        self.assertIs(choose_page(browser, "sellersprite.com"), second)

    def test_missing_page_is_clear(self) -> None:
        browser = type(
            "Browser",
            (),
            {"contexts": [type("Context", (), {"pages": []})()]},
        )()
        with self.assertRaisesRegex(LookupError, "没有找到"):
            choose_page(browser, "sellersprite.com")


if __name__ == "__main__":
    unittest.main()
