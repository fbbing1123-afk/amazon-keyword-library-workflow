from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from keyword_workflow.browser import BrowserConfig


class BrowserConfigTests(unittest.TestCase):
    def write_config(self, directory: str, **overrides: object) -> Path:
        path = Path(directory) / "browser.json"
        data: dict[str, object] = {
            "project_id": "amazon-keyword-library",
            "profile_dir": "C:/project/.workflow-state/browser-profile",
            "browser_path": "C:/Chrome/chrome.exe",
            "port": 9323,
            "cdp_url": "http://127.0.0.1:9323",
        }
        data.update(overrides)
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_load_valid_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            config = BrowserConfig.load(self.write_config(directory))
        self.assertEqual(config.port, 9323)
        self.assertEqual(config.cdp_url, "http://127.0.0.1:9323")

    def test_reject_foreign_project(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(directory, project_id="other-project")
            with self.assertRaisesRegex(ValueError, "不属于本项目"):
                BrowserConfig.load(path)

    def test_reject_non_loopback_cdp(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(
                directory, cdp_url="http://192.168.1.5:9323"
            )
            with self.assertRaisesRegex(ValueError, "回环地址"):
                BrowserConfig.load(path)

    def test_reject_port_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_config(
                directory, cdp_url="http://127.0.0.1:9444"
            )
            with self.assertRaisesRegex(ValueError, "端口与配置不一致"):
                BrowserConfig.load(path)

    @patch("keyword_workflow.browser.urlopen")
    def test_check_reports_pages(self, mocked_urlopen) -> None:
        version_response = unittest.mock.MagicMock()
        version_response.__enter__.return_value = version_response
        version_response.__exit__.return_value = None
        list_response = unittest.mock.MagicMock()
        list_response.__enter__.return_value = list_response
        list_response.__exit__.return_value = None
        mocked_urlopen.side_effect = [version_response, list_response]

        with patch(
            "keyword_workflow.browser.json.load",
            side_effect=[
                {
                    "Browser": "Chrome/158",
                    "webSocketDebuggerUrl": "ws://127.0.0.1:9323/devtools/browser/x",
                },
                [
                    {"title": "Amazon", "url": "https://www.amazon.com/", "type": "page"},
                    {
                        "title": "Extension",
                        "url": "chrome-extension://example/service-worker.js",
                        "type": "service_worker",
                    },
                ],
            ],
        ):
            config = BrowserConfig(
                profile_dir=Path("C:/profile"),
                browser_path=Path("C:/chrome.exe"),
                port=9323,
                cdp_url="http://127.0.0.1:9323",
            )
            result = config.check()

        self.assertTrue(result["connected"])
        self.assertEqual(result["page_count"], 1)
        self.assertEqual(result["pages"][0]["title"], "Amazon")


if __name__ == "__main__":
    unittest.main()
