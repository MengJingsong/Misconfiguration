#!/usr/bin/env python3
"""Score one scope of the CodeQL ablation (DESIGN.md §4-§5) from its claim, adjudication, estimate and stage-4 files.

Usage: paper/ablation-codeql/tools/analyze.py <dir> <scope-dir>
  <dir> holds: claims-keyed.csv (claim_id,place,method,constraint,sources; sources = "cond:ref;cond:ref"),
               adj/adjudicator-1.csv, adj/adjudicator-2.csv[, adj/adjudicator-3.csv] (ADJUDICATOR-BRIEF format),
               estimates.csv (condition,ref,estimate), stage4.csv (case_ref,effect,...; refs of condition a-existing/a),
               units-<scope>.csv (tools/scope_units.py --csv).
  <scope-dir>: the scope directory relative to systems/hadoop/source/.
Writes nothing; prints the per-item table and the per-condition measures (markdown).
(Written 2026-12-08 from the pilot's files.)
"""
import collections, csv, glob, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
RES = os.path.join(ROOT, 'codeql-queries/results/hadoop')


def rows(p):
    return [r for r in csv.DictReader(l for l in open(p) if not l.startswith('#'))]


def adjudication(d):
    """Final verdict and item per claim. Two adjudicators must agree on the verdict and on the partition of claims
    into items (spelling of keys may differ); adjudicator-3, if present, decides the claims they differ on."""
    a1 = {r['claim_id']: r for r in rows(os.path.join(d, 'adj/adjudicator-1.csv')) if r.get('claim_id', '').startswith('K')}
    a2 = {r['claim_id']: r for r in rows(os.path.join(d, 'adj/adjudicator-2.csv')) if r.get('claim_id', '').startswith('K')}
    a3p = os.path.join(d, 'adj/adjudicator-3.csv')
    a3 = {r['claim_id']: r for r in rows(a3p)} if os.path.exists(a3p) else {}
    # partition check: claims sharing a key under one adjudicator must share it under the other
    def groups(a):
        g = collections.defaultdict(set)
        for c, r in a.items():
            if r['verdict'] == 'check':
                g[r['item_key']].add(c)
        return {c: frozenset(s) for s in g.values() for c in s}
    g1, g2 = groups(a1), groups(a2)
    final, disagree = {}, []
    for c in a1:
        same = a1[c]['verdict'] == a2[c]['verdict'] and g1.get(c) == g2.get(c)
        if same:
            final[c] = a1[c]
        else:
            disagree.append(c)
            final[c] = a3.get(c, {'verdict': 'unresolved', 'item_key': '', 'place': ''})
    return final, disagree


def unit_index(scope):
    """(path, method-name, declaring-type suffix) -> stage-1 (path, line) pairs, from the gitignored CSVs."""
    idx = collections.defaultdict(set)
    for f in ('NarrowedIfStatements', 'HelperGuardedIfStatements', 'EnforcementPlaces', 'CapacitySetPlaces'):
        for r in csv.DictReader(open(os.path.join(RES, f + '.csv'))):
            idx[(r['path'], r['method'])].add((r['declaringType'], r['line']))
    return idx


def main(d, scope):
    scope = scope.rstrip('/') + '/'
    claims = {r['claim_id']: r for r in rows(os.path.join(d, 'claims-keyed.csv'))}
    final, disagree = adjudication(d)
    est = {(r['condition'], r['ref']): r['estimate'] for r in rows(os.path.join(d, 'estimates.csv'))}
    s4 = {r['case_ref']: r['effect'] for r in rows(os.path.join(d, 'stage4.csv'))}
    units = rows(glob.glob(os.path.join(d, 'units-*.csv'))[0])
    ubyprefix = {}
    for u in units:
        k = u['uid'][2:] if u['uid'][:2] in ('E:', 'C:') else u['uid']
        ubyprefix.setdefault(k.split('#')[0], []).append(u)

    # items: canonical key = adjudicator-1's key of the group; in scope if any claim of the item is placed in scope
    items = collections.OrderedDict()
    for c, f in sorted(final.items(), key=lambda x: x[1].get('item_key', '')):
        if f['verdict'] != 'check':
            continue
        it = items.setdefault(f['item_key'], {'claims': [], 'inscope': False, 'place': f['place']})
        it['claims'].append(c)
        if claims[c]['place'].startswith(scope) or f['place'].startswith(scope):
            it['inscope'] = True
    conds = sorted({s.split(':')[0] for r in claims.values() for s in r['sources'].split(';')})

    def found(item):
        out = collections.defaultdict(list)
        for c in items[item]['claims']:
            for s in claims[c]['sources'].split(';'):
                cond, ref = s.split(':', 1)
                out[cond].append(ref)
        return out

    idx = unit_index(scope)

    def item_units(item):
        """In-scope stage-1 units in the item's method (same file and method name; declaring type ends with the
        item's class)."""
        cls, meth = item.split('@', 1)[1].rsplit('.', 1)
        cls = cls.split('$')[-1]
        meth = meth.split('(')[0]
        if meth == '<init>':
            meth = cls
        out = []
        for c in items[item]['claims']:
            path = claims[c]['place'].rsplit(':', 1)[0]
            for (dt, line) in idx.get((path, meth), ()):
                if dt.split('.')[-1].split('$')[-1] == cls or dt == '<anonymous class>':
                    out += ubyprefix.get('%s:%s' % (path, line), [])
        return {u['uid']: u for u in out}.values()

    R = [i for i in items if items[i]['inscope']]
    print('## Items (R = %d in scope; %d out of scope)\n' % (len(R), len(items) - len(R)))
    print('| Item | ' + ' | '.join(conds) + ' | stage-1 units in its method (band, read?) | stage 4 |')
    print('|---|' + '---|' * (len(conds) + 2))
    cover = collections.Counter()
    pred_a = 0
    for i in items:
        f = found(i)
        us = list(item_units(i))
        cells = []
        for cnd in conds:
            if f.get(cnd):
                e = sorted({est.get((cnd, r), '?') for r in f[cnd]})
                cells.append('yes (%s)' % '/'.join(e))
                if items[i]['inscope']:
                    cover[cnd] += 1
            else:
                cells.append('—')
        ustr = ', '.join('%s%s' % (u['band'], '*' if u['case_file'] else '') for u in us) or 'none'
        if items[i]['inscope'] and any(u['band'] in 'ABC' for u in us):
            pred_a += 1
        eff = sorted({s4[r] for r in f.get('a-existing', []) + f.get('a', []) if r in s4})
        print('| `%s`%s | %s | %s | %s |' % (i, '' if items[i]['inscope'] else ' (outside scope)', ' | '.join(cells),
                                              ustr, '/'.join(eff) or '—'))
    print('\n(* = unit already read by stage 3)\n')
    print('## Per condition\n')
    print('| Condition | Claims | not-a-check | Items in R found | Recall | Stage-4 items right/with stage 4 |')
    print('|---|---|---|---|---|---|')
    for cnd in conds:
        cl = [c for c in claims if any(s.split(':')[0] == cnd for s in claims[c]['sources'].split(';'))]
        nref = sum(1 for c in cl for s in claims[c]['sources'].split(';') if s.split(':')[0] == cnd)
        nac = sum(1 for c in cl for s in claims[c]['sources'].split(';')
                  if s.split(':')[0] == cnd and final[c]['verdict'] != 'check')
        right = tot = 0
        for i in R:
            f = found(i)
            eff = {s4[r] for r in f.get('a-existing', []) + f.get('a', []) if r in s4}
            if len(eff) != 1 or not f.get(cnd):
                continue
            tot += 1
            e = {est.get((cnd, r)) for r in f[cnd]}
            e = {'negative' if x == 'undetermined' else x for x in e}
            right += (e == {'positive'}) == (eff == {'caps'}) and len(e) == 1
        print('| %s | %d | %d | %d | %d/%d | %d/%d |' % (cnd, nref, nac, cover[cnd], cover[cnd], len(R), right, tot))
    print('| a-complete (predicted: an A–C unit in the item\'s method) | | | %d | %d/%d | |' % (pred_a, pred_a, len(R)))
    print('\nAdjudicator disagreements: %d %s' % (len(disagree), disagree))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
