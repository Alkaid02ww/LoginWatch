# LoginWatch 登录异常分析器开发计划

目标是让使用者能解释每条告警由哪些事件触发，以及为什么可能误报。第一版只处理离线模拟数据，预计用 5 次练习完成，每次约 1 至 2 小时。

## 1　准备输入

使用 Python 3.10 标准库。在项目根目录运行 python -m venv .venv。将 .venv/、__pycache__/、data/ 和 reports/ 写入 .gitignore，只跟踪模拟样本、程序、测试和说明。先用纸笔圈出 samples/demo.csv 中可疑的时间段。

## 2　解析和校验

编写 reader.py，用 csv.DictReader 读取 UTF-8 CSV。要求表头包含 timestamp、account、source_ip、result。用 datetime.strptime 解析 UTC 时间，格式为 %Y-%m-%dT%H:%M:%SZ。账号去掉首尾空格后不能为空，ipaddress.ip_address 校验并统一 IP 格式，结果只接受 success 和 failure。缺列时终止并指出列名，坏行仅记录行号和原因。按时间升序排列，时间相同保留原顺序。每行代表一个独立事件，输入方负责去重。

验收时应读到 9 条记录，其中 8 条有效，成功 2 次，失败 6 次。第 10 行时间无效。

## 3　检测和解释

编写 detector.py，以账号与来源 IP 的组合分组。每组用 deque 保存失败时间及行号。每次新事件到达时，移除早于当前时间减 300 秒的失败记录，恰好相差 300 秒仍计入。失败数首次从 4 增至 5 时产生一条告警。持续超限只更新最近失败时间和次数。跌回 5 以下后可重新触发。

同组登录成功时，若最近一次告警尚未关联成功且距该告警最后一次失败不超过 600 秒，则给该告警补上成功时间并标记优先复核。成功后清空本组状态。阈值用于教学，可根据正常登录频率调整。共享出口、输错密码和客户端保存的旧密码均可能产生误报。

## 4　输出和复核

用 argparse 编写 main.py。计划运行 python main.py samples/demo.csv --out reports/demo.json。终端显示有效数、无效数、成功数、失败数和告警数。JSON 记录规则参数、账号、IP、首次失败时间、触发时间、失败次数、证据行号、后续成功时间和复核提示。文件只保存在本机。

样本应只产生 1 条告警。alice 从 192.0.2.1 在 10:00 至 10:05 失败 5 次，证据在第 3 至 7 行，10:06 成功。复核时先确认是否本人操作，再检查同一时段其他账号是否也有异常。仅凭告警无法确认入侵。

## 5　测试和交付

用 unittest 编写 tests/test_detector.py，运行 python -m unittest discover -s tests -v。

| 场景 | 预期 |
| --- | --- |
| 仅 4 次失败 | 无告警 |
| 5 次失败跨 300 秒或 301 秒 | 前者触发，后者不触发 |
| 同账号不同 IP 或同 IP 不同账号各不足 5 次 | 无告警 |
| 乱序输入 | 时间和次数与排序后相同 |
| 6 次持续失败 | 1 条告警，次数更新为 6 |
| 最后失败后 600 秒或 601 秒成功 | 仅前者关联 |
| 成功隔开两组各 3 次失败 | 无告警 |
| 空文件、缺列、错误时间 | 前两者提示缺表头或字段，坏行跳过并统计 |

在 README 中写明运行命令、样本预期、误报案例和限制。用 git status 和 git diff --cached 核对待提交文件。按读取、规则、报告、测试分次提交。可将完成版本推送到现有空仓库 codex-test，之后在新目录克隆并重跑测试及演示。

## 后续练习

为 Windows 登录失败事件 4625 单独写转换器。先核对事件字段，缺失来源 IP 的记录单独计数，避免把未知来源合并。只使用脱敏副本，不提交真实日志。

- [OWASP 日志指南](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [Python CSV 中文文档](https://docs.python.org/zh-cn/3.10/library/csv.html)
- [Microsoft 4625 事件字段](https://learn.microsoft.com/en-us/windows/security/threat-protection/auditing/event-4625)
