# 亚马逊词库搭建工作流

独立的亚马逊关键词库自动化项目。

当前阶段：项目初始化，后续按用户提供的实际网页、标签、点击顺序和处理规则逐步实现。

第一版独立开发，后续再决定是否接入原有选品调研项目。当前不接入 Jev；需要优化时按用户指示考虑。

代码和说明使用本地 Git 保存版本。GitHub 远程仓库待用户决定后再配置。

## 浏览器与探索方式

- 按用户要求，先使用 Browser Use 探索并核对实际操作，再将已确认的流程整理为 Python + Playwright 脚本；具体业务步骤等待用户逐段提供。
- 沿用原选品调研项目的浏览器启动和连接方法，为本项目新建独立的持久化浏览器配置。用户手动完成卖家精灵登录及需要的插件安装，后续启动复用本项目配置以保留登录状态。
- 启动时核对浏览器配置归属和实际连接地址，优先连接已运行的同配置实例；新启动时选择可用端口并在本机记录实际地址，避免误连其他浏览器。登录过期时由用户重新登录。
- 不再以查找原项目的本机配置目录为前置条件。浏览器状态、凭据和业务下载不提交到 Git。

当前核对状态（2026-12-06）：已建立本项目专用的浏览器启动、端口归属校验和 CDP 连接检查。浏览器配置与登录数据保存在 `.workflow-state/`，不会提交到 Git。Browser Use 尚未接入或执行实际探索。

## 启动项目浏览器

在项目根目录运行：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\open_browser.ps1
```

首次启动后，请在这个独立浏览器中完成：

1. 按卖家精灵官网提示安装并启用卖家精灵插件。
2. 登录卖家精灵网页，再打开 Amazon 页面右侧插件面板，确认插件也已登录。
3. 保持这个浏览器窗口开启，后续脚本通过本机 CDP 地址连接，不会操作日常 Chrome 配置。

检查连接：

```powershell
py -3.12 -m keyword_workflow.browser
```

## Browser Use 与 Playwright

安装项目依赖：

```powershell
uv sync
```

Browser Use 必须锁定项目专用 CDP，不能自动选择日常 Chrome。连接与探索方式见 [Browser Use 连接约定](docs/browser-use.md)。

只读检查卖家精灵页面：

```powershell
uv run python -m keyword_workflow.playwright_browser --url-contains sellersprite.com
```

## AI 找竞品

默认使用美国站、50 个相关竞品、开启变体去重，并导出 Excel：

```powershell
uv run python -m keyword_workflow.ai_competitor --asin B0HC74BBHL
```

只有用户明确指定时才传入 `--site` 或 `--competitor-count`。详见 [AI 找竞品流程](docs/ai-competitor.md)。

筛选竞品时按销量降序，目标最多保留 20 个；符合销量和价格条件的记录不足 20 个时保留全部。详见 [竞品筛选](docs/competitor-filter.md)。

## 卖家精灵导出

- AI 找竞品、拓展流量词等任务提交后，在“个人中心－我的导出”中点击对应记录的刷新按钮，确认状态变为“已完成”后再下载。
- 如果需要前三产品图，悬停“导出”并勾选浮层中的“导出前3产品图”，然后点击“导出”。
- 普通导出弹窗中的“展示前10产品图”不是“导出前3产品图”选项。

## 合并关键词反查表

多个 SellerSprite 关键词反查文件的主关键词表可以纵向合并，最左侧自动写入“来源ASIN”。Unique Words 和 Notes 不混入总表；跨 ASIN 的重复关键词保留。

```powershell
uv run python -m keyword_workflow.merge_reverse_keywords `
  --input .\downloads\ReverseASIN-US-B0HHRF9Y19-All-192870.xlsx `
          .\downloads\ReverseASIN-US-B0HFJHN8HF-All-192888.xlsx `
  --output .\outputs\关键词反查合并总表.xlsx
```
