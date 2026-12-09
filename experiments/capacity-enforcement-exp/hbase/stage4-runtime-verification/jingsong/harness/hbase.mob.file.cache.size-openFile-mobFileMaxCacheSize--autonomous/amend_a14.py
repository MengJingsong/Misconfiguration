#!/usr/bin/env python3
"""Adds amendment A14 (2026-12-08, after the cluster tier's attempt a) to case-amended.md. Usage: amend_a14.py <file>"""
import sys
p = sys.argv[1]
t = open(p).read()
anchor = "a heap band K9, or P1/P2 misses. **Confirmed — caps:** every band holds."
assert anchor in t and 'Amendment A14' not in t
block = ("\n\n> **Amendment A14 (2026-12-08, after attempt a of the cluster tier of run 1; a mistake that does not depend on "
         "the readings, so the cluster tier restarts with the A10 bands unchanged).** A11's flatness rule \"D'(S) ≥ ½ "
         "D'(5000) for S ∈ {20, 200, 1000}\" contradicts A10's own prediction at S = 1000: K9 predicts D'(1000) = "
         "998/2000 = 0.499 × D'(5000), so the threshold for *flat* sits inside the band for *follows* and fires on a "
         "reading that matches the prediction. The rule now applies only to the S whose predicted fraction of D'(5000) "
         "is ≤ ¼ (S = 20: 0.0045; S = 200: 0.091), where *flat* (≥ ½) and *follows* are at least ¼ of the control "
         "apart; S = 1000 stays covered by K9. Script: `harness/analyze_cluster_v2.py` (that one condition changed; "
         "known-answer set re-run, 26/26, plus a flat case). The unit tier is not affected (its rule applies at S = 10 "
         "and 50, predicted fractions 0.04 and 0.22). Attempt a's readings and both analyses (frozen v1, v2) are kept "
         "in the results file.")
t = t.replace(anchor, anchor + block)
open(p, 'w').write(t)
print('ok')
