# 运行与晚间复盘

## Windows 最小运行方式

安装 Python 3.11 或更新版本，下载本仓库后在源码目录运行 `python scripts/demo.py`。不需要配置模型密钥或购买云服务。可选的 `pip install -e .` 会安装命令行入口；尚未发布到 PyPI，不要假定 `pip install echo-token` 指向本项目。

默认时区为 Asia/Shanghai。无 IANA 时区数据库的 Windows 环境，对现代日期提供 UTC+08:00 回退；历史日期和其他命名时区可能需要可选 `tzdata`。

## 选择数据源

1. 从正在使用的客户端导出或复制已经稳定写完的指定日志。
2. Codex 使用支持的 rollout JSONL；其他平台按统一协议导出。平台名称未核实前，不猜存储路径或读取私有数据库。
3. 先在小范围导入，核对来源、事件数、计量缺失与警告。

导入一次文件具有事务性。写到一半的最后一行会报错，不给半份成功日报。文件可以重复导入，旧事件不会重复累加。目录扫描、文件监听和全机采集尚未实现。

## 每天一次

将 `echo-token.example.json` 复制到自己的私人配置目录。相对路径以配置文件所在目录为准，因此移动配置后必须修改示例输入路径。建议 database、reports、sources.path 使用明确绝对路径。

```powershell
python .\scripts\daily.py --config 'C:\EchoTokenPrivate\config.json'
```

未传日期时使用配置时区的今天；也可以通过 `--date 2026-12-02` 补报。每个文件单独事务入库；后一个文件失败时已成功的文件保留，但本次不会生成新报告，修复后重试即可。新报告写入 `<reports>/<date>/`，同日重复运行会更新这份报告。`collection.json` 记录这次输入的导入结果和兼容性警告，复盘时应一并看。

确认这条命令在实际电脑工作后，可将它填入 Windows 任务计划程序的每日任务。选择自己方便的时间和正确的 Python 可执行路径。仓库不会自动创建定时任务，也不会给他人发送消息。

## 本机声音

在 Windows PowerShell 5.1 上，安装适合中文的系统语音后运行：

```powershell
powershell -NoProfile -File .\scripts\speak.ps1 -TextPath 'C:\EchoTokenPrivate\reports\2026-12-02\podcast.md' -OutPath 'C:\EchoTokenPrivate\reports\2026-12-02\podcast.wav'
```

可以通过 `-Voice` 选择已安装语音，通过 `-Rate` 调整速度。脚本不联网，默认不覆盖已有 WAV。Windows 的脚本执行策略由本机管理员管理，本项目不自动修改策略。当前开发验证在 Linux 完成，Windows 语音合成与音色质量仍需在实际电脑测试。

## 和播客对话

让支持语音会话的宿主 Agent 同时加载 Skill、日报和有限上下文，再进行晚间追问。静态 WAV 只是录音；实时打断、麦克风、播放与会话状态由宿主负责。追问产生的新判断先保存为 feedback 或候选经验，不能凭口头流畅就认定已经验证。

## 数据管理

数据库默认保存在 `~/.echo-token/echo.db`。它包含脱敏后的摘要及证据引用，仍属于私人资料。原始文件保持不变。备份或清理时先退出正在访问数据库的命令，同时考虑相邻的 SQLite 辅助文件。此版本没有多用户权限服务、端到端加密备份或自动保留期策略。

公开分享之前只导出人工审核的内容；不要推送自己的 data、reports、原始聊天或音频。
