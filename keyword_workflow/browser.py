"""Read and verify the project browser's local CDP configuration."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import urlopen


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / ".workflow-state" / "browser.json"


@dataclass(frozen=True)
class BrowserConfig:
    profile_dir: Path
    browser_path: Path
    port: int
    cdp_url: str

    @classmethod
    def load(cls, path: Path = DEFAULT_CONFIG_PATH) -> "BrowserConfig":
        if not path.exists():
            raise FileNotFoundError(
                f"找不到项目浏览器配置：{path}。请先运行 scripts/open_browser.ps1"
            )

        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if data.get("project_id") != "amazon-keyword-library":
            raise ValueError(f"浏览器配置不属于本项目：{path}")

        port = data.get("port")
        if isinstance(port, bool) or not isinstance(port, int):
            raise ValueError(f"浏览器端口记录无效：{path}")
        if not 1 <= port <= 65535:
            raise ValueError(f"浏览器端口超出范围：{port}")

        cdp_url = str(data.get("cdp_url") or f"http://127.0.0.1:{port}")
        parsed = urlparse(cdp_url)
        if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}:
            raise ValueError(f"CDP 地址必须位于本机回环地址：{cdp_url}")
        if parsed.port != port:
            raise ValueError(f"CDP 地址端口与配置不一致：{cdp_url}")

        profile_value = data.get("profile_dir")
        browser_value = data.get("browser_path")
        if not profile_value or not browser_value:
            raise ValueError(f"浏览器配置缺少 profile_dir 或 browser_path：{path}")

        return cls(
            profile_dir=Path(profile_value),
            browser_path=Path(browser_value),
            port=port,
            cdp_url=cdp_url.rstrip("/"),
        )

    def check(self, timeout: float = 3.0) -> dict[str, object]:
        with urlopen(f"{self.cdp_url}/json/version", timeout=timeout) as response:
            version = json.load(response)
        with urlopen(f"{self.cdp_url}/json/list", timeout=timeout) as response:
            pages = json.load(response)
        if not version.get("webSocketDebuggerUrl"):
            raise RuntimeError("CDP 响应缺少 webSocketDebuggerUrl")
        if not isinstance(pages, list):
            raise RuntimeError("CDP 页面列表格式无效")
        tabs = [page for page in pages if page.get("type") == "page"]

        return {
            "connected": True,
            "project_id": "amazon-keyword-library",
            "cdp_url": self.cdp_url,
            "port": self.port,
            "profile_dir": str(self.profile_dir),
            "browser_path": str(self.browser_path),
            "browser": version.get("Browser"),
            "page_count": len(tabs),
            "pages": [
                {
                    "title": page.get("title", ""),
                    "url": page.get("url", ""),
                    "type": page.get("type", ""),
                }
                for page in tabs
            ],
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查项目专用浏览器的 CDP 连接")
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help="浏览器本机配置路径",
    )
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    try:
        result = BrowserConfig.load(args.config).check()
    except (OSError, ValueError, RuntimeError, URLError) as exc:
        print(f"浏览器未连接：{exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"已连接：{result['browser']} ({result['cdp_url']})")
        print(f"页面数：{result['page_count']}")
        for page in result["pages"]:
            print(f"- {page['title']}: {page['url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
