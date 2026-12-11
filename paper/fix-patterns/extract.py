#!/usr/bin/env python3
"""A18 step 1: extract the fix material of every phase-2 true positive, grouped by root cause (no judgment).

Usage: python3 paper/fix-patterns/extract.py [--bundles DIR]

Reads the true positives through paper/upstream-report/candidates.py (which parses the three
experiments/OOM-exp/<system>/cases/_INDEX.md files through paper/results.py), merges them by candidates.ROOT,
and for each root-cause group writes what the repository records about fixing it:
  - mechanism cell (verbatim) and mechanism class (results.mech);
  - the V4 intervention arms of the case file's design section (rows of the "... intervention" subsection
    whose arm names an intervention, with file:line), and every later line (runs, conclusion) that names one
    of those arms or "intervention", with file:line;
  - the patch/diff files under the case folder, each with the files it touches and a mechanical kind:
    "code" (touches .java), "config" (touches only yaml/xml/sh/options/properties) or "other";
  - stage 3-a label and its file (the upstream fix, when the label is known-fixed);
  - the "Suggested fix" paragraph(s) of the upstream-report draft that names the case, with file:line.
It labels nothing: whether an arm is a fix, and which pattern it follows, is decided by the labelling step
against paper/fix-patterns/CODEBOOK.md.

Outputs (generated; do not edit by hand):
  paper/fix-patterns/raw.jsonl   one JSON object per root-cause group
  paper/fix-patterns/raw.md      the same as a readable table, plus counts
  --bundles DIR                  one Markdown evidence bundle per group (input for the labelling agents)
"""
import importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
OOM = os.path.join(REPO, 'experiments', 'OOM-exp')
spec = importlib.util.spec_from_file_location('candidates', os.path.join(REPO, 'paper', 'upstream-report', 'candidates.py'))
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
R = C.R
DRAFTS = os.path.join(REPO, 'paper', 'upstream-report', 'drafts')
CODE_EXT = ('.java',)
CONF_EXT = ('.yaml', '.yml', '.xml', '.sh', '.options', '.properties', '.conf', '.cfg', '.txt', '.env')


def rel(p):
    return os.path.relpath(p, REPO)


def index_rows(system):
    """(case id -> index row) for true positives, with the case id chosen as candidates.collect does."""
    out = {}
    for r in R.rows(os.path.join(OOM, system, 'cases', '_INDEX.md')):
        if '_bad' in r or R.verdict(r) != 'true positive':
            continue
        m = re.search(r'\(([BCURS]\d+(?:-[A-Z]+)?)\b', r['Case'])
        out[m.group(1) if m else R.case_id(r)] = r
    return out


def link_path(system, cell):
    m = re.search(r'\]\(([^)]+)\)', cell or '')
    if not m:
        return None
    p = os.path.normpath(os.path.join(OOM, system, 'cases', m.group(1)))
    return p if os.path.isfile(p) else None


def section_bounds(lines):
    """Line ranges of '## 2.' (design) and the rest after it."""
    d2 = next((i for i, l in enumerate(lines) if re.match(r'## 2\.', l)), None)
    d3 = next((i for i, l in enumerate(lines) if re.match(r'## 3\.', l)), len(lines))
    return d2, d3


ARM_TOKEN = re.compile(r'(?:`|\*\*)(I[0-9A-Za-z]{0,4}(?:-[0-9A-Za-z]+)?|IV[a-z]?)(?:`|\*\*|-\d)')
HIT = re.compile(r'interven|\bV4\b', re.I)


def interventions(path):
    """Every design line (## 2.) and every later line (## 3. on) that names an intervention or V4, with
    line numbers; arm names are the backticked or bold I-tokens on the design lines."""
    lines = open(path, encoding='utf-8').read().split('\n')
    d2, d3 = section_bounds(lines)
    if d2 is None:
        d2 = d3 = 0
    design = [(i + 1, lines[i].strip()) for i in range(d2, d3) if HIT.search(lines[i])]
    arms = list(dict.fromkeys(m.group(1) for _, t in design for m in ARM_TOKEN.finditer(t)))
    names = [re.escape(a) for a in arms]
    pat = re.compile(r'(interven|\bV4\b%s)' % ''.join('|`%s' % a for a in names), re.I)
    later = [(i + 1, lines[i].strip()) for i in range(d3, len(lines)) if pat.search(lines[i])]
    return arms, design, later


def patch_files(case_dir):
    out = []
    for dp, _, fs in os.walk(case_dir):
        for f in sorted(fs):
            if not f.endswith(('.diff', '.patch')):
                continue
            p = os.path.join(dp, f)
            try:
                txt = open(p, encoding='utf-8', errors='replace').read()
            except OSError:
                continue
            touched = sorted(set(re.findall(r'^\+\+\+ (?:b/)?(\S+)', txt, re.M)))
            code = [t for t in touched if t.endswith(CODE_EXT)]
            conf = [t for t in touched if t.endswith(CONF_EXT) or 'conf' in t.split('/')[-2:-1]]
            confname = re.search(r'yaml|conf|env|options|xml|site', f, re.I)
            kind = ('code' if code else 'config' if (touched and len(conf) == len(touched)) or (not touched and confname)
                    else 'other')
            out.append(dict(file=rel(p), kind=kind, touches=touched[:12],
                            added=len(re.findall(r'^\+(?!\+\+)', txt, re.M)),
                            removed=len(re.findall(r'^-(?!--)', txt, re.M))))
    # identical copies (same name, same touches) under one case folder are listed once
    seen, uniq = set(), []
    for p in out:
        k = (os.path.basename(p['file']), tuple(p['touches']), p['added'], p['removed'])
        if k not in seen:
            seen.add(k); uniq.append(p)
    return uniq


def jira_file(system, cell):
    m = re.search(r'\]\(([^)]+)\)', cell or '')
    if not m:
        return None
    p = os.path.normpath(os.path.join(OOM, system, 'cases', m.group(1)))
    return rel(p) if os.path.exists(p) else None


def draft_fixes(system, cases):
    out = []
    if not os.path.isdir(DRAFTS):
        return out
    for f in sorted(os.listdir(DRAFTS)):
        if not f.startswith(system + '-') or not f.endswith('.md'):
            continue
        ids = f[len(system) + 1:-3].split('-')
        if not set(ids) & set(cases):
            continue
        lines = open(os.path.join(DRAFTS, f), encoding='utf-8').read().split('\n')
        i = 0
        while i < len(lines):
            if re.search(r'suggested fix', lines[i], re.I):
                j = i + 1
                while j < len(lines) and lines[j].strip() and not lines[j].startswith('#') and j - i < 25:
                    j += 1
                out.append(dict(file='paper/upstream-report/drafts/' + f, line=i + 1,
                                text=' '.join(l.strip() for l in lines[i:j])[:1500]))
                i = j
            else:
                i += 1
    return out


def collect():
    rows = C.collect()
    idx = {s: index_rows(s) for s in ('cassandra', 'hadoop', 'hbase')}
    groups = {}
    for d in rows:
        g = d['group'] or '%s-%s' % (C.PREFIX[d['system']], d['case'])
        groups.setdefault(g, []).append(d)
    out = []
    for g, members in sorted(groups.items(), key=lambda kv: (kv[1][0]['system'], kv[0])):
        system = members[0]['system']
        rec = dict(group=g, system=system, cases=[], mech_classes=sorted({m['mech'] for m in members}))
        for m in sorted(members, key=lambda m: m['case']):
            r = idx[system].get(m['case'])
            path = link_path(system, r['Link']) if r else None
            c = dict(case=m['case'], mech_class=m['mech'], mechanism_cell=r['Mechanism'] if r else '',
                     jira_label=m['jira'], jira_match=m['match'],
                     jira_file=jira_file(system, r['JIRA (stage 3-a)']) if r else None,
                     case_file=rel(path) if path else None, arms=[], design_rows=[], later_lines=[], patches=[])
            if path:
                arms, design, later = interventions(path)
                c.update(arms=arms, design_rows=design, later_lines=later,
                         patches=patch_files(os.path.dirname(path)))
            rec['cases'].append(c)
        rec['drafts'] = draft_fixes(system, [m['case'] for m in members])
        out.append(rec)
    return out


def bundle(rec):
    L = ['# Evidence bundle: root-cause group `%s` (%s)\n' % (rec['group'], rec['system']),
         'Generated by `paper/fix-patterns/extract.py`. Paths are relative to the repository root. '
         'Line numbers point into the files at the commit the bundle was made from.\n']
    for c in rec['cases']:
        L.append('## Case %s — mechanism class: %s\n' % (c['case'], c['mech_class']))
        L.append('- Mechanism cell: %s' % c['mechanism_cell'])
        L.append('- Case file: `%s`' % c['case_file'])
        L.append('- Stage 3-a: %s%s; file `%s`' % (c['jira_label'], ' (%s)' % c['jira_match'] if c['jira_match'] not in (None, '-') else '', c['jira_file']))
        L.append('- Intervention arms named in the design: %s\n' % (', '.join(c['arms']) or 'none found by the extractor'))
        L.append('### Design rows (V4)\n')
        L += ['- `%s:%d` %s' % (c['case_file'], n, t[:1200]) for n, t in c['design_rows']] or ['- none found']
        L.append('\n### Later lines naming the arms or "intervention" (runs, conclusion)\n')
        L += ['- `%s:%d` %s' % (c['case_file'], n, t[:800]) for n, t in c['later_lines'][:60]] or ['- none found']
        L.append('\n### Patch/diff files in the case folder\n')
        L += ['- `%s` — kind %s, +%d/−%d, touches %s' % (p['file'], p['kind'], p['added'], p['removed'], ', '.join(p['touches']) or '?')
              for p in c['patches']] or ['- none']
        L.append('')
    L.append('## Upstream-report draft: suggested fix\n')
    L += ['- `%s:%d` %s' % (d['file'], d['line'], d['text']) for d in rec['drafts']] or ['- no draft names this group']
    return '\n'.join(L) + '\n'


def main():
    recs = collect()
    with open(os.path.join(HERE, 'raw.jsonl'), 'w', encoding='utf-8') as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    n_tp = sum(len(r['cases']) for r in recs)
    by_sys = {}
    for r in recs:
        by_sys.setdefault(r['system'], []).append(r)
    M = ['# A18 raw fix material (generated by `paper/fix-patterns/extract.py`; do not edit by hand)\n',
         'True positives %d in %d root-cause groups (%s).\n' % (n_tp, len(recs), ', '.join(
             '%s %d' % (s, len(v)) for s, v in by_sys.items())),
         'Patch kind is mechanical: "code" = the diff touches a `.java` file; "config" = only configuration files. '
         'Whether a code patch is a fix or a diagnostic build is not decided here.\n',
         '| Group | System | Cases | Mechanism class(es) | V4 arms in design | Patch files (code / config / other) | 3-a labels | Draft suggested fix |',
         '|---|---|---|---|---|---|---|---|']
    for r in recs:
        pk = [p['kind'] for c in r['cases'] for p in c['patches']]
        M.append('| %s | %s | %s | %s | %s | %d / %d / %d | %s | %s |' % (
            r['group'], r['system'], ', '.join(c['case'] for c in r['cases']), ', '.join(r['mech_classes']),
            '; '.join('%s: %s' % (c['case'], ', '.join(c['arms']) or '–') for c in r['cases']),
            pk.count('code'), pk.count('config'), pk.count('other'),
            ', '.join(dict.fromkeys(str(c['jira_label']) for c in r['cases'])),
            'yes' if r['drafts'] else '–'))
    with open(os.path.join(HERE, 'raw.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(M) + '\n')
    if '--bundles' in sys.argv:
        d = sys.argv[sys.argv.index('--bundles') + 1]
        os.makedirs(d, exist_ok=True)
        for r in recs:
            open(os.path.join(d, r['group'] + '.md'), 'w', encoding='utf-8').write(bundle(r))
    nocase = [c['case'] for r in recs for c in r['cases'] if not c['case_file']]
    noarm = [c['case'] for r in recs for c in r['cases'] if c['case_file'] and not c['design_rows']]
    print('groups %d, true positives %d; no case file: %s; no V4 design row found: %s'
          % (len(recs), n_tp, nocase or 'none', noarm or 'none'))


if __name__ == '__main__':
    main()
