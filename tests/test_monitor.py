import unittest
from monitor import Monitor, decode, SECURITY, SESSION


def event(i, code=4625):
    return decode(f"""<Event><System><EventID>{code}</EventID><EventRecordID>{i}</EventRecordID>
    <TimeCreated SystemTime="2026-01-01T10:00:{i:02}.0000000Z"/></System>
    <EventData><Data Name="TargetUserName">demo</Data><Data Name="IpAddress">::ffff:192.0.2.1</Data>
    </EventData></Event>""", SECURITY)


class LiveTests(unittest.TestCase):
    def test_poll(self):
        messages = []
        rows = [event(i) for i in range(1,5)]
        watch = Monitor(lambda prev:(SECURITY, len(rows), rows.copy(), 0), messages.append)
        watch.tick()
        rows.append(event(5))
        watch.tick()
        watch.tick()
        self.assertEqual(messages,[1])
        watch.snapshot('review', dict(alert=1,value=True,revision=3,session=watch.status['session']))
        watch.tick()
        self.assertTrue(watch.report['alerts'][0]['reviewed'])
        rows.append(event(6,4624))
        watch.tick()
        self.assertEqual(messages,[1,1])
        self.assertFalse(watch.report['alerts'][0]['reviewed'])
        self.assertEqual(watch.report['alerts'][0]['level'],'高')
        with self.assertRaises(ValueError):
            watch.snapshot('review',dict(alert=1,value=True,revision=3,session=watch.status['session']))

    def test_session(self):
        item = decode("""<Event><System><EventID>25</EventID><EventRecordID>123</EventRecordID>
        <TimeCreated SystemTime="2026-01-01T10:10:00Z"/></System>
        <UserData><EventXML><User>demo</User><Address>LOCAL</Address></EventXML></UserData></Event>""", SESSION)
        self.assertEqual(item['ip'],'本机')
        watch=Monitor(lambda _: (SESSION,1,[item],0))
        watch.tick()
        self.assertIsNone(watch.report['summary']['failure'])

    def test_recovery(self):
        watch=Monitor(lambda _: 1/0)
        watch.tick()
        self.assertTrue(watch.status['error'])
        watch.reader=lambda _: (SECURITY, 1, [], 0)
        watch.tick()
        self.assertFalse(watch.status['error'])
