#!/usr/bin/env python3
"""Paper result numbers, computed from the OOM-exp case indexes (the source of truth).

Usage: paper/results.py [--check]

Reads experiments/OOM-exp/<system>/cases/_INDEX.md for every system that has one and prints
markdown tables for the paper (PAPER-PLAN §7 links here): verdicts, true positives by mechanism class, stage 3-a
(JIRA) labels and stage 3-b (client trigger) levels. --check also lists rows it could not
classify. Nothing here is typed by hand: if a number looks wrong, fix the index row, not this.

Counting rules (match FLOWCHART §5.1):
- A row whose verdict reads "true positive (as X, via Y)" / "false positive (as X, ...)" is the
  history of another row's case and is not counted.
- "A retry · B true positive" (Cassandra R15) counts as a retry; its condition B is still
  checked in stage 3-a/3-b and so appears in those tables.
- Mechanism class = "combo" if the cell starts with it, else the first class named in the cell.
- Stage 3-a "mentioned in JIRA" = label carries an exact or partial match (as the 3-a READMEs).
"""
import collections, datetime, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OOM = os.path.join(ROOT, 'experiments', 'OOM-exp')
CLASSES = ['convergence', 'bypass', 'unprotected accumulation', 'unprotected configuration']
LEVELS = ['network peer (no credentials)', 'pre-auth', 'unauthenticated client', 'unauthenticated network client', 'login role, no grants', 'any user name',
          'job submitter', 'data role', 'DDL role', 'operator']
JIRA_ORDER = ['new', 'known-open', 'known-fixed (incomplete)', 'known-fixed (not in release)',
              'known-wontfix / by design', 'regression', 'documented only']


def rows(path):
    hdr, out = None, []
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        if line.startswith('| Case'):
            hdr = [c.strip() for c in line.strip().strip('|').split('|')]
        elif hdr and line.startswith('|') and not line.startswith('|---'):
            cells = [c.strip() for c in line.strip()[1:-1].split('|')]
            out.append(dict(zip(hdr, cells)) if len(cells) == len(hdr) else {'_bad': line[:80]})
        elif hdr and not line.startswith('|'):
            hdr = None
    return out


def strip_parens(s):
    prev = None
    while prev != s:
        prev, s = s, re.sub(r'\([^()]*\)', '', s)
    return s


def case_id(r):
    m = (re.search(r'\(([A-Z]{1,2}\d+(?:-[A-Z]+)?)\b', r['Case'])
         or re.search(r'\b([BCURS]\d+(?:-[A-Z]+)?)\b', strip_parens(r['Case'])))
    return m.group(1) if m else '?'


def verdict(r):
    v = r['Verdict'].replace('*', '').strip()
    if re.match(r'(true|false) positive \(as ', v):
        return 'other row'
    if v.startswith('A retry'):
        return 'retry'
    for k in ('true positive', 'false positive', 'retry'):
        if v.startswith(k):
            return k
    return 'not yet verified'


def deploy(r):
    s = strip_parens(r['Status'])
    i, j = s.find('deployment'), s.find('diagnostic')
    if i < 0 and j < 0:
        return '?'
    return 'deployment' if j < 0 or (0 <= i < j) else 'diagnostic'


def outcome(r):
    s = strip_parens(r['Status'])
    return 'OOM' if 'verified-OOM' in s else 'gap (service loss / overshoot)' if 'verified-gap' in s else '?'


def mech(r):
    m = r['Mechanism'].lower()
    if m.startswith('combo'):
        return 'combo'
    hits = [(m.find(c), c) for c in CLASSES if c in m]
    return min(hits)[1] if hits else '?'


def link_text(cell):
    m = re.match(r'\[(.*?)\]\(', cell)
    t = m.group(1) if m else cell
    return re.sub(r'^condition B:\s*', '', t.strip())


def jira(r):
    c = r['JIRA (stage 3-a)']
    if c in ('', '—', '-') or c.startswith('pending'):
        return None, None
    t = link_text(c)
    if t.startswith('known-fixed (incomplete)'):
        lab = 'known-fixed (incomplete)'
    elif re.match(r'known-fixed,? \(?not in', t):
        lab = 'known-fixed (not in release)'
    else:
        lab = next((k for k in JIRA_ORDER if t.startswith(k)), '?')
    rest = t[len(lab):] if lab != 'known-fixed (not in release)' else t
    strength = 'exact' if re.search(r'\(exact', rest) else 'partial' if re.search(r'\(partial', rest) else '-'
    return lab, strength


def client(r):
    c = r['Client (stage 3-b)']
    if c in ('', '—', '-') or c.startswith('pending'):
        return None, None
    t = link_text(c)
    if t.startswith('not client-triggerable'):
        return 'not client-triggerable', '-'
    kind = 'alone' if t.startswith('alone') else 'given an outside condition' if t.startswith('given') else '?'
    tail = t.split(' · ', 1)[1] if ' · ' in t else ''
    hits = [(tail.find(l), l) for l in LEVELS if l in tail]
    return kind, (min(hits)[1] if hits else '?')


def table(title, counter, order=None, total=None):
    keys = order or sorted(counter, key=lambda k: -counter[k])
    keys = [k for k in keys if counter.get(k)] + [k for k in counter if k not in (order or keys)]
    print('| %s | Count |\n|---|---|' % title)
    for k in keys:
        print('| %s | %d |' % (k, counter[k]))
    print('| **total** | **%d** |\n' % (total if total is not None else sum(counter.values())))


def main():
    check = '--check' in sys.argv
    systems = sorted(d for d in os.listdir(OOM) if os.path.isfile(os.path.join(OOM, d, 'cases', '_INDEX.md')))
    head = subprocess.run(['git', '-C', ROOT, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
    print('# Paper result numbers (generated %s from `_INDEX.md` at %s; do not edit by hand)\n'
          % (datetime.date.today(), head or '?'))
    summary, problems = [], []
    for s in systems:
        R = rows(os.path.join(OOM, s, 'cases', '_INDEX.md'))
        bad = [r['_bad'] for r in R if '_bad' in r]
        R = [r for r in R if '_bad' not in r]
        problems += ['%s: row with wrong column count: %s' % (s, b) for b in bad]
        own = [r for r in R if verdict(r) != 'other row']
        tp = [r for r in own if verdict(r) == 'true positive']
        checked = [r for r in own if verdict(r) in ('true positive', 'retry') and jira(r)[0]]
        triggered = [r for r in own if verdict(r) in ('true positive', 'retry') and client(r)[0]]
        print('## %s\n' % s.capitalize())
        print('Index rows %d = own cases %d + history rows of other cases %d.\n' % (len(R), len(own), len(R) - len(own)))
        table('Verdict (own cases)', collections.Counter(verdict(r) for r in own),
              ['true positive', 'false positive', 'retry', 'not yet verified'])
        table('True positives: evidence status', collections.Counter('%s · %s' % (outcome(r), deploy(r)) for r in tp))
        mc = collections.Counter(mech(r) for r in tp)
        table('True positives: mechanism class', mc, CLASSES[:3] + ['combo', CLASSES[3]])
        jc = collections.Counter(jira(r)[0] for r in checked)
        js = collections.Counter(jira(r)[1] for r in checked)
        extra = len([r for r in checked if r not in tp])
        print('Stage 3-a (JIRA): checked %d (%d true positives%s); %d true positives pending.\n'
              % (len(checked), len(checked) - extra,
                 ' + %d true-positive condition of a retried case' % extra if extra else '',
                 len([r for r in tp if not jira(r)[0]])))
        if checked:
            table('Stage 3-a label', jc, JIRA_ORDER)
            print('Mentioned in JIRA (exact or partial match): %d (exact %d, partial %d).\n'
                  % (js['exact'] + js['partial'], js['exact'], js['partial']))
        cc = collections.Counter(client(r)[0] for r in triggered)
        print('Stage 3-b (client trigger): checked %d; pending %d true positives.\n'
              % (len(triggered), len([r for r in tp if not client(r)[0]])))
        if triggered:
            table('Stage 3-b trigger', cc, ['alone', 'given an outside condition', 'not client-triggerable'])
            table('Stage 3-b level, "alone" cases', collections.Counter(client(r)[1] for r in triggered if client(r)[0] == 'alone'), LEVELS)
        summary.append((s, len(tp), mc, len(checked), jc['new'], cc['alone']))
        for r in own:
            for what, val in (('case id', case_id(r) if r in tp or r in checked else ''),
                              ('mechanism', mech(r) if r in tp else '')):
                if val == '?':
                    problems.append('%s: no %s: %s' % (s, what, r['Case'][:70]))
            if r in tp and '?' in (deploy(r), outcome(r)):
                problems.append('%s %s: status not parsed: %s' % (s, case_id(r), r['Status'][:70]))
            if r in checked and '?' in jira(r):
                problems.append('%s %s: 3-a label not parsed: %s' % (s, case_id(r), r['JIRA (stage 3-a)'][:70]))
            if r in triggered and '?' in client(r):
                problems.append('%s %s: 3-b level not parsed: %s' % (s, case_id(r), r['Client (stage 3-b)'][:70]))
    print('## All systems\n')
    print('| System | True positives | Convergence | Bypass | Unprotected accumulation | Combo | Unprotected configuration '
          '| 3-a checked | 3-a new | 3-b alone |\n|---|---|---|---|---|---|---|---|---|---|')
    for s, n, mc, ch, new, alone in summary:
        print('| %s | %d | %d | %d | %d | %d | %d | %d | %d | %d |' % (
            s, n, mc['convergence'], mc['bypass'], mc['unprotected accumulation'], mc['combo'],
            mc['unprotected configuration'], ch, new, alone))
    print()
    if check or problems:
        print('## Parse check\n')
        print('\n'.join('- ' + p for p in problems) if problems else 'Every row classified.')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
