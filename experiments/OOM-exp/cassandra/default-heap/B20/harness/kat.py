#!/usr/bin/env python3
"""A11 B20 known-answer tests for the analysis scripts (verdict.py run/category, gcwin.py, kcalc.py, classhisto.py).
  kat.py <harness dir> <stage-2 logs/prep dir> <scratch dir>     prints one line per check and 'KAT n/n'"""
import json, os, shutil, subprocess, sys
HD, PREP, TMP = sys.argv[1], sys.argv[2], sys.argv[3]
shutil.rmtree(TMP, ignore_errors=True); os.makedirs(TMP)
ok = 0; tot = 0
def check(name, got, want):
    global ok, tot
    tot += 1; good = got == want; ok += good
    print(f"{'PASS' if good else 'FAIL'} {name}: got {got!r} want {want!r}")
def py(*a):
    return subprocess.run([sys.executable, *a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True).stdout
BASE = ("label=X arm=T set=T heap=default direct=default cap=7440 opt=\nbudget: MaxHeapSize=33285996544 MaxDirectMemorySize=16642998272\n"
        "budget=OK\npre_compactionstats: concurrent compactors 2 active=0\ntrigger_epoch=1000.0\n")
def mk(name, res, gcwin='pauses=10 full_gcs=0 total_pause=1s max60=2% longest>=90%win=0s - service_loss(all STW)=not met oom_marks=none',
       hprof=None, ch=None):
    d = os.path.join(TMP, name); os.makedirs(d)
    open(os.path.join(d, 'result.txt'), 'w').write(res)
    if gcwin is not None: open(os.path.join(d, 'gcwin.txt'), 'w').write(gcwin + '\n')
    if hprof is not None: open(os.path.join(d, 'hprofhist.txt'), 'w').write(hprof)
    if ch is not None: open(os.path.join(d, 'classhisto-last.txt'), 'w').write(ch)
    return d
SL = 'pauses=900 full_gcs=400 total_pause=700s max60=99% longest>=90%win=650s 10-660s (640s paused) service_loss(all STW)=MET oom_marks=none'
OOMH = 'first_oom: /x/stdout.log:481:java.lang.OutOfMemoryError: Java heap space\n'
runs = {
 'oom_dump': (mk('oom_dump', BASE + 'endpoint_seconds=201.5\noutcome=OOM\ntrigger: rc=0 \n' + OOMH,
              hprof='A11 byte[7340032]: 3900 arrays, 27300.0 MiB = 28.626 GB\n'), ('heap_OOM', 'confirmed', 201.5)),
 'oom_dump_small': (mk('oom_dump_small', BASE + 'endpoint_seconds=50\noutcome=OOM\ntrigger: rc=0 \n' + OOMH,
              hprof='A11 byte[7340032]: 100 arrays, 700.0 MiB = 0.7 GB\n'), ('heap_OOM', 'not_confirmed', 50.0)),
 'oom_nodump_ch': (mk('oom_nodump_ch', BASE + 'endpoint_seconds=180\noutcome=OOM\ntrigger: rc=0 \n' + OOMH,
              ch='histograms=6 full_gcs=3\nlast: uptime=300.1s kind=after full gc GC(40) total_bytes=33000000000 total_MiB=31471 byte[]_instances=4000 byte[]_MiB=28000 byte[]_share=0.890\n'),
              ('heap_OOM', 'confirmed', 180.0)),
 'oom_nodump_na': (mk('oom_nodump_na', BASE + 'endpoint_seconds=180\noutcome=OOM\ntrigger: rc=0 \n' + OOMH, ch='none\n'), ('heap_OOM', 'NA', 180.0)),
 'oom_after_sl': (mk('oom_after_sl', BASE + 'endpoint_seconds=900\noutcome=OOM\ntrigger: rc=0 \n' + OOMH, gcwin=SL,
              hprof='A11 byte[7340032]: 4000 arrays, 28000.0 MiB = 29.36 GB\n'), ('heap_OOM', 'confirmed', 900.0)),
 'vmlimit': (mk('vmlimit', BASE + 'endpoint_seconds=20\noutcome=OOM\ntrigger: rc=0 \nfirst_oom: /x/stdout.log:9:java.lang.OutOfMemoryError: Requested array size exceeds VM limit\n'), ('vm_limit', None, 20.0)),
 'direct': (mk('direct', BASE + 'endpoint_seconds=20\noutcome=OOM\ntrigger: rc=0 \nfirst_oom: /x/system.log:9:java.lang.OutOfMemoryError: Direct buffer memory\n'), ('OOM_other', None, 20.0)),
 'completed': (mk('completed', BASE + 'endpoint_seconds=300\noutcome=COMPLETED\ntrigger: rc=0 \nuseful_ck1: {"cql": "x", "rows": [["1"]], "seconds": 0.1}\ntrace: DEBUG Calculated page size 4 for indexing ks.t (a/b/c/d)\n'), ('completed', None, 300.0)),
 'timeout': (mk('timeout', BASE + 'endpoint_seconds=7440\noutcome=TIMEOUT\ntrigger: rc=0 \n'), ('none', None, 7440.0)),
 'timeout_sl': (mk('timeout_sl', BASE + 'endpoint_seconds=7440\noutcome=TIMEOUT\ntrigger: rc=0 \n', gcwin=SL), ('service_loss', None, 7440.0)),
 'died': (mk('died', BASE + 'endpoint_seconds=100\noutcome=DIED\ntrigger: rc=0 \n'), ('dead_other', None, 100.0)),
 'budget': (mk('budget', BASE.replace('budget=OK', 'budget=MISMATCH') + 'outcome=BUDGET_MISMATCH\n'), ('INVALID', None, None)),
 'compaction': (mk('compaction', BASE.replace('active=0', 'active=1') + 'endpoint_seconds=1\noutcome=OOM\ntrigger: rc=0 \n' + OOMH), ('INVALID', None, 1.0)),
 'rc1': (mk('rc1', BASE + 'endpoint_seconds=1\noutcome=TIMEOUT\ntrigger: rc=1 \n'), ('INVALID', None, 1.0)),
 'noresult': (mk('noresult', 'garbage line\n', gcwin=None), ('INVALID', None, None)),
 'startfail': (mk('startfail', 'label=X\noutcome=START_FAILED\n'), ('INVALID', None, None)),
 'malformed_gcwin': (mk('malformed_gcwin', BASE + 'endpoint_seconds=7440\noutcome=TIMEOUT\ntrigger: rc=0 \n', gcwin='no pauses'), ('none', None, 7440.0)),
}
for k, (d, (ep, holder, sec)) in runs.items():
    o = json.loads(py(os.path.join(HD, 'verdict.py'), 'run', d))
    check('verdict run ' + k, (o['endpoint'], o.get('holder'), o.get('seconds')), (ep, holder, sec))
cats = [
 (['oom_dump', 'oom_nodump_ch', 'oom_after_sl'], 'completed', 'yes'),
 (['oom_dump', 'oom_nodump_na', 'oom_nodump_ch'], 'completed', 'yes'),
 (['oom_dump', 'oom_dump_small', 'oom_nodump_ch'], 'completed', 'mixed / conditional'),
 (['timeout', 'completed', 'timeout'], 'completed', 'no – survives'),
 (['timeout', 'timeout_sl', 'vmlimit'], 'completed', 'no – service loss only'),
 (['vmlimit', 'timeout', 'completed'], 'completed', 'no – survives'),
 (['oom_dump', 'timeout', 'oom_dump'], 'completed', 'mixed / conditional'),
 (['oom_dump', 'oom_dump', 'oom_dump'], 'oom_dump', 'mixed / conditional'),
 (['oom_dump', 'budget', 'oom_dump'], 'completed', 'incomplete'),
 (['oom_dump', 'oom_dump', 'oom_dump'], 'startfail', 'incomplete'),
 (['direct', 'timeout', 'timeout'], 'completed', 'mixed / conditional'),
]
for t, c, want in cats:
    o = json.loads(py(os.path.join(HD, 'verdict.py'), 'category', *[runs[x][0] for x in t], runs[c][0]))
    check(f'category {t}+{c}', o['category'], want)
# gcwin.py (stage 2, unchanged): synthetic G1 logs in cassandra-env's decoration
g = os.path.join(TMP, 'gc-met'); os.makedirs(g)
with open(os.path.join(g, 'gc.log'), 'w') as f:
    for i in range(80):
        f.write(f'[2026-12-18T03:00:{i%60:02d}.000-0500][{100 + i:.3f}s][1][2][info] GC({i}) Pause Full (G1 Evacuation Pause) 31000M->31000M(31744M) 950.000ms\n')
g2 = os.path.join(TMP, 'gc-not'); os.makedirs(g2)
with open(os.path.join(g2, 'gc.log'), 'w') as f:
    for i in range(80):
        f.write(f'[2026-12-18T03:00:{i%60:02d}.000-0500][{100 + 3*i:.3f}s][1][2][info] GC({i}) Pause Young (Normal) (G1 Evacuation Pause) 3000M->300M(31744M) 50.000ms\n')
g3 = os.path.join(TMP, 'gc-empty'); os.makedirs(g3); open(os.path.join(g3, 'gc.log'), 'w').write('garbage\n')
check('gcwin MET', 'service_loss(all STW)=MET' in py(os.path.join(HD, 'gcwin.py'), g), True)
check('gcwin not met', 'service_loss(all STW)=not met' in py(os.path.join(HD, 'gcwin.py'), g2), True)
check('gcwin empty', py(os.path.join(HD, 'gcwin.py'), g3).strip(), 'no pauses')
# kcalc.py (stage 2, unchanged) on stage 2's own sstablemetadata outputs (known answers K_T = 6,618, K_C = 32)
kt = py(os.path.join(HD, 'kcalc.py'), os.path.join(PREP, 'meta-W.txt'), os.path.join(PREP, 'meta-T-nb-9-S.txt'))
kc = py(os.path.join(HD, 'kcalc.py'), os.path.join(PREP, 'meta-W.txt'))
check('kcalc stage-2 T', kt.strip().splitlines()[-1].split()[-1], 'K=6618')
check('kcalc stage-2 C', kc.strip().splitlines()[-1].split()[-1], 'K=32')
bad = os.path.join(TMP, 'bad-meta.txt'); open(bad, 'w').write('not a histogram\n')
check('kcalc malformed -> fallback 10000 (gate must not rely on it)', py(os.path.join(HD, 'kcalc.py'), bad).strip().splitlines()[-1].split()[-1], 'K=10000')
kf = os.path.join(TMP, 'kc-T.txt'); open(kf, 'w').write(kt)
bf = os.path.join(TMP, 'kc-bad.txt'); open(bf, 'w').write(py(os.path.join(HD, 'kcalc.py'), bad))
check('kgate stage-2 K 6618 >= 4000', py(os.path.join(HD, 'kgate.py'), kf, '4000').split()[1], 'PASS')
check('kgate stage-2 K 6618 < 8858', py(os.path.join(HD, 'kgate.py'), kf, '8858').split()[1], 'FAIL')
check('kgate malformed', py(os.path.join(HD, 'kgate.py'), bf, '8858').split()[1], 'FAIL')
print(f'KAT {ok}/{tot}')
