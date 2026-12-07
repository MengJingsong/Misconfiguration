#!/usr/bin/env python3
"""Count ops and ACL entries per OP_SET_ACL in an `hdfs oev` XML file (streamed line by line).
Usage: python3 -I editstats.py <label> <seg.xml>...  -> one EDITSTATS line."""
import sys
from collections import Counter

label = sys.argv[1]
ops = Counter()
per_op = Counter()
for path in sys.argv[2:]:
    cur = None
    n = 0
    with open(path) as f:
        for line in f:
            s = line.strip()
            if s.startswith('<OPCODE>'):
                cur = s[len('<OPCODE>'):-len('</OPCODE>')]
                ops[cur] += 1
                n = 0
            elif s == '<ENTRY>' and cur == 'OP_SET_ACL':
                n += 1
            elif s == '</RECORD>':
                if cur == 'OP_SET_ACL':
                    per_op[n] += 1
                cur = None
print('EDITSTATS label=%s OP_SET_ACL=%d entriesPerOp=%s ops=%s' % (
    label, ops.get('OP_SET_ACL', 0), dict(sorted(per_op.items())), dict(sorted(ops.items()))))
