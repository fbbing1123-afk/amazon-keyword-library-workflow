"""Run Browser Use against the project's dedicated Chrome over CDP."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from keyword_workflow.browser import PROJECT_ROOT, BrowserConfig


DAEMON_NAME = "amazon-keyword-library"


def find_browser_use() -> Path:
    executable_name = "browser-use.exe" if os.name == "nt" else "browser-use"
    candidates = [
        Path(sys.executable).with_name(executable_name),
        PROJECT_ROOT / ".venv" / "Scripts" / executable_name,
        PROJECT_ROOT / ".venv" / "bin" / executable_name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate

    found = shutil.which("browser-use")
    if found:
        return Path(found)
    raise FileNotFoundError(
        "找不到 browser-use。请先在项目目录运行 `uv sync`。"
    )


def build_environment(config: BrowserConfig) -> dict[str, str]:
    """Force local Browser Use traffic onto the verified project endpoint."""
    environment = os.environ.copy()
    environment.update(
        {
            "BU_NAME": DAEMON_NAME,
            "BU_CDP_URL": config.cdp_url,
            "BROWSER_USE_NO_UPDATE_CHECK": "1",
            "ANONYMIZED_TELEMETRY": "false",
        }
    )
    # The local CLI does not need a cloud key. Removing it prevents an accidental
    # switch from the user's local profile to a separate Browser Use Cloud browser.
    environment.pop("BROWSER_USE_API_KEY", None)
    return environment


def run_code(code: str, config: BrowserConfig) -> int:
    if not code.strip():
        raise ValueError("Browser Use 代码不能为空")

    config.check()
    result = subprocess.run(
        [str(find_browser_use())],
        input=code,
        text=True,
        encoding="utf-8",
        cwd=PROJECT_ROOT,
        env=build_environment(config),
        check=False,
    )
    return result.returncode


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="用 Browser Use 操作本项目专用浏览器"
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / ".workflow-state" / "browser.json",
        help="项目浏览器配置",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="只检查 Browser Use 连接与当前页面",
    )
    args = parser.parse_args(argv)

    try:
        config = BrowserConfig.load(args.config)
        code = "print(page_info())\n" if args.check else sys.stdin.read()
        return run_code(code, config)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Browser Use 连接失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
