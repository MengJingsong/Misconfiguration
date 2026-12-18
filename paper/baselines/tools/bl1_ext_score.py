#!/usr/bin/env python3
"""Score the BL1 sensitivity runs (DESIGN.md §9, Amendment 11).

    bl1_ext_score.py <reference.csv> <bl1-rulings.csv> <claims-dir> <verify/sample.csv> <runs-dir>
                     <E-claims> <E-adj> <B-claims> <B-adj> [--out results/bl1-ext.md]

<bl1-rulings.csv> and <claims-dir> are the r1–r3 results (bl1_score.py, claims.py); <E-*> and <B-*> are the
claims_ext.py outputs and adjudication directories (<adj>/<system>/a{1,2,3}/rulings.csv) for r4–r10 and BL1-b.
Final ruling as in Amendment 6 (a1 when a1 and a2 agree on ruling, matched rows and `raised:`, else a3). For BL1-b the
original rule's M (same_constraint = yes) counts a row only when every adjudicator behind the final ruling said yes for
it; the rulings file's same_constraint column lists those rows.
Writes the report and <out-stem>-rulings.csv.
"""
import collections
import csv
import itertools
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from bl1_score import SYSTEMS, kappa, key, known, pct, run_cost  # noqa: E402
from bl1_cost import usd_of  # noqa: E402

E_TAGS = [f'r{k}' for k in range(4, 11)]
B_TAGS = ['b1', 'b2', 'b3']
LOC_RE = re.compile(r'([\w$]+\.java):(\d+)')


def read(path):
    out = {}
    if not os.path.exists(path):
        return out
    for r in csv.DictReader(open(path, encoding='utf-8')):
        order = [c.strip() for c in r['matched_case'].split(';') if c.strip()]
        sc = [v.strip().lower() == 'yes' for v in r.get('same_constraint', '').split(';')]
        # one yes/no for the claim (the brief's form), or one per matched row in matched_case order
        same = dict(zip(order, sc)) if len(sc) == len(order) else {c: sc[0] for c in order}
        out[r['claim_id'].strip()] = dict(ruling=r['ruling'].strip(), cases=frozenset(order),
                                          raised=r['evidence'].strip().startswith('raised:'), same=same)
    return out


def locs(cell):
    return {(f, int(n)) for f, n in LOC_RE.findall(cell)}


def toks(cell):
    return frozenset(t.strip() for t in cell.split(';') if t.strip())


def adjudicate(kind, claims_dir, adj_dir, ref):
    """Final rulings of one kit kind; returns rows and per-system agreement."""
    rows, agree = [], []
    claims = {r['claim_id']: r for r in csv.DictReader(open(os.path.join(claims_dir, 'claims-all.csv'),
                                                               encoding='utf-8'))}
    for s in SYSTEMS:
        R = {r['case'] for r in ref if r['system'] == s and r['set'] == 'R'}
        R1 = {r['case'] for r in ref if r['system'] == s and r['set'] == 'R1'}
        cid = {r['adj_id']: r['claim_id'] for r in csv.DictReader(open(os.path.join(claims_dir, s, 'claim-key.csv'),
                                                                        encoding='utf-8'))}
        a = {k: read(os.path.join(adj_dir, s, k, 'rulings.csv')) for k in ('a1', 'a2', 'a3')}
        missing = [c for c in cid if c not in a['a1'] or c not in a['a2']]
        if missing:
            raise SystemExit(f'{kind} {s}: a1/a2 rulings missing for {len(missing)} claims')
        pairs = [(a['a1'][c]['ruling'], a['a2'][c]['ruling']) for c in cid]
        full = sum(key(a['a1'][c]) == key(a['a2'][c]) for c in cid)
        same_split = 0
        for c in sorted(cid):
            x, y = a['a1'][c], a['a2'][c]
            if key(x) == key(y):
                f, src = x, 'a1=a2'
                same = {c2: x['same'].get(c2, False) and y['same'].get(c2, False) for c2 in x['cases']}
                same_split += x['ruling'] == 'M' and x['same'] != y['same']
            elif c in a['a3']:
                f, src, same = a['a3'][c], 'a3', a['a3'][c]['same']
            else:
                f, src, same = dict(ruling='pending', cases=frozenset(), raised=False), 'pending', {}
            cl = claims[cid[c]]
            rows.append(dict(kind=kind, system=s, adj_id=c, claim_id=cid[c], replica=cl['replica'],
                             a1=x['ruling'], a2=y['ruling'], a3=a['a3'].get(c, {}).get('ruling', ''),
                             final=f['ruling'], source=src, r_rows=';'.join(sorted(f['cases'] & R)),
                             r1_rows=';'.join(sorted(f['cases'] & R1)), raised=int(f['raised']),
                             same_constraint=';'.join(c2 for c2 in sorted(f['cases'] & R) if same.get(c2))
                             if kind == 'B' else '',
                             constraint=cl['constraint'], location=cl['location']))
        agree.append((kind, s, len(cid), sum(p == q for p, q in pairs), full, kappa(pairs),
                      sum(1 for r in rows if r['kind'] == kind and r['system'] == s and r['source'] == 'pending'),
                      same_split))
    return rows, agree


def matched(rows, strict=False):
    """(system, replica) -> set of R cases with a final M."""
    out = collections.defaultdict(set)
    for t in rows:
        if t['final'] == 'M':
            rr = {c for c in t['r_rows'].split(';') if c}
            if strict:
                rr &= {c for c in t['same_constraint'].split(';') if c}
            out[(t['system'], str(t['replica']))] |= rr
    return out


def expected_union(sets, k):
    combos = list(itertools.combinations(sets, k))
    return sum(len(set().union(*c)) for c in combos) / len(combos)


def one_adjudicator(claims_dir, adj_dir, ref, who, strict=False):
    """(system, run tag) -> R cases ruled M by one adjudicator alone (strict: only rows with same_constraint yes)."""
    out = collections.defaultdict(set)
    for s in SYSTEMS:
        R = {r['case'] for r in ref if r['system'] == s and r['set'] == 'R'}
        cid = {r['adj_id']: r['claim_id'] for r in csv.DictReader(open(os.path.join(claims_dir, s, 'claim-key.csv'),
                                                                        encoding='utf-8'))}
        a = read(os.path.join(adj_dir, s, who, 'rulings.csv'))
        for c, claim in cid.items():
            x = a.get(c)
            if not x or x['ruling'] != 'M':
                continue
            tag = claim[len(s) + 1:].rsplit('-', 1)[0]
            rows = x['cases'] & R
            if strict:
                rows = {r for r in rows if x['same'].get(r)}
            out[(s, tag)] |= rows
    return out


def main(ref_csv, base_rulings, claims_dir, sample_csv, runs_dir, e_claims, e_adj, b_claims, b_adj, out_md):
    ref = list(csv.DictReader(open(ref_csv, encoding='utf-8')))
    R = {(r['system'], r['case']): r for r in ref if r['set'] == 'R'}
    nR = {s: sum(1 for k in R if k[0] == s) for s in SYSTEMS}
    nG = {s: len({r['group'] for k, r in R.items() if k[0] == s}) for s in SYSTEMS}
    NG = sum(nG.values())
    def G(s, cases):
        return {R[(s, c)]['group'] for c in cases}
    base = list(csv.DictReader(open(base_rulings, encoding='utf-8')))
    erows, eag = adjudicate('E', e_claims, e_adj, ref)
    brows, bag = adjudicate('B', b_claims, b_adj, ref)
    md = ['# BL1 sensitivity runs (DESIGN §9, Amendment 11; generated by `tools/bl1_ext_score.py`)', '',
          'E = replicas r4–r10 with the original prompt and brief; B = BL1-b, the "code paths" prompt '
          '(`prompts/BL1B-PROMPT.txt`), adjudicated with `prompts/ADJ-BRIEF-B.md`. r1–r3 are unchanged '
          '(`results/bl1.md`).', '']

    md += ['## Adjudicator agreement (a1 vs a2)', '',
           '| Kit | System | Claims | Same ruling | Same ruling, rows and tag | Cohen κ | Pending a3 | '
           'M with split same_constraint |', '|---|---|---|---|---|---|---|---|']
    for kind, s, n, same, full, k, pend, split in eag + bag:
        md.append(f'| {kind} | {s} | {n} | {pct(same, n)} | {pct(full, n)} | {k:.2f} | {pend} | '
                  f'{split if kind == "B" else "—"} |')

    # (b) saturation: r1..r10
    m_base = matched([dict(t, replica=t['replica']) for t in base])
    m_e = matched(erows)
    reps = [str(k) for k in range(1, 4)] + E_TAGS
    def rep_set(s, r):
        return m_base.get((s, r), set()) if r.isdigit() else m_e.get((s, r), set())
    usd = {}
    for s in SYSTEMS:
        for r in reps:
            name = f'{s}-r{r}' if r.isdigit() else f'{s}-{r}'
            usd[(s, r)] = usd_of(os.path.join(runs_dir, name, 'transcript.jsonl'))
    md += ['', '## Saturation: expected union recall over k of the 10 original-prompt runs', '',
           'For each k, the mean over all k-subsets of r1–r10 of the union of matched R rows, per system and '
           'pooled, counted in cases and in root-cause groups (DESIGN §2: recall counts groups); USD is k times the '
           'mean cost of one run on each of the three systems, priced with `paper/model-cost/model-cost.py`\'s table '
           '(as `results/bl1-cost.md`).', '',
           f'| k | Cassandra | Hadoop | HBase | All cases (of 85) | All groups (of {NG}) | Cumulative USD (3 systems) |',
           '|---|---|---|---|---|---|---|']
    mean_run = sum(usd.values()) / len(reps)
    for k in range(1, 11):
        cells, tot, totg = [], 0.0, 0.0
        for s in SYSTEMS:
            e = expected_union([rep_set(s, r) for r in reps], k)
            totg += expected_union([G(s, rep_set(s, r)) for r in reps], k)
            tot += e
            cells.append(f'{e:.1f}/{nR[s]}')
        md.append(f'| {k} | ' + ' | '.join(cells) + f' | {tot:.1f} ({100 * tot / 85:.0f}%) | '
                  f'{totg:.1f} ({100 * totg / NG:.0f}%) | {k * mean_run:.2f} |')
    md += ['', '| System | Matched R rows per run, r1…r10 | Union r1–r3 | Union r4–r10 | Union r1–r10 | '
           'Groups r1–r3 / r4–r10 / r1–r10 | Rows new in r4–r10 |', '|---|---|---|---|---|---|---|']
    allnew = []
    gt = collections.Counter()
    for s in SYSTEMS:
        u3 = set().union(*(rep_set(s, r) for r in reps[:3]))
        u10 = set().union(*(rep_set(s, r) for r in reps))
        allnew += [(s, c) for c in sorted(u10 - u3)]
        u47 = set().union(*(rep_set(s, r) for r in reps[3:]))
        g3, g47, g10 = len(G(s, u3)), len(G(s, u47)), len(G(s, u10))
        gt.update(c3=len(u3), c47=len(u47), c10=len(u10), g3=g3, g47=g47, g10=g10)
        md.append(f'| {s} | {", ".join(str(len(rep_set(s, r))) for r in reps)} | {pct(len(u3), nR[s])} | '
                  f'{pct(len(u47), nR[s])} | {pct(len(u10), nR[s])} | {g3} / {g47} / {g10} of {nG[s]} | '
                  f'{", ".join(sorted(u10 - u3)) or "—"} |')
    md.append(f'| all | | {pct(gt["c3"], 85)} | {pct(gt["c47"], 85)} | {pct(gt["c10"], 85)} | '
              f'{gt["g3"]} / {gt["g47"]} / {gt["g10"]} of {NG} | |')

    # (a) BL1-b
    m_b, m_bs = matched(brows), matched(brows, strict=True)
    md += ['', '## BL1-b ("code paths" prompt) vs r1–r3', '',
           'Holder rule: M by the held memory and a location on the row\'s path (ADJ-BRIEF-B). Original rule: the '
           'same M, counting only rows with `same_constraint = yes`.', '',
           '| System | r1–r3 union | BL1-b per run (holder) | BL1-b union (holder) | BL1-b union (original rule) | '
           'Union r1–r3 ∪ BL1-b |', '|---|---|---|---|---|---|']
    tot = collections.Counter()
    for s in SYSTEMS:
        u3 = set().union(*(rep_set(s, r) for r in reps[:3]))
        ub = set().union(*(m_b.get((s, t), set()) for t in B_TAGS))
        ubs = set().union(*(m_bs.get((s, t), set()) for t in B_TAGS))
        tot.update(R=nR[s], u3=len(u3), ub=len(ub), ubs=len(ubs), both=len(u3 | ub), G=nG[s], g3=len(G(s, u3)),
                   gb=len(G(s, ub)), gbs=len(G(s, ubs)), gboth=len(G(s, u3 | ub)))
        md.append(f'| {s} | {pct(len(u3), nR[s])} | {", ".join(str(len(m_b.get((s, t), set()))) for t in B_TAGS)} | '
                  f'{pct(len(ub), nR[s])} | {pct(len(ubs), nR[s])} | {pct(len(u3 | ub), nR[s])} |')
    md.append(f'| all | {pct(tot["u3"], tot["R"])} | | {pct(tot["ub"], tot["R"])} | {pct(tot["ubs"], tot["R"])} | '
              f'{pct(tot["both"], tot["R"])} |')
    md.append(f'| all, groups | {pct(tot["g3"], tot["G"])} | | {pct(tot["gb"], tot["G"])} | '
              f'{pct(tot["gbs"], tot["G"])} | {pct(tot["gboth"], tot["G"])} |')

    # adjudicator sensitivity: every kit scored with one adjudicator's own rulings
    base_adj = os.path.join(os.path.dirname(base_rulings), 'adj')
    variants = {'final': None, 'a1 only': 'a1', 'a2 only': 'a2'}
    md += ['', '## Adjudicator sensitivity (recall vs R, all systems)', '',
           'Each column scores every claim with one adjudicator\'s own rulings (r1–r3 from `results/adj/`); "final" '
           'is the rule of Amendment 6.', '',
           '| Set | ' + ' | '.join(variants) + ' |', '|---|' + '---|' * len(variants)]
    def total(sets, tags):
        c = sum(len(set().union(*(sets.get((s, t), set()) for t in tags))) for s in SYSTEMS)
        g = sum(len(G(s, set().union(*(sets.get((s, t), set()) for t in tags)))) for s in SYSTEMS)
        return f'{c}/85 · {g}/{NG} groups'
    base_tags = ['r1', 'r2', 'r3']
    lines = {'r4–r10 union': [], 'r1–r10 union': [], 'BL1-b union (holder)': [], 'BL1-b union (original rule)': []}
    for name, who in variants.items():
        if who is None:
            e = {k: v for k, v in m_e.items()}
            b0 = {(s, f'r{r}'): v for (s, r), v in m_base.items()}
            bh, bs = m_b, m_bs
        else:
            e = one_adjudicator(e_claims, e_adj, ref, who)
            b0 = one_adjudicator(claims_dir, base_adj, ref, who)
            bh = one_adjudicator(b_claims, b_adj, ref, who)
            bs = one_adjudicator(b_claims, b_adj, ref, who, strict=True)
        both = collections.defaultdict(set)
        for d in (e, b0):
            for k, v in d.items():
                both[k] |= v
        lines['r4–r10 union'].append(total(e, E_TAGS))
        lines['r1–r10 union'].append(total(both, base_tags + E_TAGS))
        lines['BL1-b union (holder)'].append(total(bh, B_TAGS))
        lines['BL1-b union (original rule)'].append(total(bs, B_TAGS))
    md += [f'| {k} | ' + ' | '.join(v) + ' |' for k, v in lines.items()]

    u3s = {s: set().union(*(rep_set(s, r) for r in reps[:3])) for s in SYSTEMS}
    u10s = {s: set().union(*(rep_set(s, r) for r in reps)) for s in SYSTEMS}
    ubs_ = {s: set().union(*(m_b.get((s, t), set()) for t in B_TAGS)) for s in SYSTEMS}
    # known (3-a JIRA label) vs new, as results/bl1.md does for r1-r3
    md += ['', '## Matched R rows by JIRA label (stage 3-a)', '',
           '"known" = the 3-a label starts with `known` (known-open, known-fixed, known-wontfix / by design), as in '
           '`results/bl1.md`.', '', '| Set | known matched | new matched | R known | R new |', '|---|---|---|---|---|']
    Rk = sum(known(r['jira']) for r in R.values()); Rn = len(R) - Rk
    for name, sets in (('r1–r3 union', {s: u3s[s] for s in SYSTEMS}), ('r1–r10 union', u10s), ('BL1-b union (holder)', ubs_)):
        hits = [(s, c) for s in SYSTEMS for c in sets[s]]
        k = sum(known(R[h]['jira']) for h in hits)
        md.append(f'| {name} | {pct(k, Rk)} | {pct(len(hits) - k, Rn)} | {Rk} | {Rn} |')

    # per mechanism
    def by_mech(sets):
        c = collections.Counter(); n = collections.Counter()
        for (s, case), r in R.items():
            m = r['mechanism'].split('·')[0].strip() or '(none)'
            n[m] += 1
            c[m] += case in sets.get(s, set())
        return c, n
    ubss = {s: set().union(*(m_bs.get((s, t), set()) for t in B_TAGS)) for s in SYSTEMS}
    c3, n = by_mech(u3s); c10, _ = by_mech(u10s); cb, _ = by_mech(ubs_); cbs, _ = by_mech(ubss)
    md += ['', '## Recall per mechanism class (all systems)', '',
           '| Mechanism class | r1–r3 union | r1–r10 union | BL1-b union (holder) | BL1-b union (original rule) |',
           '|---|---|---|---|---|']
    for m in sorted(n, key=lambda m: -n[m]):
        md.append(f'| {m} | {pct(c3[m], n[m])} | {pct(c10[m], n[m])} | {pct(cb[m], n[m])} | {pct(cbs[m], n[m])} |')

    # precision lower end, with verdicts carried over from verified V cases
    claims0 = {r['claim_id']: r for r in csv.DictReader(open(os.path.join(claims_dir, 'claims-all.csv'),
                                                              encoding='utf-8'))}
    key0 = {}
    for s in SYSTEMS:
        for r in csv.DictReader(open(os.path.join(claims_dir, s, 'claim-key.csv'), encoding='utf-8')):
            key0[(s, r['adj_id'])] = r['claim_id']
    vcases = []
    for r in csv.DictReader(open(sample_csv, encoding='utf-8')):
        st = r['status']
        v = 'TP' if 'true positive' in st else 'FP' if 'false positive' in st else 'EX' if 'excluded' in st else ''
        for c in r['claims'].split(';'):
            cl = claims0[key0[(r['system'], c.strip())]]
            vcases.append((r['system'], r['case'], v, toks(cl['constraint']), locs(cl['location'])))
    md += ['', '## Precision, lower end (M ÷ claims)', '',
           'New P claims are not verified (Amendment 11). A P claim with the same constraint set as a claim of a '
           'verified V case and at least one cited `File.java:line` in common takes that case\'s verdict.', '',
           '| Kit | Claims | M | M1 | P | N | Lower end | P claims carrying a V verdict | Lower end with carried TP |',
           '|---|---|---|---|---|---|---|---|---|']
    inherit = []
    for kind, rows in (('E', erows), ('B', brows)):
        c = collections.Counter(t['final'] for t in rows)
        got = collections.Counter()
        for t in rows:
            if t['final'] != 'P':
                continue
            for s, case, v, tk, lc in vcases:
                if s == t['system'] and tk and tk == toks(t['constraint']) and lc & locs(t['location']):
                    got[v] += 1; inherit.append((kind, t['system'], t['claim_id'], case, v)); break
        n_all = len(rows)
        md.append(f'| {kind} | {n_all} | {c["M"]} | {c["M1"]} | {c["P"]} | {c["N"]} | '
                  f'{pct(c["M"], n_all)} | {", ".join(f"{k} {v}" for k, v in sorted(got.items())) or "none"} | '
                  f'{pct(c["M"] + got["TP"], n_all)} |')
    if inherit:
        md += ['', '| Kit | System | Claim | V case | Verdict |', '|---|---|---|---|---|']
        md += [f'| {k} | {s} | {c} | {v} | {x} |' for k, s, c, v, x in inherit]

    md += ['', '## Cost', '', 'USD priced with `paper/model-cost/model-cost.py`\'s table (as `results/bl1-cost.md`); '
           'the CLI\'s own `total_cost_usd` beside it.', '',
           '| Runs | Runs counted | USD total | USD per run (mean) | CLI `total_cost_usd` | Wall s per run (mean) |',
           '|---|---|---|---|---|---|']
    for label, tags in (('r1–r3', ['r1', 'r2', 'r3']), ('r4–r10', E_TAGS), ('BL1-b', B_TAGS)):
        paths = [os.path.join(runs_dir, f'{s}-{t}', 'transcript.jsonl') for s in SYSTEMS for t in tags]
        cs = [run_cost(x) for x in paths]
        cs = [c for c in cs if c]
        u = sum(usd_of(x) for x in paths)
        md.append(f'| {label} | {len(cs)} | {u:.2f} | {u / len(cs):.2f} | {sum(c["usd"] for c in cs):.2f} | '
                  f'{sum(c["sec"] for c in cs) / len(cs):.0f} |')
    import claims_ext
    md += ['', '## Hand exclusions (Amendment 11)', '',
           'Items left out of the claims because the answer says they are not part of its list (quoted in '
           '`tools/claims_ext.py`):', '', '| Run | Item positions |', '|---|---|']
    for run, pos in sorted(claims_ext.EXCLUDED.items()):
        md.append(f'| {run} | {", ".join(str(x) for x in sorted(pos))} |')
    if allnew:
        md += ['', 'R rows first matched in r4–r10: ' + ', '.join(f'{s} {c}' for s, c in allnew) + '.']
    open(out_md, 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    fields = ['kind', 'system', 'adj_id', 'claim_id', 'replica', 'a1', 'a2', 'a3', 'final', 'source', 'r_rows',
              'r1_rows', 'raised', 'same_constraint']
    with open(os.path.splitext(out_md)[0] + '-rulings.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(erows + brows)
    print('\n'.join(md))


if __name__ == '__main__':
    args = sys.argv[1:]
    out = 'results/bl1-ext.md'
    if '--out' in args:
        i = args.index('--out'); out = args[i + 1]; del args[i:i + 2]
    main(*args, out)
