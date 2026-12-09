#!/usr/bin/env python3
"""Known-answer inputs for analyze_unit.py (order 60). Usage: known_answer_unit.py <out-dir> <analyze_unit.py>
Writes one sub-directory per case (part1.txt, part2.txt), runs the analyzer on it and compares the VERDICT line.
Every input also carries an echoed, non-READING line with wrong numbers that the analyzer must ignore."""
import json, os, subprocess, sys

N, LM = 200000, 'org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage'


def live(label, total, b, lm, rc=0):
    j = {'pid': 1, 'live_bytes': total, 'classes': {LM: {'instances': lm, 'bytes': 24 * lm}, '[B': {'instances': 1, 'bytes': b}}}
    return 'READING LIVE label=%s rc=%d json=%s' % (label, rc, json.dumps(j))


def good():
    p1 = ['[INFO] echo: READING A cap=67108864 n=200000 count=99 usage=1 maxUsage=999999999 (echo, must be ignored)',
          live('warmup-1', 27000000, 21000000, 953), live('warmup-2', 27000000, 21000000, 953), 'READING WARMUP done']
    for cap in (10240, 1048576, 67108864):
        k = cap // 1100
        p1 += [live('a-%d-base' % cap, 5000000, 400000, 0),
               live('a-%d-held' % cap, 5000000 + k * 1064 + 300, 400000 + k * 1016, k),
               'READING A cap=%d n=%d count=%d usage=%d maxUsage=%d minUsageAfterFill=%d first=%08d:1000 last=%08d:1000'
               % (cap, N, k, k * 1100, k * 1100, k * 1100, N - k, N - 1)]
    p1 += ['READING A done', live('b-base', 5000000, 400000, 0), live('b-held', 5000064, 400000, 0),
           'READING B cap=67108864 len=73400320 count=0 usage=0']
    k = 1048576 // 3100
    p1 += [live('c-base', 5000000, 400000, 0), live('c-held', 5000000 + k * 3064, 400000 + k * 3016, k),
           'READING C cap=1048576 count=%d usage=%d maxUsage=%d bytesPerMsg=3000' % (k, k * 3100, k * 3100)]
    p1 += [live('d-base', 5000000, 400000, 0), live('d-held', 5000000 + N * 1040 + 32, 400000 + N * 1016, 0),
           'READING D n=%d count=%d' % (N, N), 'READING E cap=0 result=IllegalArgumentException']
    p2 = ['READING P2 conf=4194304 cap=4194304 countBefore=0 usageBefore=0',
          'READING P2 count=4 usage=4000560 maxUsage=4000560 first=00000016:1000040 last=00000019:1000040']
    return p1, p2


def sub(lines, prefix, new):
    return [new if l.startswith(prefix) else l for l in lines]


def cases():
    p1, p2 = good()
    yield 'pass', p1, p2, 'Confirmed'
    yield 'overshoot', sub(p1, 'READING A cap=67108864', 'READING A cap=67108864 n=200000 count=61009 usage=67109900 '
                           'maxUsage=67109900 minUsageAfterFill=67108800 first=00138991:1000 last=00199999:1000'), p2, 'Refuted'
    yield 'heap-understated', sub(p1, 'READING LIVE label=a-67108864-held',
                                  live('a-67108864-held', 5000000 + 67108864 + 5 * 1048576, 400000 + 61008 * 1016, 61008)), p2, 'Refuted'
    yield 'key-ignored', p1, sub(p2, 'READING P2 count=', 'READING P2 count=1 usage=1000140 maxUsage=1000140 '
                                 'first=00000019:1000040 last=00000019:1000040'), 'Refuted'
    yield 'missing-part2', p1, [], 'Not confirmed'
    yield 'malformed-live', sub(p1, 'READING LIVE label=d-held', 'READING LIVE label=d-held rc=1 json=Traceback'), p2, 'Not confirmed'
    yield 'control-flat', sub(p1, 'READING LIVE label=d-held', live('d-held', 5000000, 400000, 0)), p2, 'Not confirmed'
    yield 'fifo-off', sub(p1, 'READING A cap=1048576', 'READING A cap=1048576 n=200000 count=953 usage=1048300 '
                          'maxUsage=1048300 minUsageAfterFill=1048300 first=00000000:1000 last=00199999:1000'), p2, 'Partial'


def main(out, analyzer):
    ok = True
    for name, p1, p2, want in cases():
        d = os.path.join(out, name)
        os.makedirs(d, exist_ok=True)
        open(os.path.join(d, 'part1.txt'), 'w').write('\n'.join(p1) + '\n')
        if p2:
            open(os.path.join(d, 'part2.txt'), 'w').write('\n'.join(p2) + '\n')
        elif os.path.exists(os.path.join(d, 'part2.txt')):
            os.remove(os.path.join(d, 'part2.txt'))
        r = subprocess.run([sys.executable, analyzer, os.path.join(d, 'part1.txt'), os.path.join(d, 'part2.txt')],
                           capture_output=True, text=True)
        got = [l for l in r.stdout.splitlines() if l.startswith('VERDICT ')]
        got = got[-1][8:] if got else 'NONE'
        print('%-18s expected=%-14s actual=%-14s %s' % (name, want, got, 'OK' if got == want else 'MISMATCH'))
        ok &= got == want
    print('KA-UNIT ' + ('ALL OK' if ok else 'MISMATCH'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
