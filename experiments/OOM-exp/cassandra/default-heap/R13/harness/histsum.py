#!/usr/bin/env python3
"""R13 A11 (new; frozen with DESIGN.md section 6): histsum.py <jcmd GC.class_histogram output> -> JSON.
Decoded-request classes (stage 2's set, case section 3.3): java.nio.HeapByteBuffer, [B, [Ljava.lang.Object;,
java.util.ArrayList, org.apache.cassandra.utils.MD5Digest. A class histogram cannot split byte[] by length (the dump could:
byte[1]), so two shares are given: 'share_lo' without [B and 'share_hi' with all [B. Holder rule (V5): share_lo >= 0.50
-> "decoded requests"; else share_hi >= 0.50 -> "decoded requests (byte[] included)"; else "other". A file without the
'Total' line (cut, killed during the walk, attach error) -> valid false, holder NA."""
import json, re, sys

DEC = ['java.nio.HeapByteBuffer', '[B', '[Ljava.lang.Object;', 'java.util.ArrayList', 'org.apache.cassandra.utils.MD5Digest']
WATCH = ['org.apache.cassandra.transport.messages.BatchMessage', 'org.apache.cassandra.transport.Envelope',
         'org.apache.cassandra.db.Mutation', 'org.apache.cassandra.db.partitions.PartitionUpdate',
         'org.apache.cassandra.db.rows.BufferCell', 'org.apache.cassandra.db.rows.BTreeRow',
         'org.apache.cassandra.cql3.statements.BatchStatement']
ROW = re.compile(r'^\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)')
TOT = re.compile(r'^Total\s+(\d+)\s+(\d+)')


def summarize(path):
    cls = {}; total = None
    try:
        lines = open(path, errors='replace').read().splitlines()
    except OSError:
        lines = []
    for l in lines:
        m = ROW.match(l)
        if m:
            n, b, c = int(m.group(1)), int(m.group(2)), m.group(3)
            a = cls.setdefault(c, [0, 0]); a[0] += n; a[1] += b
            continue
        m = TOT.match(l)
        if m:
            total = (int(m.group(1)), int(m.group(2)))
    o = {'file': path, 'valid': total is not None and bool(cls)}
    if not o['valid']:
        o['holder'] = 'NA'
        return o
    o['total_instances'], o['total_bytes'] = total
    o['decoded'] = {c: cls.get(c, [0, 0]) for c in DEC}
    lo = sum(cls.get(c, [0, 0])[1] for c in DEC if c != '[B'); hi = lo + cls.get('[B', [0, 0])[1]
    o['share_lo'] = round(lo / total[1], 4); o['share_hi'] = round(hi / total[1], 4)
    o['watch'] = {c.rsplit('.', 1)[1]: cls.get(c, [0, 0])[0] for c in WATCH}
    o['top5'] = [(c, v[0], v[1]) for c, v in sorted(cls.items(), key=lambda x: -x[1][1])[:5]]
    o['holder'] = ('decoded requests' if o['share_lo'] >= 0.5 else
                   'decoded requests (byte[] included)' if o['share_hi'] >= 0.5 else 'other')
    return o


if __name__ == '__main__':
    print(json.dumps(summarize(sys.argv[1]), indent=1))
