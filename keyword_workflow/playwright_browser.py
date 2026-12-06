"""Connect to the project browser with Playwright without owning its lifecycle."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from keyword_workflow.browser import PROJECT_ROOT, BrowserConfig


def choose_page(browser, url_contains: str):
    matches = []
    for context in browser.contexts:
        for page in context.pages:
            if url_contains in page.url:
                matches.append(page)
    if not matches:
        raise LookupError(f"没有找到 URL 包含 {url_contains!r} 的页面")
    return matches[0]


def inspect_page(config: BrowserConfig, url_contains: str, text_limit: int) -> dict:
    from playwright.sync_api import sync_playwright

    runtime = sync_playwright().start()
    try:
        browser = runtime.chromium.connect_over_cdp(config.cdp_url, timeout=20_000)
        page = choose_page(browser, url_contains)
        return {
            "url": page.url,
            "title": page.title(),
            "text": page.locator("body").inner_text()[:text_limit],
        }
        # Do not call browser.close(): this is the user's dedicated, externally
        # owned Chrome. Stopping Playwright only disconnects the client.
    finally:
        runtime.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="用 Playwright 只读检查项目专用浏览器页面"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / ".workflow-state" / "browser.json",
    )
    parser.add_argument("--url-contains", default="sellersprite.com")
    parser.add_argument("--text-limit", type=int, default=2000)
    args = parser.parse_args(argv)

    try:
        config = BrowserConfig.load(args.config)
        config.check()
        result = inspect_page(config, args.url_contains, args.text_limit)
    except Exception as exc:
        print(f"Playwright 检查失败：{exc}", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
