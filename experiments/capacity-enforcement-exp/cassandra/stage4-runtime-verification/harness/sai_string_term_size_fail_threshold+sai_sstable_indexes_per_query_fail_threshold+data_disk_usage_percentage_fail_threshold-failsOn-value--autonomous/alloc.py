# S4-A1(c): per-query read-thread allocation from `jfr print --json --events jdk.ThreadAllocationStatistics`.
# The events come in batches (one event per thread, each with its own timestamp; period everyChunk = one batch at the
# recording's start and one at its end). Batches are split where consecutive timestamps are > 0.5 s apart.
# Per thread: value in the last batch minus value in the first batch; a thread absent from the first batch starts from 0.
# Sum over threads named ReadStage-* and Native-Transport-Requests-*, divided by the query count.
# (v2, 2026-12-02: v1 took only the single earliest timestamp as the first sample - defect D3.)
import sys, json, re
from datetime import datetime
def ts(s):
    m = re.match(r'(.*T\d\d:\d\d:\d\d)(\.\d+)?(.*)$', s)
    frac = (m.group(2) or '.0')[:7]
    return datetime.fromisoformat(m.group(1) + frac.ljust(7, '0') + m.group(3)).timestamp()
d = json.load(open(sys.argv[1])); n = int(sys.argv[2])
rows = []
for e in d['recording']['events']:
    v = e['values']; th = v.get('thread') or {}
    rows.append((ts(v['startTime']), th.get('javaName') or th.get('osName') or '', int(v['allocated'])))
rows.sort()
batches = []; last = None
for r in rows:
    if last is None or r[0] - last > 0.5: batches.append([])
    batches[-1].append(r); last = r[0]
first = {name: a for _, name, a in batches[0]}
lastv = {}
for b in batches:
    for _, name, a in b: lastv[name] = a
tot = 0
for name in sorted(lastv):
    if name.startswith('ReadStage-') or name.startswith('Native-Transport-Requests-'):
        f = first.get(name, 0); print('thread=%s first=%d last=%d delta=%d%s' % (name, f, lastv[name], lastv[name] - f, '' if name in first else ' (new)'))
        tot += lastv[name] - f
print('events=%d batches=%s threads=%d read_threads_total=%d per_query=%.0f' % (len(rows), [len(b) for b in batches], len(lastv), tot, tot / n))
