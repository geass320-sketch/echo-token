# CLI 与交接

开源项目：`https://github.com/geass320-sketch/echo-token`。使用已经安装或明确提供的源码，不把链接可见当成已下载或已运行。

## 确定性流程

在源码目录运行，或者安装该包后使用同等命令：

```bash
python -m echo_token --db /private/path/echo.db init
python -m echo_token --db /private/path/echo.db ingest selected.jsonl --format generic
python -m echo_token --db /private/path/echo.db report --date 2026-12-02 --tz Asia/Shanghai --project demo-film --out /private/path/reports --max-chars 12000
```

将日期、项目、路径换成本次用户指定值。Codex 导出使用 `--format codex --project <project>`。兼容范围以仓库 adapters 文档为准；其他 Agent 先导出通用 JSONL，不能声称原生连接已经存在。

报告写出 `daily.md`、`daily.json`、`podcast.md`、`context.json`。先读 context，保留来源 id；只在有必要时补读完整证据。max-chars 以字符计，不等于 tokenizer 的 Token 预算。

## 经验流转

```bash
python -m echo_token lesson propose --text '在明确条件下先做小样验证' --project demo-film --evidence EVENT_ID
python -m echo_token lesson validate LESSON_ID --evidence VERIFIED_EVENT_ID --by REVIEWER
python -m echo_token lesson approve LESSON_ID --by REVIEWER
python -m echo_token lesson retrieve --project demo-film --query '小样'
python -m echo_token lesson outcome LESSON_ID --project demo-film --evidence EVENT_ID --result helped
python -m echo_token lesson revoke LESSON_ID --reason '发现不适用条件' --by REVIEWER
```

所有命令应使用同一数据库，必要时在 `lesson` 前加 `--db`。只有用户已明确批准该具体经验时才调用 approve。提案默认项目内复用，扩大为全局需显式 scope 与检索选项。

## 无 CLI 时

按相同顺序处理用户给定的聊天或导出文件，交付文字日报与候选经验。给各来源临时引用编号，明确“尚未入库、未运行统计、未启用经验”。不要杜撰执行结果或未读取的其他 Agent 工作。

## 交互与声音

播客追问靠章节与事件 id 回查。Windows 可选 `scripts/speak.ps1` 用本机已安装语音把文本写成 WAV；应实际运行并检查文件后才交付音频。静态 WAV 不提供实时打断。讨论后的新发现先作 feedback 或经验候选处理。
