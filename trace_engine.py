"""Evidence-bound login investigation for a single immutable input snapshot."""
import ctypes
import ntpath
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from trace_events import address, moment, select
from monitor import SECURITY, utc


def luid(value):
    try:
        n=int(str(value),16)
        return hex(n) if 0<n<2**64 else None
    except ValueError:
        return None


def parse_related(xml):
    root=ET.fromstring(xml)
    system=root.find('{*}System')
    stamp=system.find('{*}TimeCreated').get('SystemTime')
    fields={d.get('Name'):d.text for d in root.findall('.//{*}Data')}
    code=int(system.findtext('{*}EventID'))
    return dict(code=code,host=system.findtext('{*}Computer'),line=int(system.findtext('{*}EventRecordID')),
                channel=SECURITY,stamp=stamp,time=stamp.split('.')[0].rstrip('Z')+'Z',
                subject=fields.get('SubjectLogonId'),target=fields.get('TargetLogonId'),
                process=ntpath.basename(fields.get('NewProcessName') or ''),pid=fields.get('NewProcessId'),
                creator=fields.get('SubjectUserName'),targetUser=fields.get('TargetUserName'))


def windows_context(anchor,end):
    import win32evtlog as api
    tick=ctypes.windll.kernel32.GetTickCount64
    tick.restype=ctypes.c_ulonglong
    boot=datetime.now(timezone.utc)-timedelta(milliseconds=tick())
    # Conservative margin for clock precision near a boot boundary.
    verified=moment(anchor)>=boot+timedelta(seconds=2)
    start=anchor['time']
    stop=(end+timedelta(seconds=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
    query=("*[System[(EventID=4688 or EventID=4634 or EventID=4647) and "
           f"TimeCreated[@SystemTime >= '{start}' and @SystemTime < '{stop}']]]")
    handle=api.EvtQuery(SECURITY,api.EvtQueryChannelPath|api.EvtQueryForwardDirection,query)
    rows=[]
    while len(rows)<=4000:
        chunk=api.EvtNext(handle,64)
        if not chunk:
            return rows,verified,False
        for record in chunk:
            rows.append(parse_related(api.EvtRender(record,api.EvtRenderEventXml)))
    return rows[:4000],verified,True


def correlate(anchor,context,verified,limited):
    key=luid(anchor.get('logon'))
    if not key or not anchor.get('host'):
        return []
    result=[]
    ended=False
    for item in sorted(context,key=lambda e:e['line']):
        if item.get('host')!=anchor['host'] or item['line']<=anchor['line'] or moment(item)<moment(anchor):
            continue
        code=item['code']
        roles=[]
        if code==4688:
            if luid(item.get('subject'))==key:
                roles.append('创建者 SubjectLogonId')
            if luid(item.get('target'))==key:
                roles.append('目标上下文 TargetLogonId')
        elif code==4634 and luid(item.get('target'))==key:
            roles.append('注销 TargetLogonId')
        elif code==4647 and luid(item.get('subject') or item.get('target'))==key:
            roles.append('发起注销 LogonId')
        if not roles:
            # Keep a small number of counterexamples; never expose unrelated process history.
            if code==4688 and item.get('creator')==anchor['account'].split('\\')[-1] and luid(item.get('subject')) and sum(e['relation']=='排除' for e in result)<5:
                result.append(dict(item,relation='排除',reason='同名创建者的会话标识不同，不能归入当前会话'))
            continue
        reason='、'.join(roles)+' 匹配'
        if ended:
            relation,reason='排除','时间晚于该会话的结束记录'
        elif not verified or limited:
            relation='待核实'
            reason+='，启动边界、唯一性或读取范围未核实'
        else:
            relation='同会话'
            reason+='，主机和启动周期一致'
        result.append(dict(item,relation=relation,reason=reason))
        if code==4634:
            ended=True
    return result


def example():
    base=dict(host='LAB-PC',channel=SECURITY,account='LAB\\alice',ip='192.0.2.12')
    rows=[dict(base,line=5010+i,code=4625,time=f'2026-01-26T14:0{i}:12Z',result='failure') for i in range(5)]
    anchor=dict(base,line=5015,code=4624,time='2026-01-26T14:06:12Z',result='success',logon='0x72f')
    context=[dict(host='LAB-PC',channel=SECURITY,line=5016+i,code=code,creator='alice',
                  subject=sub,target=target,process=name,time='2026-01-26T'+ts+'Z')
             for i,(code,sub,target,name,ts) in enumerate([
                (4688,'0x72f',None,'notepad.exe','14:06:38'),
                (4688,'0x93c',None,'calc.exe','14:07:20'),
                (4634,None,'0x72f','','14:18:04')])]
    return dict(events=rows+[anchor],alerts=[],rules={}),context


def investigate(batch,body,database=None,reader=windows_context):
    demo=body.get('example') is True
    report=batch['report']
    if demo:
        report,context=example()
        body=dict(body,line=5015,alert=None)
    anchor,rows,start,end=select(report,body)
    gaps=[]
    source='虚构案例' if demo else 'Windows 实时快照' if batch.get('live') else '离线批次'
    if not demo and batch.get('live'):
        if batch['live'].get('error'):
            gaps.append('采集异常，使用上一次成功读取的数据')
        if len(report['events'])>=2000:
            gaps.append('登录历史仅保留最近 2,000 条匹配记录')
    if anchor.get('channel')!=SECURITY:
        gaps.append('缺少 Security 会话证据，仅显示登录行为线索')
    elif not luid(anchor.get('logon')) or not anchor.get('host'):
        gaps.append('无有效成功会话键，请选择成功登录记录继续调查')
    else:
        try:
            if demo:
                verified,limited=True,False
            else:
                context,verified,limited=reader(anchor,end)
            if any(e is not anchor and e.get('host')==anchor['host'] and luid(e.get('logon'))==luid(anchor['logon'])
                   for e in report['events']):
                verified=False
            if limited:
                gaps.append('上下文超过 4,000 条，查询截断')
            if not verified:
                gaps.append('启动边界或会话唯一性未确认')
            links=correlate(anchor,context,verified,limited)
            rows.extend(links)
            if not any(e['code']==4688 and e['relation']!='排除' for e in links):
                gaps.append('未观察到关联的进程创建记录，无法判断是否启动过进程')
            if not any(e['code']==4634 for e in links):
                gaps.append('查询范围内未观察到会话结束')
        except Exception as exc:
            gaps.append('无法查询进程及注销记录 · '+('无权限' if getattr(exc,'winerror',0)==5 else '读取失败'))
    for e in rows:
        e['key']=f"{batch['id']}:{e.get('channel','csv')}:{e['line']}:{e.get('stamp',e['time'])}"
        if e.get('code')==4688:
            e['title']='创建进程 · '+(e.get('process') or '名称未记录')
        else:
            e['title']={4634:'会话结束',4647:'发起注销',25:'会话重连'}.get(e.get('code'),
                            '登录成功' if e.get('result')=='success' else '登录失败')
    rows.sort(key=lambda e:(e['time'],e['line']))
    return dict(source=source,created=utc(),batch=batch['id'],events=rows,gaps=gaps,
                window=[start.isoformat(),end.isoformat()],rules=report['rules'],
                address=address(anchor['ip'],database),anchor=anchor['line'])
