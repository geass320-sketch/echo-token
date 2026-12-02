# 示例数据

本目录所有事件、对话、用量和证据标识均为虚构测试数据。它们不代表任何用户、客户或真实项目的工作报告。

## day.jsonl

统一 v1 格式，日期为 `2026-12-02`，时区为 `Asia/Shanghai`，项目为 `demo-film`。

- 15 条事件，来自两个虚构 Agent。
- `aspect_ratio` 两个值并存，保留待核实冲突。
- `voice_style` 通过 `supersedes` 显式更新，允许形成正常决策沿革。
- 两次失败和一次成功预览用于练习复盘，失败并不自动等于浪费。
- 已知输入 2,400 Token、输出 600 Token；缓存输入只是输入中的子集，不再加一次。第二个 Agent 缺少缓存数据，已知缓存小计为 500，整体覆盖不完整。
- 未提供真实价格、费用或人类工时，不能推断这些数值。
- `synthetic:` 开头的证据引用只是测试标识，没有实际文件可验。

## codex-rollout.jsonl

按已核实的 Codex 源码结构人工编写的兼容性样本。导入后包含 7 个事件，其中 3 个消息、4 个累计用量观测。镜像的 `event_msg` 与 `response_item` 消息只保留先出现的那一份。零基线后的已知增量为 1,000 输入、220 输出、240 缓存输入 Token。中间重复累计观测不会增加消耗。

核实日期：2026-12-02。源码版本：`openai/codex@1df7f6d42bbd503a21da85e3af91d60e497921d3`。

- [Rollout 序列化定义](https://github.com/openai/codex/blob/1df7f6d42bbd503a21da85e3af91d60e497921d3/codex-rs/history/src/rollout_payload.rs)
- [RolloutLine 定义](https://github.com/openai/codex/blob/1df7f6d42bbd503a21da85e3af91d60e497921d3/codex-rs/history/src/lib.rs)
- [TokenUsage、TokenUsageInfo、TokenCountEvent 定义](https://github.com/openai/codex/blob/1df7f6d42bbd503a21da85e3af91d60e497921d3/codex-rs/protocol/src/protocol.rs)

这些是内部持久化结构，兼容性可能随 Codex 版本变化。适配器只读取显式指定的未压缩 UTF-8 JSONL：`session_meta`、`turn_context`、可见用户/助手消息和 `token_count` 累计值。它不声称覆盖所有 Codex 客户端、数据库存储或 `codex exec --json` 流。

`token_usage_record` 暂不计入，并产生警告，防止与 `token_count` 双算。只有 `last_token_usage`、只有配额信息或缺少累计值时也不会假设零用量。执行命令、工具输出和推理记录不作为内容导入。用户消息中明确已知的宿主上下文包裹（如 `environment_context`、`user_instructions`、技能与工具说明）及标准 `## My request for Codex:` 前缀会先剥离；只有上下文、包裹不完整或嵌套无法可靠判断时跳过并警告。未知包裹不推断语义，其剩余文字始终作为不可信数据。未知事件产生可见警告；损坏或尚未写完整的 JSON 行导致整个导入回滚。

消息身份包含会话、所在任务及原始记录摘要，避免不同任务的同一秒短回复互相碰撞。消息镜像去重只匹配同一任务、角色、剥离后的全文且时间相差不超过两秒的两种载荷。其他内容相似只能作为后续审查线索。源文件本身保持不变。
