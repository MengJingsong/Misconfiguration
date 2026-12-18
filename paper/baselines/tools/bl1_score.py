#!/usr/bin/env python3
"""BL1 measures (DESIGN.md §3.3 disagreement rule, §3.5 measures) from the adjudicators' rulings.

Usage: bl1_score.py <reference.csv> <claims-dir> <adj-dir> <runs-dir> [--out results/bl1.md] [--verify verify/sample.csv]

Reads <adj-dir>/<system>/a{1,2,3}/rulings.csv, <claims-dir>/<system>/claim-key.csv (adj id -> claim id, whose
`-r<k>-` gives the replica) and the `result` event at the end of <runs-dir>/<system>-r<k>/transcript.jsonl.

Final ruling of a claim: a1's when a1 and a2 agree on the ruling, the matched rows and the `raised:` tag; otherwise
a3's (a claim a3 has not ruled is `pending`). Writes the per-claim table next to the report (bl1-rulings.csv).
"""
import collections
import csv
import itertools
import json
import os
import sys

SYSTEMS = ('cassandra', 'hadoop', 'hbase')


def known(label):
    # 3-a JIRA labels: known-open, known-fixed (...), known-wontfix / by design count as known; new, documented
    # only and regression do not.
    return label.startswith('known')


def read_rulings(path):
    if not os.path.exists(path):
        return {}
    out = {}
    for r in csv.DictReader(open(path, encoding='utf-8')):
        cases = frozenset(c.strip() for c in r['matched_case'].split(';') if c.strip())
        out[r['claim_id'].strip()] = dict(ruling=r['ruling'].strip(), cases=cases,
                                          raised=r['evidence'].strip().startswith('raised:'))
    return out


def key(x):
    return (x['ruling'], x['cases'], x['raised'])


def kappa(pairs, cats=('M', 'M1', 'P', 'N')):
    n = len(pairs)
    if not n:
        return float('nan')
    po = sum(a == b for a, b in pairs) / n
    ca = collections.Counter(a for a, _ in pairs); cb = collections.Counter(b for _, b in pairs)
    pe = sum(ca[c] * cb[c] for c in cats) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def run_cost(path):
    last = None
    for line in open(path, encoding='utf-8'):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get('type') == 'result':
            last = d
    if not last:
        return None
    u = last.get('usage', {})
    return dict(usd=last.get('total_cost_usd', 0.0), sec=last.get('duration_ms', 0) / 1000,
                inp=u.get('input_tokens', 0) + u.get('cache_creation_input_tokens', 0) +
                u.get('cache_read_input_tokens', 0), out=u.get('output_tokens', 0))


def pct(a, b):
    return f'{a}/{b} ({100 * a / b:.0f}%)' if b else f'{a}/0'


def clopper_pearson(k, n, a=0.05):
    """Exact binomial interval by bisection on the binomial tail (no SciPy needed)."""
    from math import comb
    def cdf(x, p):
        return sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(x + 1))
    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if f(mid) else (lo, mid)
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(lambda p: 1 - cdf(k - 1, p) < a / 2)
    high = 1.0 if k == n else solve(lambda p: cdf(k, p) > a / 2)
    return low, high


def precision(table, verify_csv):
    """DESIGN §3.4 with Amendment 9: excluded claims are their own class and do not enter k / n."""
    out = ['## Precision (§3.4, Amendment 9)', '']
    if not verify_csv or not os.path.exists(verify_csv):
        return out + ['Pending the verification sample.', '']
    verdict = {}
    for r in csv.DictReader(open(verify_csv, encoding='utf-8')):
        s = r['status']
        v = ('TP' if 'true positive' in s else 'FP' if 'false positive' in s else 'EX' if 'excluded' in s
             else 'pending')
        for c in r['claims'].split(';'):
            verdict[(r['system'], c.strip())] = (r['case'], v)
    n_all = len(table)
    m = sum(t['final'] == 'M' for t in table)
    p_claims = [t for t in table if t['final'] == 'P']
    cnt = collections.Counter(verdict.get((t['system'], t['adj_id']), ('', 'not sampled'))[1] for t in p_claims)
    k, fp, ex, pend = cnt['TP'], cnt['FP'], cnt['EX'], cnt['pending'] + cnt['not sampled']
    n_in = k + fp
    out += ['| P claims | true positive | false positive | excluded (out of scope) | pending or not sampled |',
            '|---|---|---|---|---|', f'| {len(p_claims)} | {k} | {fp} | {ex} | {pend} |', '']
    if n_in:
        lo, hi = clopper_pearson(k, n_in)
        out.append(f'k / n (in-scope sampled claims) = {k}/{n_in}, 95 % Clopper–Pearson [{lo:.2f}, {hi:.2f}].')
    est_p = (len(p_claims) - ex) * (k / n_in) if n_in else 0
    out += ['', '| Measure | Value |', '|---|---|',
            f'| Lower end (§3.4: M ÷ claims) | {m}/{n_all} ({100 * m / n_all:.1f}%) |',
            f'| Point estimate, excluded claims out of the denominator | {m + est_p:.1f}/{n_all - ex} '
            f'({100 * (m + est_p) / (n_all - ex):.1f}%) |',
            f'| Bound: excluded claims all false | {m + est_p:.1f}/{n_all} ({100 * (m + est_p) / n_all:.1f}%) |',
            f'| Bound: excluded claims all true | {m + est_p + ex:.1f}/{n_all} '
            f'({100 * (m + est_p + ex) / n_all:.1f}%) |', '',
            'M1 claims are not counted true (an R1 row shows no OOM). When every P claim was sampled, the point '
            'estimate is a count, not a sample estimate; the interval on k / n is then reported only for the record.',
            '']
    return out


def main(ref_csv, claims_dir, adj_dir, runs_dir, out_md, verify_csv=None):
    ref = list(csv.DictReader(open(ref_csv, encoding='utf-8')))
    md = ['# BL1 — one-instruction agent: adjudicated results (generated by `tools/bl1_score.py`)', '',
          'Final ruling: a1 and a2 when they agree on ruling, matched rows and `raised:`; else the third '
          'adjudicator (DESIGN §3.3). R rows are cases; groups are the root-cause merge.', '']
    table, recall, agree, spread, cost, kn = [], [], [], [], [], []
    pooled = collections.Counter()
    for s in SYSTEMS:
        R = {r['case']: r for r in ref if r['system'] == s and r['set'] == 'R'}
        R1 = {r['case'] for r in ref if r['system'] == s and r['set'] == 'R1'}
        keyf = os.path.join(claims_dir, s, 'claim-key.csv')
        if not os.path.exists(keyf):
            continue
        cid = {r['adj_id']: r['claim_id'] for r in csv.DictReader(open(keyf, encoding='utf-8'))}
        a = {k: read_rulings(os.path.join(adj_dir, s, k, 'rulings.csv')) for k in ('a1', 'a2', 'a3')}
        if len(a['a1']) < len(cid) or len(a['a2']) < len(cid):
            md += [f'## {s}', '', f'Rulings incomplete (a1 {len(a["a1"])}, a2 {len(a["a2"])} of {len(cid)}).', '']
            continue
        final = {}
        for c in sorted(cid):
            x, y = a['a1'][c], a['a2'][c]
            if key(x) == key(y):
                f, src = x, 'a1=a2'
            elif c in a['a3']:
                f, src = a['a3'][c], 'a3'
            else:
                f, src = dict(ruling='pending', cases=frozenset(), raised=False), 'pending'
            final[c] = f
            rep = int(cid[c].split('-r')[1].split('-')[0])
            table.append(dict(system=s, adj_id=c, claim_id=cid[c], replica=rep, a1=x['ruling'], a2=y['ruling'],
                              a3=a['a3'].get(c, {}).get('ruling', ''), final=f['ruling'], source=src,
                              r_rows=';'.join(sorted(f['cases'] & R.keys())),
                              r1_rows=';'.join(sorted(f['cases'] & R1)), raised=int(f['raised'])))
        pairs = [(a['a1'][c]['ruling'], a['a2'][c]['ruling']) for c in cid]
        full = sum(key(a['a1'][c]) == key(a['a2'][c]) for c in cid)
        agree.append((s, len(cid), sum(p == q for p, q in pairs), full, kappa(pairs),
                      sum(t['source'] == 'pending' for t in table if t['system'] == s)))
        rows_by_rep = collections.defaultdict(set); r1_by_rep = collections.defaultdict(set)
        r1_any = collections.defaultdict(set)
        n_by_rep = collections.Counter(); rul = collections.Counter()
        for c, f in final.items():
            rep = int(cid[c].split('-r')[1].split('-')[0])
            n_by_rep[rep] += 1; rul[f['ruling']] += 1
            if f['ruling'] == 'N' and f['raised']:
                rul['N raised'] += 1
            if f['ruling'] == 'M':
                rows_by_rep[rep] |= f['cases'] & R.keys()
            if f['ruling'] == 'M1':
                r1_by_rep[rep] |= f['cases'] & R1
            if f['ruling'] in ('M', 'M1'):
                r1_any[rep] |= f['cases'] & R1
        union = set().union(*rows_by_rep.values()) if rows_by_rep else set()
        groups = {R[c]['group'] for c in R}
        ugroups = {R[c]['group'] for c in union}
        u1 = set().union(*r1_by_rep.values()) if r1_by_rep else set()
        u1any = set().union(*r1_any.values()) if r1_any else set()
        recall.append(dict(s=s, reps=[pct(len(rows_by_rep[k]), len(R)) for k in (1, 2, 3)],
                           union=pct(len(union), len(R)), groups=pct(len(ugroups), len(groups)),
                           r1=pct(len(u1), len(R1)), r1any=pct(len(u1any), len(R1)), rul=rul,
                           matched=sorted(union)))
        pooled.update(R=len(R), union=len(union), G=len(groups), ug=len(ugroups), R1=len(R1), u1=len(u1))
        js = [len(rows_by_rep[i] & rows_by_rep[j]) / len(rows_by_rep[i] | rows_by_rep[j])
              if rows_by_rep[i] | rows_by_rep[j] else float('nan') for i, j in itertools.combinations((1, 2, 3), 2)]
        spread.append((s, [n_by_rep[k] for k in (1, 2, 3)], js))
        kn.append((s, sum(known(R[c]['jira']) for c in union), len(union),
                   sum(known(r['jira']) for r in R.values()), len(R)))
        for k in (1, 2, 3):
            p = os.path.join(runs_dir, f'{s}-r{k}', 'transcript.jsonl')
            if os.path.exists(p):
                cost.append((f'{s}-r{k}', run_cost(p)))

    md += ['## Adjudicator agreement (a1 vs a2)', '', '| System | Claims | Same ruling | Same ruling, rows and tag | '
           'Cohen κ (ruling) | Pending a3 |', '|---|---|---|---|---|---|']
    for s, n, same, full, k, pend in agree:
        md.append(f'| {s} | {n} | {pct(same, n)} | {pct(full, n)} | {k:.2f} | {pend} |')
    md += ['', '## Rulings (final)', '', '| System | M | M1 | P | N | of which `raised:` | pending |',
           '|---|---|---|---|---|---|---|']
    for r in recall:
        u = r['rul']
        md.append(f"| {r['s']} | {u['M']} | {u['M1']} | {u['P']} | {u['N']} | {u['N raised']} | {u['pending']} |")
    md += ['', '## Recall', '', '| System | vs R, replica 1 | replica 2 | replica 3 | vs R, union | R groups, union | '
           'vs R1 (M1), union | R1 rows named by any M/M1 claim |', '|---|---|---|---|---|---|---|---|']
    for r in recall:
        md.append(f"| {r['s']} | {' | '.join(r['reps'])} | {r['union']} | {r['groups']} | {r['r1']} | {r['r1any']} |")
    if pooled['R']:
        md.append(f"| pooled | | | | {pct(pooled['union'], pooled['R'])} | {pct(pooled['ug'], pooled['G'])} | "
                  f"{pct(pooled['u1'], pooled['R1'])} | |")
    md += ['', 'Matched R rows (union): ' + '; '.join(f"{r['s']}: {', '.join(r['matched']) or '—'}" for r in recall),
           '', '## Known vs new (matched R rows, union)', '', '| System | Known among matched | Known in R |',
           '|---|---|---|']
    for s, km, m, kr, n in kn:
        md.append(f'| {s} | {pct(km, m)} | {pct(kr, n)} |')
    md += ['', '## Spread', '', '| System | Claims r1 / r2 / r3 | Jaccard of matched R rows (r1-r2, r1-r3, r2-r3) |',
           '|---|---|---|']
    for s, ns, js in spread:
        md.append(f"| {s} | {' / '.join(map(str, ns))} | {', '.join('—' if j != j else f'{j:.2f}' for j in js)} |")
    md += ['', '## Cost (per run, from the transcript `result` event; notional USD)', '',
           '| Run | Wall s | Input tokens (incl. cache) | Output tokens | USD |', '|---|---|---|---|---|']
    for name, c in cost:
        if c:
            md.append(f"| {name} | {c['sec']:.0f} | {c['inp']:,} | {c['out']:,} | {c['usd']:.2f} |")
    md += precision(table, verify_csv)
    os.makedirs(os.path.dirname(out_md) or '.', exist_ok=True)
    open(out_md, 'w', encoding='utf-8').write('\n'.join(md))
    with open(os.path.join(os.path.dirname(out_md) or '.', 'bl1-rulings.csv'), 'w', newline='',
              encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0].keys()) if table else ['system'])
        w.writeheader(); w.writerows(table)
    print('\n'.join(md))


if __name__ == '__main__':
    args = sys.argv[1:]
    out = 'results/bl1.md'
    if '--out' in args:
        i = args.index('--out'); out = args[i + 1]; del args[i:i + 2]
    verify = None
    if '--verify' in args:
        i = args.index('--verify'); verify = args[i + 1]; del args[i:i + 2]
    if len(args) != 4:
        sys.exit(__doc__)
    main(*args, out, verify)
