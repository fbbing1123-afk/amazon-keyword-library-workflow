"""Refresh and download SellerSprite export-center records."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path


EXPORT_LOG_URL = "https://www.sellersprite.com/v2/export-log"
PENDING_STATUS = "导出中"
COMPLETED_STATUS = "已完成"
FAILED_STATUSES = {"失败", "导出失败"}


class ExportLogError(RuntimeError):
    """The SellerSprite export center did not reach the expected state."""


@dataclass(frozen=True)
class ExportRecord:
    name: str
    source: str
    status: str
    href: str


def normalize_export_name(name: str) -> str:
    value = name.strip()
    suffix = " 最新"
    if value.endswith(suffix):
        value = value[: -len(suffix)].rstrip()
    return value


def read_export_records(page, limit: int = 50) -> list[ExportRecord]:
    """Read visible export-center rows without changing page state."""
    rows = page.locator("tr[table-item-id]")
    records: list[ExportRecord] = []
    for index in range(min(rows.count(), limit)):
        row = rows.nth(index)
        cells = row.locator("td")
        if cells.count() < 2:
            continue
        name = normalize_export_name(cells.nth(1).inner_text())
        source = cells.nth(2).inner_text().strip()
        status = cells.nth(4).inner_text().strip()
        link = row.locator("a[href*='.xlsx']").first
        href = link.get_attribute("href") if link.count() else None
        records.append(
            ExportRecord(
                name=name,
                source=source,
                status=status,
                href=href or "",
            )
        )
    return records


def _row_for_name(page, name: str):
    normalized = normalize_export_name(name)
    matches = page.locator("tr[table-item-id]").filter(has_text=normalized)
    if matches.count() == 0:
        raise ExportLogError(f"我的导出中找不到任务：{normalized}")
    return matches.first


def refresh_until_completed(
    page,
    name: str,
    *,
    timeout: float = 600,
    interval: float = 10,
) -> ExportRecord:
    """Click the row refresh button until it is complete and return its URL."""
    normalized = normalize_export_name(name)
    deadline = time.monotonic() + timeout
    last_status: str | None = None

    while time.monotonic() < deadline:
        row = _row_for_name(page, normalized)
        cells = row.locator("td")
        status = cells.nth(4).inner_text().strip()
        if status != last_status:
            print(f"[导出] {normalized}：{status}", flush=True)
            last_status = status

        if status == COMPLETED_STATUS:
            href = ""
            for link in row.locator("a[href*='.xlsx']").all():
                href = link.get_attribute("href") or ""
                if href:
                    break
            if not href:
                raise ExportLogError(
                    f"任务已完成但页面没有下载地址：{normalized}"
                )
            return ExportRecord(
                name=normalized,
                source=cells.nth(2).inner_text().strip(),
                status=status,
                href=href,
            )

        if status in FAILED_STATUSES:
            raise ExportLogError(f"导出任务失败：{normalized}，状态 {status}")

        if status == PENDING_STATUS:
            refresh = row.locator("a.lhy-refresh")
            if refresh.count() > 0:
                refresh.first.click()
            page.wait_for_timeout(1000)
            if time.monotonic() + interval < deadline:
                page.wait_for_timeout(interval * 1000)
            continue

        raise ExportLogError(f"未知导出状态：{status!r}，任务 {normalized}")

    raise ExportLogError(
        f"等待导出完成超时：{normalized}，最后状态 {last_status or 'UNKNOWN'}"
    )


def download_export(
    page,
    name: str,
    destination: Path,
    *,
    timeout: float = 60_000,
) -> ExportRecord:
    """Download a completed export row to the requested path."""
    normalized = normalize_export_name(name)
    record = refresh_until_completed(page, normalized)
    row = _row_for_name(page, normalized)
    link = row.locator(f"a[href*='{normalized}.xlsx']").first
    if link.count() == 0:
        link = row.locator("a[href*='.xlsx']").first
    if link.count() == 0:
        raise ExportLogError(f"找不到下载按钮：{normalized}")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with page.expect_download(timeout=timeout) as info:
        link.click()
    download = info.value
    download.save_as(destination)
    if not destination.is_file() or destination.stat().st_size == 0:
        raise ExportLogError(f"下载文件不存在或为空：{destination}")
    print(f"[已下载] {destination} ({destination.stat().st_size} bytes)", flush=True)
    return record


def wait_for_new_record(
    page,
    *,
    previous_names: set[str],
    source: str,
    timeout: float = 120,
    interval: float = 2,
) -> ExportRecord:
    """Wait for an export row created after the export action was submitted."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(1200)
        for record in read_export_records(page):
            if record.source == source and record.name not in previous_names:
                return record
        page.wait_for_timeout(interval * 1000)
    raise ExportLogError(f"未找到新导出任务，来源：{source}")
