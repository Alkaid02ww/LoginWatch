import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from server import Store


class Storage(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file = Path(temp.name)/'test.sqlite'
        self.db = Store(self.file)

    def test_restart(self):
        data = self.db.request('import', dict(name='demo.csv', source=Path('samples/demo.csv').read_text()))
        self.db.request('review',dict(id=data['id'],alert=1,value=True))
        new = Store(self.file).request('load',{})
        self.assertTrue(new['report']['alerts'][0]['reviewed'])
        self.assertEqual(new['report']['summary']['valid'],8)
        copy = self.db.request('rules',dict(id=new['id'],rules=dict(new['report']['rules'],count=6)))
        self.assertFalse(copy['report']['alerts'])
        self.assertEqual(len(copy['history']),3)
        self.db.request('delete',dict(id=copy['id']))
        self.assertEqual(self.db.request('load',{})['id'],new['id'])

    def test_bad_requests(self):
        for action,body in [('delete',dict(id=1)),('review',dict(alert=-1)),('rules',{}),
                            ('import',dict(name='x.csv',source='bad')),('load',dict(id=123))]:
            with self.assertRaises(ValueError):
                self.db.request(action,body)
        self.assertEqual(len(self.db.request('load',{})['history']),1)
