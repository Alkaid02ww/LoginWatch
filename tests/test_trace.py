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
