# Browser Use 连接约定

Browser Use 只能通过本项目配置中记录的 CDP 地址连接，不能自动选择其它 Chrome：

```powershell
uv run python -m keyword_workflow.browser_use_cli --check
```

执行一段探索代码：

```powershell
@'
print(page_info())
'@ | uv run python -m keyword_workflow.browser_use_cli
```

封装会强制设置：

- `BU_NAME=amazon-keyword-library`
- `BU_CDP_URL` 为 `.workflow-state/browser.json` 中校验过的地址
- `ANONYMIZED_TELEMETRY=false`
- 清除 `BROWSER_USE_API_KEY`，防止误切到 Browser Use Cloud

Browser Use 探索确认页面、控件和稳定等待条件后，再用 Playwright 连接同一浏览器连接沉淀固定脚本。Playwright 不关闭用户浏览器，只断开自身连接。

只读检查当前卖家精灵页面：

```powershell
uv run python -m keyword_workflow.playwright_browser --url-contains sellersprite.com
```
