import unittest
from pathlib import Path

from analysis_engine import analyze, DEFAULTS, validate

HEADER = 'timestamp,account,source_ip,result\n'


def row(second, user='a', ip=1, result='failure', hour=10):
    return f'2026-01-02T{hour:02}:{second//60:02}:{second%60:02}Z,{user},192.0.2.{ip},{result}\n'


def check(*rows):
    return analyze(HEADER + ''.join(rows))['alerts']


class AnalysisTests(unittest.TestCase):
    def test_sample(self):
        report = analyze(Path('samples/demo.csv').read_text())
        self.assertEqual(report['summary'], dict(valid=8, invalid=1, success=2, failure=6, alerts=1))
        self.assertEqual(report['errors'][0]['line'], 10)
        self.assertEqual(report['alerts'][0]['evidence'], list(range(3, 9)))

    def test_windows(self):
        r = analyze(Path('samples/windows.csv').read_text())
        self.assertEqual(r['summary']['success'], 1)
        self.assertEqual(r['errors'][0]['reason'], '缺少来源 IP')

    def test_threshold(self):
        self.assertFalse(check(row(0)*4))
        self.assertFalse(check(row(0)*4, row(301)))
        self.assertEqual(check(row(300), row(0)*4)[0]['evidence'], [3,4,5,6,2])
        self.assertEqual(check(row(0)*6)[0]['failures'], 6)
        self.assertEqual(len(check(row(0)*6)), 1)
        self.assertEqual(len(check(row(0)*5, row(301)*5)), 2)

    def test_success(self):
        for t, level in [(600,'高'),(601,'中')]:
            self.assertEqual(check(row(0)*5, row(t,result='success'))[0]['level'], level)
        self.assertFalse(check(row(0)*3, row(1,result='success'), row(2)*3))

    def test_groups(self):
        self.assertFalse(check(row(0)*3,row(0,'b')*3,row(0,ip=2)*3))
        self.assertEqual(check(*(row(0, str(i)) for i in range(5)))[0]['rule'],'R004')
        self.assertEqual(check(*(row(0, ip=i) for i in range(5)))[0]['rule'],'R005')

    def test_night(self):
        source = HEADER + row(0, result='success', hour=1)
        self.assertEqual(analyze(source)['alerts'][0]['rule'],'R003')
        self.assertFalse(analyze(source,dict(DEFAULTS,night=False))['alerts'])

    def test_invalid(self):
        for source in ['', HEADER, 'timestamp\n', HEADER + row(0,ip=400), HEADER + row(0,'')]:
            with self.assertRaises(ValueError):
                analyze(source)
        for count in [True,0,51,3.5]:
            with self.assertRaises(ValueError):
                validate(dict(DEFAULTS,count=count))
