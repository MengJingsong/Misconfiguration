#!/usr/bin/env python3
"""Known-answer inputs for analyze_cluster.py. usage: known_answer_cluster.py <real instcheck mode dir> <workdir>
Mutated copies of the REAL pre-freeze instcheck arms (IC1 = C1, IC2b = C2, IC3 = C2CTL), plus run1-mode inputs made by
re-labelling those arms to the run-1 values (C, NCELLS, flush size) with chunk counts from the B3c formulas."""
import json, math, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
IC, WD = sys.argv[1], sys.argv[2]
OC = 'org.apache.hadoop.hbase.regionserver.OnheapChunk'


def copy(name):
    d = os.path.join(WD, name)
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(IC, d)
    return d


def sub(path, pat, rep, count=0):
    s = open(path).read()
    s2 = re.sub(pat, rep, s, count=count, flags=re.M)
    assert s2 != s, (path, pat)
    open(path, 'w').write(s2)


def setlive(path, chunks=None, live=None):
    j = json.load(open(path))
    if chunks is not None:
        j['classes'][OC]['instances'] = chunks
    if live is not None:
        j['live_bytes'] = live
    json.dump(j, open(path, 'w'))


def relabel_c1(src, dst, C, n=65536, t2=16777216, chunks=None):
    shutil.copytree(src, dst)
    sub(dst + '/run.log', r'C=\d+ NCELLS=\d+ T2FLUSH=\d+', 'C=%d NCELLS=%d T2FLUSH=%d' % (C, n, t2), 1)
    gunz(dst)
    sub(dst + '/rs-conf.xml', r'(<name>hbase.hregion.memstore.mslab.chunksize</name>\s*<value>)\d+', r'\g<1>%d' % C)
    for t in ('t1', 't2'):
        sub(dst + '/load-%s.out' % t, r'^LOADED \d+ ', 'LOADED %d ' % n)
    k = (C - 4) // 1000
    ch = chunks if chunks is not None else -(-n // k)
    b = json.load(open(dst + '/live-B.json'))
    b0, c0 = b['live_bytes'], b['classes'][OC]['instances']
    setlive(dst + '/live-N1.json', c0 + ch, b0 + ch * C + 5_000_000)
    setlive(dst + '/live-N2.json', c0 + ch + 3, b0 + ch * C + 9_000_000)
    sub(dst + '/readings.txt', r'(label=N2 .*flushes_t2=)\d+', r'\g<1>3')


def relabel_c2(src, dst, C, kind):
    shutil.copytree(src, dst)
    sub(dst + '/run.log', r'kind=\S+ C=\d+', 'kind=%s C=%d' % (kind, C), 1)
    gunz(dst)
    sub(dst + '/rs-conf.xml', r'(<name>hbase.hregion.memstore.mslab.chunksize</name>\s*<value>)\d+', r'\g<1>%d' % C)
    if kind == 'C2':
        sub(dst + '/rs-conf.xml', r'(<name>hbase.hregion.memstore.mslab.max.allocation</name>\s*<value>)\d+', r'\g<1>%d' % C)
        sub(dst + '/hist-onheapchunk.txt', r'OnheapChunk instances=\d+', 'OnheapChunk instances=980')
    else:
        sub(dst + '/get-trigger.out', r'^GOTLEN r1 \d+', 'GOTLEN r1 %d' % (C - 26))
    sub(dst + '/get-control.out', r'^GOTLEN c1 \d+', 'GOTLEN c1 %d' % (C - 1024))


def gunz(dst):
    import gzip
    if os.path.exists(dst + '/rs-conf.xml.gz'):
        open(dst + '/rs-conf.xml', 'w').write(gzip.open(dst + '/rs-conf.xml.gz', 'rt').read())
        os.remove(dst + '/rs-conf.xml.gz')


def run1(name, follow_c=False):
    d = os.path.join(WD, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for arm, C in (('C1-64K', 65536), ('C1-2M', 2097152), ('C1-8M', 8388608)):
        relabel_c1(os.path.join(IC, 'IC1'), os.path.join(d, arm), C, chunks=(20 if follow_c else None))
    relabel_c2(os.path.join(IC, 'IC2b'), os.path.join(d, 'C2'), 2097152, 'C2')
    relabel_c2(os.path.join(IC, 'IC3'), os.path.join(d, 'C2CTL'), 2097152, 'C2CTL')
    return d


cases = []
cases.append((copy('ic-pass'), 'instcheck', 'Confirmed'))   # real; load-*.out echo the literal 'LOADED #{n}' line
d = copy('ic-c1-one-chunk'); setlive(d + '/IC1/live-N1.json', chunks=json.load(open(d + '/IC1/live-B.json'))['classes'][OC]['instances'] + 1)
cases.append((d, 'instcheck', 'Refuted'))
d = copy('ic-c2-bounded')
sub(d + '/IC2b/readings.txt', r'rs_dead_epoch=\d+ dt=\d+', 'rs_dead_epoch=none dt=NA')
open(d + '/IC2b/readings.txt', 'a').write('READING label=trigger_shell rc=0\n')
open(d + '/IC2b/put-trigger.out', 'a').write('Took 0.4321 seconds\n')
cases.append((d, 'instcheck', 'Refuted'))
d = copy('ic-n1-missing'); os.remove(d + '/IC1/live-N1.json')
cases.append((d, 'instcheck', 'Not confirmed'))
d = copy('ic-n1-traceback'); open(d + '/IC1/live-N1.json', 'w').write('Traceback (most recent call last):\n  File "jvm.py"\nRuntimeError: jcmd failed\n')
cases.append((d, 'instcheck', 'Not confirmed'))
d = copy('ic-posctl-noflush'); sub(d + '/IC1/readings.txt', r'(label=N2 .*flushes_t2=)\d+', r'\g<1>0')
cases.append((d, 'instcheck', 'Not confirmed'))
d = copy('ic-c2ctl-died'); sub(d + '/IC3/readings.txt', r'rs_dead_epoch=none dt=NA', 'rs_dead_epoch=1796791000 dt=18')
cases.append((d, 'instcheck', 'Not confirmed'))
d = copy('ic-sideband-dlive'); j = json.load(open(d + '/IC1/live-N1.json')); setlive(d + '/IC1/live-N1.json', live=j['live_bytes'] + 40 * 1024 * 1024)
cases.append((d, 'instcheck', 'Partial'))
d = copy('ic-c2-no-histogram'); open(d + '/IC2b/hist-onheapchunk.txt', 'w').write('')
cases.append((d, 'instcheck', 'Not confirmed'))
cases.append((run1('r1-relabel-pass'), 'run1', 'Confirmed'))
cases.append((run1('r1-relabel-follows-C', follow_c=True), 'run1', 'Refuted'))

ok = True
for d, mode, exp in cases:
    out = subprocess.run([sys.executable, os.path.join(HERE, 'analyze_cluster.py'), d, mode], stdout=subprocess.PIPE,
                         universal_newlines=True).stdout
    v = [l for l in out.splitlines() if l.startswith('VERDICT')]
    got = v[0] if v else 'VERDICT <none>'
    good = got.startswith('VERDICT ' + exp)
    ok &= good
    print('KA %-24s mode=%-9s expected=%-13s got=%s  %s' % (os.path.basename(d), mode, exp, got[8:], 'OK' if good else 'MISMATCH'))
print('KA-CLUSTER ALL OK' if ok else 'KA-CLUSTER FAILURES')
