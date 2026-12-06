"""Export SellerSprite full-history reverse keywords for up to five ASINs."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from keyword_workflow.browser import PROJECT_ROOT, BrowserConfig
from keyword_workflow.export_log import (
    EXPORT_LOG_URL,
    download_export,
    read_export_records,
    wait_for_new_record,
)


REVERSE_URL = "https://www.sellersprite.com/v3/keyword-reverse"
REVERSE_SOURCE = "关键词反查"
SITE_LABELS = {
    "US": "美国站",
    "JP": "日本站",
    "UK": "英国站",
    "DE": "德国站",
    "FR": "法国站",
    "IT": "意大利",
    "ES": "西班牙",
    "CA": "加拿大",
    "IN": "印度站",
    "MX": "墨西哥",
}


class FlowError(RuntimeError):
    """A reverse-keyword step did not reach its expected state."""


def parse_asins(value: str, *, limit: int = 5) -> list[str]:
    tokens = [
        token.upper()
        for token in re.split(r"[\s,;/]+", value.strip())
        if token.strip()
    ]
    invalid = [
        token for token in tokens if not re.fullmatch(r"B0[A-Z0-9]{8}", token)
    ]
    if invalid:
        raise ValueError(f"ASIN 格式不正确：{', '.join(invalid)}")
    deduplicated = list(dict.fromkeys(tokens))
    if not deduplicated:
        raise ValueError("至少提供一个 ASIN")
    if len(deduplicated) > limit:
        raise ValueError(f"最多查询 {limit} 个 ASIN，当前 {len(deduplicated)} 个")
    return deduplicated


def _wait_for_text(page, texts: list[str], timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = page.locator("body").inner_text()
        if any(text in body for text in texts):
            return
        page.wait_for_timeout(1200)
    raise FlowError(f"等待页面状态超时：{texts}")


def open_history_mode(page, asin: str, site: str) -> None:
    page.goto(REVERSE_URL, wait_until="domcontentloaded")
    mode = page.locator("text=历史全量关键词导出").first
    mode.wait_for(state="visible", timeout=30_000)
    mode.click()

    site_input = page.locator("input.el-input__inner").nth(0)
    asin_input = page.locator(
        "input[placeholder*='请输入单个ASIN或产品链接']"
    ).first
    asin_input.wait_for(state="visible", timeout=10_000)
    expected_site = SITE_LABELS[site]
    if site_input.input_value().strip() != expected_site:
        site_input.click()
        option = page.locator(".el-select-dropdown__item").filter(
            has_text=expected_site
        ).first
        option.wait_for(state="visible", timeout=5_000)
        option.click()

    asin_input.fill(asin)
    if asin_input.input_value().strip().upper() != asin:
        raise FlowError("ASIN 输入核对失败")
    page.locator("button").filter(has_text="立即查询").first.click()
    _wait_for_text(page, ["导出数据", "全量关键词"], timeout=90)
    print(f"[反查关键词] 已查询：{asin}", flush=True)


def submit_export(page, asin: str) -> None:
    export = page.locator("button").filter(has_text="导出数据").first
    export.wait_for(state="visible", timeout=30_000)
    export.click()
    page.wait_for_timeout(500)
    body = page.locator("body").inner_text()
    if "导出中" not in body and "我的导出" not in body:
        # Some variants open a confirmation dialog.
        confirm = page.locator(".el-message-box:visible button").filter(
            has_text="确定"
        )
        if confirm.count():
            confirm.first.click()
    print(f"[反查关键词] 已提交导出：{asin}", flush=True)


def run(
    *,
    asin_text: str,
    site: str = "US",
    output_dir: Path = PROJECT_ROOT / "downloads",
    timeout: float = 1200,
    config_path: Path = PROJECT_ROOT / ".workflow-state" / "browser.json",
) -> dict[str, object]:
    site_code = site.strip().upper()
    if site_code not in SITE_LABELS:
        raise ValueError(f"不支持的站点：{site}。可选：{', '.join(SITE_LABELS)}")
    asins = parse_asins(asin_text)
    config = BrowserConfig.load(config_path)
    config.check()

    from playwright.sync_api import sync_playwright

    runtime = sync_playwright().start()
    try:
        browser = runtime.chromium.connect_over_cdp(config.cdp_url, timeout=20_000)
        if not browser.contexts:
            raise FlowError("项目浏览器没有可用上下文")
        page = browser.contexts[0].new_page()
        page.set_default_timeout(30_000)
        output_dir.mkdir(parents=True, exist_ok=True)
        outputs: list[dict[str, object]] = []

        for asin in asins:
            page.goto(EXPORT_LOG_URL, wait_until="domcontentloaded")
            page.wait_for_timeout(1000)
            previous_names = {record.name for record in read_export_records(page)}

            open_history_mode(page, asin, site_code)
            submit_export(page, asin)
            page.goto(EXPORT_LOG_URL, wait_until="domcontentloaded")
            page.wait_for_timeout(1200)
            record = wait_for_new_record(
                page,
                previous_names=previous_names,
                source=REVERSE_SOURCE,
                timeout=timeout,
            )
            destination = output_dir / f"{record.name}.xlsx"
            download_export(page, record.name, destination, timeout=60_000)
            outputs.append(
                {
                    "asin": asin,
                    "export_name": record.name,
                    "output": str(destination),
                    "size": destination.stat().st_size,
                }
            )
        return {"site": site_code, "asins": asins, "outputs": outputs}
    finally:
        runtime.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="按 ASIN 导出卖家精灵历史全量反查关键词"
    )
    parser.add_argument("--asins", required=True, help="最多 5 个 ASIN")
    parser.add_argument("--site", default="US", choices=SITE_LABELS)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "downloads",
    )
    parser.add_argument("--timeout", type=float, default=1200)
    args = parser.parse_args(argv)
    try:
        result = run(
            asin_text=args.asins,
            site=args.site,
            output_dir=args.output_dir,
            timeout=args.timeout,
        )
    except Exception as exc:
        print(f"反查关键词失败：{exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
