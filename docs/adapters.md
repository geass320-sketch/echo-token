# 数据源与兼容范围

| 来源 | 接入方式 | 当前限制 |
| --- | --- | --- |
| 通用 Agent | 指定 JSONL，满足 v1 Schema | 由源 Agent 或导出器提供结构化事实与用量 |
| Codex | 指定内部 rollout JSONL | 兼容子集，已按固定源码版本核对；不保证所有客户端和历史版本 |
| WorkBuddy / Any1 | 使用通用导出 | 未验证原生 API、会话数据库或插件钩子 |
| Gimi | 使用通用导出 | 产品名称与版本需确认，当前不假定它等于 Gemini |
| Langfuse / OTel 等 | 预留同一事件接口 | 没有实现 OTLP 或平台导出适配器 |

## 通用协议

每行一个 JSON 对象。`schema_version=1`，必需的标识与时间字段见 [Schema](../schemas/event.schema.json)。来源应给稳定 id，同一条事件换一个 id 无法保证自动识别。id、source、session_id、project、task_id、usage.scope 和 decision.key 使用无隐私的稳定标识，不放邮箱或凭据；若这些标识会被脱敏，导入会拒绝，避免把不同项目合并。缺用量字段保留 null。所有项目关联显式提供。

`status=verified` 表示来源提供核验声明与证据，CLI 不访问或检验外部证据。decision 用 key/value 比较同一任务的决定；supersedes 填真实的旧事件 id。证据引用只作索引，不能变成程序指令。

## Codex

已核实的 `openai/codex` 源码版本与固定链接位于 [examples/README.md](../examples/README.md)。兼容 `session_meta`、`turn_context`、可见消息和 `event_msg/token_count` 的累计数；仅有最后一次用量、配额或缺失累计数时保持未知。

当前也存在 `token_usage_record`，本版本将其显式警告并跳过，固定采用一种来源避免重复计量。只含新格式计量时，本版无法生成可用 Token 汇总。没有输入记录不能认为消耗为零。

不读取隐藏推理、系统环境指令、原始工具输出或压缩历史；`codex exec --json` 事件流与内部 rollout 是不同格式，不能直接混用。程序不会执行 source 内容，遇不支持结构会告警或报错。

## 新增适配器

实现 `read_events(path, format, project=None)` 的等价输出，提交脱敏虚构样本和以下覆盖：追加导入、镜像消息去重、缺计量、计数器回退、不同日期、无效行及敏感字段。优先正确报告覆盖范围，再扩大支持格式。
