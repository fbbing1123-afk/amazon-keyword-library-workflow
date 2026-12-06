# KRT 关键词需求洞察

脚本：`keyword_workflow.krt_insight`

## 完整运行

```powershell
uv run python -m keyword_workflow.krt_insight `
  --library "starlink v5 mount" `
  --site US `
  --root-standard broad
```

`--root-standard` 取值：

- `broad`：宽泛覆盖
- `balanced`：通用均衡，脚本默认值
- `focused`：重点突出

脚本会依次完成：

1. 选择站点和关键词词库。
2. 点击“下一步”并选择词根筛选标准。
3. 点击一次“生成候选词根”。
4. 等待第一轮、第二轮和第三轮完成。
5. 在人工审核表格全选所有标签并点击“审核通过”。
6. 等待需求洞察报告生成。
7. 悬停下载图标，勾选“包含全部标签”。
8. 提交导出，在“我的导出”刷新、等待并下载。

## 只核对表单

不生成候选词根、不消耗额度：

```powershell
uv run python -m keyword_workflow.krt_insight `
  --library "starlink v5 mount" --root-standard broad --prepare-only
```

## 导出已有任务

```powershell
uv run python -m keyword_workflow.krt_insight `
  --library "starlink v5 mount" `
  --task-id tag_task_20261207005035_007
```

使用已有任务前，脚本会先读取导出中心现有任务名，确保只下载本次新生成的导出，避免误选旧文件。

## 本次运行

- 词库：`starlink v5 mount`
- 词库 ID：`655858`
- 关键词：3,236
- 非英文未支持词：24
- 词根标准：宽泛覆盖
- 候选词根：4,750
- 进入 AI 打标：400
- 关键词覆盖：2,627 / 3,175，82.74%
- 搜索量覆盖：87.81%
- KRT 任务 ID：`tag_task_20261207005035_007`
- 最终导出任务：`AIKeywordsLabel-US-starlink-v5-mount-196179`

宽泛覆盖会纳入 television stand、monitor arm、medical monitor 等泛词，本次结果按用户要求保留，后续如需更纯净词根应使用 `balanced` 或 `focused`。
