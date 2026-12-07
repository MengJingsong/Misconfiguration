#!/usr/bin/env python3
"""Order 43 self-check (written after the freeze): re-parses the RAW files of run 1 against the frozen rows
(B2f/B2g with A3-A5; B3f/B3g with A7, A9). Uses only sim611.py (frozen) for model values.
Usage: python3 -I selfcheck.py <run1-dir>"""
import glob, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sim611

RUN = sys.argv[1]
MIB = 1 << 20
res = []
def chk(name, ok, detail=''):
    res.append(ok)
    print(('PASS ' if ok else 'FAIL ') + name + ('  ' + detail if detail else ''))

def kv(line):
    return dict(p.split('=', 1) for p in line.strip().split(',')[2:] if '=' in p)

# ---------------- unit ----------------
SH = {'small': (4, 1019, 131072), 'half': (4, 524291, 300), 'large': (4, 2000000, 80)}
B2F = {  # frozen B2f cells: (inmem, retained, accounted)
    (0, 'small'): (0, 0, 0), (0, 'half'): (0, 0, 0), (0, 'large'): (0, 0, 0),
    (4 * MIB, 'small'): (4083, 4198376, 4193331), (16 * MIB, 'small'): (16335, 16793504, 16776351),
    (64 * MIB, 'small'): (65343, 67174016, 67108431), (4 * MIB, 'half'): (7, 7339852, 3670226),
    (16 * MIB, 'half'): (31, 32504956, 16253858), (64 * MIB, 'half'): (127, 133165372, 66588386),
    (4 * MIB, 'large'): (2, 4000054, 4000054), (16 * MIB, 'large'): (8, 16000216, 16000216),
    (64 * MIB, 'large'): (33, 66000891, 66000891)}
A3 = {  # frozen A3 refusal operands (refusalAvail, refusalIdx)
    (0, 'small'): (0, 0), (0, 'half'): (0, 0), (0, 'large'): (0, 0),
    (4 * MIB, 'small'): (973, 4083), (4 * MIB, 'half'): (524078, 7), (4 * MIB, 'large'): (194250, 2),
    (16 * MIB, 'small'): (865, 16335), (16 * MIB, 'half'): (523358, 31), (16 * MIB, 'large'): (777000, 8),
    (64 * MIB, 'small'): (433, 65343), (64 * MIB, 'half'): (520478, 127), (64 * MIB, 'large'): (1107973, 33)}
EXACT = ['maxSize', 'accounted', 'retained', 'inMemRecs', 'disk', 'count', 'refusalIdx', 'refusalAvail',
         'dbgNoSpace', 'dbgReserving', 'dbgUnreserving']
reps = {}
for rep in (1, 2):
    f = os.path.join(RUN, 'unit', 'rep%d' % rep, 'org.apache.hadoop.mapred.TestBackupStoreCap-output.txt')
    if not os.path.exists(f):
        chk('unit rep%d output exists' % rep, False, f); continue
    lines = open(f, errors='replace').read().splitlines()
    arms = {l.split(',')[1]: kv(l) for l in lines if l.startswith('BSCAP,') and not l.startswith('BSCAP,instr')}
    dbg = {}
    for l in lines:
        if l.startswith('BSDBG,'):
            _, lab, msg = l.split(',', 2); dbg.setdefault(lab, []).append(msg)
    reps[rep] = arms
    instr = [l for l in lines if l.startswith('BSCAP,instr')]
    chk('unit rep%d instr ParallelGC -Xmx2048m' % rep, bool(instr) and 'PS MarkSweep' in instr[0] and '-Xmx2048m' in instr[0],
        instr[0][:160] if instr else '')
    sur = glob.glob(os.path.join(RUN, 'unit', 'rep%d' % rep, '*TestBackupStoreCap.txt'))
    st = open(sur[0]).read() if sur else ''
    chk('unit rep%d surefire 1 run 0 fail 0 err' % rep, 'Tests run: 1, Failures: 0, Errors: 0' in st)
    infos = [l for l in lines if 'Created a new BackupStore with a memory of' in l]
    chk('unit rep%d INFO "Created a new BackupStore" lines = 14' % rep, len(infos) == 14, str(len(infos)))
    anydbg = any(int(a.get('dbgReserving', 0)) + int(a.get('dbgUnreserving', 0)) + int(a.get('dbgMemBlock', 0)) > 0
                 for a in arms.values())
    chk('unit rep%d DEBUG capture works (some BackupStore DEBUG line captured)' % rep, anydbg)
    for size in (0, 4 * MIB, 16 * MIB, 64 * MIB):
        for shape in ('small', 'half', 'large'):
            lab = 'S%d-%s' % (size, shape); a = arms.get(lab)
            if a is None:
                chk('unit rep%d %s present' % (rep, lab), False); continue
            k, v, n = SH[shape]; r = sim611.rec_len(k, v); mn = r + 18
            im, ret, acc = B2F[(size, shape)]
            ok = (int(a['inMemRecs']) == im and int(a['retained']) == ret and int(a['accounted']) == acc)
            chk('unit rep%d %s cells inmem/retained/accounted = B2f' % (rep, lab), ok,
                '%s/%s/%s vs %d/%d/%d' % (a['inMemRecs'], a['retained'], a['accounted'], im, ret, acc))
            dexp = (n - im) * r + 6
            chk('unit rep%d %s disk within 64 B of %d' % (rep, lab, dexp), abs(int(a['disk']) - dexp) <= 64 and int(a['disk']) > 0, a['disk'])
            chk('unit rep%d %s count = n, lenMismatch 0' % (rep, lab), int(a['count']) == n and int(a['lenMismatch']) == 0)
            chk('unit rep%d %s maxSize = size' % (rep, lab), int(a['maxSize']) == size)
            hd = int(a['heapDelta']) - ret
            chk('unit rep%d %s |heapDelta - retained| <= 4 MiB' % (rep, lab), abs(hd) <= 4 * MIB, 'heapDelta %s diff %d' % (a['heapDelta'], hd))
            ra, ri = A3[(size, shape)]
            ok = int(a['refusalAvail']) == ra and int(a['refusalIdx']) == ri and int(a['minSize']) == mn and ra < mn
            chk('unit rep%d %s line-611 operands avail %d < minSize %d at record %d' % (rep, lab, ra, mn, ri), ok,
                'got avail %s idx %s minSize %s' % (a['refusalAvail'], a['refusalIdx'], a['minSize']))
            msgs = dbg.get(lab, [])
            want = 'No space available. Available: %d MinSize: %d' % (ra, mn)
            chk('unit rep%d %s one DEBUG "%s"' % (rep, lab, want), len(msgs) == 1 and msgs[0].strip() == want, str(msgs))
    a = arms.get('P0.03125-small')
    if a:
        ms = int(a['maxSize']); s = sim611.simulate(ms, [1027] * 131072)
        chk('unit rep%d percent maxSize = expFloat' % rep, ms == int(a['expFloat']), '%s vs %s (maxMemory %s)' % (ms, a['expFloat'], a['maxMemory']))
        ok = (int(a['inMemRecs']) == s['inmem_recs'] and int(a['retained']) == s['retained'] and
              int(a['accounted']) == s['accounted'] and abs(int(a['disk']) - s['disk_bytes_out']) <= 64 and
              int(a['refusalAvail']) == s['refusal_avail'] and int(a['refusalIdx']) == s['first_refusal_index'])
        chk('unit rep%d percent cells = sim611(maxSize)' % rep, ok, 'got %s/%s/%s/%s/%s; model %d/%d/%d/%d/%d' % (
            a['inMemRecs'], a['retained'], a['accounted'], a['disk'], a['refusalAvail'],
            s['inmem_recs'], s['retained'], s['accounted'], s['disk_bytes_out'], s['refusal_avail']))
        chk('unit rep%d percent |heapDelta - retained| <= 4 MiB' % rep, abs(int(a['heapDelta']) - int(a['retained'])) <= 4 * MIB, a['heapDelta'])
        msgs = dbg.get('P0.03125-small', [])
        want = 'No space available. Available: %d MinSize: 1045' % s['refusal_avail']
        chk('unit rep%d percent one DEBUG "%s"' % (rep, want), len(msgs) == 1 and msgs[0].strip() == want, str(msgs))
    else:
        chk('unit rep%d percent arm present' % rep, False)
if 1 in reps and 2 in reps:
    diffs = [(lab, f) for lab in reps[1] if lab != 'WARMUP' for f in EXACT
             if reps[1][lab].get(f) != reps.get(2, {}).get(lab, {}).get(f)]
    chk('unit rep2 = rep1 in every exact column', not diffs, str(diffs[:6]))

# ---------------- cluster ----------------
CL = {  # label: (maxSize or None for C4, n, vlen, delta cell or None for C4, disk D or None)
    'C0': (0, 131072, 1015, 0, 134610950), 'C1': (67108864, 131072, 1015, 67200000, 67503689),
    'C2': (67108864, 300, 524287, 133200000, 90703906), 'C3': (16777216, 300, 524287, 32500000, 141036706),
    'C4': (None, 131072, 1015, None, None), 'C5': (67108864, 30000, 1015, 30800000, 0)}
DBG = {'C0': (0, 1045), 'C1': (433, 1045), 'C2': (520478, 524318), 'C3': (523358, 524318), 'C4': None, 'C5': 'none'}
cdir = os.path.join(RUN, 'cluster')
deltas = {}
for lab, (M0, n, vlen, cell, D) in CL.items():
    se = [p for p in glob.glob(os.path.join(cdir, lab + '.containers', '*', 'stderr')) if 'MARKCAP-RESULT' in open(p, errors='replace').read()]
    if not se:
        chk('cluster %s reducer stderr with MARKCAP-RESULT' % lab, False); continue
    d = os.path.dirname(se[0]); err = open(se[0], errors='replace').read(); sl = open(os.path.join(d, 'syslog'), errors='replace').read()
    mm = re.search(r'Created a new BackupStore with a memory of (\d+)', sl)
    M = int(mm.group(1)) if mm else None
    instr = re.search(r'MARKCAP-INSTR maxMemory=(\d+) gc=(\S+)', err)
    maxMem = int(instr.group(1)) if instr else None
    if lab == 'C4':
        import struct
        f32 = struct.unpack('f', struct.pack('f', 0.0625))[0]
        exp = int(min(float(struct.unpack('f', struct.pack('f', maxMem * f32))[0]), 2**31 - 1)) if maxMem else None
        chk('cluster C4 maxSize = (int)(maxMemory x 0.0625f)', M is not None and M == exp, 'M %s exp %s maxMemory %s' % (M, exp, maxMem))
        s = sim611.simulate(M or 0, [1027] * n)
        cell = 1.001 * (M or 0); D = s['disk_bytes_out']; DBG['C4'] = (s['refusal_avail'], 1045)
        print('INFO C4 model: inmem %d pauseB_retained %d disk %d refusal avail %s' % (s['inmem_recs'], s['pauseB_retained'], D, s['refusal_avail']))
    else:
        chk('cluster %s maxSize = %d' % (lab, M0), M == M0, str(M))
    chk('cluster %s GC ParallelGC (PS MarkSweep), -Xmx1536m' % lab, bool(instr) and 'PS' in instr.group(2) and '-Xmx1536m' in err, instr.group(0) if instr else '')
    hb = {}
    for t in 'ABC':
        p = os.path.join(cdir, '%s.histoB-%s.txt' % (lab, t))
        x = open(p).read().split() if os.path.exists(p) else []
        hb[t] = int(x[2]) if len(x) >= 3 else None
    delta = hb['B'] - hb['A'] if hb['A'] is not None and hb['B'] is not None else None
    deltas[lab] = delta
    chk('cluster %s |delta - %d| <= 8,000,000' % (lab, cell), delta is not None and abs(delta - cell) <= 8000000,
        'delta %s ([B] A %s B %s C %s)' % (delta, hb['A'], hb['B'], hb['C']))
    bc = open(os.path.join(cdir, '%s.backup-C.txt' % lab)).read().splitlines() if os.path.exists(os.path.join(cdir, '%s.backup-C.txt' % lab)) else []
    outs = [int(l.split()[4]) for l in bc if re.search(r'/backup_[^/]*\.out$', l)]
    if D == 0:
        chk('cluster %s no backup_*.out' % lab, not outs, str(outs))
        chk('cluster %s no "Created file"' % lab, 'Created file: output/backup_' not in sl)
    else:
        chk('cluster %s disk at C within 1 MiB of %d' % (lab, D), len(outs) == 1 and abs(outs[0] - D) <= MIB, str(outs))
        chk('cluster %s "Created file: output/backup_0_0.out" in syslog' % lab, 'Created file: output/backup_0_0.out' in sl)
    out = re.findall(r'^(\d+)\t(\d+)$', open(os.path.join(cdir, '%s.output.txt' % lab)).read(), re.M)
    chk('cluster %s output = n x 1,000,001' % lab, len(out) == 1 and int(out[0][1]) == n * 1000001, str(out))
    dl = re.findall(r'MARKCAP-DBG611 No space available\. Available: (\d+) MinSize: (\d+)', err)
    rr = re.search(r'MARKCAP-RESULT c1=(\d+) c2=(\d+) dbgNoSpace=(\d+) dbgReserving=(\d+) dbgUnreserving=(\d+)', err)
    if DBG[lab] == 'none':
        chk('cluster %s no DBG611 line' % lab, not dl, str(dl))
    else:
        chk('cluster %s one DBG611 Available %s MinSize %s' % (lab, DBG[lab][0], DBG[lab][1]),
            len(dl) == 1 and (int(dl[0][0]), int(dl[0][1])) == DBG[lab] and int(dl[0][0]) < int(dl[0][1]), str(dl))
    print('INFO cluster %s RESULT %s; HEAP %s' % (lab, rr.group(0) if rr else None,
          ' '.join(re.findall(r'MARKCAP-HEAP-(\w) used=(\d+)', err) and ['%s=%s' % t for t in re.findall(r'MARKCAP-HEAP-(\w) used=(\d+)', err)])))
    sh = open(os.path.join(d, 'syslog.shuffle'), errors='replace').read() if os.path.exists(os.path.join(d, 'syslog.shuffle')) else ''
    for pat in (r'Merged \d+ segments, \d+ bytes to disk to satisfy reduce memory limit', r'Shuffling to disk since \d+',
                r'finalMerge called with \d+ in-memory map-outputs and \d+ on-disk map-outputs'):
        m = re.search(pat, sh + sl)
        print('INFO cluster %s shuffle: %s' % (lab, m.group(0) if m else '(no "%s")' % pat[:30]))
if deltas.get('C1') is not None and deltas.get('C0') is not None:
    chk('cluster |delta(C1) - delta(C0)| >= 8,000,000 (row 3 excluded)', abs(deltas['C1'] - deltas['C0']) >= 8000000)
if deltas.get('C2') and deltas.get('C3'):
    print('INFO delta(C2)/delta(C3) = %.3f; delta(C1)-delta(C5) = %s' % (deltas['C2'] / deltas['C3'],
          (deltas['C1'] - deltas['C5']) if deltas.get('C1') is not None and deltas.get('C5') is not None else None))
print('SUMMARY %d PASS, %d FAIL' % (sum(res), len(res) - sum(res)))
