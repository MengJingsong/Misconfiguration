#!/usr/bin/env python3
"""Known-answer inputs for analyze_unit.py and analyze_cluster.py (order 58), built from the REAL pre-freeze
instcheck outputs by small edits, one per verdict branch. Usage:
  known_answer.py <unit-instcheck-dir> <cluster-instcheck-dir> <cluster-run.log> <outdir>
Writes <outdir>/<case>/..., runs the analysis on each and prints expected vs actual verdicts; exit 1 on a mismatch."""
import json, os, re, shutil, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
ud, cd, clog, out = sys.argv[1:5]
CSCRIPT = sys.argv[5] if len(sys.argv) > 5 else 'analyze_cluster.py'   # v2: analyze_cluster_v2.py (A14)
UARGS = ['--f', '40', '--rounds', '1', '--serial', '0,10,1000', '--nconc', '1']
CARGS = ['--n', '60', '--serial', '0,10,5000', '--par', '10']


def sub_file(p, pat, rep, count=0):
    t = open(p).read()
    t2 = re.sub(pat, rep, t, count=count, flags=re.M)
    if t2 == t:
        raise SystemExit('known-answer edit did not apply: %s %s' % (p, pat))
    open(p, 'w').write(t2)


def set_result(d, arm, **kw):
    p = [os.path.join(d, arm, f) for f in os.listdir(os.path.join(d, arm)) if f.startswith('summary-')][0]
    for k, v in kw.items():
        sub_file(p, r'^(O58-RESULT .*\b%s=)-?\d+' % k, r'\g<1>%d' % v)


def edit_json(p, fn):
    j = json.load(open(p))
    fn(j)
    json.dump(j, open(p, 'w'))


def edit_tsv(p, col, fn, rows='all'):
    lines = open(p).read().splitlines()
    hdr = lines[0].split('\t')
    i = hdr.index(col)
    for n in range(1, len(lines)):
        if rows == 'last' and n != len(lines) - 1:
            continue
        f = lines[n].split('\t')
        f[i] = str(fn(f[i]))
        lines[n] = '\t'.join(f)
    open(p, 'w').write('\n'.join(lines) + '\n')


cases = []


def unit_case(name, expect, edit):
    d = os.path.join(out, 'unit-' + name)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(ud, d, ignore=shutil.ignore_patterns('*.gz', 'mvn.log', 'unit-run.log'))
    edit(d)
    cases.append(('unit-' + name, expect, [sys.executable, os.path.join(H, 'analyze_unit.py'), d] + UARGS, 'UNIT VERDICT'))


def clu_case(name, expect, edit):
    d = os.path.join(out, 'cluster-' + name)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(cd, d)
    edit(d)
    cases.append(('cluster-' + name, expect, [sys.executable, os.path.join(H, CSCRIPT), d, clog] + CARGS, 'CLUSTER VERDICT'))


# ---------------- unit
unit_case('pass', 'Confirmed - caps', lambda d: None)
unit_case('refute-count', 'Refuted - does not cap',
          lambda d: set_result(d, 'ic-serial-S10', maxSize=40, finalSize=40, evicted=0, dCached=40, dPread=40, mobFdsEnd=40, mobFdsMax=40))
unit_case('refute-leak', 'Refuted - does not cap', lambda d: set_result(d, 'ic-serial-S10', dCached=40, mobFdsEnd=40))
unit_case('refute-heapflat', 'Refuted - does not cap', lambda d: set_result(d, 'ic-serial-S10', dLive=6000000))
unit_case('partial-heap0', 'Partial', lambda d: set_result(d, 'ic-serial-S0', dLive=3 * 1024 * 1024))
unit_case('partial-stats', 'Partial',
          lambda d: sub_file(os.path.join(d, 'ic-serial-S10', 'log-extract.txt'), r'^.*MobFileCache Statistics.*evicted files: 6\n', '', count=1))
unit_case('partial-conc', 'Partial', lambda d: set_result(d, 'ic-conc-S10', finalSize=50, dCached=50, dPread=50, mobFdsEnd=50))
unit_case('refute-conc-leak', 'Refuted - does not cap', lambda d: set_result(d, 'ic-conc-S10', dCached=40))


def marker(d):
    # an echoed RESULT line (indented, as unit-run.log prints it) with bogus values, and a non-log4j marker line
    p = os.path.join(d, 'ic-serial-S10', 'summary-serial-S10.txt')
    open(p, 'a').write('   O58-RESULT mode=serial S=10 F=40 gets=1 bad=9 maxSize=99 finalSize=99 dCached=99\n')
    p = os.path.join(d, 'ic-serial-S10', 'log-extract.txt')
    open(p, 'a').write('echo O58-MARK measured-start\n2026 INFO x mob.MobFileCache(327): MobFileCache Statistics, junk\n')


unit_case('marker-echo', 'Confirmed - caps', marker)
unit_case('missing-arm', 'Not confirmed', lambda d: shutil.rmtree(os.path.join(d, 'ic-serial-S1000')))
unit_case('heap-NA', 'Not confirmed',
          lambda d: open(os.path.join(d, 'ic-serial-S10', 'livheap-serial-S10-end.json'), 'w').write('{"error": "jcmd failed"}'))
unit_case('surefire-fail', 'Not confirmed',
          lambda d: sub_file(os.path.join(d, 'ic-serial-S10', 'org.apache.hadoop.hbase.mob.TestMobFileCacheBound.txt'), r'Failures: 0', 'Failures: 1'))
unit_case('control-flat', 'Not confirmed', lambda d: set_result(d, 'ic-serial-S1000', dLive=100000))
unit_case('bad-values', 'Not confirmed', lambda d: set_result(d, 'ic-serial-S10', bad=3))

# ---------------- cluster
clu_case('pass', 'Confirmed - caps', lambda d: None)


def c_refute(d):
    edit_tsv(os.path.join(d, 'S10', 'end-sample.tsv'), 'mobFileCacheCount', lambda v: 63)
    edit_json(os.path.join(d, 'S10', 'livheap-end.json'), lambda j: j['classes']['org.apache.hadoop.hbase.mob.CachedMobFile'].update(instances=63))
    edit_tsv(os.path.join(d, 'S10', 'end-sample.tsv'), 'allMobFds', lambda v: 63)


clu_case('refute-count', 'Refuted - does not cap', c_refute)
clu_case('refute-leak', 'Refuted - does not cap',
         lambda d: edit_tsv(os.path.join(d, 'S10', 'end-sample.tsv'), 'allMobFds', lambda v: int(v) + 30))
clu_case('partial-stats', 'Partial',
         lambda d: sub_file(os.path.join(d, 'S10', 'rslog-window.txt'), r'^.*MobFileCache Statistics.*\n', '', count=1))
clu_case('partial-par', 'Partial', lambda d: edit_tsv(os.path.join(d, 'par-S10', 'sample.tsv'), 'mobFileCacheCount', lambda v: 200 if v != 'NA' else v))
clu_case('na-end-sample', 'Not confirmed', lambda d: edit_tsv(os.path.join(d, 'S10', 'end-sample.tsv'), 'mobFileCacheCount', lambda v: 'NA'))
clu_case('na-one-run-sample', 'Confirmed - caps',
         lambda d: edit_tsv(os.path.join(d, 'S10', 'sample.tsv'), 'mobFileCacheCount', lambda v: 'NA', rows='last'))
clu_case('control-flat', 'Not confirmed',
         lambda d: edit_json(os.path.join(d, 'S5000', 'livheap-end.json'), lambda j: j.update(live_bytes=json.load(open(os.path.join(d, 'S5000', 'livheap-base.json')))['live_bytes'])))
clu_case('missing-arm', 'Not confirmed', lambda d: shutil.rmtree(os.path.join(d, 'S10')))
clu_case('client-bad', 'Not confirmed', lambda d: sub_file(os.path.join(d, 'S10', 'client.txt'), r'bad=0', 'bad=5'))


def c_echo(d):
    p = os.path.join(d, 'S10', 'client.txt')
    t = open(p).read()
    open(p, 'w').write('echo O58C-READ-END gets=1 bad=9\n' + t)
    p = os.path.join(d, 'S10', 'rslog-window.txt')
    open(p, 'a').write('2026 INFO [x] regionserver.Foo(1): user said MobFileCache Statistics in a message\n')


clu_case('marker-echo', 'Confirmed - caps', c_echo)


def c_flat(d, frac):
    # set D'(10) = frac x D'(5000) by moving S10's end live_bytes
    lb = lambda arm, f: json.load(open(os.path.join(d, arm, f)))['live_bytes']
    d0 = lb('S0', 'livheap-end.json') - lb('S0', 'livheap-base.json')
    dpc = lb('S5000', 'livheap-end.json') - lb('S5000', 'livheap-base.json') - d0
    target = int(frac * dpc) + d0 + lb('S10', 'livheap-base.json')
    edit_json(os.path.join(d, 'S10', 'livheap-end.json'), lambda j: j.update(live_bytes=target))


clu_case('refute-heapflat', 'Refuted - does not cap', lambda d: c_flat(d, 0.9))

bad = 0
for name, expect, cmd, key in cases:
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    open(os.path.join(out, name + '.analysis.txt'), 'w').write(r.stdout)
    m = re.search(key + r': (.+?)  \(', r.stdout)
    got = m.group(1) if m else 'NO VERDICT (exit %d)' % r.returncode
    ok = got == expect
    bad += not ok
    print('%-28s expected %-24s actual %-24s %s' % (name, expect, got, 'OK' if ok else 'MISMATCH'))
print('known-answer: %d inputs, %d mismatches' % (len(cases), bad))
sys.exit(1 if bad else 0)
