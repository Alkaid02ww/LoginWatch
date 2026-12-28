# LoginWatch

单机登录安全分析工具。用离线数据学习如何从异常登录回到原始事件、识别误报并记录复核结果。当前交付范围见 [制作路线](docs/roadmap.md)，[最初的学习计划](PLAN.md) 留作设计记录。

## 运行

需要 Python 3.10 或更高版本，运行时只用标准库。在 Windows 双击 **start.cmd**，或在当前目录执行以下命令。

```powershell
python server.py --open
```

打开 [本机工作台](http://127.0.0.1:8765/)。终端按 Ctrl+C 停止。如果默认端口占用，可以使用 `python server.py --port 8766 --open`。只监听本机，适用于可信的单用户电脑。没有用户认证或数据库加密，请勿通过反向代理开放到公网。

## 第一次使用

1. 首次启动会生成两周模拟数据。默认展示最后 7 天的 10,974 条事件和 23 条告警。标题下可切换批次，右上角切换明暗主题。侧栏数字表示所选时间内待复核的告警数。
2. 点击环形图下的“高危”，打开任意一条告警。按证据行号核对同一账号的失败和成功记录。确认情况后点击“标记已复核”，也可撤销。
3. 通过“导入日志”选择 samples/demo.csv。文件含 9 行数据，其中第 10 行时间错误。8 条有效记录触发 1 条高危告警，查看详情可见第 3 至 8 行。
4. 打开“检测规则”，将连续失败次数提高到 6 后保存。重算批次应该没有告警。可切回原批次查看之前的复核状态。
5. 在“分析报告”下载整批 JSON。报告含账号和来源 IP。设置页可删除导入批次，原始文件、已下载的报告及其他重算批次不受影响。

![白色主题实测](docs/light.png)
![黑色主题实测](docs/dark.png)

## 数据和检测逻辑

- UTF-8 CSV，网页限制每批 4 MB、20,000 行。必需列为 timestamp、account、source_ip、result。时间采用 UTC，形如 2026-01-01T10:00:00Z。账号区分大小写，来源为 IPv4 或 IPv6，结果为 success 或 failure。每行计一次，导入前自行去重。等时事件保持文件内顺序。坏行显示行号与原因。
- 系统按每批最新日期计算时间范围。图表显示登录尝试数，长时间跨度按多天合并。环比使用前一个同长度周期。批次间独立分析，跨文件事件不会合并。
- R001 按账号和来源组合维护滑动窗口，默认 5 分钟内 5 次失败触发。持续超限更新原告警，成功登录重置计数。R002 在最后一次超限失败后 10 分钟内出现成功登录，原告警升级为高危。两项边界均包含等号。告警列表显示首次达到阈值的时间。
- R003 标记 UTC 零点到早六点前的成功登录，已升级 R002 的成功事件不重复提示。R004 和 R005 在同一统计窗口检查一个来源关联多个账号、一个账号关联多个来源的失败行为，默认阈值为 5 个不同对象。每个对象保留一条代表证据。
- 阈值属于教学示例。夜班、共享出口、旧凭据重试均可能触发告警，需要结合实际环境判断。工具不拦截登录，也不实时监视主机。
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
- server.py 负责本地 HTTP 和 SQLite 批次。demo.py 构造确定性模拟数据。
- web 目录包含无需打包的前端、SVG 图表和响应式样式。
- tests 包含分析、存储和浏览器回归。运行 `git log --oneline --decorate` 查阅版本记录。

设计资料见 [OWASP 日志指南](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) 和 [Windows 4625 字段](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4625)。
