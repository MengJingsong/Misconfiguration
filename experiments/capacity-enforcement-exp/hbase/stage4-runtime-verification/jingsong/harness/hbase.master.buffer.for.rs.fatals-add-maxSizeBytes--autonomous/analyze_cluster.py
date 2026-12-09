#!/usr/bin/env python3
"""Order 60, cluster tier (B3) frozen analysis. Usage: analyze_cluster.py <label-dir> [control-arm-name]
<label-dir> holds one sub-directory per arm written by cluster-run.sh (arm.txt, conf.xml, sender.log, sender.rc,
live-base.json, live-held.json, dump-summary.txt, warn-count.txt). The arm with the largest cap (or the one named)
is the no-bind control. Predictions come from an exact simulation of MemoryBoundedLogMessageBuffer.add
(MemoryBoundedLogMessageBuffer.java:52-62) over the sender's sequence: one warm-up report (E_w = 48 + 100) and
n flood reports (E = 1,000,040 + 100). Prints one line per band and 'VERDICT <row>' per arm and for the tier:
  Confirmed | Refuted | Not confirmed | Partial
Allowances (frozen, A-amendment): A_B = 4 MiB on delta [B, A_T = 8 MiB on delta live Total (histogram, TLAB-free).
"""
import json, os, re, sys

MIB = 1 << 20
A_B, A_T = 4 * MIB, 8 * MIB
DEFAULT_CAP = 1048576
E_W, E = 148, 1000140
HEAP_PER = 1000104               # [B(16 + 1,000,040) + LogMessage 24 + LinkedList$Node 24
B_PER = 1000056                  # the [B alone
WARM_B = 64                      # [B of the 48-byte warm-up message (16 + 48)
LM = 'org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage'
KEY = 'hbase.master.buffer.for.rs.fatals'


def simulate(cap, n):
    """Exact replay of add(): returns (flood messages kept, warm-up kept, max usage after any add)."""
    msgs, usage, mx = [], 0, 0
    for e in [E_W] + [E] * n:
        usage += e
        msgs.append(e)
        while usage > cap:
            usage -= msgs.pop(0)
        mx = max(mx, usage)
    warm = 1 if (msgs and msgs[0] == E_W) else 0
    return len(msgs) - warm, warm, mx


def read(path):
    try:
        return open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return None


def kv(text):
    return dict(re.findall(r'(\w+)=(\S+)', text or ''))


def live(path):
    t = read(path)
    try:
        j = json.loads(t)
        return j if 'live_bytes' in j else None
    except (TypeError, ValueError):
        return None


def conf_value(xml):
    """Value of KEY in the /conf servlet XML, 'absent' if the key is not listed, None if the page is missing."""
    if not xml or '<configuration' not in xml:
        return None
    m = re.search(r'<name>' + re.escape(KEY) + r'</name>\s*<value>([^<]*)</value>', xml)
    return m.group(1) if m else 'absent'


def arm(d):
    out, missing, refute = [], [], []
    a = kv(read(os.path.join(d, 'arm.txt')))
    name, capS, n = a.get('arm', os.path.basename(d)), a.get('cap'), int(a.get('reports', '0'))
    cap = DEFAULT_CAP if capS == 'unset' else int(capS)
    k, w, mx = simulate(cap, n)

    def band(nm, ok, val, want, validity=False):
        st = 'NA' if ok is None else ('PASS' if ok else 'FAIL')
        out.append((nm, st, val, want, validity))
        if ok is None:
            missing.append(nm)
        return ok

    # validity
    cv = conf_value(read(os.path.join(d, 'conf.xml')))
    band('V /conf value', None if cv is None else (cv == ('absent' if capS == 'unset' else capS)), cv,
         'absent' if capS == 'unset' else capS, True)
    s = kv(' '.join(l for l in (read(os.path.join(d, 'sender.log')) or '').splitlines() if l.startswith('FLOOD ')))
    rc = kv(read(os.path.join(d, 'sender.rc'))).get('sender_rc')
    band('V sender sent=n errors=0 rc=0', None if 'sent' not in s or rc is None else
         (s.get('sent') == str(n) and s.get('errors') == '0' and rc == '0'), '%s/%s/%s' % (s.get('sent'), s.get('errors'), rc),
         '%d/0/0' % n, True)
    wc = (read(os.path.join(d, 'warn-count.txt')) or '').strip()
    band('V master WARN lines == n', None if not wc.isdigit() else int(wc) == n, wc, n, True)
    b, h = live(os.path.join(d, 'live-base.json')), live(os.path.join(d, 'live-held.json'))
    lm = lambda j: (j.get('classes', {}).get(LM, {}).get('instances') if j else None)
    band('V warm-up report in buffer at baseline (LogMessage == 1)', None if b is None else lm(b) == 1, lm(b), 1, True)
    ds = kv(read(os.path.join(d, 'dump-summary.txt')))
    band('V /dump section found and closed', None if not ds else (ds.get('section') == 'found' and ds.get('section_closed') == 'yes'),
         '%s/%s' % (ds.get('section'), ds.get('section_closed')), 'found/yes', True)
    # bands
    band('K1 held LogMessage instances == kept (flood + warm-up)', None if h is None else lm(h) == k + w, lm(h), k + w)
    fh, wh, il = ds.get('fake_headers'), ds.get('warmup_headers'), ds.get('index_lines')
    band('K2 /dump fake headers == index lines == kept flood; warm-up headers', None if fh is None or il is None or wh is None
         else (int(fh) == k and int(il) == k and int(wh) == w), '%s/%s/%s' % (fh, il, wh), '%d/%d/%d' % (k, k, w))
    if k > 0:
        mi, ma, co = ds.get('min_index'), ds.get('max_index'), ds.get('contiguous')
        band('K3 /dump FIFO: indices n-k..n-1 contiguous', None if mi is None or ma is None else
             (mi == str(n - k) and ma == str(n - 1) and co == 'yes'), '%s..%s %s' % (mi, ma, co), '%d..%d yes' % (n - k, n - 1))
    dB = dT = None
    if b and h:
        try:
            dB = h['classes']['[B']['bytes'] - b['classes']['[B']['bytes']
        except (KeyError, TypeError):
            dB = None
        dT = h['live_bytes'] - b['live_bytes']
    wB = k * HEAP_PER - (0 if w else WARM_B + 48)
    eB = k * B_PER - (0 if w else WARM_B)
    band('H1 delta [B == k*1000056 +- 4 MiB', None if dB is None else abs(dB - eB) <= A_B, dB, '%d +- %d' % (eB, A_B))
    band('H2 delta live Total == k*1000104 +- 8 MiB', None if dT is None else abs(dT - wB) <= A_T, dT, '%d +- %d' % (wB, A_T))
    # refuting readings (claim wrong)
    binding = (n * E + E_W) > cap
    if h is not None and lm(h) is not None and lm(h) > k + w:
        refute.append('%s retained %d LogMessages > %d allowed by the cap' % (name, lm(h), k + w))
    if fh is not None and int(fh) > k:
        refute.append('%s /dump shows %s flood messages > %d' % (name, fh, k))
    if binding and dT is not None and dT > cap + A_T:
        refute.append('%s retained heap delta %d > C + 8 MiB' % (name, dT))
    return {'name': name, 'cap': cap, 'n': n, 'k': k, 'w': w, 'binding': binding, 'bands': out,
            'missing': missing, 'refute': refute, 'dT': dT, 'held_lm': lm(h)}


def main(argv):
    root = argv[1]
    arms = [arm(os.path.join(root, x)) for x in sorted(os.listdir(root))
            if os.path.isfile(os.path.join(root, x, 'arm.txt'))]
    if not arms:
        print('VERDICT Not confirmed (no arms)')
        return 0
    ctl = [a for a in arms if a['name'] == argv[2]][0] if len(argv) > 2 else max(arms, key=lambda a: a['cap'])
    refute, missing, fails = [], [], []
    for a in arms:
        print('== arm %s cap=%d n=%d predicted flood kept=%d warm-up kept=%d binding=%s%s' % (
            a['name'], a['cap'], a['n'], a['k'], a['w'], a['binding'], ' (control)' if a is ctl else ''))
        for b in a['bands']:
            print('%-4s %-62s value=%s want=%s' % (b[1], b[0], b[2], b[3]))
            if b[1] == 'FAIL' and b[4]:
                missing.append('%s %s (validity)' % (a['name'], b[0]))
            elif b[1] == 'FAIL':
                fails.append('%s %s' % (a['name'], b[0]))
        missing += ['%s %s' % (a['name'], m) for m in a['missing']]
        refute += a['refute']
    # key not applied: a binding arm retains as much as the control
    for a in arms:
        if a is not ctl and a['binding'] and ctl['held_lm'] is not None and a['held_lm'] is not None \
                and ctl['n'] == a['n'] and a['held_lm'] >= ctl['held_lm']:
            refute.append('%s retains as much as the control (key not applied)' % a['name'])
    ctl_ok = (not ctl['binding']) and ctl['dT'] is not None and ctl['dT'] >= ctl['k'] * HEAP_PER - A_T
    print('CONTROL %s grows: %s (delta Total %s >= %d)' % (ctl['name'], ctl_ok, ctl['dT'], ctl['k'] * HEAP_PER - A_T))
    if refute:
        v = 'Refuted'
    elif missing or not ctl_ok:
        v = 'Not confirmed'
    elif fails:
        v = 'Partial'
    else:
        v = 'Confirmed'
    print('REFUTE ' + ('; '.join(refute) if refute else 'none'))
    print('MISSING/INVALID ' + ('; '.join(missing) if missing else 'none'))
    print('FAILED ' + ('; '.join(fails) if fails else 'none'))
    print('VERDICT ' + v)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
