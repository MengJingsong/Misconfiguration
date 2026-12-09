#!/usr/bin/env python3
"""Runs the frozen analysis scripts on every known-answer input (A8) and compares the verdict prefix with
expected.txt. Usage: known_answer.py  -> prints one line per input and exits 1 on any mismatch."""
import glob
import os
import subprocess
import sys

H = os.path.dirname(os.path.abspath(__file__))
bad = 0
for kind, script, args in (('unit', 'analyze_unit.py', []), ('cluster', 'analyze_cluster.py', ['400', '4000'])):
    for d in sorted(glob.glob(os.path.join(H, 'known-answer', kind, '*'))):
        exp = open(os.path.join(d, 'expected.txt')).read().strip()
        out = subprocess.run([sys.executable, os.path.join(H, script), d] + args, stdout=subprocess.PIPE,
                             universal_newlines=True).stdout
        v = [l for l in out.splitlines() if 'VERDICT:' in l]
        got = v[-1].split('VERDICT: ', 1)[1] if v else '<none>'
        ok = got.startswith(exp)
        bad += not ok
        print('%-4s %-8s %-22s expected=%-26s got=%s' % ('OK' if ok else 'BAD', kind, os.path.basename(d), exp, got))
sys.exit(1 if bad else 0)
