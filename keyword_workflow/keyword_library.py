"""Create a SellerSprite keyword library and import a plain word list."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from keyword_workflow.browser import PROJECT_ROOT, BrowserConfig


KEYWORD_STORE_URL = "https://www.sellersprite.com/v3/keyword-store"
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
    """A keyword-library step did not reach its expected state."""


def read_words(path: Path) -> list[str]:
    words: list[str] = []
    seen: set[str] = set()
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        word = re.sub(r"\s+", " ", line).strip()
        if not word:
            continue
        key = word.casefold()
        if key in seen:
            continue
        seen.add(key)
        words.append(word)
    if not words:
        raise ValueError(f"关键词文件为空：{path}")
    return words


def _wait_body_text(page, text: str, timeout: float = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if text in page.locator("body").inner_text():
            return
        page.wait_for_timeout(1000)
    raise FlowError(f"等待页面文本超时：{text}")


def find_library_row(page, library_name: str):
    rows = page.locator("tr").filter(has_text=library_name)
    for index in range(rows.count()):
        row = rows.nth(index)
        if library_name in row.inner_text():
            return row
    raise FlowError(f"词库列表中找不到：{library_name}")


def library_id_from_row(row) -> str:
    checkbox = row.locator("input[type=checkbox]").first
    value = checkbox.get_attribute("value") if checkbox.count() else ""
    if not value or not value.isdigit():
        raise FlowError("词库行中没有可用的词库 ID")
    return value


def create_library(
    page,
    library_name: str,
    site: str,
) -> None:
    page.goto(KEYWORD_STORE_URL, wait_until="domcontentloaded")
    create = page.locator("button").filter(has_text="新建词库").first
    try:
        create.wait_for(state="visible", timeout=30_000)
    except Exception as exc:
        if "/user/login" in page.url:
            raise FlowError("项目浏览器尚未登录卖家精灵") from exc
        raise FlowError("关键词词库列表页未正常加载") from exc

    page.locator("tr").filter(has_text=library_name).count()
    if page.locator("tr").filter(has_text=library_name).count():
        raise FlowError(f"词库已存在：{library_name}。如需复用，请使用 --library-id")

    create.click()
    dialog = page.locator("[role=dialog]").filter(has_text="新建关键词词库").first
    dialog.wait_for(state="visible", timeout=10_000)

    expected_site = SITE_LABELS[site]
    if site != "US":
        select = dialog.locator(".el-select").first
        select.click()
        option = page.locator(".el-select-dropdown__item").filter(
            has_text=expected_site
        ).first
        option.wait_for(state="visible", timeout=5_000)
        option.click()

    name_input = dialog.locator('input[placeholder="输入关键词词库名称"]')
    name_input.fill(library_name)
    if name_input.input_value().strip() != library_name:
        raise FlowError("词库名称未正确填入")
    dialog.get_by_role("button", name="确定", exact=True).click()
    _wait_body_text(page, library_name)
    print(f"[词库] 已创建：{library_name}（{expected_site}）", flush=True)


def import_words(page, library_id: str, site: str, words: list[str]) -> None:
    market = site.lower()
    page.goto(
        f"https://www.sellersprite.com/v3/keyword-store/{library_id}?market={market}",
        wait_until="domcontentloaded",
    )
    add = page.locator("button").filter(has_text="新增关键词").first
    add.wait_for(state="visible", timeout=30_000)
    add.click()

    drawer = page.locator(".el-drawer.ss-add-keyword").filter(has_text="新增关键词")
    drawer.wait_for(state="visible", timeout=10_000)
    textarea = drawer.locator("textarea").first
    textarea.fill("\n".join(words))
    if textarea.input_value().splitlines() != words:
        raise FlowError("关键词文本未完整写入新增关键词面板")

    submit = drawer.get_by_role(
        "button", name=re.compile("已确认.*提交")
    )
    submit.click()
    page.wait_for_timeout(500)

    # The site may ask for final confirmation. Only confirm a visible message box.
    choices = page.locator(".el-message-box:visible button")
    if choices.count():
        for index in range(choices.count()):
            button = choices.nth(index)
            if button.inner_text().strip() == "确定":
                button.click()
                break
    _wait_body_text(page, "关键词数量", timeout=120)
    print(f"[词库] 已提交 {len(words)} 个关键词：{library_id}", flush=True)


def run(
    *,
    words_path: Path,
    library_name: str,
    site: str = "US",
    library_id: str = "",
    config_path: Path = PROJECT_ROOT / ".workflow-state" / "browser.json",
) -> dict[str, object]:
    site_code = site.strip().upper()
    if site_code not in SITE_LABELS:
        raise ValueError(f"不支持的站点：{site}。可选：{', '.join(SITE_LABELS)}")
    library_name = library_name.strip()
    if not library_name:
        raise ValueError("词库名称不能为空")
    words = read_words(words_path)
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
        if not library_id:
            create_library(page, library_name, site_code)
            page.goto(KEYWORD_STORE_URL, wait_until="domcontentloaded")
            page.wait_for_timeout(1200)
            library_id = library_id_from_row(find_library_row(page, library_name))

        import_words(page, library_id, site_code, words)
        return {
            "library_name": library_name,
            "library_id": library_id,
            "site": site_code,
            "keyword_count": len(words),
            "words_file": str(words_path),
        }
    finally:
        runtime.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="新建卖家精灵关键词词库并批量导入关键词"
    )
    parser.add_argument("--words", type=Path, required=True)
    parser.add_argument("--name", required=True, help="词库名称")
    parser.add_argument("--site", default="US", choices=SITE_LABELS)
    parser.add_argument(
        "--library-id",
        default="",
        help="导入现有词库时填写；留空则新建词库",
    )
    args = parser.parse_args(argv)
    try:
        result = run(
            words_path=args.words,
            library_name=args.name,
            site=args.site,
            library_id=args.library_id,
        )
    except Exception as exc:
        print(f"词库导入失败：{exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
