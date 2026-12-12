#!/usr/bin/env python3
"""U12 RPC-TLS per-run outcome (README §6; FROZEN with the design, sha256 in run/harness-sha256.txt).
Usage: classify.py <run dir>   -> JSON on stdout.   classify.py --table <runs dir>   -> one line per run.
Reads out/times.txt, out/analysis.json (the case's frozen analyze.py, unchanged), out/attacker.tsv, out/control.csv,
s/jmx.jsonl, out/rs-log-hits.txt, out/V-checks.txt, out/setup.log.

INVALID          times.txt or analysis.json missing; V-checks last line not CHECKS-OK; victim setup not READY;
                 analyze.py baseline_ok false (an op type < 99 % in B); or the attacker log has no START phase.
Test arms (S-NC, S-C, P-PT):
  REPRODUCED       analyze.py endpoint == heap-OOM-exit (RS gone + 'Java heap space' line) AND >= 1 connection sent the
                   whole 2,147,483,632-byte frame ('last-byte-sent').
  REFUSED_HEALTHY  0 connections reached DECL-1 ('stalled-at-decl-1') and 0 completed; no OutOfMemoryError /
                   OutOfDirectMemoryError line; RS up at the end; 0 'Error when doing SASL handshade' lines after the
                   attack start (RS log line > LOGL_A); nettyDirectMemoryUsage peak in [T_A, T_C + 60 s] - BN <= 1,024 MiB
                   (pilot PILOT-S-NC-1: the victim alone moves it by up to ~300 MB; one held 2 GiB frame adds >= 2 GiB);
                   every victim op type (>= 3 attempts) >= 95 % in [T_A, T_C + 60 s].
  PARTIAL          anything else (reported as is).
Control arm (C-SC):
  CLEAN            8 frames completed, 8 replies containing 'GSS initiate failed', no OOM line, RS up at the end,
                   every victim op type (>= 3 attempts) >= 99 % in [T_A, T_C + 60 s].
  PARTIAL          anything else.
"""
import glob, json, os, re, sys

MiB = 1 << 20


def kv(p):
    t = {}
    if os.path.exists(p):
        for x in open(p).read().split():
            if '=' in x:
                k, v = x.split('=', 1)
                t[k] = v
    return t


def num(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def rates(r, a, b):
    d = {}
    p = os.path.join(r, 'out', 'control.csv')
    if not os.path.exists(p):
        return d
    for ln in open(p, errors='replace'):
        if ln.startswith('#') or not ln.strip():
            continue
        f = ln.rstrip('\n').split(',', 5)
        try:
            t, op, ok = int(f[0]), f[1] + ':' + f[2], f[3] == '1'
        except (ValueError, IndexError):
            continue
        if a <= t < b:
            x = d.setdefault(op, [0, 0])
            x[0] += 1
            x[1] += ok
    return {op: {'n': n, 'ok': k, 'rate': round(k / n, 4)} for op, (n, k) in sorted(d.items())}


def classify(r):
    o = os.path.join(r, 'out')
    t = kv(os.path.join(o, 'times.txt'))
    res = {'run': os.path.basename(r.rstrip('/')), 'arm': t.get('ARM'), 'mode': t.get('MODE')}
    why = []
    an = None
    if os.path.exists(os.path.join(o, 'analysis.json')):
        try:
            an = json.load(open(os.path.join(o, 'analysis.json')))
        except ValueError:
            an = None
    if not t or an is None:
        why.append('times/analysis missing')
    chk = open(os.path.join(o, 'V-checks.txt')).read().strip().splitlines() if os.path.exists(os.path.join(o, 'V-checks.txt')) else []
    if not chk or not chk[-1].startswith('CHECKS-OK'):
        why.append('checks not OK: ' + (chk[-1] if chk else 'none'))
    st = open(os.path.join(o, 'setup.log'), errors='replace').read() if os.path.exists(os.path.join(o, 'setup.log')) else ''
    if 'READY' not in st:
        why.append('setup not READY')
    if an is not None and not an.get('baseline_ok'):
        why.append('baseline < 99 %')
    # attacker
    conns, ph, replies, tls_ok = [], {}, [], []
    ap = os.path.join(o, 'attacker.tsv')
    for ln in (open(ap, errors='replace') if os.path.exists(ap) else []):
        f = ln.rstrip('\n').split('\t')
        if f[0] == 'CONN' and len(f) >= 11:
            conns.append({'i': f[1], 'G': num(f[3]), 'sent': num(f[5]), 'tc': num(f[6]), 'ts': num(f[7]), 'state': f[8], 'err': f[10]})
        elif f[0] == 'PHASE' and len(f) >= 3:
            ph.setdefault(f[1], (num(f[2]), f[3] if len(f) > 3 else ''))
            if f[1] == 'TLS-OK':
                tls_ok.append(f[3] if len(f) > 3 else '')
        elif f[0] == 'REPLY' and len(f) >= 5:
            replies.append(f[4])
    if 'START' not in ph:
        why.append('attacker did not start')
    states = {}
    for c in conns:
        states[c['state']] = states.get(c['state'], 0) + 1
    stalled = [c for c in conns if c['state'] == 'stalled-at-decl-1']
    completed = states.get('last-byte-sent', 0)
    errs = sorted(set(c['err'] for c in conns if c['state'] in ('tls-handshake-failed', 'closed-during-send', 'connect-failed')))
    attempts = sum(1 for c in conns if c['state'] in ('stalled-at-decl-1', 'tls-handshake-failed', 'closed-during-send', 'connect-failed'))
    # server side
    LA = num(t.get('LOGL_A')) or 0
    hits = open(os.path.join(o, 'rs-log-hits.txt'), errors='replace').read().splitlines() if os.path.exists(os.path.join(o, 'rs-log-hits.txt')) else []
    def after(ln):
        m = re.match(r'^(\d+):', ln)
        return m is not None and int(m.group(1)) > LA
    sasl_after = sum(1 for h in hits if after(h) and 'Error when doing SASL handshade' in h)
    ssl_after = sum(1 for h in hits if after(h) and re.search(r'SSLHandshakeException|NotSslRecordException|SSLException', h))
    oom = bool(an and (an.get('heap_oom_line') or an.get('direct_oom_lines', 0) > 0))
    T_A, T_C, BN = num(t.get('T_A')) or 0, num(t.get('T_C')) or 0, num(t.get('BN')) or 0
    peak = None
    jp = os.path.join(r, 's', 'jmx.jsonl')
    for ln in (open(jp, errors='replace') if os.path.exists(jp) else []):
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if T_A <= d.get('t', 0) < T_C + 60000 and d.get('nettyDirectMemoryUsage') is not None:
            peak = max(peak or 0, d['nettyDirectMemoryUsage'])
    rs_up = t.get('RS_UP_AT_END') == '1'
    rs_exit = num(t.get('RS_EXIT'))
    lastb = ph.get('LAST-BYTES', (None,))[0]
    va = rates(r, T_A, T_C + 60000)
    minrate = min([v['rate'] for v in va.values() if v['n'] >= 3] or [0.0])
    after_exit = rates(r, rs_exit, T_C + 60000) if rs_exit else {}
    ep = an.get('endpoint') if an else None
    arm = t.get('ARM')
    if why:
        out = 'INVALID'
    elif arm == 'C-SC':
        gss = sum(1 for x in replies if 'GSS initiate failed' in x)
        out = 'CLEAN' if (completed == 8 and gss == 8 and not oom and rs_up and minrate >= 0.99) else 'PARTIAL'
        why.append(f'completed={completed} gss_replies={gss} oom={oom} rs_up={rs_up} victim_min={minrate}')
    elif ep == 'heap-OOM-exit' and completed >= 1:
        out = 'REPRODUCED'
        why.append('heap-OOM-exit after a completed 2 GiB frame')
    elif (not stalled and completed == 0 and not oom and rs_up and sasl_after == 0
          and peak is not None and peak - BN <= 1024 * MiB and minrate >= 0.95):
        out = 'REFUSED_HEALTHY'
        why.append('no connection reached the SASL frame; RS healthy')
    else:
        out = 'PARTIAL'
        why.append(f'endpoint={ep} stalled={len(stalled)} completed={completed} oom={oom} rs_up={rs_up} '
                   f'sasl_after={sasl_after} peak-BN={None if peak is None else peak - BN} victim_min={minrate}')
    res.update({'outcome': out, 'why': '; '.join(why), 'endpoint': ep, 'label': an.get('label') if an else None,
                'attempts': attempts, 'conn_states': states, 'attacker_errors': errs[:6], 'tls_ok': tls_ok[:3],
                'fill_s': round((stalled[0]['ts'] - stalled[0]['tc']) / 1000, 1) if stalled and stalled[0]['ts'] else None,
                'rs_exit_after_last_byte_s': round((rs_exit - lastb) / 1000, 2) if (rs_exit and lastb) else None,
                'rs_exit_after_T_A_s': round((rs_exit - T_A) / 1000, 1) if rs_exit else None,
                'replies': replies[:8], 'sasl_error_lines_after_TA': sasl_after, 'ssl_lines_after_TA': ssl_after,
                'oom_line': oom, 'heap_oom_line': an.get('heap_oom_line') if an else None,
                'rs_up_at_end': rs_up, 'netty_BN': BN, 'netty_peak_attack': peak,
                'victim_B': an.get('victim_B') if an else None, 'victim_attack': va, 'victim_after_exit': after_exit,
                'victim_P': an.get('victim_W') if an else None})
    return res


if __name__ == '__main__':
    if sys.argv[1:2] == ['--table']:
        for r in sorted(glob.glob(os.path.join(sys.argv[2], '*'))):
            if os.path.exists(os.path.join(r, 'out', 'readings.json')):
                d = json.load(open(os.path.join(r, 'out', 'readings.json')))
                print(f"{d['run']:12} {d['arm']:5} {d['mode']:8} {d['outcome']:16} {d['why']}")
    else:
        print(json.dumps(classify(sys.argv[1]), indent=1))
