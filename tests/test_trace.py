from pathlib import Path
import tempfile
import unittest
from analysis_engine import analyze
from trace_events import address,select,same_user


class Trace(unittest.TestCase):
    def test_old_csv(self):
        r=analyze(Path('samples/demo.csv').read_text())
        a,rows,*_=select(r,dict(line=8,alert=1))
        self.assertEqual(len(rows),6)
        self.assertEqual(rows[-1]['relation'],'起点')
        self.assertFalse(same_user(dict(account='A\\x'),dict(account='B\\x')))
        self.assertFalse(same_user(dict(account='x',sid='a'),dict(account='x',sid='b')))

    def test_ip(self):
        self.assertEqual(address('::ffff:10.1.1.1')['type'],'内网')
        self.assertEqual(address('192.0.2.1')['attribution'],'不适用')
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'ip.csv'
            path.write_text('network,region,asn,organization,version\n8.8.8.0/24,test,AS1,sample,v1')
            self.assertIn('AS1',address('8.8.8.8',path)['attribution'])
from trace_engine import correlate,example,investigate,parse_related


class SessionTests(unittest.TestCase):
    def test_boundaries(self):
        report,ctx=example()
        anchor=report['events'][-1]
        self.assertEqual([e['relation'] for e in correlate(anchor,ctx,True,False)],['同会话','排除','同会话'])
        self.assertEqual(correlate(anchor,ctx,False,False)[0]['relation'],'待核实')
        self.assertEqual(correlate(anchor,ctx,True,True)[0]['relation'],'待核实')
        self.assertFalse(correlate(anchor,[dict(ctx[0],host='other')],True,False))
        after=dict(ctx[0],line=5040,time='2026-01-26T14:19:00Z')
        self.assertEqual(correlate(anchor,ctx+[after],True,False)[-1]['relation'],'排除')
        target=dict(ctx[1],target='0x72f')
        self.assertIn('目标上下文',correlate(anchor,[target],True,False)[0]['reason'])

    def test_gap(self):
        report,ctx=example()
        def denied(*args):
            raise PermissionError()
        result=investigate(dict(id=-1,report=report),dict(line=5015),reader=denied)
        self.assertEqual(len(result['events']),6)
        self.assertTrue(result['gaps'])

    def test_process(self):
        item=parse_related('<Event><System><EventID>4688</EventID><EventRecordID>23</EventRecordID><TimeCreated SystemTime="2026-01-01T10:00:00Z"/></System><EventData><Data Name="NewProcessName">C:/personal/test.exe</Data><Data Name="CommandLine">secret</Data></EventData></Event>')
        self.assertEqual(item['process'],'test.exe')
        self.assertNotIn('secret',str(item))
