#!/usr/bin/env python3
"""Order 61 prediction model (frozen with A3/A5): an exact re-implementation of MemoryBoundedLogMessageBuffer.add
(rel/2.6.7 :52-62) plus the per-message JVM footprint (64-bit HotSpot, compressed oops, 8-byte alignment).

Message text = "fatal-load.example,1,1 reported a fatal error:\n" (47 chars) + payload; all ASCII, so UTF-8 bytes = chars.
estimate E = len + 100 (BASE_USAGE); footprint F = align8(16 + len) [byte[]] + 24 [LogMessage] + 24 [LinkedList$Node].
Big message: len 65,583 -> E 65,683, F 65,648. Warm-up message (1,024-char payload): len 1,071 -> E 1,171, F 1,136.
"""
import sys

PREFIX_LEN = 47
MiB = 1048576
WAVES, PER_WAVE, WARM_N = 8, 250, 64


def align8(n):
    return (n + 7) // 8 * 8


def msg(payload, tag):
    ln = PREFIX_LEN + payload
    return {'E': ln + 100, 'F': align8(16 + ln) + 48, 'tag': tag}


def simulate(limit, warm, waves=WAVES):
    """Returns list of dicts for wave 0..waves: count, usage, first, last, fp (retained footprint), maxusage."""
    buf, usage, out, maxu = [], 0, [], 0

    def add(m):
        nonlocal usage, maxu
        usage += m['E']
        buf.append(m)
        while usage > limit:
            r = buf.pop(0)
            usage -= r['E']
        maxu = max(maxu, usage)

    def snap(w, sent):
        out.append({'wave': w, 'sent': sent, 'count': len(buf), 'usage': usage,
                    'first': buf[0]['tag'] if buf else 'none', 'last': buf[-1]['tag'] if buf else 'none',
                    'fp': sum(m['F'] for m in buf), 'maxusage': maxu})
    if warm:
        for i in range(WARM_N):
            add(msg(1024, '#w%d#' % i))
    warm_state = (len(buf), usage, sum(m['F'] for m in buf))
    maxu = 0
    snap(0, 0)
    i = 0
    for w in range(1, waves + 1):
        for _ in range(PER_WAVE):
            add(msg(65536, '#%d#' % i))
            i += 1
        snap(w, i)
    for o in out:
        o['dfp'] = o['fp'] - out[0]['fp']
    return out, warm_state


def is_control(limit, warm, waves=WAVES):
    """A positive-control arm: the limit is above the whole workload's estimate, so nothing is evicted."""
    total = (WARM_N * msg(1024, '')['E'] if warm else 0) + waves * PER_WAVE * msg(65536, '')['E']
    return limit >= total


def edge():
    """B2c edge: 1 MiB buffer, 250 big reports, then one 2 MiB payload."""
    buf, usage = [], 0
    for i in range(PER_WAVE):
        m = msg(65536, '#e%d#' % i)
        usage += m['E']; buf.append(m)
        while usage > MiB:
            usage -= buf.pop(0)['E']
    before = (len(buf), usage)
    m = msg(2 * MiB, '#big#')
    usage += m['E']; buf.append(m)
    while usage > MiB:
        usage -= buf.pop(0)['E']
    return before, (len(buf), usage)


if __name__ == '__main__':
    for warm in (False, True):
        for L in (MiB, 16 * MiB, 256 * MiB) + ((4 * MiB,) if len(sys.argv) > 1 else ()):
            o, ws = simulate(L, warm)
            print('limit=%d warm=%s warm_state(count,usage,fp)=%s' % (L, warm, ws))
            for r in o:
                print('  w=%(wave)d sent=%(sent)d count=%(count)d usage=%(usage)d first=%(first)s last=%(last)s '
                      'fp=%(fp)d dfp=%(dfp)d maxusage=%(maxusage)d' % r)
    print('edge before/after (count,usage):', edge())
