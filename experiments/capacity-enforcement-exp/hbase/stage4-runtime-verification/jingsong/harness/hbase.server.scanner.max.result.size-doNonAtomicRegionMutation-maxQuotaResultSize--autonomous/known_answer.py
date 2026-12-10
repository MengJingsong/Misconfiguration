#!/usr/bin/env python3
"""Order 82: known-answer tests of analyze_unit.py and analyze_cluster.py (run before the freeze).
Builds inputs under harness/known-answer/ from the real pre-freeze instcheck outputs (prefreeze/) and hand-made
mutations, runs each analyzer and compares the VERDICT line prefix with the expected one."""
import os
import re
import shutil
import subprocess
import sys

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KA = os.path.join(W, 'harness', 'known-answer')
PF = os.path.join(W, 'prefreeze')
AU = os.path.join(W, 'harness', 'analyze_unit.py')
AC = os.path.join(W, 'harness', 'analyze_cluster.py')


def verdict(cmd):
    out = subprocess.run([sys.executable] + cmd, capture_output=True, text=True).stdout
    v = [l for l in out.splitlines() if l.startswith('VERDICT')]
    return (v[-1] if v else 'NO VERDICT LINE'), out


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(text)


def main():
    shutil.rmtree(KA, ignore_errors=True)
    os.makedirs(KA)
    um = open(os.path.join(PF, 'instcheck-main', 'readings.txt')).read()
    ur = open(os.path.join(PF, 'instcheck-restart', 'readings.txt')).read()
    cases = []
    # unit 1: real instcheck -> Confirmed
    write(os.path.join(KA, 'u1-pass', 'main.txt'), um); write(os.path.join(KA, 'u1-pass', 'restart.txt'), ur)
    cases.append(('u1 real instcheck (pass)', [AU, KA + '/u1-pass/main.txt', KA + '/u1-pass/restart.txt', '--rows', '40'],
                  'VERDICT unit: Confirmed'))
    # unit 2: a capped call carries 9 admitted / 590,103 cell bytes (>= 2L at 256 KiB) -> Refuted
    m2 = um.replace('CALL phase=M L=262144 i=0 admitted=4 cellBytes=262268', 'CALL phase=M L=262144 i=0 admitted=9 cellBytes=590103', 1)
    write(os.path.join(KA, 'u2-refute', 'main.txt'), m2); write(os.path.join(KA, 'u2-refute', 'restart.txt'), ur)
    cases.append(('u2 call >= 2L (refute)', [AU, KA + '/u2-refute/main.txt', KA + '/u2-refute/restart.txt', '--rows', '40'],
                  'VERDICT unit: Refuted'))
    # unit 3: counter off by one + a malformed line + a dropped LL record -> Partial
    m3 = um.replace('ARM phase=M L=262144 effL=262144 n=40 calls=10 ll=10 llOther=0 dCounter=9',
                    'ARM phase=M L=262144 effL=262144 n=40 calls=10 ll=10 llOther=0 dCounter=8', 1)
    m3 = re.sub(r'^LL phase=M L=262144 i=9 [^\n]*\n', 'LL phase=M L=262144 i=9 start=NA responseSize=garbage\n', m3, count=1, flags=re.M)
    write(os.path.join(KA, 'u3-partial', 'main.txt'), m3); write(os.path.join(KA, 'u3-partial', 'restart.txt'), ur)
    cases.append(('u3 counter miss + malformed line (partial)', [AU, KA + '/u3-partial/main.txt', KA + '/u3-partial/restart.txt', '--rows', '40'],
                  'VERDICT unit: Partial'))
    # unit 4: restart file missing -> Partial
    write(os.path.join(KA, 'u4-missing', 'main.txt'), um)
    cases.append(('u4 missing restart input (partial)', [AU, KA + '/u4-missing/main.txt', KA + '/u4-missing/none.txt', '--rows', '40'],
                  'VERDICT unit: Partial'))
    # cluster 1: real instcheck -> Confirmed
    cdir = os.path.join(PF, 'cluster-instcheck')
    c1 = os.path.join(KA, 'c1-pass'); shutil.copytree(cdir, c1)
    cases.append(('c1 real instcheck (pass)', [AC, c1, '--instcheck'], 'VERDICT cluster: Confirmed'))
    # cluster 2: capped arm record with cell part >= 2L -> Refuted
    c2 = os.path.join(KA, 'c2-refute'); shutil.copytree(cdir, c2)
    p = os.path.join(c2, 'out', 'probe-g40-L4194304.txt'); t = open(p).read()
    t = re.sub(r'(LL tag=g40-L4194304 i=0 start=\d+ responseSize=)\d+', r'\g<1>9000000', t, count=1)
    open(p, 'w').write(t)
    cases.append(('c2 record cell part >= 2L (refute)', [AC, c2, '--instcheck'], 'VERDICT cluster: Refuted'))
    # cluster 3: counter JSON unreadable (NA, as a failed JMX read) + malformed probe line -> Partial
    c3 = os.path.join(KA, 'c3-partial'); shutil.copytree(cdir, c3)
    open(os.path.join(c3, 'out', 'jmx-ipc-c1-L4194304.json'), 'w').write('')
    p = os.path.join(c3, 'out', 'probe-g20-L4194304.txt'); open(p, 'a').write('t=1 LL tag=g20 i=x responseSize=NA\n')
    cases.append(('c3 NA counter + malformed line (partial)', [AC, c3, '--instcheck'], 'VERDICT cluster: Partial'))
    # cluster 4: held heap of capped arm outside its band -> Partial
    c4 = os.path.join(KA, 'c4-heap'); shutil.copytree(cdir, c4)
    p = os.path.join(c4, 'out', 'heap-held-L4194304.json'); t = open(p).read()
    t = re.sub(r'("\[B": \{\s*"instances": \d+,\s*"bytes": )(\d+)', lambda m: m.group(1) + str(int(m.group(2)) + 12000000), t)
    open(p, 'w').write(t)
    cases.append(('c4 held heap outside band (partial)', [AC, c4, '--instcheck'], 'VERDICT cluster: Partial'))
    allok = True
    for name, cmd, exp in cases:
        v, out = verdict(cmd)
        ok = v.startswith(exp)
        allok &= ok
        print('%s | expected %s | got %s | %s' % (name, exp, v[:150], 'OK' if ok else 'MISMATCH'))
    print('ALL OK' if allok else 'SOME MISMATCH')


if __name__ == '__main__':
    main()
