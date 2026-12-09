#!/usr/bin/env python3
"""Rank the phase-2 true positives for upstream reporting (W3 of the 2026-12-08 pipeline review).

Reads experiments/OOM-exp/<system>/cases/_INDEX.md through paper/results.py (same parsing, same vocabulary) and
prints a Markdown table, most report-worthy first. Nothing here is typed by hand except the ranking rules below and
the root-cause groups (ROOT), which merge variants of one defect into one report (review item W4).

Ranking key (lower first): trigger condition, then privilege, then JIRA state.
  condition : alone 0 · given an outside condition 1 · not client-triggerable 2
  privilege : no credentials 0 (Cassandra network peer / pre-auth; Hadoop unauthenticated client)
              any login 1 (Cassandra login role, no grants; Hadoop any user name — under `simple` auth this is also no
              credential, which W2's Kerberos reruns must settle) · data role / job submitter 2 · DDL role 3
  JIRA      : new 0 · known-fixed (incomplete) 1 · known-open 2 · known-fixed (not in release) 3 · documented only 4
Proposed action from the JIRA label:
  new                         -> new report
  known-fixed (incomplete)    -> new report that names the earlier fix as incomplete
  known-open (exact)          -> reproduction added to the existing issue
  known-open (partial)        -> new report linked to the partial issue
  known-fixed (not in release)-> ask for a backport only; no new report
  documented only             -> documentation/hardening note, lowest priority
Usage: python3 paper/upstream-report/candidates.py [--all]   (default: only rows whose action is a report)
"""
import importlib.util, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location('results', os.path.join(ROOT_DIR, 'paper', 'results.py'))
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)

COND = {'alone': 0, 'given an outside condition': 1, 'not client-triggerable': 2}
PRIV = {'network peer (no credentials)': 0, 'pre-auth': 0, 'unauthenticated client': 0,
        'login role, no grants': 1, 'any user name': 1,
        'data role': 2, 'job submitter': 2, 'DDL role': 3, '-': 9}
JIRA = {'new': 0, 'known-fixed (incomplete)': 1, 'known-open': 2, 'known-fixed (not in release)': 3,
        'documented only': 4}

# Variants of one defect, reported once (W4). Key = (system, case) -> group label. Filled from the case files'
# own cross-references (PAPER-PLAN §7/§7b, pipeline review W4); extend when a new overlap is found.
ROOT = {
    ('cassandra', 'U18'): 'C-internode-forged-peer', ('cassandra', 'B30'): 'C-internode-forged-peer',
    ('cassandra', 'B31'): 'C-internode-forged-peer',
    ('cassandra', 'U4'): 'C-unpaged-read-holder', ('cassandra', 'U10'): 'C-unpaged-read-holder',
    ('cassandra', 'B17'): 'C-unpaged-read-holder',
    ('hadoop', 'U12'): 'H-RM-launch-context', ('hadoop', 'B33'): 'H-RM-launch-context',
    ('hadoop', 'S1'): 'H-batched-listing', ('hadoop', 'B30'): 'H-batched-listing',
    ('hadoop', 'B9'): 'H-concat-blocks',
}

HEAP_RE = re.compile(r'(largest failing (?:heap|direct) [^;]{0,40}|(?:no OOM at the )?default (?:30 GiB )?heap[^;]{0,40}|'
                     r'15,872 ?MiB|up to [\d,. ]+GiB|fails to [\d,. ]+GiB)', re.I)


def action(label, match):
    if label == 'new': return 'new report'
    if label == 'known-fixed (incomplete)': return 'new report (earlier fix incomplete)'
    if label == 'known-open': return 'add reproduction to existing issue' if match == 'exact' else 'new report, linked'
    if label == 'known-fixed (not in release)': return 'backport request only'
    if label == 'documented only': return 'doc/hardening note'
    return '?'


def collect():
    out = []
    for system in ('cassandra', 'hadoop'):
        path = os.path.join(ROOT_DIR, 'experiments', 'OOM-exp', system, 'cases', '_INDEX.md')
        for r in R.rows(path):
            try:
                if R.verdict(r) != 'true positive': continue
            except Exception:
                continue
            # results.case_id picks the first parenthesised id, which for B19's row is its arm "(T2)"; prefer a
            # case-letter id inside parentheses here (B, C, U, R, S).
            m = re.search(r'\(([BCURS]\d+(?:-[A-Z]+)?)\b', r['Case'])
            cid = m.group(1) if m else R.case_id(r)
            jl, jm = R.jira(r)
            cc, cp = R.client(r)
            heap = '; '.join(dict.fromkeys(m.group(0).strip() for m in HEAP_RE.finditer(r['Result (one line)'])))
            out.append(dict(system=system, case=cid, mech=R.mech(r), jira=jl, match=jm, cond=cc, priv=cp,
                            act=action(jl, jm), group=ROOT.get((system, cid), ''), heap=heap or '–',
                            key=(COND.get(cc, 9), PRIV.get(cp, 9), JIRA.get(jl, 9), system, cid)))
    return sorted(out, key=lambda d: d['key'])


def main():
    show_all = '--all' in sys.argv
    rows = collect()
    reportable = [d for d in rows if d['act'] not in ('backport request only', 'doc/hardening note')]
    print('# Upstream-report candidates (generated by `paper/upstream-report/candidates.py`; do not edit by hand)\n')
    print('True positives: %d; with a report action: %d; backport only: %d; doc note: %d.\n' % (
        len(rows), len(reportable), sum(d['act'] == 'backport request only' for d in rows),
        sum(d['act'] == 'doc/hardening note' for d in rows)))
    groups = {}
    for d in reportable:
        g = d['group'] or '%s-%s' % (d['system'][0].upper(), d['case'])
        groups.setdefault(g, []).append(d)
    print('Distinct reports after merging variants (W4): %d (Cassandra %d, Hadoop %d).\n' % (
        len(groups), sum(v[0]['system'] == 'cassandra' for v in groups.values()),
        sum(v[0]['system'] == 'hadoop' for v in groups.values())))
    print('| Rank | System | Case | Root-cause group | Trigger | Privilege | Mechanism | JIRA (3-a) | Action | Heap evidence in the index row |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for i, d in enumerate(rows if show_all else reportable, 1):
        jira = d['jira'] + ('' if d['match'] in ('-', '') else ' (%s)' % d['match'])
        print('| %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            i, d['system'], d['case'], d['group'] or '–', d['cond'], d['priv'], d['mech'], jira, d['act'],
            d['heap'].replace('|', '/')))


if __name__ == '__main__':
    main()
