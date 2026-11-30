#!/usr/bin/env python3
"""Order-42 self-check (written after the freeze, before any reading). Re-parses the raw files in run1/ against the
frozen B2f/B2g (A4, A5) and B3f/B3g (A8) rows. Usage: python3 -I selfcheck.py <run1 dir>"""
import glob
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model  # noqa: E402

RUN = sys.argv[1]
MIB = 1 << 20
res = {'PASS': 0, 'FAIL': 0}


def chk(name, ok, detail=''):
    k = 'PASS' if ok else 'FAIL'
    res[k] += 1
    print(f'{k} {name} {detail}')


def f32mul(mm, p):
    f = struct.unpack('f', struct.pack('f', p))[0]
    return int(min(float(struct.unpack('f', struct.pack('f', mm * f))[0]), 2**31 - 1))


# ---------------- unit tier ----------------
EXACT = {  # A4: maxSize inmem acc R diskRecs fileBytes avail4 p601true p601reach
    'U0': (0, 0, 0, 0, 335544, 33554406, 0, '1/1/2', '1/2'),
    'U1': (1048576, 10485, 1048518, 1048576, 325059, 32505906, 0, '0/0/0', '1/2'),
    'U4': (4194304, 41942, 4194290, 4194536, 293602, 29360206, 3145728, '0/0/0', '5/6'),
    'U16': (16777216, 167769, 16777206, 16778144, 167775, 16777506, 15728640, '0/0/0', '17/18'),
    'UA4': (4194304, 7, 3145810, 7339972, 73, 38796722, 3145728, '0/0/0', '7/8'),
    'UA16': (16777216, 31, 15728962, 32505556, 49, 26214002, 15728640, '0/0/0', '31/32'),
}
CMP = ['maxSize', 'avail0', 'block0', 'dout0Null', 'accW', 'Rw', 'acc', 'R', 'arrays', 'memSegs', 'diskSegs',
       'inmem', 'diskRecs', 'fileBytes', 'files', 'count', 'crcEqual', 'avail4', 'segs4', 'R4closed', 'arrLens']
U = [100] * 335544


def parse_unit(build):
    fs = glob.glob(f'{RUN}/unit/{build}/*TestBackupStoreBudget-output.txt')
    arms, instr, created = {}, [], 0
    if not fs:
        return arms, instr, created, ''
    txt = open(fs[0]).read()
    for line in txt.splitlines():
        if line.startswith('BSBUD,instr'):
            instr.append(line)
        elif line.startswith('BSBUD,' + build + ','):
            parts = line.split(',')
            d = dict(p.split('=', 1) for p in parts[3:])
            arms[parts[2]] = d
    created = len(re.findall(r'Created file: output/backup_', txt))
    return arms, instr, created, txt


unit = {}
for b in ('orig1', 'orig2', 'probe', 'ablate'):
    arms, instr, created, txt = parse_unit(b)
    unit[b] = arms
    sf = glob.glob(f'{RUN}/unit/{b}/*TestBackupStoreBudget.txt')
    st = open(sf[0]).read() if sf else ''
    chk(f'unit {b} surefire 7/0/0', 'Tests run: 7, Failures: 0, Errors: 0, Skipped: 0' in st)
    chk(f'unit {b} arms', sorted(arms) == sorted(list(EXACT) + ['UP']), str(sorted(arms)))
    chk(f'unit {b} argLine', bool(instr) and all('-Xmx2048m' in i and 'PS MarkSweep' in i for i in instr),
        instr[0][:160] if instr else '')
    chk(f'unit {b} Created file lines >= 7', created >= 7, str(created))
    for a, d in arms.items():
        ms = int(d['maxSize'])
        if a == 'UP':
            mm = int(d['maxMemory'])
            exp = f32mul(mm, 0.01)
            chk(f'unit {b} UP maxSize float formula', ms == exp == int(d['expFloat']), f'{ms} {exp}')
            chk(f'unit {b} UP range', 18253611 <= ms <= 21474836, str(ms))
            m = model.sim(ms, U)
            e = (ms, m['inmem'], m['accounted'], m['R'], m['disk'], m['diskBytes'], m['avail_after_reinit'],
                 '0/0/0', f"{m['l601_reach']}/{m['l601_reach_final']}")
        else:
            e = EXACT[a]
        got = (ms, int(d['inmem']), int(d['acc']), int(d['R']), int(d['diskRecs']), int(d['fileBytes']),
               int(d['avail4']))
        chk(f'unit {b} {a} exact cells', got == e[:7], f'got {got} exp {e[:7]}')
        chk(f'unit {b} {a} accW=acc Rw=R', d['accW'] == d['acc'] and d['Rw'] == d['R'])
        chk(f'unit {b} {a} replay', d['count'] == d['N'] and d['lenMismatch'] == '0' and d['crcEqual'] == 'true')
        chk(f'unit {b} {a} reinit', d['segs4'] == '0' and d['R4closed'] == '0')
        chk(f'unit {b} {a} spill file', int(d['files']) >= 1, d['files'])
        chk(f'unit {b} {a} R <= 2*maxSize+1MiB', int(d['R']) <= 2 * ms + MIB, f"{d['R']} vs {2*ms+MIB}")
        if a == 'U0':
            chk(f'unit {b} U0 line-601 state', d['dout0Null'] == 'true' and d['block0'] == '0')
        if b == 'probe':
            chk(f'unit probe {a} p601true', d['p601true'] == e[7], f"{d['p601true']} exp {e[7]}")
            chk(f'unit probe {a} p601reach', d['p601reach'] == e[8], f"{d['p601reach']} exp {e[8]}")
        else:
            chk(f'unit {b} {a} no probe fields', d['p601true'] == 'na')
    if b == 'probe':
        tl = len(re.findall(r'L601PROBE true', txt))
        chk('unit probe L601PROBE true log lines = 2', tl == 2, str(tl))
for b in ('orig2', 'ablate'):
    for a in unit.get('orig1', {}):
        d1, d2 = unit['orig1'][a], unit.get(b, {}).get(a, {})
        diff = [k for k in CMP if d1.get(k) != d2.get(k)]
        chk(f'unit {b} == orig1 {a}', not diff, str(diff))
jp = {b: open(f'{RUN}/unit/{b}/javap-reserve.txt').read() if os.path.exists(f'{RUN}/unit/{b}/javap-reserve.txt')
      else '' for b in ('orig1', 'probe', 'ablate')}
chk('unit javap probe has L601 refs', 'L601' in jp['probe'])
chk('unit javap ablate shorter than orig (guard gone)', 0 < len(jp['ablate'].splitlines()) < len(jp['orig1'].splitlines()),
    f"{len(jp['ablate'].splitlines())} vs {len(jp['orig1'].splitlines())}")

# ---------------- cluster tier ----------------
C = f'{RUN}/cluster'
D = [100] * 2684354
CA_RECS = [14, 1048556] * 200


def red(label):
    for d in sorted(glob.glob(f'{C}/{label}.containers/*/')):
        if os.path.exists(d + 'stderr') and 'MRJ REDUCE' in open(d + 'stderr', errors='replace').read():
            return d
    return None


def rd(path):
    return open(path, errors='replace').read() if os.path.exists(path) else ''


def histB(label, h):
    t = rd(f'{C}/{label}.{h}.histo-B.txt').split()
    return int(t[2]) if len(t) >= 4 else None


def backup(label, h):
    t = rd(f'{C}/{label}.{h}.backup.txt').split()
    return int(t[0]) if t else None


info = {}
for lab in ('C0', 'C5', 'C10', 'C25', 'CS', 'CA0', 'CA', 'CR', 'C0p', 'C5p'):
    d = red(lab)
    if d is None:
        chk(f'cluster {lab} reduce container found', False)
        continue
    sl, se = rd(d + 'syslog'), rd(d + 'stderr')
    m = re.search(r'Created a new BackupStore with a memory of (\d+)', sl)
    mm = re.search(r'maxMemory=(\d+)', se)
    r = re.search(r'MRJ RESULT reducer=(\w+) (\S+) (\S+)', se)
    info[lab] = dict(N=int(m.group(1)) if m else None, maxMemory=int(mm.group(1)) if mm else None,
                     created=len(re.findall(r'Created file: output/backup_', sl)), result=r.group(0) if r else '',
                     H1=histB(lab, 'H1'), H2=histB(lab, 'H2'), bH2=backup(lab, 'H2'), bH1=backup(lab, 'H1'),
                     ptrue=len(re.findall(r'L601PROBE true', sl)), preach=len(re.findall(r'L601PROBE reached', sl)),
                     out=rd(f'{C}/{lab}.output.txt').strip())
    print('INFO', lab, info[lab])

recs = {'C0': 2684354, 'C5': 2684354, 'C10': 2684354, 'C25': 2684354, 'CS': 2684354, 'CA0': 400, 'CA': 400}
for lab, n in recs.items():
    i = info.get(lab, {})
    chk(f'cluster {lab} n1=n2=records', f'n1={n} n2={n}' in i.get('result', ''), i.get('result', ''))
    chk(f'cluster {lab} hold readings present', i.get('H1') is not None and i.get('H2') is not None)
mmx = info.get('C5', {}).get('maxMemory')
chk('cluster maxMemory in [0.85,1.0] x 1536 MiB', mmx is not None and 0.85 * 1536 * MIB <= mmx <= 1536 * MIB, str(mmx))
expN = {'C0': 0, 'CA0': 0, 'CS': 33554432, 'CA': 67108864}
for lab, p in (('C5', 0.05), ('C10', 0.10), ('C25', 0.25)):
    expN[lab] = f32mul(info.get(lab, {}).get('maxMemory') or 0, p)
for lab, e in expN.items():
    chk(f'cluster {lab} N', info.get(lab, {}).get('N') == e, f"{info.get(lab, {}).get('N')} exp {e}")
chk('cluster CR no BackupStore', info.get('CR', {}).get('N') is None)

models = {lab: model.sim(info[lab]['N'], D) for lab in ('C5', 'C10', 'C25', 'CS') if info.get(lab, {}).get('N')}
if info.get('CA', {}).get('N'):
    models['CA'] = model.sim(info['CA']['N'], CA_RECS)
models['C0'] = model.sim(0, D)
models['CA0'] = model.sim(0, CA_RECS)
delta = {}
for h in ('H1', 'H2'):
    b0 = info.get('C0', {}).get(h)
    for lab in ('C5', 'C10', 'C25', 'CS'):
        x = info.get(lab, {}).get(h)
        if b0 is None or x is None or lab not in models:
            chk(f'cluster {lab} {h} delta computable', False)
            continue
        dl = x - b0
        delta[(lab, h)] = dl
        Rm = models[lab]['R']
        chk(f'cluster {lab} {h} |delta - R_model| <= 1 MiB', abs(dl - Rm) <= MIB,
            f'delta {dl} R_model {Rm} diff {dl - Rm}')
    a0, a = info.get('CA0', {}).get(h), info.get('CA', {}).get(h)
    if a0 is not None and a is not None:
        dl = a - a0
        delta[('CA', h)] = dl
        N = 67108864
        chk(f'cluster CA {h} delta in [1.9N, 2N+1MiB]', 1.9 * N <= dl <= 2 * N + MIB,
            f'delta {dl} ratio {dl / N:.4f} model {models["CA"]["R"]}')
        print(f'INFO CA {h} delta vs C0 = {a - info["C0"][h] if info.get("C0", {}).get(h) else None}')
cr, c0 = info.get('CR', {}).get('H1'), info.get('C0', {}).get('H1')
if cr is not None and c0 is not None:
    chk('cluster CR delta in [73,670,615, 81,425,417]', 73670615 <= cr - c0 <= 81425417, str(cr - c0))
if ('C5', 'H1') in delta and ('C10', 'H1') in delta:
    q = delta[('C10', 'H1')] / delta[('C5', 'H1')]
    chk('cluster delta(C10)/delta(C5) in [1.95,2.05]', 1.95 <= q <= 2.05, f'{q:.4f}')
for lab in ('C0', 'C5', 'C10', 'CS', 'CA0', 'CA'):
    e = models[lab]['diskBytes'] if lab in models else None
    g = info.get(lab, {}).get('bH2')
    chk(f'cluster {lab} backup at H2 within 0.1% of model', e and g is not None and abs(g - e) <= 0.001 * e,
        f'got {g} model {e} diff {None if g is None or e is None else g - e}')
    chk(f'cluster {lab} Created file line', info.get(lab, {}).get('created', 0) >= 1)
for lab in ('C25', 'CR'):
    chk(f'cluster {lab} no backup file, no Created file',
        info.get(lab, {}).get('bH2') is None and info.get(lab, {}).get('bH1') is None
        and info.get(lab, {}).get('created', 1) == 0)
chk('cluster C25 N >= 269,469,184 (257 blocks)', (info.get('C25', {}).get('N') or 0) >= 269469184)
chk('cluster C0p L601PROBE true = 2', info.get('C0p', {}).get('ptrue') == 2, str(info.get('C0p', {}).get('ptrue')))
c5pN = info.get('C5p', {}).get('N')
exp_reach = model.sim(c5pN, D)['l601_reach_final'] if c5pN else None
chk('cluster C5p L601PROBE true = 0', info.get('C5p', {}).get('ptrue') == 0, str(info.get('C5p', {}).get('ptrue')))
chk('cluster C5p L601PROBE reached = model', info.get('C5p', {}).get('preach') == exp_reach,
    f"{info.get('C5p', {}).get('preach')} exp {exp_reach}")
chk('cluster C0p/C5p n1=n2', all(f'n1=2684354 n2=2684354' in info.get(l, {}).get('result', '') for l in ('C0p', 'C5p')))
print(f"SUMMARY {res['PASS']} PASS, {res['FAIL']} FAIL")
