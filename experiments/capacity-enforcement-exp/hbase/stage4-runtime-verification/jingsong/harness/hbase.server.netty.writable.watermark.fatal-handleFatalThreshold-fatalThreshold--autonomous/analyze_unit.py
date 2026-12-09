#!/usr/bin/env python3
"""Order 49 unit-tier analysis (B2f/B2g as amended A1-A8). Input: lines.txt grepped from the surefire -output.txt
(O49U/O49S/O49P/O49R/O49E/O49MARK lines and the RpcServer/NettyRpcServer WARN/INFO lines).
Usage: analyze_unit.py <lines.txt> [run|instcheck]
Prints one PASS/FAIL line per band, then 'UNIT VERDICT: <row>'.
"""
import re
import sys

PARAMS = {
    'run': dict(N=128, F1=1048576, F4=4194304, ONLINE_FIRST=32),
    'instcheck': dict(N=24, F1=262144, F4=524288, ONLINE_FIRST=8),
}
R_LO, R_HI = 65600, 65700          # 65,550 B encoded response + 96 B Netty ChannelOutboundBuffer entry overhead = 65,646 (A6b)
STEP_SLACK = 2                     # call-id varint may add a byte per response (A6)
ARMS = ['off', 'f1m', 'f4m', 'ignored', 'valid-bp', 'online']


def parse(path):
    arms = {}
    cur = None
    for raw in open(path, errors='replace'):
        line = raw.rstrip('\n')
        m = re.match(r'^O49MARK (start|end) (\S+) epochms (\d+)$', line)
        if m:
            if m.group(1) == 'start':
                cur = m.group(2)
                arms[cur] = dict(u=None, samples=[], p=None, rej=0, err=0, warn_x=[], ignoring=0, updated=[])
            else:
                cur = None
            continue
        if cur is None:
            continue
        a = arms[cur]
        if line.startswith('O49U '):
            a['u'] = dict(kv.split('=', 1) for kv in line.split()[1:] if '=' in kv)
        elif line.startswith('O49S '):
            f = line.split()
            if len(f) == 5 and f[1] == cur and f[2].isdigit():
                a['samples'].append((int(f[2]), int(f[3]), int(f[4])))
            else:
                a['err'] += 1
        elif line.startswith('O49P '):
            a['p'] = dict(kv.split('=', 1) for kv in line.split()[2:] if '=' in kv)
        elif line.startswith('O49R '):
            a['rej'] += 1
        elif line.startswith('O49E '):
            a['err'] += 1
        else:
            m = re.search(r'Closing connection because outbound buffer size of (\d+) exceeds fatal threshold of (\d+)', line)
            if m:
                a['warn_x'].append((int(m.group(1)), int(m.group(2))))
            elif re.search(r'Detected a hbase\.server\.netty\.writable\.watermark\.fatal value of \d+, which is lower than', line):
                a['ignoring'] += 1
            else:
                m = re.search(r'Updated netty outbound write buffer watermarks: low=(\S+), high=(\S+), fatal=(\S+)', line)
                if m:
                    a['updated'].append(m.group(3))
    return arms


def main():
    path = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'run'
    P = PARAMS[mode]
    N = P['N']
    arms = parse(path)
    res = []      # (arm, band, ok, detail, kind)  kind: valid | cap | ctrl | side

    def band(arm, name, ok, detail, kind):
        res.append((arm, name, bool(ok), detail, kind))

    for arm in ARMS:
        a = arms.get(arm)
        if a is None or a['u'] is None:
            band(arm, 'arm present with summary line', False, 'missing', 'valid')
            continue
        u = a['u']
        s = [x[1] for x in sorted(a['samples'])]
        opens = [x[2] for x in sorted(a['samples'])]
        idx_ok = [x[0] for x in sorted(a['samples'])] == list(range(len(s)))
        nS = int(u.get('nSamples', -1))
        band(arm, 'validity: samples parsed = nSamples, contiguous', idx_ok and nS == len(s) and a['err'] == 0,
             'parsed=%d nSamples=%d errs=%d' % (len(s), nS, a['err']), 'valid')
        band(arm, 'validity: gate not timed out, no dispatch rejection, all N dispatched',
             u.get('gateTimedOut') == 'false' and a['rej'] == 0 and int(u.get('dispatched', -1)) == N,
             'gateTimedOut=%s rej=%d dispatched=%s' % (u.get('gateTimedOut'), a['rej'], u.get('dispatched')), 'valid')
        if not s:
            band(arm, 'validity: at least one sample', False, 'no samples', 'valid')
            continue
        R = s[0]
        band(arm, 'validity: R = samples[0] in [%d,%d]' % (R_LO, R_HI), R_LO <= R <= R_HI, 'R=%d' % R, 'valid')
        steps_ok = True
        for i in range(1, len(s)):
            if s[i] == 0:
                break
            if not (R <= s[i] - s[i - 1] <= R + STEP_SLACK):
                steps_ok = False
        band(arm, 'validity: each open write adds one response (step in [R, R+2])', steps_ok, '', 'valid')
        cdelta = int(u.get('counterDelta', -99))
        done = int(u.get('doneBeforeStop', -1))
        if arm in ('off', 'ignored'):
            F = P['F1'] if arm == 'ignored' else 0
            band(arm, 'effective F = 0', u.get('effFstart') == '0' and u.get('effFend') == '0',
                 'effFstart=%s effFend=%s' % (u.get('effFstart'), u.get('effFend')), 'ctrl')
            band(arm, 'growth: nSamples = N, no zero, all open', len(s) == N and 0 not in s and all(o == 1 for o in opens),
                 'nSamples=%d zeros=%d' % (len(s), s.count(0)), 'ctrl')
            band(arm, 'growth: max pending in [N*R, N*(R+2)]', N * R <= max(s) <= N * (R + STEP_SLACK),
                 'max=%d N*R=%d' % (max(s), N * R), 'ctrl')
            band(arm, 'no close: counterDelta = 0 and no close WARN', cdelta == 0 and not a['warn_x'],
                 'counterDelta=%d warns=%d' % (cdelta, len(a['warn_x'])), 'ctrl')
            band(arm, 'no release while held: doneBeforeStop = 0', done == 0, 'done=%d' % done, 'ctrl')
            if arm == 'ignored':
                band(arm, 'line-254 WARN (ignoring) logged in arm', a['ignoring'] >= 1, 'ignoring=%d' % a['ignoring'], 'ctrl')
            continue
        # capped arms: f1m f4m valid-bp online
        F = P['F4'] if arm == 'f4m' else P['F1']
        effend = u.get('effFend')
        band(arm, 'effective F = %d at the closing write' % F, effend == str(F), 'effFend=%s' % effend, 'cap')
        # k = first index whose pending >= F (pending after k+1 writes)
        k = None
        if arm == 'online':
            # phase 1 ran with F disabled; the first write after the change must find pending = ONLINE_FIRST*R >= F
            k = P['ONLINE_FIRST'] - 1 if len(s) >= P['ONLINE_FIRST'] and s[P['ONLINE_FIRST'] - 1] >= F else None
        else:
            for i, v in enumerate(s):
                if v >= F:
                    k = i
                    break
        if k is None:
            band(arm, 'CAP: limit reached (some sample >= F at the expected write)', False, 'max=%d F=%d' % (max(s), F), 'cap')
            band(arm, 'CAP: no write passes once pending >= F', True, 'never reached', 'cap')
            continue
        peak = s[k]
        if arm == 'online':
            OF = P['ONLINE_FIRST']
            band(arm, 'CAP: peak pending = the pre-change pending in [OF*R, OF*(R+2)] (no write after the change passed)',
                 OF * R <= peak <= OF * (R + STEP_SLACK) and max(s) == peak, 'peak=%d max=%d OF*R=%d' % (peak, max(s), OF * R), 'cap')
        else:
            band(arm, 'CAP: peak pending in [F, F+R+2]', F <= max(s) <= F + R + STEP_SLACK and max(s) == peak,
                 'peak=%d max=%d F=%d F+R=%d' % (peak, max(s), F, F + R), 'cap')
        nxt_ok = (len(s) == k + 2 and s[k + 1] == 0 and opens[k + 1] == 0)
        band(arm, 'CAP: the next write closes (sample k+1 = 0, closed) and no further write (nSamples = k+2)', nxt_ok,
             'k=%d nSamples=%d next=%s' % (k, len(s), s[k + 1] if len(s) > k + 1 else None), 'cap')
        band(arm, 'CAP: below F every write passed (all samples up to k open; for online, all pre-change writes)',
             all(o == 1 for o in opens[:k + 1]) and (arm == 'online' or k == 0 or s[k - 1] < F), 'k=%d' % k, 'cap')
        if arm == 'online':
            pre = P['ONLINE_FIRST']
            band(arm, 'online: change applied after %d writes (k = %d)' % (pre, pre - 1), k == pre - 1 and u.get('effFstart') == '0',
                 'k=%d effFstart=%s' % (k, u.get('effFstart')), 'cap')
            pp = a['p'] or {}
            band(arm, 'online: probe after the change, before any write: pending = peak and channel open',
                 pp.get('probePending') == str(peak) and pp.get('probeOpen') == '1',
                 'probe=%s open=%s' % (pp.get('probePending'), pp.get('probeOpen')), 'cap')
            band(arm, 'online: "Updated ... fatal=%d" logged' % F, str(F) in a['updated'], 'updated=%s' % a['updated'], 'cap')
        band(arm, 'DISALLOW: counterDelta = 1 and one close WARN with X = peak, threshold = F',
             cdelta == 1 and len(a['warn_x']) == 1 and a['warn_x'][0] == (peak, F),
             'counterDelta=%d warns=%s' % (cdelta, a['warn_x']), 'cap')
        band(arm, 'RELEASE: done() ran for every written response (doneBeforeStop = nSamples)', done == len(s),
             'done=%d nSamples=%d' % (done, len(s)), 'cap')
        band(arm, 'RELEASE: connection gone (openConnsAfter = 0)', u.get('openConnsAfter') == '0',
             'openConnsAfter=%s' % u.get('openConnsAfter'), 'cap')

    for r in res:
        print('%-4s %-9s %-95s %s' % ('PASS' if r[2] else 'FAIL', r[0], r[1], r[3]))
    fails = [r for r in res if not r[2]]
    valid_fail = [r for r in fails if r[4] == 'valid' or (r[0] == 'off' and r[4] == 'ctrl')]
    cap_core = ('CAP:', 'DISALLOW:', 'RELEASE:')
    cap_fail = [r for r in fails if r[4] == 'cap' and r[1].startswith(cap_core)]
    ign_capped = [r for r in fails if r[0] == 'ignored' and r[4] == 'ctrl']
    other = [r for r in fails if r not in valid_fail and r not in cap_fail and r not in ign_capped]
    if valid_fail:
        verdict = 'Not confirmed (workload broken or invalid arm: B2g row 3)'
    elif cap_fail or ign_capped:
        verdict = 'Refuted (B2g row 2%s)' % (' / row 4: ignored arm capped' if ign_capped else '')
    elif other:
        verdict = 'Partial (a non-core band missed)'
    else:
        verdict = 'Confirmed — caps (B2g row 1)'
    print('BANDS: %d pass, %d fail' % (len(res) - len(fails), len(fails)))
    print('UNIT VERDICT: ' + verdict)


if __name__ == '__main__':
    main()
