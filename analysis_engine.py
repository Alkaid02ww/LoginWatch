"""Offline analysis. One row represents one authentication attempt."""
import csv
from collections import Counter, deque
from datetime import datetime
from io import StringIO
from ipaddress import ip_address

FIELDS = ('timestamp', 'account', 'source_ip', 'result')
WINDOWS = ('TimeCreated', 'TargetUserName', 'IpAddress', 'EventID')
STAMP = '%Y-%m-%dT%H:%M:%SZ'
DEFAULTS = dict(count=5, minutes=5, follow=10, night=True, spread=5)
LIMITS = dict(count=(2, 50), minutes=(1, 60), follow=(1, 120), spread=(2, 50))
TITLES = dict(R001='连续登录失败', R002='多次失败后登录成功', R003='非常规时间登录',
              R004='同一来源多账号失败', R005='同一账号多来源失败')


def validate(rules):
    if not isinstance(rules, dict) or rules.keys() != DEFAULTS.keys() or type(rules['night']) is not bool:
        raise ValueError('规则字段有误')
    for key, (low, high) in LIMITS.items():
        if type(rules[key]) is not int or not low <= rules[key] <= high:
            raise ValueError(f'{key} 需为 {low} 至 {high} 的整数')


def parse(source):
    reader = csv.reader(StringIO(source.lstrip('\ufeff'), newline=''), strict=True)
    header = next(reader, [])
    if not header or len(set(header)) != len(header):
        raise ValueError('缺少表头或存在重复列')
    windows = set(WINDOWS) <= set(header)
    fields = WINDOWS if windows else FIELDS
    if not set(fields) <= set(header):
        raise ValueError('缺少列 ' + ', '.join(k for k in fields if k not in header))
    positions = [header.index(k) for k in fields]
    events, errors = [], []
    for row in reader:
        line = reader.line_num
        if line > 20001:
            raise ValueError('单批最多 20000 行')
        try:
            if len(row) != len(header):
                raise ValueError('列数不匹配')
            ts, user, ip, result = [row[i].strip() for i in positions]
            if windows:
                result = {'4624': 'success', '4625': 'failure'}.get(result)
            if result not in ('success', 'failure'):
                raise ValueError('未知结果或事件编号')
            if not user or len(user) > 100 or not user.isprintable() or user == '-':
                raise ValueError('无效账号')
            if not ip or ip == '-':
                raise ValueError('缺少来源 IP')
            try:
                if '%' in ip:
                    raise ValueError
                ip = str(ip_address(ip))
            except ValueError:
                raise ValueError('无效 IP')
            try:
                dt = datetime.strptime(ts, STAMP)
                if dt.strftime(STAMP) != ts:
                    raise ValueError
            except ValueError:
                raise ValueError('需要 UTC 时间 YYYY-MM-DDTHH:MM:SSZ')
            events.append(dict(line=line, time=ts, account=user, ip=ip, result=result))
        except ValueError as exc:
            errors.append(dict(line=line, reason=str(exc)))
    if not events:
        raise ValueError('没有有效记录' + ('，首个错误为' + errors[0]['reason'] if errors else ''))
    return sorted(events, key=lambda e: e['time']), errors


def detect(events, rules):
    validate(rules)
    alerts, groups, distribution = [], {}, {}
    window = rules['minutes'] * 60

    def add(code, event, rows):
        item = dict(id=len(alerts) + 1, rule=code, title=TITLES[code], time=event['time'],
                    account=event['account'], ip=event['ip'], evidence=list(rows),
                    level='低' if code == 'R003' else '中', success=None, reviewed=False)
        alerts.append(item)
        return item

    def spread(code, key, value, now, event):
        queue, counts = distribution.setdefault((code, key), (deque(), Counter()))
        while queue and now - queue[0][0] > window:
            _, old, _ = queue.popleft()
            counts[old] -= 1
            if not counts[old]:
                del counts[old]
        if value not in counts and len(counts) == rules['spread'] - 1:
            # Keep one example per distinct value, even for a large burst.
            examples = {v: line for _, v, line in queue}
            add(code, event, sorted(examples.values(), key=order.get) + [event['line']])
        counts[value] += 1
        queue.append((now, value, event['line']))

    order = {e['line']: i for i, e in enumerate(events)}
    for event in events:
        dt = datetime.strptime(event['time'], STAMP)
        now = dt.toordinal() * 86400 + dt.hour * 3600 + dt.minute * 60 + dt.second
        key = user, ip = event['account'], event['ip']
        queue, active, last = groups.get(key, (deque(), None, None))
        if event['result'] == 'success':
            if active and now - last <= rules['follow'] * 60:
                active.update(rule='R002', title=TITLES['R002'], level='高', success=event['time'])
                active['evidence'].append(event['line'])
            elif rules['night'] and dt.hour < 6:
                add('R003', event, [event['line']])
            groups.pop(key, None)
            continue
        while queue and now - queue[0][0] > window:
            queue.popleft()
        queue.append((now, event['line']))
        if len(queue) == rules['count']:
            active = add('R001', event, [line for _, line in queue])
            last = now
        elif len(queue) > rules['count']:
            active['evidence'].append(event['line'])
            last = now
        groups[key] = queue, active, last
        spread('R004', ip, user, now, event)
        spread('R005', user, ip, now, event)
    for a in alerts:
        a['failures'] = len(a['evidence']) - (a['success'] is not None) if a['rule'] != 'R003' else 0
        a['first'] = events[order[a['evidence'][0]]]['time']
    return alerts


def analyze(source, rules=None):
    rules = DEFAULTS if rules is None else rules
    events, errors = parse(source)
    alerts = detect(events, rules)
    success = sum(e['result'] == 'success' for e in events)
    return dict(events=events, errors=errors, alerts=alerts, rules=rules,
                summary=dict(valid=len(events), invalid=len(errors), success=success,
                             failure=len(events)-success, alerts=len(alerts)),
                advice='核对登录设备、本人操作和共享出口情况。告警不能单独证明入侵。')

