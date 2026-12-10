#!/usr/bin/env python3
"""Rank the phase-2 true positives for upstream reporting (W3 of the 2026-12-08 pipeline review).

Reads experiments/OOM-exp/<system>/cases/_INDEX.md for Cassandra, Hadoop and HBase through paper/results.py (same parsing, same vocabulary) and
prints a Markdown table, most report-worthy first. Nothing here is typed by hand except the ranking rules below and
the root-cause groups (ROOT), which merge variants of one defect into one report (review item W4).

Ranking key (lower first): trigger condition, then privilege, then JIRA state.
  condition : alone 0 · given an outside condition 1 · not client-triggerable 2
  privilege : no credentials 0 (Cassandra network peer / pre-auth; Hadoop unauthenticated client)
              any login 1 (Cassandra login role, no grants; Hadoop any user name — under `simple` auth this is also no
              credential, which W2's Kerberos reruns must settle) · data role / job submitter 2 · DDL role 3
              HBase: every 3-b level reads "unauthenticated network client [<secured level>]"; the bracket decides, at
              its lowest tier: any authenticated principal, no grant 1 · table reader / table writer / table writer +
              reader 2 · table creator 3 (a heap condition inside the bracket does not raise the tier by itself;
              see RAISED)
  RAISED    : a privilege level that holds only under a further condition is ranked one tier higher
              (owner, 2026-12-10); the cases are listed in RAISED with the condition
  JIRA      : new 0 · known-fixed (incomplete) 1 · known-open 2 · known-wontfix / by design 3 ·
              known-fixed (not in release) 4 · documented only 5
Proposed action from the JIRA label:
  new                         -> new report
  known-fixed (incomplete)    -> new report that names the earlier fix as incomplete
  known-open (exact)          -> reproduction added to the existing issue
  known-open (partial)        -> new report linked to the partial issue
  known-wontfix / by design   -> new report challenging the by-design ruling (low priority)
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
        'data role': 2, 'job submitter': 2, 'DDL role': 3, '-': 9,
        # HBase secured levels (the bracket after "unauthenticated network client"; hbase_priv below)
        'any authenticated principal, no grant': 1, 'table reader': 2, 'table writer': 2, 'table writer + reader': 2,
        'table creator': 3}
JIRA = {'new': 0, 'known-fixed (incomplete)': 1, 'known-open': 2, 'known-wontfix / by design': 3,
        'known-fixed (not in release)': 4, 'documented only': 5}
PREFIX = {'cassandra': 'C', 'hadoop': 'H', 'hbase': 'HB'}  # group-label prefix; HBase needs two letters (Hadoop has H)
HBASE_TERMS = {'no grant': 'any authenticated principal, no grant', 'table writer + reader': 'table writer + reader',
               'table reader': 'table reader', 'table writer': 'table writer', 'table creator': 'table creator'}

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
    # HBase (2026-12-09): no merges. Each pair below shares an area or an amplifier but has a different holder or a
    # different missing charge, so one fix would not fix both (paths under experiments/OOM-exp/hbase/):
    #  B6 / B9 (both the RSRpcServices multi cap): B6 skips the cap (header without VersionInfo), holder the result
    #    cells; B9 trips it, holder the per-action stringified exception pairs (stage3b-client-trigger/B9.md:258,
    #    B9 case file :99).
    #  B3 / B4 (both on the event loop before the call-queue charge): B3 holds the decompressed cell block, B4 the
    #    parsed protobuf param graph; B4's intervention excludes cell blocks (ServerCall.param case file :518) and
    #    B3's design uses an empty param (CellBlockBuilder.decompress case file :114).
    #  B9 / B11: B9's diagnostic patch R removed B11's render holder and B9 still failed (0.83 M vs 1.68 M pairs at
    #    the OOM): amplifier only (stage3b-client-trigger/B9.md:8, :69).
    #  B4 / B9: B4's parsed MultiRequest is co-resident in B9's heap, "recorded, not counted" (B9 case file :100, :497).
    #  C7 / U5: C7's re-sent responses hold U5's Netty direct copy, but as an amplifier after the kill; C7's holder is
    #    the row's blocks + cell block (stage3b-client-trigger/C7.md:107-108, C7 case file :578-579).
    #  B2 / B11 and B1 / B11: the TaskMonitor render (B11's holder) appeared as a secondary copier in B2's 6 GiB dump
    #    and B1's T-def-3 dump; B2's holder is the fatal-error log buffer, B1's the merged Append cells
    #    (MasterRpcServices.reportRSFatalError case file :613, B11 case file :541-545).
    #  The 15 wave-1 duplicates closed as covered by B3, S8, B4 (wave1-plan.md:74) are not true positives here.
    # Cross-system: no group spans systems (different code bases; no fix in one ships in another).
}

# Conditional privilege levels, ranked one tier higher (owner, 2026-12-10; TODO A11). Key = (system, case) -> condition.
RAISED = {
    ('hbase', 'B11'): 'no grant only at RS heap <= ~5 GiB or with writes blocked by the global memstore',
    ('hbase', 'S8'): 'table writer only given an existing region x family layout, else table creator',
}

HEAP_RE = re.compile(r'(largest failing (?:heap|direct) [^;]{0,40}|(?:no OOM at the )?default (?:30 GiB )?heap[^;]{0,40}|'
                     r'15,872 ?MiB|up to [\d,. ]+GiB|fails to [\d,. ]+GiB)', re.I)


def hbase_priv(r):
    """Lowest-tier HBase secured level from the bracket after 'unauthenticated network client' (stage 3-b)."""
    m = re.search(r'unauthenticated network client \[([^\]]*)\]', R.link_text(r['Client (stage 3-b)']))
    if not m: return None
    hits = [(PRIV[lab], m.group(1).find(t), -len(t), lab) for t, lab in HBASE_TERMS.items() if t in m.group(1)]
    return min(hits)[3] if hits else None


def action(label, match):
    if label == 'new': return 'new report'
    if label == 'known-fixed (incomplete)': return 'new report (earlier fix incomplete)'
    if label == 'known-open': return 'add reproduction to existing issue' if match == 'exact' else 'new report, linked'
    if label == 'known-wontfix / by design': return 'new report challenging the by-design ruling (low priority)'
    if label == 'known-fixed (not in release)': return 'backport request only'
    if label == 'documented only': return 'doc/hardening note'
    return '?'


def collect():
    out = []
    for system in ('cassandra', 'hadoop', 'hbase'):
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
            if system == 'hbase': cp = hbase_priv(r) or cp
            heap = '; '.join(dict.fromkeys(m.group(0).strip() for m in HEAP_RE.finditer(r['Result (one line)'])))
            tier = PRIV.get(cp, 9)
            if (system, cid) in RAISED:
                tier += 1; cp = f'{cp} (conditional, ranked one tier higher)'
            out.append(dict(system=system, case=cid, mech=R.mech(r), jira=jl, match=jm, cond=cc, priv=cp,
                            act=action(jl, jm), group=ROOT.get((system, cid), ''), heap=heap or '–',
                            key=(COND.get(cc, 9), tier, JIRA.get(jl, 9), system, cid)))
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
        g = d['group'] or '%s-%s' % (PREFIX[d['system']], d['case'])
        groups.setdefault(g, []).append(d)
    systems = list(dict.fromkeys(d['system'] for d in sorted(rows, key=lambda d: d['system'])))
    print('Distinct reports after merging variants (W4): %d (%s).\n' % (len(groups), ', '.join(
        '%s %d' % (s.capitalize() if s != 'hbase' else 'HBase', sum(v[0]['system'] == s for v in groups.values()))
        for s in systems)))
    print('| Rank | System | Case | Root-cause group | Trigger | Privilege | Mechanism | JIRA (3-a) | Action | Heap evidence in the index row |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for i, d in enumerate(rows if show_all else reportable, 1):
        jira = d['jira'] + ('' if d['match'] in ('-', '') else ' (%s)' % d['match'])
        print('| %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |' % (
            i, d['system'], d['case'], d['group'] or '–', d['cond'], d['priv'], d['mech'], jira, d['act'],
            d['heap'].replace('|', '/')))


if __name__ == '__main__':
    main()
