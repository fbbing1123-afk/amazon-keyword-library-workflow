"""Generate and export a SellerSprite AI competitor report."""

from __future__ import annotations

import argparse
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from zipfile import ZipFile

from keyword_workflow.browser import PROJECT_ROOT, BrowserConfig


AI_COMPETITOR_URL = "https://www.sellersprite.com/v3/ai-history/cl"
REPORT_URL = "https://www.sellersprite.com/v3/report"
DEFAULT_SITE = "US"
DEFAULT_COMPETITOR_COUNT = 50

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

COMPETITOR_COUNTS = (20, 30, 50, 75, 100, 150)
TERMINAL_FAILURE_STATUSES = {
    "FAILED",
    "ERROR",
    "NO_DATA",
    "EXCEED_LIMIT",
    "INSUFFICIENT_QUOTA",
}


class FlowError(RuntimeError):
    """A verified business-flow step did not reach its expected state."""


def normalize_asin(value: str) -> str:
    asin = value.strip().upper()
    if not re.fullmatch(r"B0[A-Z0-9]{8}", asin):
        raise ValueError(
            f"ASIN 格式不正确：{value!r}。当前页面要求单个 B0 开头的 10 位 ASIN"
        )
    return asin


def validate_settings(site: str, competitor_count: int) -> tuple[str, int]:
    site_code = site.strip().upper()
    if site_code not in SITE_LABELS:
        raise ValueError(f"不支持的站点：{site}。可选：{', '.join(SITE_LABELS)}")
    if competitor_count not in COMPETITOR_COUNTS:
        raise ValueError(
            f"不支持的竞品数量：{competitor_count}。可选：{COMPETITOR_COUNTS}"
        )
    return site_code, competitor_count


def output_path(
    output_dir: Path, site: str, asin: str, now: datetime | None = None
) -> Path:
    date_text = (now or datetime.now()).strftime("%Y%m%d")
    base = output_dir / f"AI-Competitor-{site}-{asin}-{date_text}"
    candidate = base.with_suffix(".xlsx")
    index = 2
    while candidate.exists():
        candidate = base.with_name(f"{base.name}-{index}").with_suffix(".xlsx")
        index += 1
    return candidate


def workbook_summary(path: Path) -> dict[str, object]:
    if not path.is_file() or path.stat().st_size == 0:
        raise FlowError(f"导出文件不存在或为空：{path}")
    try:
        with ZipFile(path) as archive:
            sheet_name = "xl/worksheets/sheet1.xml"
            if sheet_name not in archive.namelist():
                raise FlowError(f"Excel 缺少工作表：{path}")
            sheet = archive.read(sheet_name).decode("utf-8", errors="replace")
    except Exception as exc:
        raise FlowError(f"Excel 文件无法打开：{path}：{exc}") from exc

    rows = len(re.findall(r"<row\b", sheet))
    dimension_match = re.search(r'<dimension ref="([^"]+)"', sheet)
    return {
        "size": path.stat().st_size,
        "rows": rows,
        "data_rows": max(0, rows - 1),
        "dimension": dimension_match.group(1) if dimension_match else None,
    }


def _field_input(page, label: str):
    return (
        page.locator(".panel-field")
        .filter(has_text=label)
        .locator("input.el-input__inner")
        .first
    )


def _select_option(page, field, option_text: str) -> None:
    field.scroll_into_view_if_needed()
    select = field.locator(
        "xpath=ancestor::*[contains(concat(' ', normalize-space(@class), ' '),"
        " ' el-select ')][1]"
    ).first
    select.click()
    options = page.locator(".el-select-dropdown__item")
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for index in range(options.count()):
            option = options.nth(index)
            if option.is_visible() and option.inner_text().strip() == option_text:
                option.click()
                page.wait_for_timeout(200)
                if field.input_value().strip() != option_text:
                    raise FlowError(
                        f"下拉选项未生效：期望 {option_text!r}，实际 "
                        f"{field.input_value()!r}"
                    )
                return
        page.wait_for_timeout(100)
    raise FlowError(f"未找到可点击的下拉选项：{option_text}")


def _get_submissions(page) -> list[dict]:
    result = page.evaluate(
        """async () => {
            const response = await fetch(
                "/v3/api/ai-analysis/get-submitted",
                {credentials: "include"}
            );
            return await response.json();
        }"""
    )
    if not result.get("success"):
        raise FlowError(f"读取已提交任务失败：{result}")
    return result.get("data") or []


def _get_task(page, task_id: str) -> dict:
    result = page.evaluate(
        """async (taskId) => {
            const response = await fetch(
                `/v3/api/ai-analysis/task/${taskId}`,
                {credentials: "include"}
            );
            return await response.json();
        }""",
        task_id,
    )
    if not result.get("success"):
        raise FlowError(f"读取任务失败：{result}")
    return result.get("data") or {}


def wait_for_submission(
    page,
    previous_task_ids: set[str],
    asin: str,
    timeout: float = 30,
) -> str:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for item in _get_submissions(page):
            task_id = str(item.get("taskId") or "")
            title = str(item.get("tabTitle") or "")
            if task_id and task_id not in previous_task_ids and asin in title:
                return task_id
        page.wait_for_timeout(500)

    errors = page.locator(".el-message").all_inner_texts()
    detail = "；".join(text.strip() for text in errors if text.strip())
    raise FlowError(f"提交后未找到新任务{f'：{detail}' if detail else ''}")


def wait_for_completion(page, task_id: str, timeout: float) -> dict:
    deadline = time.monotonic() + timeout
    last_status: str | None = None
    last_reported = 0.0
    while True:
        data = _get_task(page, task_id)
        status = str(data.get("taskStatus") or "")
        if status != last_status:
            print(f"[任务] {task_id}：{status}", flush=True)
            last_status = status
        if status == "COMPLETED":
            return data
        if status in TERMINAL_FAILURE_STATUSES:
            raise FlowError(
                f"任务失败：{status}；{data.get('taskErrMsg') or '页面未提供错误详情'}"
            )
        if time.monotonic() >= deadline:
            raise FlowError(
                f"等待报告超时（{timeout:g} 秒），最后状态：{status or 'UNKNOWN'}"
            )
        now = time.monotonic()
        if now - last_reported >= 30:
            print(
                f"[等待] 已等待 {timeout - (deadline - now):.0f} 秒，"
                f"状态 {status or 'UNKNOWN'}",
                flush=True,
            )
            last_reported = now
        page.wait_for_timeout(5000)


def prepare_form(
    page, asin: str, site: str, competitor_count: int
) -> None:
    page.goto(AI_COMPETITOR_URL, wait_until="domcontentloaded")
    submit = page.get_by_role(
        "button", name=re.compile("立即生成解读报告")
    )
    try:
        submit.wait_for(state="visible", timeout=30_000)
    except Exception as exc:
        if "/user/login" in page.url:
            raise FlowError("项目浏览器尚未登录卖家精灵") from exc
        raise FlowError("AI-找竞品页面未正常加载") from exc

    site_field = _field_input(page, "选择站点")
    count_field = _field_input(page, "选择相关竞品数量")
    _select_option(page, site_field, SITE_LABELS[site])
    _select_option(page, count_field, f"{competitor_count}个相关竞品")

    asin_input = page.locator('textarea[placeholder*="ASIN"]').first
    asin_input.fill(asin)

    dedup_label = page.locator("label.el-checkbox").filter(has_text="变体去重").first
    dedup = dedup_label.locator("input[type=checkbox]").first
    if not dedup.is_checked():
        dedup_label.click()
        page.wait_for_timeout(200)

    actual = {
        "site": site_field.input_value().strip(),
        "count": count_field.input_value().strip(),
        "asin": asin_input.input_value().strip(),
        "variant_dedup": dedup.is_checked(),
    }
    expected = {
        "site": SITE_LABELS[site],
        "count": f"{competitor_count}个相关竞品",
        "asin": asin,
        "variant_dedup": True,
    }
    if actual != expected:
        raise FlowError(f"表单核对失败：期望 {expected}，实际 {actual}")
    print(
        f"[准备完成] site={site} count={competitor_count} "
        f"asin={asin} variant_dedup=True",
        flush=True,
    )


def submit_and_export(
    page, asin: str, timeout: float, destination: Path
) -> tuple[str, dict[str, object]]:
    previous_task_ids = {
        str(item.get("taskId"))
        for item in _get_submissions(page)
        if item.get("taskId")
    }
    submit = page.get_by_role(
        "button", name=re.compile("立即生成解读报告")
    )
    if not submit.is_enabled():
        raise FlowError("生成报告按钮不可用")
    submit.click()

    task_id = wait_for_submission(page, previous_task_ids, asin)
    print(f"[已提交] taskId={task_id}", flush=True)
    wait_for_completion(page, task_id, timeout)
    summary = export_completed_report(page, asin, task_id, destination)
    return task_id, summary


def export_completed_report(
    page, asin: str, task_id: str, destination: Path
) -> dict[str, object]:
    page.goto(AI_COMPETITOR_URL, wait_until="domcontentloaded")
    task = _get_task(page, task_id)
    if task.get("taskStatus") != "COMPLETED":
        raise FlowError(
            f"任务尚未完成：{task_id}，状态 {task.get('taskStatus') or 'UNKNOWN'}"
        )
    if asin not in str(task.get("tabTitle") or ""):
        raise FlowError(
            f"任务 {task_id} 的 ASIN 与请求不一致：{task.get('tabTitle')}"
        )
    page.goto(
        f"https://www.sellersprite.com/v3/ai-report?id={task_id}&from=history",
        wait_until="domcontentloaded",
    )
    page.get_by_text(f"相关竞品数据列表 - ASIN: {asin}", exact=False).first.wait_for(
        state="visible", timeout=30_000
    )

    download_icon = page.locator(".operate-icon-right").filter(
        has=page.locator(".icon-download")
    ).first
    download_icon.wait_for(state="visible", timeout=30_000)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with page.expect_download(timeout=60_000) as download_info:
        download_icon.click()
    download = download_info.value
    download.save_as(destination)
    summary = workbook_summary(destination)
    print(f"[已导出] {destination}", flush=True)
    return summary


def run(
    *,
    asin: str,
    site: str,
    competitor_count: int,
    timeout: float,
    destination: Path,
    prepare_only: bool = False,
    existing_task_id: str | None = None,
    config_path: Path = PROJECT_ROOT / ".workflow-state" / "browser.json",
) -> dict[str, object]:
    normalized_asin = normalize_asin(asin)
    site_code, count = validate_settings(site, competitor_count)
    config = BrowserConfig.load(config_path)
    config.check()

    from playwright.sync_api import sync_playwright

    runtime = sync_playwright().start()
    try:
        browser = runtime.chromium.connect_over_cdp(config.cdp_url, timeout=20_000)
        if not browser.contexts:
            raise FlowError("项目浏览器没有可用上下文")
        page = browser.contexts[0].new_page()
        page.set_default_timeout(20_000)
        if existing_task_id:
            summary = export_completed_report(
                page, normalized_asin, existing_task_id, destination
            )
            return {
                "site": site_code,
                "asin": normalized_asin,
                "task_id": existing_task_id,
                "report_url": (
                    f"https://www.sellersprite.com/v3/ai-report"
                    f"?id={existing_task_id}&from=history"
                ),
                "output": str(destination),
                **summary,
            }

        prepare_form(page, normalized_asin, site_code, count)
        if prepare_only:
            return {
                "prepared": True,
                "site": site_code,
                "competitor_count": count,
                "asin": normalized_asin,
                "url": page.url,
            }

        task_id, summary = submit_and_export(
            page, normalized_asin, timeout, destination
        )
        return {
            "prepared": True,
            "site": site_code,
            "competitor_count": count,
            "asin": normalized_asin,
            "task_id": task_id,
            "report_url": (
                f"https://www.sellersprite.com/v3/ai-report?id={task_id}&from=history"
            ),
            "output": str(destination),
            **summary,
        }
    finally:
        # The CDP browser is externally owned. Stopping Playwright disconnects
        # this client without closing the user's project browser.
        runtime.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="生成卖家精灵 AI 找竞品报告并导出 Excel"
    )
    parser.add_argument("--asin", required=True, help="单个 B0 开头的 10 位 ASIN")
    parser.add_argument("--site", default=DEFAULT_SITE, choices=SITE_LABELS)
    parser.add_argument(
        "--competitor-count",
        type=int,
        default=DEFAULT_COMPETITOR_COUNT,
        choices=COMPETITOR_COUNTS,
    )
    parser.add_argument(
        "--timeout", type=float, default=900, help="等待报告完成的秒数"
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "downloads",
    )
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="只填写并核对表单，不提交、不消耗额度",
    )
    parser.add_argument(
        "--task-id",
        default="",
        help="从已完成的报告任务直接导出，不重新生成或消耗额度",
    )
    args = parser.parse_args(argv)

    asin = normalize_asin(args.asin)
    destination = output_path(args.output_dir, args.site.upper(), asin)
    try:
        result = run(
            asin=asin,
            site=args.site,
            competitor_count=args.competitor_count,
            timeout=args.timeout,
            destination=destination,
            prepare_only=args.prepare_only,
            existing_task_id=args.task_id.strip() or None,
        )
    except Exception as exc:
        print(f"AI 找竞品流程失败：{exc}", file=sys.stderr)
        return 1

    for key, value in result.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
