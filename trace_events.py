"""Bounded local lookups. No network access."""
import csv
import ipaddress
from datetime import datetime, timezone, timedelta
from pathlib import Path


def address(value, database=None):
    result = dict(type='未知', attribution='不适用')
    if value == '本机':
        return dict(type='本机', attribution='不适用')
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return result
    ip = getattr(ip,'ipv4_mapped',None) or ip
    if ip.is_loopback:
        result['type']='本机'
    elif ip.is_link_local:
        result['type']='链路本地'
    elif ip.is_multicast or ip.is_unspecified or ip.is_reserved:
        result['type']='保留地址'
    elif any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','fc00::/7')):
        result['type']='内网'
    elif not ip.is_global:
        result['type']='保留或共享地址'
    else:
        result.update(type='公网',attribution='未配置离线库')
        if database and Path(database).is_file():
            try:
                best = -1
                result['attribution']='离线库未命中'
                with open(database,encoding='utf-8-sig',newline='') as stream:
                    for row in csv.DictReader(stream):
                        net=ipaddress.ip_network(row['network'])
                        if ip in net and net.prefixlen>best:
                            best=net.prefixlen
                            result['attribution']=' · '.join(row[k][:120] for k in ('region','asn','organization','version'))
            except (OSError,ValueError,KeyError,TypeError,csv.Error):
                result['attribution']='离线库格式错误'
    return result


def same_user(a,b):
    x,y=a.get('sid'),b.get('sid')
    if all(v and v not in ('S-1-0-0','-') for v in (x,y)):
        return x==y
    return a['account']==b['account']


def moment(e):
    return datetime.fromisoformat(e['time'].replace('Z','+00:00'))


def select(report,body):
    events=report['events']
    anchor=next((e for e in events if e['line']==body.get('line')),None)
    if not anchor:
        raise ValueError('记录已不在当前范围')
    minutes=body.get('minutes',30)
    if type(minutes)!=int or minutes not in (30,120,1440):
        raise ValueError('时间范围无效')
    start=moment(anchor)-timedelta(minutes=10)
    end=moment(anchor)+timedelta(minutes=minutes)
    evidence=set()
    if body.get('alert'):
        alert=next((a for a in report['alerts'] if a['id']==body['alert']),None)
        if not alert or anchor['line'] not in alert['evidence']:
            raise ValueError('告警与事件不匹配')
        evidence.update(alert['evidence'])
    chosen=[]
    for e in events:
        user=same_user(e,anchor)
        ip=e['ip']==anchor['ip'] and e['ip'] not in ('未知','本机')
        if e['line'] not in evidence and not (start<=moment(e)<=end and (user or ip)):
            continue
        reason='同账号与来源' if ip and user else '同账号' if user else '同来源' if ip else '原告警证据'
        chosen.append(dict(e,relation='起点' if e is anchor else '线索',
                           reason='选中记录' if e is anchor else reason+'，不能确认同一操作者'))
    return anchor,chosen,start,end
