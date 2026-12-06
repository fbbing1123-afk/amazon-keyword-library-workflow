# AI 找竞品：生成并导出 Excel

该流程只接受一个主 ASIN，相关竞品由卖家精灵自动查找。默认参数：

- 站点：`US`
- 相关竞品数量：`50`
- 变体去重：开启
- 导出：Excel

默认操作：

```powershell
uv run python -m keyword_workflow.ai_competitor --asin B0HC74BBHL
```

只有用户明确指定时才覆盖站点或数量：

```powershell
uv run python -m keyword_workflow.ai_competitor `
  --asin B0HC74BBHL --site JP --competitor-count 100
```

可用站点：`US JP UK DE FR IT ES CA IN MX`。

可用竞品数量：`20 30 50 75 100 150`。

只填写并核对表单、不提交也不消耗额度：

```powershell
uv run python -m keyword_workflow.ai_competitor `
  --asin B0HC74BBHL --prepare-only
```

从已完成的报告任务重复导出，不重新生成：

```powershell
uv run python -m keyword_workflow.ai_competitor `
  --asin B0HC74BBHL --task-id 5e40340662ee8fd7a17dd109f5e938f9
```

`--task-id` 只用于核对和导出已有报告，不会消耗生成额度。

脚本连接项目专用浏览器的既有 CDP 会话，不关闭浏览器。Excel 默认保存到项目的 `downloads/`，该目录不提交 Git。
