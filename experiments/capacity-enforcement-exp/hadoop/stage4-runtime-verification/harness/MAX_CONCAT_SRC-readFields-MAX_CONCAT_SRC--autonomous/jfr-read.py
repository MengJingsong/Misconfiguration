# A6: list jdk.ObjectAllocationOutsideTLAB events from `jfr print --json` output.
# Usage: python3 -I jfr-read.py <events.json> <case>
import json, sys
d = json.load(open(sys.argv[1])); case = sys.argv[2]
evs = d['recording']['events']
ARR = ('java.lang.String[]', '[Ljava.lang.String;', 'org.apache.hadoop.hdfs.server.namenode.INodeFile[]',
       '[Lorg.apache.hadoop.hdfs.server.namenode.INodeFile;')
# 2026-11-25 fix: jfr --json spells class names with '/' (e.g. '[Ljava/lang/String;'); normalise to '.'
def cname(v): return ((v.get('objectClass') or {}).get('name', '?')).replace('/', '.')
def frames(e):
    st = e['values'].get('stackTrace') or {}
    out = []
    for f in st.get('frames', []) or []:
        m = f.get('method') or {}
        t = (m.get('type') or {}).get('name', '?')
        out.append('%s.%s:%s' % (t, m.get('name', '?'), f.get('lineNumber')))
    return out
n_all = 0; big = 0
for e in evs:
    v = e['values']; cls = cname(v); size = v.get('allocationSize')
    n_all += 1
    fr = frames(e)
    on_rf = any('ConcatDeleteOp.readFields' in f for f in fr)
    on_apply = any('FSEditLogLoader.applyEditLogOp' in f for f in fr)
    if cls in ARR or (size is not None and size >= 1048576):
        big += 1
        print('JFR case=%s class=%s size=%s readFields=%s applyEditLogOp=%s top=%s' % (
            case, cls, size, on_rf, on_apply, ' < '.join(fr[:4])))
print('JFRSUM case=%s outsideTLAB_events=%d listed=%d strArr_readFields=%d' % (case, n_all, big,
      sum(1 for e in evs if cname(e['values']) in ARR[:2]
          and any('ConcatDeleteOp.readFields' in f for f in frames(e)))))
