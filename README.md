# 亚马逊词库搭建工作流

基于卖家精灵网页、Browser Use 和 Python + Playwright 的亚马逊关键词库工作流。

本仓库保存可复用脚本、开发文档，以及已经跑通阶段的业务产物。浏览器登录态、Cookies、密钥和缓存不进入 Git。

## 当前进度

完整链路已经形成第一版脚本：

1. AI 找竞品并产出相关竞品 Excel。
2. 按月销量和目标价格区间筛选竞品，并在原表标黄。
3. 用选中 ASIN 批量查询拓展流量词，支持全部变体和前三产品图导出。
4. 对前 5 个 ASIN 逐个导出历史全量反查关键词。
5. 合并反查 Excel，并在最左侧标记来源 ASIN。
6. 合并拓展流量词与反查关键词，按不区分大小写去重。
7. 新建卖家精灵词库并批量导入关键词。
8. 运行 KRT 关键词需求洞察，审核全部标签，并导出“包含全部标签”的报告。

本次真实业务的阶段文件已放入 `downloads/`、`outputs/` 和 `work/`。详细状态、任务 ID、已知问题和下一步见 [项目交接](docs/handoff.md) 与 [完整工作流](docs/workflow.md)。

## 环境准备

```powershell
uv sync
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\open_browser.ps1
```

首次启动项目专用浏览器后，手动完成卖家精灵登录和必要插件安装。后续脚本通过本机 CDP 复用该登录态。

检查连接：

```powershell
uv run python -m keyword_workflow.browser
```

## 快速运行

AI 找竞品。默认美国站、50 个相关竞品、变体去重：

```powershell
uv run python -m keyword_workflow.ai_competitor --asin B0HC74BBHL
```

筛选并标黄：

```powershell
uv run python -m keyword_workflow.competitor_filter `
  --input .\downloads\AI-Competitor-US-B0HC74BBHL-20261206.xlsx `
  --sheet "Competitor Analysis" `
  --target-asin B0HC74BBHL `
  --target-price 42.99 `
  --price-percent 0.15 `
  --limit 20 `
  --output-json .\work\competitor-filter.json `
  --output-xlsx .\outputs\AI-Competitor-US-B0HC74BBHL-top20-highlighted.xlsx
```

拓展流量词：

```powershell
uv run python -m keyword_workflow.traffic_extend `
  --asins "B0HHRF9Y19 B0HFJHN8HF B0HGBBK3RT B0H3993NTC B0HK8KCP9M" `
  --site US
```

前 5 个 ASIN 的历史全量反查：

```powershell
uv run python -m keyword_workflow.reverse_keyword `
  --asins "B0HHRF9Y19 B0HFJHN8HF B0HGBBK3RT B0H3993NTC B0HK8KCP9M" `
  --site US
```

合并反查表：

```powershell
uv run python -m keyword_workflow.merge_reverse_keywords `
  --input .\downloads\ReverseASIN-US-B0HHRF9Y19-All-192870.xlsx `
          .\downloads\ReverseASIN-US-B0HFJHN8HF-All-192888.xlsx `
          .\downloads\ReverseASIN-US-B0HGBBK3RT-All-192889.xlsx `
          .\downloads\ReverseASIN-US-B0H3993NTC-All-192891.xlsx `
          .\downloads\ReverseASIN-US-B0HK8KCP9M-All-192899.xlsx `
  --output .\outputs\ReverseASIN-US-5ASIN-All-Keywords-merged.xlsx
```

合并两类关键词来源：

```powershell
uv run python -m keyword_workflow.keyword_union `
  --extension .\downloads\Traffic-Extend-US-B0HHRF9Y19-batch20-products-20261206.xlsx `
  --reverse .\outputs\ReverseASIN-US-5ASIN-All-Keywords-merged.xlsx `
  --words-output .\work\keyword-library-all-words.txt `
  --summary-output .\work\keyword-union-summary.json
```

导入卖家精灵词库：

```powershell
uv run python -m keyword_workflow.keyword_library `
  --words .\work\keyword-library-all-words.txt `
  --name "starlink v5 mount" `
  --site US
```

运行 KRT 并导出包含全部标签的 Excel：

```powershell
uv run python -m keyword_workflow.krt_insight `
  --library "starlink v5 mount" `
  --site US `
  --root-standard broad
```

## 文档

- [完整工作流与阶段映射](docs/workflow.md)
- [项目交接与本次业务快照](docs/handoff.md)
- [浏览器与 Browser Use](docs/browser-use.md)
- [AI 找竞品](docs/ai-competitor.md)
- [竞品筛选与标黄](docs/competitor-filter.md)
- [KRT 关键词需求洞察](docs/krt-insight.md)
- [关键词词库创建与导入](docs/keyword-library.md)

## 测试

```powershell
uv run python -X utf8 -m unittest discover -s tests -v
```
