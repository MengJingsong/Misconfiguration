#!/usr/bin/env python3
"""Independent self-check of run 1 from the raw files (not from the results text).
Usage: python3 -I selfcheck.py <run1-dir>
Unit: compares run1/unit-{stock,patched}/readings.txt with B2f. Cluster: compares run1/cluster/*.csv
and aclload.log with B3f as amended 2026-11-25 (tolerances in the B3f amendment)."""
import os
import re
import sys

R = sys.argv[1]
bad = []


def chk(name, cond, detail):
    print(('OK   ' if cond else 'FAIL ') + name + ': ' + detail)
    if not cond:
        bad.append(name)


def kv(line):
    return dict(re.findall(r'(\w+)=(\S+)', line))


def unit(arm):
    lines = [l.strip()[len('READING '):] for l in open(os.path.join(R, 'unit-' + arm, 'readings.txt'))]
    recs = [(l, kv(l)) for l in lines]
    setup = [d for l, d in recs if d.get('part') == 'setup'][0]
    cap = int(setup['MAX_ENTRIES'])
    chk(arm + ' setup', setup['aclsEnabled'] == 'true' and cap == (32 if arm == 'stock' else 1024),
        'aclsEnabled=%s MAX_ENTRIES=%d' % (setup['aclsEnabled'], cap))
    for l, d in recs:
        if d.get('part') == '1':
            k = int(d['k'])
            acc = d['accepted'] == 'true'
            want = k + 4 <= cap
            if want:
                ok = acc and int(d['resultSize']) == k + 4
            else:
                n = k + 4 if k + 3 <= cap else k + 3  # post-check (mask added) vs pre-check (spec size)
                ok = (not acc) and ('ACL has %d access entries' % n) in l
            chk('%s part1 %s k=%d' % (arm, d['op'], k), ok, l[:140])
        if d.get('part') == '2':
            k = int(d['k'])
            acc = d['accepted'] == 'true'
            st = int(d['stored'])
            if k + 4 <= cap:
                exp = k + 1 if d['kind'] == 'file' else 2 * k + 5
                ok = acc and st == exp and int(d['aclStatus']) == exp
            else:
                n = k + 4 if k + 3 <= cap else k + 3
                ok = (not acc) and st == 0 and d['uniqBefore'] == d['uniqAfter'] and \
                    ('ACL has %d access entries' % n) in l
                exp = 'reject'
            chk('%s part2 %s k=%d' % (arm, d['kind'], k), ok, 'exp=%s %s' % (exp, l[:150]))
            if arm == 'stock':
                chk('%s part2 stored<=61 k=%d %s' % (arm, k, d['kind']), st <= 61, 'stored=%d' % st)
    inc = [(l, d) for l, d in recs if d.get('part') == '2inc']
    if arm == 'stock':
        okinc = all((d['accepted'] == 'true') == (int(d['call']) <= 28) and
                    int(d['stored']) == min(int(d['call']), 28) + 1 for l, d in inc)
        okinc = okinc and all('ACL has 33 access entries' in l for l, d in inc if int(d['call']) > 28)
        okinc = okinc and all(d['uniqBefore'] == d['uniqAfter'] for l, d in inc if int(d['call']) > 28)
        chk('stock incremental', okinc and len(inc) == 40, 'calls 1-28 accepted, 29-40 rejected (33), stored 29')
    inh = [d for l, d in recs if d.get('part') == '2inh'][0]
    chk(arm + ' inheritance', inh['childDirStored'] == '61' and inh['childFileStored'] == '29',
        'dir=%s file=%s' % (inh['childDirStored'], inh['childFileStored']))
    p3 = [d for l, d in recs if d.get('part') == '3'][0]
    chk(arm + ' part3 control', p3['accepted'] == 'true' and p3['stored'] == '1001', 'stored=' + p3['stored'])
    p4 = [d for l, d in recs if d.get('part') == '4'][0]
    chk(arm + ' part4', p4['uniqDelta'] == '2000' and p4['sumStored'] == '122000' and p4['maxStored'] == '61',
        'uniqDelta=%s sum=%s max=%s' % (p4['uniqDelta'], p4['sumStored'], p4['maxStored']))
    h = {d['label']: d for l, d in recs if d.get('part') == '4h'}
    af = int(h['after']['AclFeature'].split(',')[0]) - int(h['before']['AclFeature'].split(',')[0])
    ib = int(h['after']['intArr'].split(',')[1]) - int(h['before']['intArr'].split(',')[1])
    print('INFO %s part4 heap: AclFeature +%d instances, [I +%d B (2000 x 264 = 528000)' % (arm, af, ib))


def cluster():
    d = os.path.join(R, 'cluster')
    if not os.path.isdir(d):
        print('INFO no cluster folder')
        return
    H = {}
    for l in open(os.path.join(d, 'histo.csv')):
        x = kv(l)
        H[x['label']] = (int(x['AclFeature'].split(',')[0]), int(x['intArr'].split(',')[1]))
    loads = [kv(l) for l in open(os.path.join(d, 'aclload.log')) if l.startswith('ACLLOAD')]
    raw = [l for l in open(os.path.join(d, 'aclload.log')) if l.startswith('ACLLOAD')]
    E = {}
    for l in open(os.path.join(d, 'edits.csv')):
        x = kv(l)
        if l.startswith('EDITS '):
            E.setdefault(x['label'], {})['bytes'] = int(x['bytes'])
        else:
            E.setdefault(x['label'], {})['setacl'] = int(x['OP_SET_ACL'])
            E[x['label']]['per'] = l.split('entriesPerOp=')[1].split(' ops=')[0]
    h0 = [H[k][1] for k in ('H0a', 'H0b', 'H0c')]
    noise = max(h0) - min(h0)
    print('INFO H0 [I samples %s spread %d B' % (h0, noise))
    dA1, dI1 = H['H1'][0] - H['H0c'][0], H['H1'][1] - H['H0c'][1]
    chk('P1 load', loads[1]['accepted'] == '10000', raw[1][:120])
    chk('P1 AclFeature +10000 +-10', abs(dA1 - 10000) <= 10, str(dA1))
    chk('P1 [I 2.64 MB +-0.5 MB', abs(dI1 - 2640000) <= 500000, str(dI1))
    chk('E1 10000 OP_SET_ACL of 64', E['E1'].get('setacl') == 10000 and E['E1']['per'] == '{64: 10000}',
        '%s %s bytes=%d' % (E['E1'].get('setacl'), E['E1'].get('per'), E['E1']['bytes']))
    exp = ['ACL has 33 access entries', 'ACL has 103 access entries', 'ACL has 1003 access entries',
           'ACL has 33 access entries']
    for i, e in enumerate(exp):
        x, l = loads[2 + i], raw[2 + i]
        chk('P2 load %d' % i, x['accepted'] == '0' and x['rejected'] == '10000' and e in l and l.count('=') and
            l.count('ACL has') == 2, l[:200])  # distinctMsgs (one) + firstMsg
    dA2, dI2 = H['H2'][0] - H['H1'][0], H['H2'][1] - H['H1'][1]
    chk('P2 AclFeature +0 +-10', abs(dA2) <= 10, str(dA2))
    chk('P2 |[I| <= 0.5 MB', abs(dI2) <= 500000, str(dI2))
    chk('E2 no OP_SET_ACL', E['E2'].get('setacl', 0) == 0, '%s bytes=%d' % (E['E2'].get('setacl', 0), E['E2']['bytes']))
    x = loads[6]
    chk('control load', x['accepted'] == '10000', raw[6][:120])
    dA3, dI3 = H['H3'][0] - H['H2'][0], H['H3'][1] - H['H2'][1]
    chk('control AclFeature +0 +-10', abs(dA3) <= 10, str(dA3))
    chk('control [I 38.88 MB +-10%', abs(dI3 - 38880000) <= 3888000, str(dI3))
    print('INFO control vs restart baseline H2r: [I %d' % (H['H3'][1] - H['H2r'][1]))
    chk('E3 10000 OP_SET_ACL of 1036, >=100 MB', E['E3'].get('setacl') == 10000 and
        E['E3']['per'] == '{1036: 10000}' and E['E3']['bytes'] >= 100e6,
        '%s %s bytes=%d' % (E['E3'].get('setacl'), E['E3'].get('per'), E['E3']['bytes']))
    chk('H4 ~ H3', abs(H['H4'][0] - H['H3'][0]) <= 10 and abs(H['H4'][1] - H['H3'][1]) <= 0.1 * H['H3'][1],
        'H3=%s H4=%s' % (H['H3'], H['H4']))
    for l in open(os.path.join(d, 'getfacl.csv')):
        print('INFO ' + l.strip())
    for l in open(os.path.join(d, 'fsimage.csv')):
        print('INFO ' + l.strip())


unit('stock')
unit('patched')
cluster()
print('SELFCHECK %s' % ('all OK' if not bad else 'FAILED: ' + ', '.join(bad)))
