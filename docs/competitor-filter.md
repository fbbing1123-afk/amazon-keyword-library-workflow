# 竞品筛选

从卖家精灵 Excel 中筛选销量较高的竞品：

```powershell
uv run python -m keyword_workflow.competitor_filter `
  --input .\downloads\AI-Competitor-US-B0HC74BBHL-20261206.xlsx `
  --target-asin B0HC74BBHL `
  --target-price 42.99 `
  --price-percent 0.15 `
  --limit 20 `
  --output-json .\work\competitor-filter.json `
  --output-xlsx .\outputs\AI-Competitor-US-B0HC74BBHL-top20-highlighted.xlsx
```

规则：

- 排除月销量为空或无法识别的记录。
- 排除价格为空或无法识别的记录。
- 价格必须位于目标价的上下浮动范围内，边界值包含在内。
- 按月销量降序排列，销量相同时再按 ASIN 升序排列。
- 目标是最多保留 20 个；符合条件的记录不足 20 个时保留全部，不补造、不放宽规则。符合条件的记录为 0 个时输出空列表。
- `--output-xlsx` 会复制原始工作簿，只把入选 ASIN 的原始行标黄，不新增“筛选前20”工作表。
