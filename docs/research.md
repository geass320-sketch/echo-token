# 词源回声：研究依据与取舍

核实日期：2026-12-02。范围为八组一手论文、项目文档和许可证。本文区分已有研究结果、本项目的设计推断与待验证假设；没有复现实验，也没有引入下列项目的代码或运行时依赖。机器可读来源见 [sources.json](sources.json)。

## 研究结论

已有工作分别提供了反馈记忆、知识关联、分层检索和调用观测机制。词源回声可以把这些机制组成一个小闭环：保存证据，提出改进候选，验证与批准，下次按需检索，再记录使用效果。

首版选用 Python 标准库、本地 SQLite 和轻量 Skill。确定性程序负责导入、去重、计量和证据索引；宿主 Agent 根据有界上下文进行语义复盘。这个取舍能控制依赖和额外模型调用，实际节省量需要在真实工作数据上测量。

## 八组已核实来源

| 来源 | 时间 | 可借鉴机制 | 本项目取舍与局限 |
| --- | --- | --- | --- |
| [Reflexion](https://arxiv.org/abs/2303.11366)，[NeurIPS 2023](https://proceedings.neurips.cc/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html) | 首发 2023-03-20 | 把任务反馈写成可供下次尝试使用的文字记忆 | 借鉴“结果、原因、下次动作”的经验卡；增加证据与人工批准。论文的任务实验不能证明通用工作日报必然有效。 |
| [A-MEM](https://arxiv.org/abs/2502.12110) | 首发 2025-02-17；论文页注明 NeurIPS 2025 | 结构化笔记、标签、记忆间关联及后续更新 | 保留标签、适用范围、来源和替代关系；首版采用显式关联。自动生成关联和自动改写旧记忆仍需模型调用与错误控制。 |
| [Mem0](https://arxiv.org/abs/2504.19413) | 2025-04-28 | 从会话提取重点，合并更新，再检索相关记忆 | 借鉴少量相关经验优先进入上下文的方式。其 LOCOMO 实验属于特定对话记忆评测，论文中的节省比例不作为本项目承诺。 |
| [MemGPT](https://arxiv.org/abs/2310.08560)，[Letta 官方说明](https://www.letta.com/blog/memgpt-and-letta/) | 首发 2023-10-12；修订 2024-02-12 | 用分层记忆管理有限上下文；研究模式与运行框架分开 | 原始记录引用、每日摘要、已批准经验分层保存。首版不运行完整的常驻 Agent 服务，避免引入一整套服务部署。 |
| [OpenTelemetry GenAI](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/README.md)，[属性定义](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/model/gen-ai/registry.yaml) | 持续更新文档，核实时为 Development | 统一会话、调用、模型与用量字段，明确计量语义 | 参考字段含义，保留内部协议版本；首版不声称实现 OTLP。旧官网 gen-ai 页面已标注迁移，继续接入时应核对新仓库版本。 |
| [Langfuse 观测文档](https://langfuse.com/docs/observability/overview)，[仓库](https://github.com/langfuse/langfuse) | 持续更新项目 | 将调用、工具、耗时、用量与评价关联到 trace | 借鉴证据可定位和评价能回到执行记录的做法。首版不部署观测平台；现有用户后续可做导出适配器。 |
| [Lost in the Middle](https://aclanthology.org/2024.tacl-1.9/) | TACL 2024 | 长上下文中的证据位置会影响特定模型和任务的表现 | 限制单次复盘上下文，把关键证据与结论相邻展示，提供原文索引。结论来自论文所测模型，需对当前宿主模型另做验证。 |
| [生成式 AI 与批判性思考调查](https://www.microsoft.com/en-us/research/publication/the-impact-of-generative-ai-on-critical-thinking-self-reported-reductions-in-cognitive-effort-and-confidence-effects-from-a-survey-of-knowledge-workers/) | CHI 2025，2025-04 | 自报调查显示，对 AI 的信任与批判性思考投入存在关联；工作转向核验、整合和任务把关 | 每日保留关键选择、证据、替代方案与人的判断。调查不能证明长期能力退化，也不能证明晚间播客能改善认知。 |

## 许可证核对

以下结果只描述核实当日查看的许可证。论文版权、实现代码和数据集应分别处理；论文许可不能替代代码许可，仓库主许可证也不能自动覆盖外部数据或托管服务条款。首版仅引用机制和链接，不镜像论文、训练数据或第三方源码。

| 来源 | 论文或文档许可 | 代码许可及核对位置 |
| --- | --- | --- |
| Reflexion | arXiv 论文页许可链接为 CC BY 4.0 | MIT，[LICENSE](https://github.com/noahshinn/reflexion/blob/main/LICENSE) |
| A-MEM | arXiv Non-exclusive license to distribute。该条目仅确认 arXiv 的分发许可 | 系统实现 MIT，[LICENSE](https://github.com/agiresearch/A-mem/blob/main/LICENSE)。评测实现是另一个仓库，未将其数据许可纳入本次核查 |
| Mem0 | arXiv Non-exclusive license to distribute | Apache-2.0，[LICENSE](https://github.com/mem0ai/mem0/blob/main/LICENSE) |
| MemGPT / Letta | MemGPT 的 arXiv 论文页许可链接为 CC BY 4.0 | Letta 仓库 Apache-2.0，[LICENSE](https://github.com/letta-ai/letta/blob/main/LICENSE) |
| OpenTelemetry GenAI | 当前规范仓库根许可 Apache-2.0 | [LICENSE](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/LICENSE)；没有复制规范全文或生成代码 |
| Langfuse | 官方在线文档本次仅链接 | 核心为 MIT；ee/、web/src/ee/、worker/src/ee/ 等目录由独立企业许可约束。见[根许可](https://github.com/langfuse/langfuse/blob/main/LICENSE)和[企业许可](https://github.com/langfuse/langfuse/blob/main/ee/LICENSE) |
| Lost in the Middle | 本次未确认论文全文的独立再分发许可，仅链接出版页 | 作者代码 MIT，[LICENSE](https://github.com/nelson-liu/lost-in-the-middle/blob/main/LICENSE) |
| CHI 2025 思考调查 | [作者 PDF](https://www.microsoft.com/en-us/research/wp-content/uploads/2025/01/lee_2025_ai_critical_thinking_survey.pdf)首页注明 CC BY 4.0 | 本次未确认配套代码仓库，不引入代码或调查数据 |

## 研究转成实现规则

下表为本项目设计决定，属于对研究的工程化应用。

| 问题 | 首版规则 | 可检查的结果 |
| --- | --- | --- |
| 摘要编造完成情况 | 分开保存计划、尝试、产物和验证结果；结论带事件编号 | “已完成”能回查到产物或验证记录，缺证据时标注待核实 |
| 跨 Agent 判断不同 | 对同一项目、对象、属性和适用范围的不同值提出冲突候选 | 两方证据并列；人工判断是否属于时间更新、不同条件或真实冲突 |
| 重复导入放大用量 | 以稳定来源标识进行幂等导入，保持来源追溯 | 相同文件再次导入不增加事件数或计量 |
| 重复文字被误判为浪费 | 内容相似只触发复查；独立复核、重试和不同目标保留上下文 | 每个“浪费”判断给出可避免的具体动作及证据 |
| Token 重复计数 | 输入总数已含缓存；输出总数已含 reasoning，细项不再次相加。[属性依据](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/model/gen-ai/registry.yaml) | 报告说明计量覆盖范围；缺失用量用 null，累计计数与单次计数分开处理 |
| 时间和钱被猜测 | 会话跨度、工具耗时与人的主动工作时间分开；无价格和币种证据就不生成金额 | 已知小计、未知条数和计量来源分别展示 |
| 反思自身越来越昂贵 | 先确定性聚合，再对有价值的证据片段进行语义复盘；经验按需载入 | 记录复盘自身的调用与 Token；未接宿主计量时明确未知 |
| 错误经验被固化 | 候选经验经过可验证结果与人工批准，再进入默认复用范围 | 保留来源与范围；经验文本描述失效条件，历史记录保存验证、批准与撤回 |
| 日报增加注意力负担 | 优先讲关键进展、分歧和下一步选择，允许无新进展时缩短 | 每条建议能回答“下一次哪个动作会变化” |

## 最小评价方案

先用虚构数据验证程序，再用明确授权的一小批真实任务评估工作价值。

1. **证据准确性**：抽查报告中的完成声明与改进建议，统计有来源支撑的比例；虚构记录应为零。
2. **计量可靠性**：重复导入前后已知 Token 不增长；未知字段不自动变成零；细项不二次累加。
3. **冲突质量**：检查冲突候选是否对应同一对象和条件，记录误报；自动检测范围外的自然语言分歧交由宿主 Agent 复核。
4. **复用价值**：记录某条已批准经验在后续任务是否被使用、结果如何，失败时修订或撤回。
5. **复盘成本**：比较复盘所需时间和模型开销，与实际避免的重复操作；没有基线时先记观察值。
6. **人的判断**：由使用者记录是否理解关键选择、能否提出替代方案。这里测工作体验与决策过程，不据此下认知或健康诊断。

当前研究支持采用这些机制作为起点。跨平台完整日志读取、任意语义矛盾识别、长期收益、播客对认知的效果，都需要后续真实集成与评估。
