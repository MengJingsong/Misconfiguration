# S4-A1(c): per-query read-thread allocation from `jfr print --json --events jdk.ThreadAllocationStatistics`.
# Per thread: last value minus first; a thread first seen after the first sample starts from 0. Sum over threads named
# ReadStage-* and Native-Transport-Requests-*, divided by the query count.
import sys, json
d = json.load(open(sys.argv[1])); n = int(sys.argv[2])
ev = d['recording']['events']
samples = []
for e in ev:
    v = e['values']; th = v.get('thread') or {}
    name = th.get('javaName') or th.get('osName') or ''
    samples.append((v['startTime'], name, int(v['allocated'])))
times = sorted(set(s[0] for s in samples)); first_t = times[0] if times else None
per = {}
for t, name, a in sorted(samples):
    if name not in per: per[name] = [a if t == first_t else 0, a]
    else: per[name][1] = a
tot = 0
for name, (f, l) in sorted(per.items()):
    if name.startswith('ReadStage-') or name.startswith('Native-Transport-Requests-'):
        print('thread=%s first=%d last=%d delta=%d' % (name, f, l, l - f)); tot += l - f
print('samples=%d timestamps=%d threads=%d read_threads_total=%d per_query=%.0f' % (len(samples), len(times), len(per), tot, tot / n))
