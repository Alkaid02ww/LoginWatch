"""Deterministic, synthetic activity on documentation-only networks."""
import random
from datetime import date, timedelta
from analysis_engine import STAMP, FIELDS


def sample():
    rand = random.Random(17)
    rows = [','.join(FIELDS)]
    users = ['alice', 'bob', 'tom', 'lisa', 'mia', 'chen', 'leo', 'ava']
    for i, volume in enumerate([704, 1023, 697, 1264, 1233, 943, 1100,
                                842, 1756, 1130, 1612, 2486, 1396, 1682]):
        day = date(2026, 1, 12) + timedelta(days=i)
        def write(sec, user, ip, result):
            rows.append(f'{day}T{sec//3600:02}:{sec//60%60:02}:{sec%60:02}Z,{user},192.0.2.{ip},{result}')
        for n in range(volume):
            j = rand.randrange(len(users))
            write(rand.randrange(6*3600, 86400), users[j], 101+j, 'success' if n%24 else 'failure')
        if i >= 7:
            for j in range(1 if i < 9 else 2):
                write(7800+j*7253, users[(i+j)%8], 30+j, 'success')
            for j in range(2 if i in (9,11,12,13) else 1):
                start = 49512 if j == 1 else 42123
                for k in range(5):
                    write(start+k*60, users[1-j], 36 if not j else 12, 'failure')
                if j and i != 9:
                    write(start+360, 'alice', 12, 'success')
    return '\n'.join(rows)
