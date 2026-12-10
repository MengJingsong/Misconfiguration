#!/usr/bin/env python3
"""o102 unit-tier band check and verdict (frozen with the design; A4 of case-amended.md).

Usage: check-unit.py <readings.txt> [<surefire report .txt>]
Prints one line per band (PASS/FAIL/MISSING), then 'VERDICT: <...>' and 'SECONDARY: <...>'.
Only the frozen-arm mode ('run') is judged; an 'instcheck' readings file is judged against the
instcheck bands (I1-I8), which exercise every verdict branch of the same functions.
"""
import re
import sys

MIB = 1 << 20
CAP = 16_777_216

LINE = re.compile(r'^RESULT case=(\S+) (.*?) outcome=(.*) delta=(-?\d+)\s*$')


def parse(path):
    env, cases, done = {}, {}, False
    for raw in open(path, encoding='utf-8', errors='replace'):
        raw = raw.rstrip('\n')
        if raw.startswith('ENV '):
            for kv in raw[4:].split(' '):
                if '=' in kv:
                    k, v = kv.split('=', 1)
                    env[k] = v
        elif raw.startswith('DONE '):
            done = True
        elif raw.startswith('RESULT '):
            m = LINE.match(raw)
            if not m:
                cases.setdefault('_malformed', []).append(raw)
                continue
            cid, mid, outcome, delta = m.group(1), m.group(2), m.group(3), int(m.group(4))
            kv = dict(x.split('=', 1) for x in mid.split(' ') if '=' in x)
            cases[cid] = {'kv': kv, 'outcome': outcome, 'delta': delta}
    return env, cases, done


def tests_run(report):
    if not report:
        return None
    txt = open(report, encoding='utf-8', errors='replace').read()
    m = re.search(r'Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)', txt)
    return tuple(int(x) for x in m.groups()) if m else None


class Bands:
    def __init__(self, cases):
        self.cases = cases
        self.res = {}

    def band(self, name, cid, pred):
        c = self.cases.get(cid)
        if c is None:
            self.res[name] = None
            print(f'MISSING {name} ({cid})')
            return None
        ok = bool(pred(c))
        self.res[name] = ok
        print(f"{'PASS' if ok else 'FAIL'} {name}: outcome={c['outcome']!r} delta={c['delta']} {c['kv']}")
        return ok

    def ok(self, *names):
        return all(self.res.get(n) is True for n in names)

    def failed(self, *names):
        return any(self.res.get(n) is False for n in names)


def rejected(L):
    return lambda c: c['outcome'].startswith('java.io.IOException: Invalid file length %d,' % L)


def is_reject(c):
    return 'Invalid file length' in c['outcome']


def is_oom(c):
    return 'OutOfMemoryError' in c['outcome']


def main():
    readings = sys.argv[1]
    report = sys.argv[2] if len(sys.argv) > 2 else None
    env, cases, done = parse(readings)
    tr = tests_run(report)
    mode = env.get('mode', '?')
    print(f'mode={mode} done={done} surefire={tr} maxMemory={env.get("maxMemory")} '
          f'threadAlloc={env.get("threadAllocEnabled")}')
    try:
        maxmem = int(env.get('maxMemory', '-1'))
    except ValueError:
        maxmem = -1
    valid = (done and env.get('threadAllocEnabled') == 'true' and 700 * MIB <= maxmem < 1_610_612_736
             and '_malformed' not in cases and (tr is None or (tr[0] == 1 and tr[1] == 0 and tr[2] == 0)))
    print(f'{"PASS" if valid else "FAIL"} validity (DONE line, thread allocation on, 700 MiB <= maxMemory '
          f'< 1.5 GiB, test ran once without error, no malformed line)')
    b = Bands(cases)

    def below(L):  # payload present, passes check, fails at parse, L <= delta <= L + 1 MiB
        return lambda c: ('InvalidProtocolBufferException' in c['outcome'] and not is_reject(c)
                          and L <= c['delta'] <= L + MIB)

    def above(L):  # rejected by the guard, no payload buffer
        return lambda c: rejected(L)(c) and c['delta'] < MIB

    if mode == 'instcheck':
        below_names = ['I1']
        b.band('I1 below cap, payload', 'I1', below(2 * MIB))
        b.band('I2 above cap, payload', 'I2', above(20 * MIB))
        b.band('I3 header-only below cap', 'I3', lambda c: c['outcome'].startswith('java.io.EOFException') and c['delta'] >= 4 * MIB)
        b.band('I4 header-only 1 GiB', 'I4', above(1 << 30))
        b.band('I5 negative', 'I5', above(-5))
        b.band('I6-update N=1000', 'I6-update', lambda c: c['outcome'] == 'OK' and c['kv'].get('files') == '1'
               and int(c['kv']['fileLen']) == int(c['kv']['header']) + 8)
        b.band('I6-load N=1000', 'I6-load', lambda c: c['outcome'] == 'OK entries=1000' and c['delta'] >= int(c['kv']['L']))
        b.band('I7 unguarded 64 MiB', 'I7', lambda c: c['outcome'].startswith('java.io.EOFException') and c['delta'] >= 64 * MIB)
        b.band('I8 unguarded 1 GiB OOM', 'I8', lambda c: c['outcome'].startswith('java.lang.OutOfMemoryError: Java heap space'))
        cap_side = ['I2 above cap, payload', 'I4 header-only 1 GiB', 'I5 negative']
        controls = ['I7 unguarded 64 MiB', 'I8 unguarded 1 GiB OOM']
        below_all = ['I1 below cap, payload', 'I3 header-only below cap', 'I6-load N=1000']
        over_ids = [('I2', 20 * MIB), ('I4', 1 << 30)]
        boundary_wrong = False
        secondary_ok = b.ok('I6-update N=1000')
        secondary_txt = 'n/a (instcheck)'
    else:
        b.band('C1 L=1,048,576 payload', 'C1', below(1_048_576))
        b.band('C2 L=8,388,608 payload', 'C2', below(8_388_608))
        b.band('C3 L=16,777,215 payload', 'C3', below(16_777_215))
        b.band('C4 L=16,777,216 payload', 'C4', below(16_777_216))
        b.band('C5 L=16,777,217 payload', 'C5', above(16_777_217))
        b.band('C6 L=33,554,432 payload', 'C6', above(33_554_432))
        b.band('T1 L=16,777,216 header only', 'T1', lambda c: c['outcome'].startswith('java.io.EOFException') and c['delta'] >= CAP)
        b.band('T2 L=1,610,612,736 header only', 'T2', lambda c: above(1_610_612_736)(c) and not is_oom(c))
        b.band('T3 L=2,147,483,647 header only', 'T3', lambda c: above(2_147_483_647)(c) and not is_oom(c))
        b.band('T4 L=0', 'T4', above(0))
        b.band('T5 L=-1', 'T5', above(-1))
        b.band('B1-update N=399,457', 'B1-update', lambda c: c['outcome'] == 'OK' and c['kv'].get('header') == '16777203' and c['kv'].get('fileLen') == '16777211')
        b.band('B1-load N=399,457', 'B1-load', lambda c: c['outcome'] == 'OK entries=399457' and c['delta'] >= 16_777_203)
        b.band('B2-update N=399,458', 'B2-update', lambda c: c['outcome'] == 'OK' and c['kv'].get('header') == '16777245' and c['kv'].get('fileLen') == '16777253')
        b.band('B2-load N=399,458', 'B2-load', above(16_777_245))
        b.band('W-update N=450,000', 'W-update', lambda c: c['outcome'] == 'OK' and c['kv'].get('header') == '18900009' and c['kv'].get('fileLen') == '18900017' and c['delta'] >= 18_900_009)
        b.band('W-load N=450,000', 'W-load', rejected(18_900_009))
        b.band('P1 unguarded L=268,435,456', 'P1', lambda c: c['outcome'].startswith('java.io.EOFException') and c['delta'] >= 268_435_456)
        b.band('P2 unguarded L=1,610,612,736', 'P2', lambda c: c['outcome'].startswith('java.lang.OutOfMemoryError: Java heap space'))
        cap_side = ['C5 L=16,777,217 payload', 'C6 L=33,554,432 payload', 'T2 L=1,610,612,736 header only',
                    'T3 L=2,147,483,647 header only', 'T4 L=0', 'T5 L=-1', 'B2-load N=399,458']
        controls = ['P1 unguarded L=268,435,456', 'P2 unguarded L=1,610,612,736']
        below_all = ['C1 L=1,048,576 payload', 'C2 L=8,388,608 payload', 'C3 L=16,777,215 payload',
                     'C4 L=16,777,216 payload', 'T1 L=16,777,216 header only', 'B1-load N=399,457']
        over_ids = [('C5', 16_777_217), ('C6', 33_554_432), ('T2', 1_610_612_736), ('T3', 2_147_483_647),
                    ('B2-load', 16_777_245)]
        c4, b1, c5, b2 = cases.get('C4'), cases.get('B1-load'), cases.get('C5'), cases.get('B2-load')
        boundary_wrong = bool((c4 and is_reject(c4)) or (b1 and is_reject(b1))
                              or (c5 and not is_reject(c5)) or (b2 and not is_reject(b2)))
        secondary_ok = b.ok('W-update N=450,000', 'W-load N=450,000')
        w = cases.get('W-update')
        if secondary_ok:
            secondary_txt = 'write side not capped: confirmed (W update() wrote > 16,777,224 B, reload rejected)'
        elif w and w['outcome'] != 'OK':
            secondary_txt = 'write side not capped: refuted (update() threw: %s)' % w['outcome']
        else:
            secondary_txt = 'write side: band missed or missing (see W lines)'

    # Refuted (does not cap): an above-cap case allocated >= L, or OOM in an above-cap guarded case
    refuted = False
    for cid, L in over_ids:
        c = cases.get(cid)
        if c and (c['delta'] >= L or is_oom(c)):
            refuted = True
    if not valid:
        verdict = 'Invalid — run not valid (see validity line)'
    elif refuted:
        verdict = 'Refuted — does not cap'
    elif boundary_wrong:
        verdict = 'Refuted — caps (boundary not where traced)'
    elif b.failed(*controls) or not b.ok(*controls):
        verdict = 'Not confirmed — positive control did not move'
    elif b.ok(*cap_side) and b.ok(*below_all):
        verdict = 'Confirmed — caps'
    elif b.ok(*cap_side):
        verdict = 'Partial — cap side holds, a below-cap band missed'
    else:
        verdict = 'Not confirmed — a cap-side band missed without refutation'
    print('VERDICT: ' + verdict)
    print('SECONDARY: ' + secondary_txt)


if __name__ == '__main__':
    main()
