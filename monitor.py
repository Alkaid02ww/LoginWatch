"""Windows event log reader. Live events are retained only in process memory."""
import ipaddress
import uuid
import threading
import xml.etree.ElementTree as XML
from datetime import datetime, timezone

from analysis_engine import DEFAULTS, detect, validate

SECURITY = 'Security'
SESSION = 'Microsoft-Windows-TerminalServices-LocalSessionManager/Operational'
CHANNELS = [(SECURITY, (4624, 4625)), (SESSION, (21, 25))]
LIMIT = 2000
INTERVAL = 5


def utc():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def decode(xml, channel):
    root = XML.fromstring(xml)
    sys = root.find('{*}System')
    code = int(sys.findtext('{*}EventID'))
    rid = int(sys.findtext('{*}EventRecordID'))
    stamp = sys.find('{*}TimeCreated').get('SystemTime')
    time = stamp.split('.')[0].rstrip('Z') + 'Z'
    datetime.strptime(time, '%Y-%m-%dT%H:%M:%SZ')
    data = {n.get('Name'): n.text for n in root.findall('.//{*}Data')}
    if channel == SECURITY:
        user = data.get('TargetUserName')
        domain = data.get('TargetDomainName')
        address = data.get('IpAddress')
        kind = data.get('LogonType')
        if domain and domain != '-' and user:
            user = domain + '\\' + user
    else:
        user = root.findtext('.//{*}User')
        address = root.findtext('.//{*}Address')
        kind = '会话登录' if code == 21 else '会话重连'
    if not user or user == '-':
        return None
    try:
        addr = ipaddress.ip_address(address)
        ip = str(getattr(addr, 'ipv4_mapped', None) or addr)
    except ValueError:
        local = (channel == SESSION and address in ('LOCAL', '本地')) or (
            channel == SECURITY and kind in ('2', '7', '11', '13') and address in (None,'','-'))
        ip = '本机' if local else '未知'
    return dict(line=rid, time=time, account=user, ip=ip, code=code, kind=kind,
                stamp=stamp, host=sys.findtext('{*}Computer'), channel=channel,
                version=sys.findtext('{*}Version'), sid=data.get('TargetUserSid'),
                workstation=data.get('WorkstationName'), status=data.get('Status'),
                terminal=root.findtext('.//{*}SessionID') if channel == SESSION else None,
                logon=data.get('TargetLogonId') if code == 4624 else None,
                result='failure' if code == 4625 else 'success')


def read_windows(previous=None):
    import win32evtlog as api
    import pywintypes
    for channel, codes in CHANNELS:
        query = f'*[System[(EventID={codes[0]} or EventID={codes[1]})]]'
        try:
            handle = api.EvtQuery(channel, api.EvtQueryChannelPath | api.EvtQueryReverseDirection, query)
            events, skipped, total, cursor = [], 0, 0, None
            while total < LIMIT:
                chunk = api.EvtNext(handle, min(64, LIMIT-total))
                if not chunk:
                    break
                for record in chunk:
                    xml = api.EvtRender(record, api.EvtRenderEventXml)
                    if not total:
                        cursor = (channel, xml)
                        if cursor == previous:
                            return None
                    total += 1
                    try:
                        event = decode(xml, channel)
                    except (ValueError, AttributeError, TypeError, XML.ParseError):
                        event = None
                    if event:
                        events.append(event)
                    else:
                        skipped += 1
            events.sort(key=lambda e: (e['time'], e['line']))
            return channel, cursor, events, skipped
        except pywintypes.error as exc:
            if channel != SECURITY or exc.winerror != 5:
                raise


def notify_desktop(count):
    # Do not disclose account names or source addresses on the lock screen.
    import win32gui as gui
    import win32con as con
    import time
    window = gui.CreateWindow('STATIC', 'LoginWatch', 0, 0, 0, 0, 0, 0, 0, 0, None)
    try:
        icon = gui.LoadIcon(0, con.IDI_INFORMATION)
        gui.Shell_NotifyIcon(gui.NIM_ADD, (window, 1, gui.NIF_ICON | gui.NIF_TIP, 0, icon, 'LoginWatch'))
        message = f'检测到 {count} 条新登录告警，请在本机工作台核对。' if count else '桌面通知测试成功，无需处理。'
        gui.Shell_NotifyIcon(gui.NIM_MODIFY, (window, 1, gui.NIF_INFO, 0, icon, 'LoginWatch',
                                             message, 8000, 'LoginWatch', 2))
        for _ in range(100):
            gui.PumpWaitingMessages()
            time.sleep(.1)
    finally:
        gui.Shell_NotifyIcon(gui.NIM_DELETE, (window, 1))
        gui.DestroyWindow(window)


def make_report(events, rules, channel):
    # Unknown network sources cannot safely be grouped together.
    usable = [e for e in events if e['ip'] != '未知']
    alerts = detect(usable, rules)
    failures = sum(e['result'] == 'failure' for e in events)
    return dict(events=events, errors=[], alerts=alerts, rules=rules,
                summary=dict(valid=len(events), invalid=0, success=len(events)-failures,
                             failure=failures if channel == SECURITY else None, alerts=len(alerts)),
                advice='请核对 Windows 事件编号和登录类型。服务登录、夜班及会话重连都可能产生误报。')


class Monitor:
    def __init__(self, reader=read_windows, notify=None):
        self.reader = reader
        self.notify = notify or self.send_notice
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.cursor = None
        self.report = make_report([], DEFAULTS, None)
        self.status = dict(session=uuid.uuid4().hex, channel=None, checked=None, revision=0, error='', skipped=0,
                           unknown=0, notifications=True, noticeError=False)
        self.baseline = False

    def send_notice(self, count):
        def display():
            try:
                notify_desktop(count)
                self.status['noticeError'] = False
            except Exception:
                self.status['noticeError'] = True
        threading.Thread(target=display, daemon=True).start()

    def tick(self):
        try:
            result = self.reader(self.cursor)
        except Exception as exc:
            with self.lock:
                self.status.update(error=f'无法读取 Windows 日志（{getattr(exc,"winerror",type(exc).__name__)}），正在重试')
            return
        with self.lock:
            self.status.update(checked=utc(), error='')
            if result is None or (self.baseline and result[1] is None and not self.cursor and self.status['channel']==result[0]):
                return
            channel, cursor, events, skipped = result
            old = self.report
            fresh = make_report(events, old['rules'], channel)
            same = channel == self.status['channel']
            seen = {(a['rule'],tuple(a['evidence'])):a['reviewed'] for a in old['alerts']} if same else {}
            last = max((e['line'] for e in old['events']), default=0)
            count = 0
            for alert in fresh['alerts']:
                key = (alert['rule'], tuple(alert['evidence']))
                alert['reviewed'] = seen.get(key, False)
                if key not in seen and max(alert['evidence']) > last:
                    count += 1
            self.report, self.cursor = fresh, cursor
            self.status.update(channel=channel, skipped=skipped, revision=self.status['revision']+1,
                               unknown=sum(e['ip']=='未知' for e in events))
            if self.baseline and same and count and self.status['notifications']:
                self.notify(count)
            self.baseline = True

    def snapshot(self, action, body):
        with self.lock:
            if action == 'status':
                return dict(self.status)
            if action == 'test-notice':
                self.notify(0)
            elif action == 'notifications' and type(body.get('value')) is bool:
                self.status['notifications'] = body['value']
            elif action in ('rules','review'):
                if body.get('revision') != self.status['revision'] or body.get('session') != self.status['session']:
                    raise ValueError('监控数据已更新，请刷新后重试')
                if action == 'rules':
                    validate(body.get('rules'))
                    self.report = make_report(self.report['events'],body['rules'],self.status['channel'])
                else:
                    idx = body.get('alert')
                    if type(idx) is not int or not 1 <= idx <= len(self.report['alerts']) or type(body.get('value')) is not bool:
                        raise ValueError('复核信息无效')
                    self.report['alerts'][idx-1]['reviewed'] = body['value']
                self.status['revision'] += 1
            elif action != 'load':
                raise ValueError('监控操作无效')
            return dict(id=-1, name='Windows 实时监控', live=dict(self.status), report=self.report)

    def run(self):
        while not self.stop.wait(INTERVAL):
            self.tick()

