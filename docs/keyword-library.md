# 关键词词库创建与导入

脚本：`keyword_workflow.keyword_library`

默认美国站，新建词库后直接导入纯文本词表，不添加标签：

```powershell
uv run python -m keyword_workflow.keyword_library `
  --words .\work\keyword-library-all-words.txt `
  --name "starlink v5 mount" `
  --site US
```

向已有词库追加关键词时指定 ID：

```powershell
uv run python -m keyword_workflow.keyword_library `
  --words .\work\keyword-library-all-words.txt `
  --name "starlink v5 mount" `
  --library-id 655858 `
  --site US
```

## 页面约定

- 站点默认美国站。
- 词库名称直接使用业务确认名称，不自动添加“拓展流量词”前缀。
- 点击“新增关键词”后打开右侧抽屉。
- 把所有关键词按行粘贴。
- 不选择标签，直接点击“已确认，提交吧！”。

## 本次词库

- 名称：`starlink v5 mount`
- ID：`655858`
- 站点：US
- 关键词：3,236
- 拓展流量词去重：1,745
- 反查关键词去重：2,779
- 两来源重合：1,288
- 仅反查来源：1,491
- 最终去重：3,236
