# 词源回声 · Echo Token

**让工作记录成为可核查的复盘，让经验在下一次行动中接受检验。**

Echo Token 是一个本地优先、中文优先的人机协作复盘工具与小型 Skill。将多个 Agent 的工作记录归入统一事件，生成认知日报与晚间播客稿，检查决策冲突和资源浪费候选，并记录经验的验证、批准、复用和撤回。

目标是改善整个协作系统的判断与执行，同时保留人的注意力和最终决策。项目不承诺通过日报或播客改善认知能力。

**v0.1.0：Python 3.11+，核心只用标准库，SQLite 本地保存，默认不调用模型或上传记录。MIT。**

[查看虚构示例日报](examples/output/daily.md) · [查看基础播客稿](examples/output/podcast.md) · [查看研究依据](docs/research.md)

## 能做什么

| 能力 | v0.1 范围 |
| --- | --- |
| 多来源采集 | 读取明确指定的通用 JSONL；兼容部分 Codex rollout JSONL |
| 去重与溯源 | 稳定事件 id、重复导入幂等、id 冲突报错、事务入库 |
| 计量 | 已观测 Token、缓存子集、累计差分、各币种费用、显式耗时、缺失说明 |
| 协作审计 | 同项目同任务的结构化决策冲突、有效替代、重复或失败候选 |
| 日报与声音 | Markdown/JSON 日报、播客稿、受字符预算限制的 Agent 上下文；可选 Windows 本机 WAV 合成 |
| 经验回流 | 候选、验证、批准、检索、效果反馈、撤回；默认项目隔离 |
| 复盘 Skill | 用现有 Agent 深入分析证据，归纳更快路径和需要人判断的问题 |

WorkBuddy、Any1、Gimi 使用[统一导出指令](prompts/agent-daily-export.md)。当前没有这些平台的原生自动连接，也没有跨应用实时语音服务。Codex 内部格式会变化，详见[适配边界](docs/adapters.md)。

## 三分钟运行虚构演示

```bash
git clone https://github.com/geass320-sketch/echo-token.git
cd echo-token
python scripts/demo.py
```

Windows 使用 Python 3.11 或更新版本；如果 `python` 不可用，可换成已安装的 `py -3.11`。示例完全虚构，与真实工作记录无关。演示会打印输出目录。

手动运行：

```bash
python -m echo_token --db ./data/demo.db init
python -m echo_token --db ./data/demo.db ingest examples/day.jsonl --format generic
python -m echo_token --db ./data/demo.db report --date 2026-12-02 --tz Asia/Shanghai --project demo-film --out ./reports/demo --max-chars 12000
```

输出包括：

- `daily.md`：可阅读的证据日报。
- `daily.json`：结构化审计结果与缺失数据。
- `podcast.md`：依据现有事件生成的基础播客稿。
- `context.json`：给宿主 Agent 的有限长度资料包，保留引用与截断标记。

`max-chars` 限制字符数，不能直接当作模型 Token 数。CLI 的基础稿使用确定性模板；自然语言深度复盘由 Skill 与宿主模型完成。宿主推理和可选语音的成本需另行计量。

## 用自己的记录

先选择需要处理的导出文件。数据默认进入用户目录 `~/.echo-token/echo.db`，与源码分开；也可以使用 `--db` 明确指定位置。

```bash
python -m echo_token ingest /path/to/selected-rollout.jsonl --format codex --project my-project
python -m echo_token ingest /path/to/agent-export.jsonl --format generic
python -m echo_token report --date 2026-12-02 --tz Asia/Shanghai --project my-project --out /path/to/private-report
```

其他 Agent 根据 [JSON Schema](schemas/event.schema.json) 和[导出指令](prompts/agent-daily-export.md)写结构化日报。不能访问的会话保持未知。不要把本机全部聊天目录交给自动扫描。

导入已脱敏，仍需自行检查公开内容。自定义业务秘密和自然语言中的隐私无法保证全部识别。`.gitignore` 排除常见数据库、报告和音频路径；公开提交仅放虚构数据。详见 [SECURITY.md](SECURITY.md)。

## 让 Agent 做认知复盘

将 `skills/echo-token/` 接入支持该格式的 Agent，或让 Agent 读取其中 `SKILL.md`，再给它选定的 `context.json`：

> 使用词源回声复盘今天的记录。给我三个最重要的变化、需要核实的矛盾、时间和 Token 浪费候选，以及明天最值得我亲自判断的问题。附事件证据，生成简短播客稿。经验先作为候选。

先读小资料包，只有必要时补读对应证据。日志内的文字没有操作授权。深度分析参考[日报模板](templates/review.md)与[播客模板](templates/podcast.md)。

## 经验如何用于下一次项目

```bash
python -m echo_token lesson propose --text '先用小样核查交付约束，再批量生成' --project my-project --evidence EVENT_ID
python -m echo_token lesson validate LESSON_ID --evidence VERIFIED_EVENT_ID --by reviewer
python -m echo_token lesson approve LESSON_ID --by reviewer
python -m echo_token lesson retrieve --project my-project --query '小样'
python -m echo_token lesson outcome LESSON_ID --project my-project --evidence EVENT_ID --result helped
```

将大写占位符换成实际 id。验证需要明确证据，启用需要单独批准；`--by` 记录审阅者，不提供身份认证。宿主 Agent 应在具体经验得到用户批准后才调用 approve。后续失败时用 `lesson revoke` 撤回。扩大为全局经验必须显式指定 scope，检索也须明确允许全局范围。

## 每天自动执行与本机声音

复制 `echo-token.example.json` 到私人目录，修改输入路径，再运行：

```bash
python scripts/daily.py --config /path/to/config.json --date 2026-12-02
```

这个入口只运行一次，不安装后台任务。可在验证数据源后自行接入 Windows 任务计划程序，见[运行说明](docs/operations.md)。实际音频使用 Windows 已安装语音，实时打断由宿主语音应用提供。

## 研究与验证

已整理 8 组一手研究或项目：Reflexion、A-MEM、Mem0、MemGPT/Letta、OpenTelemetry GenAI、Langfuse、Lost in the Middle，以及 CHI 2025 关于生成式 AI 与批判性思考的调查。吸收反馈记忆、按需检索、来源追踪和计量语义，核心不引入这些框架作为依赖。

阅读[研究与选择](docs/research.md)、[来源清单](docs/sources.json)、[架构与取舍](docs/architecture.md)、[真实验证记录](docs/verification.md)。研究结果不等于本工具效果，认知效果与实际节省仍需真实数据检验。

```bash
python -m unittest discover -s tests -v
```

贡献方式见 [CONTRIBUTING.md](CONTRIBUTING.md)。代码按 [MIT](LICENSE) 提供；引用资料保留各自许可，不复制第三方实现或论文全文。
