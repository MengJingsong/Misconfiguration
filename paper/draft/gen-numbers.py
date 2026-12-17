#!/usr/bin/env python3
"""LaTeX number macros for the paper, computed through paper/results.py (TODO O10, A14).

Usage: paper/draft/gen-numbers.py             prints numbers.tex to stdout
       paper/draft/gen-numbers.py --out PATH  writes it to PATH

The paper's source lives in the paper repository (github.com/MengJingsong/atc27-paper, edited in Overleaf);
paper/draft/overleaf-sync.sh runs this script and pushes numbers.tex there. numbers.tex is not kept in this
repository: regenerate it at any time.

Every number in the paper that comes from the OOM-exp case indexes is a macro defined here (\\CassTP, \\AllMechBypass,
...), never typed into the .tex by hand. The counting is paper/results.py's: this script imports its parsers (as
stage4-coverage.py, a11-columns/default-heap.py and upstream-report/candidates.py do) and applies the same row sets
(own cases, true positives, stage 3-a checked, stage 3-b checked). If a number looks wrong, fix the _INDEX.md row.

Macro names: <System><Field>, System in Cass, Hadoop, HBase, All (sum of the three); fields in FIELDS below.
Besides results.py, two fields come from other scripts, through their own code:
  - RootCauses: root-cause groups of the true positives, as paper/upstream-report/candidates.py merges them (its ROOT
    table; a case outside ROOT is its own group). A11's dedup is expected to use the same table.
  - LedgerYes / LedgerPartial: the A18 fix-pattern labels (paper/fix-patterns/labels.jsonl with the owner rulings,
    applied by score.py's apply_rulings), field `ledger`: would a node-wide ledger charging the held bytes stop the
    OOM. A judgement from the case evidence, not a run. The script warns when the labelled groups no longer match
    RootCauses (new cases since the labelling).
  - Units / BandsAtoC / Candidates: phase-1 stages 1, 2 and 5, counted from the data files (rows of
    stage2-ai-preprocessing/bands.csv, one per stage-1 unit; rows of stage5-oom-clue-find/phase1-oom-candidates.md).
  - Pone*/TP*StageFour/...: phase-1 stage-4 coverage, parsed from paper/stage4-coverage.py --brief (its counting
    lives in its main()); the true positives it traces must add up to results.py's count.
  - VFourYes / VFourPartial / VFourUnread: the V4 audit (paper/v4-interventions/v4.jsonl, one row per true positive,
    read from the case files by agents; check.py verifies coverage and each quote). Only the current true positives
    are counted; a true positive without a row counts as VFourUnread and the script warns.
  - Def*: A11's "OOM at the shipped default heap?" column, from paper/a11-columns/default-heap.py's collect() (the
    same rows as default-heap-draft.md, matched to the index rows by case-file path). The owner checked every row on
    2026-12-17 (paper/a11-columns/check-proposals.md, check-proposals-2.md); DefCheck counts rows not yet checked and
    the script warns if it is not 0 (a new true positive, or a changed row). Four classes:
    OOM (yes), NoOOM (survives, no OOM by the case's own bound (paper check, not run), GC service loss only, VM limit), Mixed (mixed / conditional, boundary below default,
    multi-frame-only), NotRun (never run at a shipped default heap: the paper says "not measured", owner 2026-12-12).
Numbers from other scripts (strict vs lenient, ablation, recall, cost) are not here yet; add them as those items
settle, with the same rule: computed, not copied.
"""
import collections, csv, datetime, importlib.util, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
spec = importlib.util.spec_from_file_location('results', os.path.join(ROOT, 'paper', 'results.py'))
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
SYSTEMS = (('cassandra', 'Cass'), ('hadoop', 'Hadoop'), ('hbase', 'HBase'))


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


CAND = _module('candidates', 'paper/upstream-report/candidates.py')
SCORE = _module('score', 'paper/fix-patterns/score.py')
DH = _module('defaultheap', 'paper/a11-columns/default-heap.py')
# default-heap.py category -> A11 class
DEF_CLASS = {'yes': 'OOM', DH.YES_MULTI: 'Mixed', 'no – service loss only': 'NoOOM', DH.LOST_VM: 'NoOOM',
             'no – survives': 'NoOOM', DH.OWN_BOUND: 'NoOOM', 'boundary below default': 'Mixed', 'mixed / conditional': 'Mixed',
             'not run at default': 'NotRun'}
DEF_DETAIL = {'no – survives': 'DefNoOOMSurvive', DH.OWN_BOUND: 'DefNoOOMOwnBound', 'no – service loss only': 'DefNoOOMServiceLoss',
              DH.LOST_VM: 'DefNoOOMVMLimit', 'boundary below default': 'DefBoundary'}


def root_causes():
    seen, c = set(), collections.Counter()
    for d in CAND.collect():
        key = (d['system'], d['group'] or d['case'])
        if key not in seen:
            seen.add(key); c[d['system']] += 1
    return c


def stage4_coverage():
    """Parse paper/stage4-coverage.py --brief (its counting lives in its main(), so its output is the interface)."""
    out = subprocess.run([sys.executable, os.path.join(ROOT, 'paper', 'stage4-coverage.py'), '--brief'],
                         capture_output=True, text=True, check=True).stdout
    c, table = collections.Counter(), 0
    for line in out.splitlines():
        if line.startswith('## 1.'): table = 1
        elif line.startswith('## 2.'): table = 2
        elif line.startswith('## '): table = 0
        cells = [x.strip() for x in line.strip().strip('|').split('|')]
        if not line.startswith('|') or cells[0] not in ('cassandra', 'hadoop', 'hbase'):
            continue
        if table == 1:
            c[(cells[0], 'PoneCaseFiles')], c[(cells[0], 'PoneStageFour')] = int(cells[1]), int(cells[2])
        elif table == 2:
            c[(cells[0], 'TPFromStageFour')], c[(cells[0], 'TPEstimateOnly')], c[(cells[0], 'TPNoPhaseOne')] = \
                int(cells[2]), int(cells[3]), int(cells[4])
    for s, _ in SYSTEMS:
        if (s, 'PoneCaseFiles') not in c or (s, 'TPFromStageFour') not in c:
            sys.exit('stage4-coverage.py output changed: no row for %s; update stage4_coverage()' % s)
    return c


def phase1(system):
    """Stage-1 units and their stage-2 bands (bands.csv, one row per unit) and stage-5 candidates (OC-n rows)."""
    base = os.path.join(ROOT, 'experiments', 'capacity-enforcement-exp', system)
    with open(os.path.join(base, 'stage2-ai-preprocessing', 'bands.csv'), newline='', encoding='utf-8') as f:
        bands = collections.Counter(r['band'] for r in csv.DictReader(f))
    if set(bands) - set('ABCD'):
        sys.exit('%s bands.csv: unknown band %s' % (system, sorted(set(bands) - set('ABCD'))))
    with open(os.path.join(base, 'stage5-oom-clue-find', 'phase1-oom-candidates.md'), encoding='utf-8') as f:
        cands = sum(1 for line in f if re.match(r'\| OC-\d+ \|', line))
    return {'Units': sum(bands.values()), 'BandsAtoC': bands['A'] + bands['B'] + bands['C'], 'Candidates': cands}


def v4_audit():
    """(system, case file relative to cases/) -> v4 label, from paper/v4-interventions/v4.jsonl."""
    out = {}
    with open(os.path.join(ROOT, 'paper', 'v4-interventions', 'v4.jsonl'), encoding='utf-8') as f:
        for r in (json.loads(l) for l in f if l.strip()):
            out[(r['system'], r['evidence'].rsplit(':', 1)[0].split('/cases/')[1])] = r['v4']
    return out


def ledger():
    raw = {r['group']: r for r in SCORE.load('raw.jsonl')}
    labels, _ = SCORE.apply_rulings({l['group']: l for l in SCORE.load('labels.jsonl')})
    c = collections.Counter((raw[g]['system'], l['ledger']) for g, l in labels.items())
    return c, collections.Counter(raw[g]['system'] for g in labels)

# field -> one-line meaning (also written as a comment into numbers.tex)
FIELDS = collections.OrderedDict([
    ('OwnCases', 'phase-2 cases with their own index row (history rows of other cases excluded)'),
    ('TP', 'true positives'),
    ('FP', 'false positives'),
    ('Retry', 'retries'),
    ('NotVerified', 'not yet verified'),
    ('OutcomeOOM', 'true positives verified as OOM'),
    ('OutcomeGap', 'true positives verified as a gap (service loss / overshoot), not an OOM'),
    ('MechConv', 'true positives: convergence'),
    ('MechBypass', 'true positives: bypass'),
    ('MechAccum', 'true positives: unprotected accumulation'),
    ('MechCombo', 'true positives: combo'),
    ('MechUnprotCfg', 'true positives: unprotected configuration'),
    ('FamLimitFails', 'true positives where a limit exists and fails: convergence + bypass + combo (owner, 2026-12-11, S1)'),
    ('FamNoLimit', 'true positives with no effective limit: unprotected accumulation + unprotected configuration (S1)'),
    ('JiraChecked', 'stage 3-a checked (true positives + true-positive conditions of retried cases)'),
    ('JiraNew', 'stage 3-a label "new"'),
    ('JiraMentioned', 'stage 3-a exact or partial JIRA match'),
    ('TrigChecked', 'stage 3-b checked'),
    ('TrigAlone', 'stage 3-b: client-triggerable alone'),
    ('TrigGiven', 'stage 3-b: client-triggerable given an outside condition'),
    ('TrigNot', 'stage 3-b: not client-triggerable'),
    ('TrigAloneNoCred', 'stage 3-b alone, at a level with no credentials (network peer, pre-auth, unauthenticated '
                        'client, unauthenticated network client), under the shipped settings'),
    ('TPJiraNew', 'true positives whose stage 3-a label is "new" (JiraNew without the retried cases\' conditions); '
                  'use this where the text says "of the true positives"'),
    ('TPTrigAlone', 'true positives that are client-triggerable alone (TrigAlone without the retried cases\' conditions)'),
    ('TPTrigAloneNoCred', 'true positives that are client-triggerable alone at a level with no credentials'),
    ('VFourYes', 'true positives whose intervention arm ran at least three times and never reached the endpoint '
                 '(paper/v4-interventions/v4.jsonl, read by agents on 2026-12-12)'),
    ('VFourPartial', 'true positives that ran an intervention but met V4 only with a qualification (v4.jsonl note)'),
    ('VFourUnread', 'true positives with no row in v4.jsonl yet (0 when the audit is current)'),
    ('RootCauses', 'root-cause groups of the true positives (upstream-report/candidates.py ROOT)'),
    ('LedgerYes', 'A18 fix-pattern groups whose ledger label is "yes" (a node-wide ledger would stop the OOM; '
                  'judged from the evidence, not run)'),
    ('LedgerPartial', 'A18 fix-pattern groups whose ledger label is "partial"'),
    ('Units', 'phase-1 stage-1 units (CodeQL rows after collapsing), one row each in stage-2 bands.csv'),
    ('BandsAtoC', 'stage-1 units the stage-2 banding put in bands A-C'),
    ('Candidates', 'phase-1 OOM candidates (stage 5, phase1-oom-candidates.md OC rows)'),
    ('PoneCaseFiles', 'phase-1 case files (stage 3), from paper/stage4-coverage.py table 1'),
    ('PoneStageFour', 'phase-1 case files with a stage-4 result (stage4-coverage.py table 1)'),
    ('TPFromStageFour', 'true positives traced to a phase-1 case file with a stage-4 result (stage4-coverage.py table 2)'),
    ('TPEstimateOnly', 'true positives whose phase-1 case files have a stage-3 estimate only (table 2)'),
    ('TPNoPhaseOne', 'true positives with no phase-1 case file (table 2)'),
])
DRAFT = ''  # was ' [A11 draft ...]' until the owner had checked every row (2026-12-17)
_CLS = (('OOM', 'OOM at the shipped default heap'), ('NoOOM', 'no OOM at the shipped default heap (survives, GC '
        'service loss only, or VM limit)'), ('Mixed', 'mixed / conditional, or a boundary below the default heap'),
        ('NotRun', 'not run at a shipped default heap ("not measured")'))
for _k, _m in _CLS:
    FIELDS['Def' + _k] = 'true positives: ' + _m + DRAFT
FIELDS['DefTested'] = 'true positives run at a shipped default heap (all classes but NotRun)' + DRAFT
FIELDS['DefNoOOMSurvive'] = 'of DefNoOOM: survives' + DRAFT
FIELDS['DefNoOOMOwnBound'] = ('of DefNoOOM: not run; a bound that does not grow with the heap keeps the held memory '
                              'below the shipped budget (paper check, owner 2026-12-17)') + DRAFT
FIELDS['DefNoOOMServiceLoss'] = 'of DefNoOOM: GC service loss only (owner 2026-12-10: not an OOM)' + DRAFT
FIELDS['DefNoOOMVMLimit'] = 'of DefNoOOM: process lost through the VM limit, not a heap OOM (owner 2026-12-10)' + DRAFT
FIELDS['DefBoundary'] = 'of DefMixed: boundary below the default heap' + DRAFT
FIELDS['DefCheck'] = 'true positives whose default-heap row is still marked "check" (0 when the owner has checked all)'
for _k, _m in _CLS:
    for _mech, _f in (('convergence', 'MechConv'), ('bypass', 'MechBypass'), ('unprotected accumulation', 'MechAccum'),
                      ('combo', 'MechCombo'), ('unprotected configuration', 'MechUnprotCfg'),
                      ('limit exists and fails', 'FamLimitFails'), ('no effective limit', 'FamNoLimit'),
                      ('client-triggerable alone, no credentials', 'AloneNoCred'),
                      ('client-triggerable alone, with credentials', 'AloneCred'),
                      ('not client-triggerable alone (outside condition, not triggerable, or unchecked)', 'NotAlone')):
        FIELDS['Def' + _k + _f] = 'true positives, %s: %s' % (_mech, _m) + DRAFT
NOCRED = {'network peer (no credentials)', 'pre-auth', 'unauthenticated client', 'unauthenticated network client'}
MECH = {'convergence': 'MechConv', 'bypass': 'MechBypass', 'unprotected accumulation': 'MechAccum',
        'combo': 'MechCombo', 'unprotected configuration': 'MechUnprotCfg'}


def counts(system):
    rows = [r for r in R.rows(os.path.join(R.OOM, system, 'cases', '_INDEX.md')) if '_bad' not in r]
    own = [r for r in rows if R.verdict(r) != 'other row']
    tp = [r for r in own if R.verdict(r) == 'true positive']
    checked = [r for r in own if R.verdict(r) in ('true positive', 'retry') and R.jira(r)[0]]
    triggered = [r for r in own if R.verdict(r) in ('true positive', 'retry') and R.client(r)[0]]
    v = collections.Counter(R.verdict(r) for r in own)
    c = collections.Counter({f: 0 for f in FIELDS})
    c.update(OwnCases=len(own), TP=len(tp), FP=v['false positive'], Retry=v['retry'],
             NotVerified=v['not yet verified'], JiraChecked=len(checked), TrigChecked=len(triggered))
    for r in tp:
        c['OutcomeOOM' if R.outcome(r) == 'OOM' else 'OutcomeGap' if R.outcome(r).startswith('gap') else '_'] += 1
        c[MECH.get(R.mech(r), '_')] += 1
    c['FamLimitFails'] = c['MechConv'] + c['MechBypass'] + c['MechCombo']
    c['FamNoLimit'] = c['MechAccum'] + c['MechUnprotCfg']
    for r in checked:
        lab, strength = R.jira(r)
        c['JiraNew'] += lab == 'new'
        c['JiraMentioned'] += strength in ('exact', 'partial')
    for r in triggered:
        kind, level = R.client(r)
        c[{'alone': 'TrigAlone', 'given an outside condition': 'TrigGiven',
           'not client-triggerable': 'TrigNot'}.get(kind, '_')] += 1
        c['TrigAloneNoCred'] += kind == 'alone' and level in NOCRED
    for r in tp:
        c['TPJiraNew'] += R.jira(r)[0] == 'new'
        kind, level = R.client(r)
        c['TPTrigAlone'] += kind == 'alone'
        c['TPTrigAloneNoCred'] += kind == 'alone' and level in NOCRED
    for r in tp:
        m = re.search(r'\]\(([^)]+\.md)\)', r['Link'])
        c[{'yes': 'VFourYes', 'partial': 'VFourPartial'}.get(V4.get((system, m.group(1) if m else '')), 'VFourUnread')] += 1
    idx_dir = os.path.join(R.OOM, system, 'cases')
    for r in tp:
        m = re.search(r'\]\(([^)]+\.md)', r['Link'])
        path = os.path.relpath(os.path.normpath(os.path.join(idx_dir, m.group(1))), ROOT) if m else ''
        d = DEFHEAP.get((system, path))
        if d is None:
            sys.exit('%s: no default-heap row for %s (%s); default-heap.py and results.py disagree' % (system, r['Case'], path))
        k = DEF_CLASS[d['cat']]
        kind, level = R.client(r)
        reach = 'AloneNoCred' if kind == 'alone' and level in NOCRED else 'AloneCred' if kind == 'alone' else 'NotAlone'
        mech = MECH[R.mech(r)]
        fam = 'FamLimitFails' if mech in ('MechConv', 'MechBypass', 'MechCombo') else 'FamNoLimit'
        for f in ('Def' + k, 'Def' + k + mech, 'Def' + k + fam, 'Def' + k + reach) + (
                (DEF_DETAIL[d['cat']],) if d['cat'] in DEF_DETAIL else ()):
            c[f] += 1
        c['DefTested'] += k != 'NotRun'
        c['DefCheck'] += d['check'] != '✔'
    c['RootCauses'] = ROOTS[system]
    c['LedgerYes'], c['LedgerPartial'] = LEDGER[(system, 'yes')], LEDGER[(system, 'partial')]
    c.update(phase1(system))
    for f in ('PoneCaseFiles', 'PoneStageFour', 'TPFromStageFour', 'TPEstimateOnly', 'TPNoPhaseOne'):
        c[f] = S4[(system, f)]
    if c['TPFromStageFour'] + c['TPEstimateOnly'] + c['TPNoPhaseOne'] != c['TP']:
        sys.exit('%s: stage4-coverage.py traces %d true positives, results.py counts %d' % (
            system, c['TPFromStageFour'] + c['TPEstimateOnly'] + c['TPNoPhaseOne'], c['TP']))
    if c['_']:
        sys.exit('%s: %d rows not classified; run paper/results.py --check' % (system, c['_']))
    return c


def main():
    global ROOTS, LEDGER, S4, V4, DEFHEAP
    ROOTS = root_causes()
    DEFHEAP = {(d['system'], d['path']): d for d in DH.collect()}
    V4 = v4_audit()
    S4 = stage4_coverage()
    LEDGER, labelled = ledger()
    for s, _ in SYSTEMS:
        if labelled[s] != ROOTS[s]:
            print('WARNING: %s has %d root-cause groups but %d fix-pattern labels; re-run the A18 labelling for the '
                  'new groups before using LedgerYes' % (s, ROOTS[s], labelled[s]), file=sys.stderr)
    head = subprocess.run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
    per = [(prefix, counts(s)) for s, prefix in SYSTEMS]
    total = collections.Counter()
    for _, c in per:
        total.update({f: c[f] for f in FIELDS})
    if total['DefCheck']:
        print('WARNING: %d default-heap rows are not checked by the owner (paper/a11-columns/default-heap-draft.md, '
              '"Why check"); the Def* macros are a draft until DefCheck is 0' % total['DefCheck'], file=sys.stderr)
    if total['VFourUnread']:
        print('WARNING: %d true positives have no row in paper/v4-interventions/v4.jsonl; read them and add rows '
              '(README there) before using VFourYes' % total['VFourUnread'], file=sys.stderr)
    out = ['%% Generated by paper/draft/gen-numbers.py from the OOM-exp _INDEX.md files at %s on %s.'
           % (head or '?', datetime.date.today()),
           '% Do not edit by hand: fix the _INDEX.md row and re-run the script.', '']
    for f, meaning in FIELDS.items():
        out.append('%% %s: %s' % (f, meaning))
        for prefix, c in per + [('All', total)]:
            out.append('\\newcommand{\\%s%s}{%s}' % (prefix, f, '{:,}'.format(c[f]).replace(',', '{,}')))
    out += ['', '\\newcommand{\\NumbersCommit}{%s}' % (head or '?'),
            '\\newcommand{\\NumbersDate}{%s}' % datetime.date.today(), '']
    text = '\n'.join(out)
    if '--out' in sys.argv:
        out_path = sys.argv[sys.argv.index('--out') + 1]
        open(out_path, 'w', encoding='utf-8').write(text)
        print('wrote %s (%d macros)' % (out_path, len(FIELDS) * 4 + 2), file=sys.stderr)
    else:
        sys.stdout.write(text)


if __name__ == '__main__':
    main()
