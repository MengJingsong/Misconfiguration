#!/usr/bin/env python3
"""Snapshot the baselines' reference sets (DESIGN.md §2) from the case indexes.

    reference.py [--out paper/baselines/reference-<date>.csv]

R  = phase-2 true positives of the three systems (experiments/OOM-exp/<system>/cases/_INDEX.md), one row per case,
     with its root-cause group from paper/upstream-report/candidates.py (a group counts once in recall).
R1 = phase-1 cases whose stage-4 run found that the constraint does NOT cap what it names: outcome class
     `true negative` or `weak true negative` (a `false positive` would also qualify; none exists) in
     experiments/capacity-enforcement-exp/<system>/stage3-ai-deep-read/.../_INDEX.md.
     (Phase-1 `true positive` means "predicted to cap and does cap", which is not a defect.)
"""
import argparse
import csv
import datetime
import importlib.util
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RES = load('results', os.path.join(REPO, 'paper', 'results.py'))
CAND = load('candidates', os.path.join(REPO, 'paper', 'upstream-report', 'candidates.py'))

PHASE1 = {
    'cassandra': 'experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/_INDEX.md',
    'hadoop': 'experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/_INDEX.md',
    'hbase': 'experiments/capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/_INDEX.md',
}
R1_CLASSES = ('true negative', 'weak true negative', 'false positive', 'weak false positive')


def link(cell, base):
    """(text, repo-relative target) of the first markdown link in a cell."""
    # targets may hold one level of parentheses, e.g. `...-alloc-data.capacity()--autonomous.md`
    m = re.search(r'\[(.*?)\]\(([^()\s]*(?:\([^()]*\)[^()\s]*)*)\)', cell)
    if not m:
        return cell.strip(), ''
    target = os.path.normpath(os.path.join(base, m.group(2).split('#')[0]))
    return m.group(1).strip(), os.path.relpath(target, REPO)


def phase2():
    groups = {(d['system'], d['case']): d for d in CAND.collect()}
    out = []
    for system in ('cassandra', 'hadoop', 'hbase'):
        path = os.path.join(REPO, 'experiments', 'OOM-exp', system, 'cases', '_INDEX.md')
        base = os.path.dirname(path)
        for r in RES.rows(path):
            if '_bad' in r:
                continue
            for cid_any in re.findall(r'\(([BCURS]\d+(?:-[A-Z]+)?)\b', r['Case'])[:1]:
                CELLS.setdefault((system, cid_any), r.get('Phase-1 case file', ''))
        for r in RES.rows(path):
            if '_bad' in r or RES.verdict(r) != 'true positive':
                continue
            m = re.search(r'\(([BCURS]\d+(?:-[A-Z]+)?)\b', r['Case'])
            cid = m.group(1) if m else RES.case_id(r)
            d = groups.get((system, cid), {})
            _, folder = link(r.get('Link', ''), base)
            p1 = phase1_files(system, r.get('Phase-1 case file', ''), base)
            note = r.get('Phase-1 case file', '').strip()
            out.append(dict(set='R', system=system, case=cid, phase1_note=note if not p1 else '',
                            group=d.get('group') or f'{system}:{cid}', mechanism=RES.mech(r),
                            jira=d.get('jira') or '', title=re.sub(r'\s+', ' ', r['Case']),
                            case_file=folder, phase1_case_file=';'.join(p1),
                            entry=';'.join(filter(None, (entry_pointer(f) for f in p1)))))
    for x in out:  # "(as R5)": the phase-1 cell of row R5, which may be a retried (not true-positive) row
        seen = set()
        while (m := re.match(r'\(as ([A-Z]+\d+(?:-[A-Z]+)?)\)', x['phase1_note'])) and m.group(1) not in seen:
            seen.add(m.group(1))
            cell = OVERRIDE.get((x['system'], x['case'])) or CELLS.get((x['system'], m.group(1)), '')
            base = os.path.join(REPO, 'experiments', 'OOM-exp', x['system'], 'cases')
            p1 = phase1_files(x['system'], cell, base)
            x.update(phase1_case_file=';'.join(p1), entry=';'.join(filter(None, map(entry_pointer, p1))),
                     phase1_note='' if p1 else cell)
    return out


# Rows whose "(as X)" chain ends at a row that is not in the table, resolved from the case file's own field.
OVERRIDE = {
    # R18 -> "(as R5)" -> R10 "(as R5)"; R5 has no row. R18's case file, "Phase-1 case file" field.
    ('cassandra', 'R18'): '`index_summary_capacity-adjustSamplingLevels-remainingSpace--autonomous`',
}

CELLS = {}  # (system, case id) -> "Phase-1 case file" cell, for every row of the phase-2 indexes


STAGE3 = {s: os.path.dirname(os.path.join(REPO, rel)) for s, rel in {
    'cassandra': 'experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/_INDEX.md',
    'hadoop': 'experiments/capacity-enforcement-exp/hadoop/stage3-ai-deep-read/_INDEX.md',
    'hbase': 'experiments/capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/_INDEX.md'}.items()}


def candidate_stems(system):
    """OC-<n> -> phase-1 case stems, from stage 5's candidate list."""
    path = os.path.join(REPO, 'experiments', 'capacity-enforcement-exp', system, 'stage5-oom-clue-find',
                        'phase1-oom-candidates.md')
    out = {}
    for line in open(path, encoding='utf-8'):
        m = re.match(r'\|\s*(OC-\d+)\s*\|[^|]*\|([^|]*)\|', line)
        if m:
            out[m.group(1)] = re.findall(r'`([^`]+)`', m.group(2))
    return out


_CAND = {}


def resolve_stem(system, stem):
    stem = stem.removesuffix('.md')
    for root, _, files in os.walk(STAGE3[system]):
        if os.path.basename(root) != 'cases':
            continue
        hits = sorted(f for f in files if f == stem + '.md' or f.startswith(stem + '--'))
        if hits:
            return os.path.relpath(os.path.join(root, hits[0]), REPO)
    return None


def phase1_files(system, cell, base):
    """Repo-relative phase-1 case files named in a phase-2 row's "Phase-1 case file" cell.

    Forms: a markdown link; backticked case stems; "(phase-1 case of OC-<n>)" (looked up in stage 5's candidate
    list); "(as <case>)" (resolved later from that row); "none (...)" (the case did not start from a stage-1 unit).
    """
    _, target = link(cell, base)
    if target and os.path.exists(os.path.join(REPO, target)):
        return [target]
    stems = re.findall(r'`([^`]+)`', cell)
    if not stems and 'OC-' in cell:
        if system not in _CAND:
            _CAND[system] = candidate_stems(system)
        for oc in re.findall(r'OC-\d+', cell):
            stems += _CAND[system].get(oc, [])
    return [f for f in (resolve_stem(system, st) for st in stems) if f]


def entry_pointer(case_file):
    """`path:line` of the stage-1 unit a phase-1 case file starts from (its "Entry pointer" field)."""
    for line in open(os.path.join(REPO, case_file), encoding='utf-8'):
        if line.startswith(('| Entry pointer', '| **Capacity check**')):  # autonomous / guided templates
            m = re.search(r'/blob/(?:rel/)?[^/]+/([^#)\s]+)#L(\d+)', line) or re.search(r'`([\w./$-]+\.java):(\d+)', line)
            return f'{m.group(1)}:{m.group(2)}' if m else ''
    return ''


def phase1():
    out = []
    for system, rel in PHASE1.items():
        path = os.path.join(REPO, rel)
        base = os.path.dirname(path)
        hdr = None
        for line in open(path, encoding='utf-8'):
            if line.startswith('| Constraint'):
                hdr = [c.strip() for c in line.strip().strip('|').split('|')]
                continue
            if hdr and line.startswith('|') and not line.startswith('|---'):
                cells = [c.strip() for c in line.strip()[1:-1].split('|')]
                if len(cells) != len(hdr):
                    continue
                row = dict(zip(hdr, cells))
                cls = re.sub(r'\(.*', '', row['Outcome class']).replace('*', '').strip()
                if cls not in R1_CLASSES:
                    continue
                title, case_file = link(row['Constraint (→ case file)'], base)
                order = row.get('Queue order', '')
                out.append(dict(set='R1', system=system, case=order or os.path.basename(case_file), phase1_note='',
                                group='', mechanism='', jira='', title=f'{title} — {cls}',
                                case_file=case_file, phase1_case_file=case_file,
                                entry=entry_pointer(case_file) if case_file else ''))
            elif hdr and not line.startswith('|'):
                hdr = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(
        REPO, 'paper', 'baselines', f'reference-{datetime.date.today().isoformat()}.csv'))
    a = ap.parse_args()
    rows = phase2() + phase1()
    with open(a.out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for s in ('cassandra', 'hadoop', 'hbase'):
        r = [x for x in rows if x['system'] == s and x['set'] == 'R']
        print(f"{s}: R {len(r)} cases in {len({x['group'] for x in r})} root-cause groups; "
              f"R1 {sum(1 for x in rows if x['system'] == s and x['set'] == 'R1')}")
    missing = [x for x in rows if not x['case_file'] or not os.path.exists(os.path.join(REPO, x['case_file']))]
    no_p1 = [x for x in rows if x['set'] == 'R' and not x['phase1_case_file']]
    no_entry = [x for x in rows if x['phase1_case_file'] and not x['entry']]
    print(f'R rows without a phase-1 case file: {len(no_p1)}',
          *[f"  {x['system']} {x['case']}: {x['phase1_note'][:90]}" for x in no_p1], sep='\n')
    print(f'rows whose phase-1 case file has no parsable entry pointer: {len(no_entry)}',
          *[f"  {x['set']} {x['system']} {x['case']}" for x in no_entry], sep='\n')
    print(f'rows without an existing case file: {len(missing)}', *[f"  {x['set']} {x['system']} {x['case']}" for x in missing], sep='\n')
    print('written', os.path.relpath(a.out, REPO))


if __name__ == '__main__':
    main()
