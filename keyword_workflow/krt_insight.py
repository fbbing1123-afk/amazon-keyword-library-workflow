"""Run SellerSprite keyword-demand insight (KRT) analysis and export it."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from keyword_workflow.browser import PROJECT_ROOT, BrowserConfig
from keyword_workflow.export_log import (
    EXPORT_LOG_URL,
    download_export,
    read_export_records,
    wait_for_new_record,
)


KRT_HOME_URL = "https://www.sellersprite.com/v3/ai-history/krt"
KRT_SOURCE = "AI关键词需求洞察"
ROOT_STANDARDS = {
    "broad": "宽泛覆盖",
    "balanced": "通用均衡",
    "focused": "重点突出",
}
SITE_LABELS = {
    "US": "美国站",
    "JP": "日本站",
    "UK": "英国站",
    "DE": "德国站",
}


class FlowError(RuntimeError):
    """A KRT workflow step did not reach its expected state."""


def task_url(task_id: str) -> str:
    return f"https://www.sellersprite.com/v3/ai-report?type=krt&id={task_id}&from=history"


def task_id_from_url(url: str) -> str:
    value = parse_qs(urlparse(url).query).get("id", [""])[0].strip()
    if not value:
        raise ValueError(f"报告地址中没有任务 ID：{url}")
    return value


def validate_settings(site: str, root_standard: str) -> tuple[str, str]:
    site_code = site.strip().upper()
    if site_code not in SITE_LABELS:
        raise ValueError(f"不支持的站点：{site}。可选：{', '.join(SITE_LABELS)}")
    standard = root_standard.strip().lower()
    if standard not in ROOT_STANDARDS:
        raise ValueError(
            f"不支持的词根筛选标准：{root_standard}。"
            f"可选：{', '.join(ROOT_STANDARDS)}"
        )
    return site_code, ROOT_STANDARDS[standard]


def _wait_for_any_text(page, texts: list[str], timeout: float) -> str:
    deadline = time.monotonic() + timeout
    last_text = ""
    while time.monotonic() < deadline:
        last_text = page.locator("body").inner_text()
        for text in texts:
            if text in last_text:
                return text
        page.wait_for_timeout(3000)
    sample = " | ".join(line.strip() for line in last_text.splitlines() if line.strip())
    raise FlowError(f"等待页面状态超时，目标：{texts}；当前内容：{sample[:500]}")


def select_keyword_library(page, library_name: str, site_label: str) -> None:
    page.goto(KRT_HOME_URL, wait_until="domcontentloaded")
    select = page.locator(".panel-select--krt-store").first
    select.wait_for(state="visible", timeout=30_000)
    body = page.locator("body").inner_text()
    if site_label not in body:
        raise FlowError(f"KRT 页面未显示期望站点：{site_label}")

    select.click()
    options = page.locator(".el-select-dropdown__item")
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for index in range(options.count()):
            option = options.nth(index)
            if not option.is_visible():
                continue
            name = option.locator(".krt-store-option__name")
            if name.count() and name.inner_text().strip() == library_name:
                option.click()
                page.wait_for_timeout(300)
                selected = select.locator("input.el-input__inner").input_value().strip()
                if library_name not in selected:
                    raise FlowError(
                        f"词库选择未生效：期望 {library_name!r}，实际 {selected!r}"
                    )
                print(
                    f"[KRT] 已选择词库 {library_name}，站点 {site_label}",
                    flush=True,
                )
                return
        page.wait_for_timeout(200)
    raise FlowError(f"KRT 词库下拉列表中找不到：{library_name}")


def open_root_standard(page, root_standard_label: str) -> None:
    next_button = page.get_by_role("button", name="下一步", exact=True)
    if next_button.count() != 1:
        raise FlowError("KRT 首页的“下一步”按钮不存在或不唯一")
    next_button.click()
    generate = page.get_by_role(
        "button", name=re.compile(r"生成候选词根")
    )
    try:
        generate.wait_for(state="visible", timeout=30_000)
    except Exception as exc:
        if "/user/login" in page.url:
            raise FlowError("项目浏览器尚未登录卖家精灵") from exc
        raise FlowError("KRT 未进入候选词根页面") from exc

    standard = page.get_by_role(
        "button", name=re.compile(root_standard_label), exact=False
    )
    if standard.count() == 0:
        raise FlowError(f"KRT 页面找不到词根筛选标准：{root_standard_label}")
    standard.first.click()
    page.wait_for_timeout(500)
    print(f"[KRT] 词根筛选标准：{root_standard_label}", flush=True)


def generate_and_approve(page, timeout: float) -> str:
    generate = page.get_by_role(
        "button", name=re.compile(r"生成候选词根")
    )
    if not generate.first.is_enabled():
        raise FlowError("“生成候选词根”按钮不可用，请检查额度或页面状态")
    generate.first.click()
    print("[KRT] 已提交候选词根生成", flush=True)

    _wait_for_any_text(
        page,
        ["待人工审核标签结果", "待人工处理"],
        timeout,
    )
    approve = page.locator(".keyword-tag-result-panel__approve")
    approve.wait_for(state="visible", timeout=30_000)

    select_all = page.locator(".el-table__header-wrapper label.el-checkbox").first
    if select_all.count() == 0:
        raise FlowError("人工审核表格中找不到全选复选框")
    select_all.click()
    page.wait_for_timeout(500)

    table_checkboxes = page.locator(
        ".el-table__body-wrapper input.el-checkbox__original"
    )
    checked = sum(
        table_checkboxes.nth(index).is_checked()
        for index in range(table_checkboxes.count())
    )
    if table_checkboxes.count() == 0 or checked != table_checkboxes.count():
        raise FlowError(
            f"标签全选未生效：已选 {checked}/{table_checkboxes.count()}"
        )

    approve.click()
    _wait_for_any_text(
        page,
        ["需求洞察已生成", "关键词需求洞察报告"],
        timeout,
    )
    task_id = task_id_from_url(page.url)
    print(f"[KRT] 报告已生成：{task_id}", flush=True)
    return task_id


def _report_page_from_task(page, task_id: str) -> None:
    page.goto(task_url(task_id), wait_until="domcontentloaded")
    _wait_for_any_text(
        page,
        ["关键词需求洞察报告", "需求洞察已生成"],
        timeout=120,
    )


def export_with_all_labels(
    page,
    task_id: str,
    output_dir: Path,
) -> dict[str, object]:
    _report_page_from_task(page, task_id)
    page.goto(EXPORT_LOG_URL, wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
    previous_names = {record.name for record in read_export_records(page)}

    _report_page_from_task(page, task_id)
    icon = page.locator(".kt-insight__actions .icon-download").first
    icon.wait_for(state="visible", timeout=30_000)
    icon.hover()
    tooltip = page.locator("[role='tooltip'].cl-export-tooltip").first
    tooltip.wait_for(state="visible", timeout=10_000)
    option = tooltip.locator("label.kt-insight__export-all")
    checkbox = option.locator("input.el-checkbox__original")
    if not checkbox.is_checked():
        option.click()
    page.wait_for_timeout(200)
    if not checkbox.is_checked():
        raise FlowError("“包含全部标签”复选框未勾选")
    print("[KRT] 已勾选“包含全部标签”", flush=True)
    icon.click()
    _wait_for_any_text(page, ["数据导出中", "请稍后在“个人中心-我的导出”中下载"], 20)

    page.goto(EXPORT_LOG_URL, wait_until="domcontentloaded")
    page.wait_for_timeout(1200)
    record = wait_for_new_record(
        page,
        previous_names=previous_names,
        source=KRT_SOURCE,
    )
    destination = output_dir / f"{record.name}.xlsx"
    download_export(page, record.name, destination)
    return {
        "export_name": record.name,
        "output": str(destination),
        "size": destination.stat().st_size,
        "include_all_labels": True,
    }


def run(
    *,
    library_name: str,
    site: str = "US",
    root_standard: str = "balanced",
    timeout: float = 3600,
    output_dir: Path = PROJECT_ROOT / "outputs",
    prepare_only: bool = False,
    task_id: str = "",
    export: bool = True,
    config_path: Path = PROJECT_ROOT / ".workflow-state" / "browser.json",
) -> dict[str, object]:
    site_code, standard_label = validate_settings(site, root_standard)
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

        current_task = task_id.strip()
        used_existing_task = bool(current_task)
        if not current_task:
            select_keyword_library(page, library_name, SITE_LABELS[site_code])
            open_root_standard(page, standard_label)
            if prepare_only:
                return {
                    "prepared": True,
                    "library": library_name,
                    "site": site_code,
                    "root_standard": standard_label,
                    "url": page.url,
                }
            current_task = generate_and_approve(page, timeout)
        else:
            _report_page_from_task(page, current_task)

        result: dict[str, object] = {
            "prepared": True,
            "library": library_name,
            "site": site_code,
            "root_standard": (
                "existing_task" if used_existing_task else standard_label
            ),
            "task_id": current_task,
            "report_url": task_url(current_task),
        }
        if export:
            result.update(
                export_with_all_labels(page, current_task, output_dir)
            )
        return result
    finally:
        runtime.stop()


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="运行卖家精灵关键词需求洞察并导出包含全部标签的 Excel"
    )
    parser.add_argument("--library", required=True, help="关键词词库名称")
    parser.add_argument("--site", default="US", choices=SITE_LABELS)
    parser.add_argument(
        "--root-standard",
        default="balanced",
        choices=ROOT_STANDARDS,
        help="词根筛选标准：broad=宽泛覆盖, balanced=通用均衡, focused=重点突出",
    )
    parser.add_argument("--timeout", type=float, default=3600)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "outputs",
    )
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="只选择词库和筛选标准，不生成候选词根、不消耗额度",
    )
    parser.add_argument(
        "--task-id",
        default="",
        help="直接打开已生成报告，审核/导出已有的 KRT 任务",
    )
    parser.add_argument(
        "--no-export",
        action="store_true",
        help="只生成或审核报告，不导出 Excel",
    )
    args = parser.parse_args(argv)

    try:
        result = run(
            library_name=args.library.strip(),
            site=args.site,
            root_standard=args.root_standard,
            timeout=args.timeout,
            output_dir=args.output_dir,
            prepare_only=args.prepare_only,
            task_id=args.task_id,
            export=not args.no_export,
        )
    except Exception as exc:
        print(f"KRT 流程失败：{exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
