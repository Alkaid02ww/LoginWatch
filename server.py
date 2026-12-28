"""Single-user loopback application, no external services."""
import argparse
import csv
import json
import sqlite3
import threading
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from analysis_engine import analyze, detect, validate, DEFAULTS
from demo import sample

BASE = Path(__file__).resolve().parent
FILES = {'/': ('index.html', 'text/html'), '/app.js': ('app.js', 'text/javascript'),
         '/style.css': ('style.css', 'text/css'), '/sample.csv': ('../samples/demo.csv', 'text/csv')}


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode()


class Store:
    def __init__(self, file):
        self.file = file
        file.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(file)) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, report BLOB)')
            if not db.execute('SELECT 1 FROM batches LIMIT 1').fetchone():
                db.execute('INSERT INTO batches(name,report) VALUES(?,?)',
                           ('模拟数据 · 两周', encode(analyze(sample()))))

    def request(self, action, body):
        with closing(sqlite3.connect(self.file)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            key = body.get('id')
            if key is None:
                key = db.execute('SELECT MAX(id) FROM batches').fetchone()[0]
            if type(key) is not int or not 1 <= key <= 2**53:
                raise ValueError('批次编号无效')
            row = db.execute('SELECT name,report FROM batches WHERE id=?', (key,)).fetchone()
            if not row:
                raise ValueError('批次不存在，请刷新')
            name, data = row
            report = json.loads(data)
            if action == 'import':
                name = body.get('name')
                source = body.get('source')
                if not isinstance(name, str) or not name.lower().endswith('.csv') or not isinstance(source, str):
                    raise ValueError('请选择 CSV 文件')
                name = name[:120]
                report = analyze(source, report['rules'])
            elif action == 'rules':
                rules = body.get('rules')
                validate(rules)
                report['rules'] = rules
                report['alerts'] = detect(report['events'], rules)
                report['summary']['alerts'] = len(report['alerts'])
                name = name.split(' · 重算')[0] + ' · 重算'
            elif action == 'review':
                number, value = body.get('alert'), body.get('value')
                if type(number) is not int or not 1 <= number <= len(report['alerts']) or type(value) is not bool:
                    raise ValueError('复核信息无效')
                report['alerts'][number-1]['reviewed'] = value
                db.execute('UPDATE batches SET report=? WHERE id=?', (encode(report), key))
            elif action == 'delete':
                if key == 1:
                    raise ValueError('保留初始模拟数据')
                db.execute('DELETE FROM batches WHERE id=?', (key,))
                return {'deleted': key}
            elif action != 'load':
                raise ValueError('未知请求')
            if action in ('import', 'rules'):
                key = db.execute('INSERT INTO batches(name, report) VALUES(?,?)', (name,encode(report))).lastrowid
            history = [dict(id=i, name=n, created=t) for i,n,t in
                       db.execute('SELECT id,name,created FROM batches ORDER BY id DESC')]
            return dict(id=key, name=name, history=history, report=report)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, mime='application/json'):
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(content)

    def allowed(self):
        host = self.headers.get('Host', '')
        return host in [f'{domain}:{self.server.server_port}' for domain in ('127.0.0.1','localhost')] and (
            self.headers.get('Origin', 'http://' + host) == 'http://' + host)

    def do_GET(self):
        path = urlsplit(self.path).path
        if not self.allowed() or path not in FILES:
            return self.respond(404, b'{}')
        name, mime = FILES[path]
        self.respond(200, (BASE / 'web' / name).read_bytes(), mime)

    def do_POST(self):
        if not self.allowed() or not self.path.startswith('/api/') or self.headers.get('X-LoginWatch') != '1':
            return self.respond(403, b'{}')
        try:
            length = int(self.headers.get('Content-Length', '-1'))
            if not 0 < length <= 6*1024*1024:
                raise ValueError('请求过大或为空')
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError('请求格式错误')
            response = self.server.store.request(self.path[5:], body)
            self.respond(200, encode(response))
        except (csv.Error, UnicodeError, RecursionError):
            self.respond(400, encode(dict(error='请检查文件编码、引号和字段长度')))
        except ValueError as exc:
            self.respond(400, encode(dict(error=str(exc))))
        except sqlite3.Error:
            self.respond(500, encode(dict(error='数据库读写失败，请检查权限或稍后重试')))


def create(port=8765, file=BASE/'data'/'loginwatch.sqlite'):
    http = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    http.store = Store(file)
    return http


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true')
    args = parser.parse_args()
    with create(args.port) as http:
        url = f'http://127.0.0.1:{http.server_port}/'
        print('LoginWatch', url, flush=True)
        if args.open:
            threading.Timer(.3, webbrowser.open, args=(url,)).start()
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
