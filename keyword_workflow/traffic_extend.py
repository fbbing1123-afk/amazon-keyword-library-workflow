"""Query SellerSprite traffic keywords for a batch of ASINs and export Excel."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from keyword_workflow.browser import PROJECT_ROOT, BrowserConfig
from keyword_workflow.export_log import (
    EXPORT_LOG_URL,
    download_export,
    read_export_records,
    wait_for_new_record,
)


TRAFFIC_EXTEND_URL = "https://www.sellersprite.com/v3/traffic/extend"
TRAFFIC_SOURCE = "拓展流量词"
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
    """A traffic-extension step did not reach its expected state."""


def parse_asins(value: str, *, limit: int = 20) -> list[str]:
    tokens = [
        token.upper()
        for token in re.split(r"[\s,;/]+", value.strip())
        if token.strip()
    ]
    invalid = [
        token
        for token in tokens
        if not re.fullmatch(r"B0[A-Z0-9]{8}", token)
    ]
    if invalid:
        raise ValueError(f"ASIN 格式不正确：{', '.join(invalid)}")
    deduplicated = list(dict.fromkeys(tokens))
    if not deduplicated:
        raise ValueError("至少提供一个 ASIN")
    if len(deduplicated) > limit:
        raise ValueError(f"最多输入 {limit} 个 ASIN，当前 {len(deduplicated)} 个")
    return deduplicated


def output_path(output_dir: Path, site: str, count: int) -> Path:
    date_text = datetime.now().strftime("%Y%m%d")
    return output_dir / f"Traffic-Extend-{site}-batch{count}-{date_text}.xlsx"


def _wait_for_text(page, texts: list[str], timeout: float) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        body = page.locator("body").inner_text()
        if any(text in body for text in texts):
            return
        page.wait_for_timeout(1500)
    raise FlowError(f"等待页面状态超时：{texts}")


def prepare_query(page, asins: list[str], site: str) -> None:
    page.goto(TRAFFIC_EXTEND_URL, wait_until="domcontentloaded")
    query = page.locator("button").filter(has_text="立即查询").first
    query.wait_for(state="visible", timeout=30_000)

    site_input = page.locator(".el-input__inner").nth(0)
    date_input = page.locator(".el-input__inner").nth(1)
    asin_input = page.locator(
        "input[placeholder*='ASIN'][placeholder*='最多20个']"
    ).first
    expected_site = SITE_LABELS[site]
    if site_input.input_value().strip() != expected_site:
        site_input.click()
        option = page.locator(".el-select-dropdown__item").filter(
            has_text=expected_site
        ).first
        option.wait_for(state="visible", timeout=5_000)
        option.click()
    if date_input.input_value().strip() != "最近30天":
        date_input.click()
        option = page.locator(".el-select-dropdown__item").filter(
            has_text="最近30天"
        ).first
        option.wait_for(state="visible", timeout=5_000)
        option.click()

    asin_input.fill(" ".join(asins))
    actual = parse_asins(asin_input.input_value())
    if actual != asins:
        raise FlowError(f"ASIN 输入核对失败：期望 {asins}，实际 {actual}")
    query.click()
    _wait_for_text(
        page,
        ["用全部变体拓词", "选择拓词方式", "搜索结果"],
        timeout=60,
    )
    print(f"[拓展流量词] 已提交 {len(asins)} 个 ASIN", flush=True)


def choose_all_variants(page) -> None:
    button = page.get_by_role(
        "button", name=re.compile("用全部变体拓词")
    )
    if button.count():
        button.first.click()
    _wait_for_text(page, ["导出", "搜索结果"], timeout=120)


def submit_export(page, *, include_product_images: bool) -> None:
    export_button = page.locator("button").filter(
        has_text=re.compile(r"^\s*导出\s*$")
    ).first
    export_button.wait_for(state="visible", timeout=30_000)
    if include_product_images:
        export_button.hover()
        tooltip = page.locator("[role=tooltip]:visible").filter(
            has_text="导出前3产品图"
        ).first
        tooltip.wait_for(state="visible", timeout=10_000)
        label = tooltip.locator("label").filter(has_text="导出前3产品图").first
        checkbox = label.locator("input[type=checkbox]").first
        if not checkbox.is_checked():
            label.click()
        page.wait_for_timeout(200)
        if not checkbox.is_checked():
            raise FlowError("“导出前3产品图”未勾选")
        print("[拓展流量词] 已勾选“导出前3产品图”", flush=True)
    export_button.click()
    _wait_for_text(
        page,
        ["数据导出中", "个人中心-我的导出", "导出任务"],
        timeout=30,
    )


def run(
    *,
    asin_text: str,
    site: str = "US",
    include_product_images: bool = True,
    output_dir: Path = PROJECT_ROOT / "downloads",
    timeout: float = 900,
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
        destination = output_path(output_dir, site_code, len(asins))

        page.goto(EXPORT_LOG_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(1200)
        previous_names = {record.name for record in read_export_records(page)}

        prepare_query(page, asins, site_code)
        choose_all_variants(page)
        submit_export(page, include_product_images=include_product_images)

        page.goto(EXPORT_LOG_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(1200)
        record = wait_for_new_record(
            page,
            previous_names=previous_names,
            source=TRAFFIC_SOURCE,
            timeout=timeout,
        )
        download_export(page, record.name, destination, timeout=60_000)
        return {
            "site": site_code,
            "asins": asins,
            "include_product_images": include_product_images,
            "export_name": record.name,
            "output": str(destination),
            "size": destination.stat().st_size,
        }
    finally:
        runtime.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="批量查询卖家精灵拓展流量词并导出 Excel"
    )
    parser.add_argument("--asins", required=True, help="最多 20 个 ASIN")
    parser.add_argument("--site", default="US", choices=SITE_LABELS)
    parser.add_argument(
        "--no-product-images",
        action="store_true",
        help="不导出前三产品图；默认导出",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "downloads",
    )
    parser.add_argument("--timeout", type=float, default=900)
    args = parser.parse_args(argv)
    try:
        result = run(
            asin_text=args.asins,
            site=args.site,
            include_product_images=not args.no_product_images,
            output_dir=args.output_dir,
            timeout=args.timeout,
        )
    except Exception as exc:
        print(f"拓展流量词失败：{exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
