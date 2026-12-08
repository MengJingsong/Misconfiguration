#!/usr/bin/env python3
"""Phase-1 stage-4 coverage, computed from the data files (PAPER-PLAN §4 "Phase 1 stage-4 coverage number").

Usage: paper/stage4-coverage.py [--brief]

Two numbers per system:

1. Plain phase-1 coverage: phase-1 case files (capacity-enforcement-exp stage 3) that have a stage-4 runtime-
   verification result, out of all case files. Source: the "Stage 4" column of
   experiments/capacity-enforcement-exp/<sys>/stage3-ai-deep-read[/jingsong]/_INDEX.md §1 (a non-empty cell = run;
   this is the same count as FLOWCHART §5.1 "Stage 4: run N + not run M").

2. Coverage of the phase-2 true positives: for each phase-2 (OOM-exp) true positive (the rows paper/results.py counts
   as true positive in experiments/OOM-exp/<sys>/cases/_INDEX.md), trace back to the phase-1 case files it came from,
   and ask whether any of them has a stage-4 result. "Came from" = the union of
     (a) the candidate rows of <sys>/stage5-oom-clue-find/phase1-oom-candidates.md whose Status names the case as
         "true positive (<case>...)" (a part ending "was retry"/"were retry" names an earlier, superseded case and is
         ignored), each with its "Phase-1 case file" cell; and
     (b) the case file(s) named in the index row's "Phase-1 case file" cell ("(as R5)" follows the named row,
         "(phase-1 case of OC-n)" follows the candidate row).
   Candidate rows closed as "covered by <case>" or "duplicate of <case>" are NOT origins (the case covered them after
   the fact; their phase-1 files say nothing about how this case was found) and are reported only as a side count.
   Classes: "stage 4 run" (at least one origin case file has a stage-4 result), "stage-3 estimate only" (origin case
   files exist, none has a stage-4 result), "no phase-1 case file" (the case did not come from a phase-1 case file,
   e.g. a phase-2-raised candidate or a lead with no capacity constraint).

--timing adds, from git history (`git log --follow`, first commit of each file), whether the earliest stage-4
results file of a case's origin files was committed before, on the same day as, or after the phase-2 case file; i.e.
whether the case reached phase 2 with a stage-4 result already in hand or from the stage-3 estimate. Commit dates are a
proxy for when the work happened (results are often committed a few days after the run).

Read-only; nothing is written. If a stem cannot be resolved to a case file it is listed under "Unresolved".
"""
import collections, importlib.util, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP = os.path.join(ROOT, 'experiments')
CEE = os.path.join(EXP, 'capacity-enforcement-exp')
spec = importlib.util.spec_from_file_location('results', os.path.join(ROOT, 'paper', 'results.py'))
results = importlib.util.module_from_spec(spec)
spec.loader.exec_module(results)

PHASE1_INDEX = {
    'cassandra': os.path.join(CEE, 'cassandra', 'stage3-ai-deep-read', '_INDEX.md'),
    'hadoop': os.path.join(CEE, 'hadoop', 'stage3-ai-deep-read', '_INDEX.md'),
    'hbase': os.path.join(CEE, 'hbase', 'stage3-ai-deep-read', 'jingsong', '_INDEX.md'),
}
CASE_RE = r'[A-Z]{1,2}\d+(?:-[A-Z]+)?'
EMPTY = ('', '—', '-', '–')


def table_rows(path, first_col):
    """Rows of the markdown table(s) whose header starts with first_col, as lists of cells."""
    hdr, out = None, []
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        if line.startswith('| ' + first_col):
            hdr = [c.strip() for c in line.strip()[1:-1].split('|')]
        elif hdr and line.startswith('|') and not line.startswith('|---'):
            out.append(dict(zip(hdr, [c.strip() for c in line.strip()[1:-1].split('|')])))
        elif hdr and not line.startswith('|'):
            hdr = None
    return out


def phase1(sys_):
    """stem -> (stage-4 cell text, outcome class) for every phase-1 case file of a system."""
    out = {}
    for r in table_rows(PHASE1_INDEX[sys_], 'Constraint (→ case file)'):
        m = re.search(r'\(cases/(.+?)\.md\)', r['Constraint (→ case file)'])
        if not m:
            continue
        s4 = re.sub(r'\]\(.*?\)', '', r.get('Stage 4', '')).replace('[', '').strip()
        out[m.group(1)] = (s4, r.get('Outcome class', '').strip())
    return out


def has_s4(cell):
    c = cell.lower()
    return c not in EMPTY and not c.startswith(('pending', 'not run', 'waiting'))


def resolve(stem, files):
    """Index cells sometimes omit the --autonomous/--guided suffix."""
    if stem in files:
        return stem
    hits = [f for f in files if f.rsplit('--', 1)[0] == stem]
    return hits[0] if len(hits) == 1 else None


def candidates(sys_):
    path = os.path.join(CEE, sys_, 'stage5-oom-clue-find', 'phase1-oom-candidates.md')
    if not os.path.isfile(path):
        return {}
    out = {}
    for r in table_rows(path, 'ID'):
        oc = r['ID'].replace('hadoop:', '').strip('`')
        stems = re.findall(r'`([^`]+)`', r.get('Phase-1 case file', ''))
        out[oc] = (stems, r.get('Status', ''))
    return out


def origin_cases(status):
    """Case ids that a candidate Status names as 'true positive (...)', minus superseded retries."""
    ids = []
    for grp in re.findall(r'true positive \(([^()]*)\)', status):
        for part in grp.split(';'):
            if re.search(r'\bwere? retry\b', part):
                continue
            m = re.match(r'\s*(' + CASE_RE + r')', part)
            if m:
                ids.append(m.group(1))
    return ids


def covered_cases(status):
    return re.findall(r'(?:covered by|duplicate of) (' + CASE_RE + r')', status)


def case_id(r):
    """results.case_id, except that a parenthesised tag that is not a case id (Cassandra B19's "(T2)") is skipped."""
    for m in re.finditer(r'\(([BCURS]\d+(?:-[A-Z]+)?)\b', r['Case']):
        return m.group(1)
    return results.case_id(r)


def index_stems(cell, by_id, cands, depth=0):
    m = re.match(r'\(as (' + CASE_RE + r')\)', cell)
    if m and depth < 3 and m.group(1) in by_id:
        return index_stems(by_id[m.group(1)]['Phase-1 case file'], by_id, cands, depth + 1)
    m = re.match(r'\(phase-1 case of (OC-\d+)\)', cell)
    if m:
        return cands.get(m.group(1), ([], ''))[0]
    return re.findall(r'`([^`]+)`', cell)


_first = {}


def first_commit(path):
    """Date (YYYY-MM-DD) of the first commit that added path, following renames; None if untracked."""
    if path not in _first:
        out = subprocess.run(['git', '-C', ROOT, 'log', '--follow', '--format=%ad', '--date=short', '--', path],
                             capture_output=True, text=True).stdout.split()
        _first[path] = out[-1] if out else None
    return _first[path]


def main():
    brief = '--brief' in sys.argv
    timing = '--timing' in sys.argv
    print('# Phase-1 stage-4 coverage (generated by `paper/stage4-coverage.py`; do not edit by hand)\n')
    print('## 1. Phase-1 case files with a stage-4 result\n')
    print('| System | Case files | Stage 4 run | Not run | Coverage | Outcome classes of the run files |')
    print('|---|---|---|---|---|---|')
    P1 = {}
    for s in ('cassandra', 'hadoop', 'hbase'):
        if not os.path.isfile(PHASE1_INDEX[s]):
            continue
        P1[s] = phase1(s)
        run = {k: v for k, v in P1[s].items() if has_s4(v[0])}
        oc = collections.Counter(re.sub(r'\s*\(.*', '', v[1]) or '(blank)' for v in run.values())
        print('| %s | %d | %d | %d | %.0f %% | %s |' % (
            s, len(P1[s]), len(run), len(P1[s]) - len(run), 100.0 * len(run) / max(1, len(P1[s])),
            ', '.join('%s %d' % kv for kv in sorted(oc.items(), key=lambda kv: -kv[1])) or '–'))
    print()
    print('## 2. Phase-2 true positives traced back to phase-1 case files\n')
    summary, detail, unresolved = [], [], []
    tcls = collections.defaultdict(collections.Counter)
    for s in ('cassandra', 'hadoop', 'hbase'):
        idx = os.path.join(EXP, 'OOM-exp', s, 'cases', '_INDEX.md')
        if not os.path.isfile(idx) or s not in P1:
            continue
        R = [r for r in results.rows(idx) if '_bad' not in r]
        own = [r for r in R if results.verdict(r) != 'other row']
        by_id = {}
        for r in own:
            by_id.setdefault(case_id(r), r)
        tps = [r for r in own if results.verdict(r) == 'true positive']
        cands = candidates(s)
        origin_ocs = collections.defaultdict(list)
        covered_ocs = collections.defaultdict(list)
        for oc, (stems, st) in cands.items():
            for cid in origin_cases(st):
                origin_ocs[cid].append(oc)
            for cid in covered_cases(st):
                covered_ocs[cid].append(oc)
        cls = collections.Counter()
        all_run = 0
        for r in tps:
            cid = case_id(r)
            stems = []
            for oc in origin_ocs.get(cid, []):
                stems += cands[oc][0]
            stems += index_stems(r['Phase-1 case file'], by_id, cands)
            files = []
            for st in stems:
                f = resolve(st, P1[s])
                if f is None:
                    if st not in ('none',):
                        unresolved.append('%s %s: `%s`' % (s, cid, st))
                elif f not in files:
                    files.append(f)
            runs = [f for f in files if has_s4(P1[s][f][0])]
            c = 'stage 4 run' if runs else 'stage-3 estimate only' if files else 'no phase-1 case file'
            cls[c] += 1
            all_run += bool(files) and len(runs) == len(files)
            when = ''
            if timing:
                m = re.search(r'\]\(([^)]+\.md)\)', r['Link'])
                p2 = first_commit(os.path.join(os.path.dirname(idx), m.group(1))) if m else None
                s4 = sorted(d for d in (first_commit(os.path.join(CEE, s, 'stage4-runtime-verification', 'results',
                                                                    f + '.md')) for f in runs) if d)
                if not runs:
                    when = 'no stage 4'
                elif not (p2 and s4):
                    when = 'date unknown'
                else:
                    when = ('stage 4 first (%s < %s)' if s4[0] < p2 else 'same day (%s = %s)' if s4[0] == p2
                            else 'phase 2 first (%s > %s)') % (s4[0], p2)
                tcls[s][when.split(' (')[0]] += 1
            detail.append((s, cid, c, origin_ocs.get(cid, []), len(covered_ocs.get(cid, [])),
                           ['`%s` (%s)' % (f, (re.sub(r'\s*\(.*', '', P1[s][f][1]) or 'stage 4 run')
                                           if has_s4(P1[s][f][0]) else 'no stage 4') for f in files], when))
        summary.append((s, len(tps), cls, all_run))
    print('| System | Phase-2 true positives | From a case file with stage 4 | Stage-3 estimate only '
          '| No phase-1 case file | All origin files have stage 4 |')
    print('|---|---|---|---|---|---|')
    for s, n, cls, all_run in summary:
        print('| %s | %d | %d | %d | %d | %d |' % (s, n, cls['stage 4 run'], cls['stage-3 estimate only'],
                                                cls['no phase-1 case file'], all_run))
    if not any(s == 'hbase' for s, *_ in summary):
        print('| hbase | – (phase 2 not started) | – | – | – | – |')
    print()
    if timing:
        print('Timing (git first-commit dates, stage-4 results file vs phase-2 case file):\n')
        for s, cnt in tcls.items():
            print('- %s: %s' % (s, ', '.join('%s %d' % kv for kv in sorted(cnt.items()))))
        print()
    if not brief:
        print('### Per case\n')
        print('| System | Case | Class | Origin candidate rows | Rows it covered (not origins) '
              '| Origin case files (stage-4 outcome) |' + (' Timing |' if timing else ''))
        print('|---|---|---|---|---|---|' + ('---|' if timing else ''))
        for s, cid, c, ocs, ncov, files, when in detail:
            print('| %s | %s | %s | %s | %d | %s |' % (s, cid, c, ', '.join(ocs) or '–', ncov,
                                                    '<br>'.join(files) or '–') + (' %s |' % when if timing else ''))
        print()
    if unresolved:
        print('## Unresolved stems\n')
        print('\n'.join('- ' + u for u in unresolved))
    return 0


if __name__ == '__main__':
    sys.exit(main())
