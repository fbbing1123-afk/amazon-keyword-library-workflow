# 项目交接

更新时间：2026-12-07

## 当前业务对象

- 目标产品 ASIN：`B0HC74BBHL`
- 目标价格：`$42.99`
- 价格区间：`$36.5415–$49.4385`，上下 15%
- 初始竞品数据：149 行
- 月销量空值：43
- 价格符合条件：43
- 最终标黄：20 个 ASIN
- 关键词词库：`starlink v5 mount`
- 卖家精灵词库 ID：`655858`

## 本次产物

### 竞品阶段

- `downloads/AI-Competitor-US-B0HC74BBHL-20261206.xlsx`：原始竞品导出
- `downloads/AI-Competitor-US-B0HC74BBHL-20261206-2.xlsx`：筛选时实际使用的副本
- `outputs/01a24a5c-c84c-7413-b5a9-e37a2c4fb146/AI-Competitor-US-B0HC74BBHL-top20-price-filtered.xlsx`：历史筛选表
- `outputs/01a24a5c-c84c-7413-b5a9-e37a2c4fb146/AI-Competitor-US-B0HC74BBHL-top20-highlighted.xlsx`：最终确认的原表标黄版本
- `work/competitor-filter-verified.json`：筛选结果
- `work/top20_filter_data.json`：前 20 个 ASIN 的整理数据

### 流量词与反查阶段

- `downloads/Traffic-Extend-US-B0HHRF9Y19-batch20-20261206.xlsx`：不含产品图片的流量词导出
- `downloads/Traffic-Extend-US-B0HHRF9Y19-batch20-products-20261206.xlsx`：最终含前三产品图的流量词导出
- `downloads/ReverseASIN-US-B0HHRF9Y19-All-192870.xlsx`
- `downloads/ReverseASIN-US-B0HFJHN8HF-All-192888.xlsx`
- `downloads/ReverseASIN-US-B0HGBBK3RT-All-192889.xlsx`
- `downloads/ReverseASIN-US-B0H3993NTC-All-192891.xlsx`
- `downloads/ReverseASIN-US-B0HK8KCP9M-All-192899.xlsx`
- `outputs/01a24a5c-c84c-7413-b5a9-e37a2c4fb146/ReverseASIN-US-5ASIN-All-Keywords-merged.xlsx`

### 词库与 KRT 阶段

- `work/keyword-library-all-words.txt`：3,236 个去重关键词
- `work/keyword-union-summary.json`：两来源数量、重合数和仅反查关键词
- `outputs/01a24a5c-c84c-7413-b5a9-e37a2c4fb146/AIKeywordsLabel-US-starlink-v5-mount-196179.xlsx`：含全部标签的最终 KRT Excel

KRT 任务 ID：`tag_task_20261207005035_007`

## 脚本验证状态

已真实跑通：

- AI 找竞品生成和导出
- 竞品筛选与 Excel 标黄
- 拓展流量词页面查询和导出规则
- 历史全量反查页面查询和导出规则
- 反查表合并
- 关键词库创建和导入页面操作
- KRT 生成、审核和“包含全部标签”导出页面操作

已自动化和单元测试化：

- 全链路各模块的输入校验和核心规则
- 导出中心刷新与下载
- 关键词双来源去重统计

仍需明天优先真实回归：

1. 用不消耗或可回滚的小词库跑一次 `keyword_library.py`。
2. 用已有 KRT 任务验证 `krt_insight.py --task-id ... --no-export`。
3. 用一个明确 ASIN 集合回归 `traffic_extend.py` 的前三产品图勾选。
4. 用一个 ASIN 回归 `reverse_keyword.py` 在“历史全量关键词导出”模式下的查询。

这些是网页选择器级回归，不代表业务规则尚未实现。

## 已知问题

- 宽泛覆盖的 KRT 报告含跨品类噪声，本次按用户要求保留。
- 卖家精灵“我的导出”刷新后，下载链接的 CSS class 可能变化；脚本按 Excel `href` 查找，不依赖固定 class。
- 页面存在大量同名“确定”和历史弹窗，脚本优先限定在当前可见弹窗、抽屉或表格内。
- 公开仓库会包含本次 ASIN、关键词和 Excel 业务数据；用户已明确同意公开。

## 建议下一步

1. 明天先阅读 `README.md`、`docs/workflow.md` 和本文件。
2. 不要重新生成 KRT；先用任务 ID `tag_task_20261207005035_007` 回归导出。
3. 若继续业务分析，优先处理 KRT 报告中的跨品类噪声，再决定是否用 `balanced` 重跑。
4. 若继续开发，先为每个网页模块增加基于真实页面的选择器回归或录制稳定 DOM fixture。
