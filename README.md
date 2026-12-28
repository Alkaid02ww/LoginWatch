# LoginWatch

**Windows 登录监控、事件溯源与离线分析**　·　Windows x64　·　简体中文　·　v1.2.0

[下载 Windows 版](https://github.com/Alkaid02ww/LoginWatch/releases/latest)　·　[版本记录](CHANGELOG.md)　·　[构建与测试](docs/v1.2.0.md)　·　[安全与隐私](SECURITY.md)

遇到陌生登录时，先看发生时间，再沿着告警时间线核对账号、来源和原始事件。LoginWatch 可以在本机持续读取 Windows 日志，也能用一份 CSV 复盘登录过程。无需云端账号。

![浅色主题下的安全概览，使用模拟数据](docs/light.png)

| 想做什么 | 从哪里开始 |
| --- | --- |
| 查看这台电脑的登录情况 | 打开实时页，先核对状态栏的数据源和最近检查时间 |
| 查明为什么触发告警 | 进入告警中心，按风险筛选，点开详情逐条核对证据 |
| 练习日志分析 | 点击“查看模拟数据”，或导入 [演示 CSV](samples/demo.csv) |
| 保存分析结果 | 在分析报告页导出 JSON，报告包含当前批次的明细 |

<details>
<summary>查看黑色主题和窄屏布局</summary>

![黑色主题，模拟数据](docs/dark.png)

<img src="docs/mobile.png" alt="窄屏布局，模拟数据" width="320">

</details>

## 一个登录会话里发生了什么？

在“事件溯源”中点击“体验虚构案例”。从一次成功登录出发，可以看到之前的五次失败、之后的进程创建和会话结束。另一个同名账号创建的进程因为会话标识不同，单独显示为排除项。

![事件关系图与证据详情，虚构案例](docs/trace.png)

- 从告警详情、日志行或搜索进入。按账号、SID、IP、登录标识或记录编号找起点。
- 实线连接同一会话的记录，虚线标记相邻行为。查看右侧证据再下结论。来源相同不能证明操作者相同。
- 支持筛选、缩放和拖动。查询时间为起点前 10 分钟到后 30 分钟、2 小时或 24 小时。原告警的证据即使在窗口外也保留。
- 调查快照不随轮询改变。查看新事件时请先导出，再点“重新选择”。调查结论独立于告警复核状态。
- 调查页的“导出调查”默认使用别名并省略备注和进程名。分析报告页的整批 JSON 仍含原始标识，请勿公开。

## 快速开始

1. 从 [Releases](https://github.com/Alkaid02ww/LoginWatch/releases/latest) 下载 LoginWatch.exe 或解压 Windows 发行包。GitHub 自动生成的源码包不含 EXE。
2. 双击程序。只想体验样例时，可在程序目录运行 `./LoginWatch.exe --offline`。
3. 浏览器打开后查看数据源。仅会话模式无法统计失败登录。需要 Security 日志时，请使用有读取权限的账号。

## 运行

Windows x64 用户可以直接运行 **LoginWatch.exe**，无需 Python。控制台会打印本机地址并自动打开浏览器。关闭控制台或按 Ctrl+C 停止监控。默认端口忙时 EXE 自动选择空闲端口。EXE 的离线批次保存在 %LOCALAPPDATA%/LoginWatch/data，源码版本使用项目内 data 目录，两者独立。

从源码运行需要 Python 3.10+ 和 pywin32，可先执行 `python -m pip install pywin32` 再双击 start.cmd。

```powershell
python server.py --open
```

打开 [本机工作台](http://127.0.0.1:8766/)。终端按 Ctrl+C 停止。如果默认端口占用，可以使用 `python server.py --port 8767 --open`。只监听本机，适用于可信的单用户电脑。没有用户认证或数据库加密，请勿通过反向代理开放到公网。

## 实时监控

首次访问默认展示实时页，之后浏览器记住最近查看的批次。状态栏可在模拟数据和实时数据间切换。切到离线页面仍继续采集，如需停止采集请结束程序后以 `LoginWatch.exe --offline` 启动。

- 每 5 秒查询本机 Windows 日志，网页每 5 秒检查更新。弹窗、编辑规则和输入期间暂缓替换页面内容。网页打开时通常约 5 至 10 秒内反映变化，后台浏览器可能延迟。
- 优先读取 Security 4624 / 4625。若访问被拒绝，改用 TerminalServices-LocalSessionManager/Operational 21 和 25。后者仅代表会话登录和重连，不能判断失败次数。要使用完整模式，需在被授权读取 Security 的 Windows 身份下运行，系统也须记录相应审计事件。程序不修改权限和审计策略。
- 最多保留最近 2,000 条匹配事件。初始历史不会发通知。工作台中的时间筛选以最后记录日为基准，显示 UTC。来源未知的事件仅展示，不参与规则分析。夜间提示使用 UTC，可能和本地作息不一致。
- 实时数据、复核、规则和通知偏好只保留在当前进程。保存规则会重算并清空实时复核状态。若需留存可手动导出报告，其中含敏感信息。程序运行时同一电脑上的其他进程可能访问本地接口，仅限可信单用户环境。
- 系统设置页可关闭或测试通知。新告警通过 Windows 通知区提示，横幅可见性取决于系统设置。程序不会拦截登录。
- [构建与验收](docs/v1.2.0.md)

## 离线示例

在实时页点击“查看模拟数据”。

1. 首次启动会生成两周模拟数据。默认展示最后 7 天的 10,974 条事件和 23 条告警。标题下可切换批次，右上角切换明暗主题。侧栏数字表示所选时间内待复核的告警数。
2. 点击环形图下的“高危”，打开任意一条告警。按证据行号核对同一账号的失败和成功记录。确认情况后点击“标记已复核”，也可撤销。
3. 通过“导入日志”选择 samples/demo.csv。文件含 9 行数据，其中第 10 行时间错误。8 条有效记录触发 1 条高危告警，查看详情可见第 3 至 8 行。
4. 打开“检测规则”，将连续失败次数提高到 6 后保存。重算批次应该没有告警。可切回原批次查看之前的复核状态。
5. 在“分析报告”下载整批 JSON。报告含账号和来源 IP。设置页可删除导入批次，原始文件、已下载的报告及其他重算批次不受影响。

## 常见问题

**首页没有失败记录，说明没有失败登录吗？** 先确认是否接入 Security。即使接入，也只代表当前审计配置和读取范围内的记录。程序最多读取最近 2,000 条匹配事件。

**为什么能看到记录，却没有告警？** 来源未知的事件只显示在日志里。其他事件需要满足规则才会告警。Windows 服务登录也可能被记录为成功登录。

**关闭浏览器还会采集吗？** 控制台仍在运行就会继续采集。关闭控制台或按 Ctrl+C 才会停止。

## 数据和检测逻辑

- UTF-8 CSV，网页限制每批 4 MB、20,000 行。必需列为 timestamp、account、source_ip、result。时间采用 UTC，形如 2026-01-01T10:00:00Z。账号区分大小写，来源为 IPv4 或 IPv6，结果为 success 或 failure。每行计一次，导入前自行去重。等时事件保持文件内顺序。坏行显示行号与原因。
- 系统按每批最新日期计算时间范围。图表显示登录尝试数，长时间跨度按多天合并。环比使用前一个同长度周期。批次间独立分析，跨文件事件不会合并。
- R001 按账号和来源组合维护滑动窗口，默认 5 分钟内 5 次失败触发。持续超限更新原告警，成功登录重置计数。R002 在最后一次超限失败后 10 分钟内出现成功登录，原告警升级为高危。两项边界均包含等号。告警列表显示首次达到阈值的时间。
- R003 标记 UTC 零点到早六点前的成功登录，已升级 R002 的成功事件不重复提示。R004 和 R005 在同一统计窗口检查一个来源关联多个账号、一个账号关联多个来源的失败行为，默认阈值为 5 个不同对象。每个对象保留一条代表证据。
- 阈值属于教学示例。夜班、共享出口、旧凭据重试均可能触发告警，需要结合实际环境判断。离线分析不会与实时事件合并。
- 批次保存在 data/loginwatch.sqlite。浏览器只保留主题和当前批次编号。项目中 data、reports 和非样例 CSV 均由 Git 忽略。不要把真实日志放入 samples 或提交至版本库。

## Windows 离线事件

在 PowerShell 中转换已获授权的 Windows 事件导出文件。只提取 4624 和 4625，转换后再导入 CSV。直接导出的本地化事件查看器 CSV 列名可能不适用。

```powershell
New-Item -ItemType Directory -Force data
./windows_export.ps1 -Source ./samples/events.xml -Destination ./data/windows.csv
```

源也可以是 Windows 上的 .evtx 文件，目标需使用新文件名。CSV 列参考 [样例](samples/windows.csv)。缺少账号或网络地址的本地登录将被跳过，无法用于完整的 Windows 登录审计。请先脱敏，注意不同域的同名账号可能被分到同一组。

## 命令行与复测

```powershell
python main.py samples/demo.csv --out reports/demo.json
python -m unittest discover -s tests -v
python tests/browser_check.py
```

最后一项才需要 Playwright 和 Chromium。若环境缺少依赖，可在虚拟环境执行 `python -m pip install playwright` 与 `python -m playwright install chromium`。浏览器测试使用临时数据库和随机本机端口，截图输出到 reports。

## 开发结构

- analysis_engine.py 校验数据和生成带证据的告警。main.py 是命令行入口。
- monitor.py 读取 Windows 事件、跟踪变化并发出桌面通知。
- server.py 负责本地 HTTP 和 SQLite 批次。demo.py 构造确定性模拟数据。
- web 目录包含无需打包的前端、SVG 图表和响应式样式。
- tests 包含分析、存储和浏览器回归。运行 `git log --oneline --decorate` 查阅版本记录。

设计资料见 [OWASP 日志指南](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) 和 [Windows 4625 字段](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4625)。
