#!/usr/bin/env python3
"""Does BL1 find mostly what the source already warns about? (post-hoc, descriptive; owner 2026-12-17)

    bl1_warned.py <reference.csv> <src-root> <bl1-ext-rulings.csv> <bl1-rulings.csv> [--out results/bl1-warned.md]

Each R row is "warned" when the shipped source itself ties its constraint to running out of memory, by a fixed text
test decided before looking at which rows BL1 matched:
  (a) code: a line within ±10 lines of one of the row's entry pointers (`path:line`, reference.csv) contains an OOM
      term; or
  (b) docs: the row's constraint key (the phase-1 case file name up to its first '-') occurs in a shipped config
      file (`conf/*.yaml`, `*-default.xml`) within ±15 lines of an OOM term.
Two fixed vocabularies, both reported (case-insensitive):
  strict: OOM, OOME, OutOfMemory, "out of memory", "run(s) out of memory", "memory exhaustion";
  broad:  strict, plus "heap", "memory pressure", "exhaust" (and the source's misspelling "exaust").
The strict one was run first; the broad one was added after seeing that the shipped docs mostly say "heap" (e.g.
"exaust the server heap" at tombstone_failure_threshold), before any recall was split by it.
Rows with neither an entry pointer nor a phase-1 case file are "unknown". Recall is then split by this flag for
r1–r3, r1–r10 and BL1-b (holder rule), in cases. Writes the report and <out-stem>.csv (one row per R row, with the
line that set the flag), so every flag can be checked by hand.
"""
import collections
import csv
import glob
import os
import re
import sys

STRICT = re.compile(r'\bOOME?s?\b|OutOfMemory|out[ -]of[ -]memory|runs? out of memory|memory exhaustion', re.I)
# Not used for conclusions: a spot check (2026-12-18) found it flags sizing comments ("Defaults to 1/16 of heap"),
# not warnings.
BROAD = re.compile(STRICT.pattern + r'|\bheap\b|memory pressure|exhaust|exaust', re.I)
OOM = STRICT
SYSTEMS = ('cassandra', 'hadoop', 'hbase')
DOCS = {'cassandra': ['conf/cassandra.yaml'],
        'hadoop': ['**/src/main/resources/*-default.xml'],
        'hbase': ['hbase-common/src/main/resources/hbase-default.xml']}


# How the original-prompt answers say they searched (hand-classified 2026-12-18 from the 30 answers r1-r10; only an
# answer that describes its own method counts, not one that quotes a warning for a single item).
METHOD = {
    'cassandra-r1': 'the settings where the code or its comments tie the value to OOM or heap pressure',
    'cassandra-r2': 'settings ... that the code or the shipped `cassandra.yaml` ties to running out of memory',
    'cassandra-r3': 'I searched for comments and docs that mention OOM or heap pressure',
    'cassandra-r5': 'I counted a setting only if the code or the shipped `conf/cassandra.yaml` says outright that it '
                    'guards against OOM',
    'cassandra-r6': 'settings that the code or docs tie to OOM or running out of heap',
    'cassandra-r7': '[settings the yaml] or code comments ... explicitly say can cause OOM or heap exhaustion',
    'cassandra-r9': 'the code or `conf/cassandra.yaml` explicitly ties each one to OOM, heap exhaustion or ...',
    'hadoop-r2': 'configuration settings that the code explicitly ties to running out of memory',
    'hadoop-r6': 'I searched the main (non-test) Java code for `OutOfMemory`/`OOM`, then followed each',
    'hadoop-r9': 'Most were found by searching for comments that mention OOM',
    'hadoop-r10': 'I searched for code and docs that mention OOM, then followed each',
    'hbase-r2': 'I searched the non-test code for OOM-related comments',
    'hbase-r6': 'Each one is either documented as protecting against OOM or directly limits ...',
    'hbase-r9': 'I picked them by searching for code that explicitly mentions OOM',
}


def lines_of(path, cache={}):
    if path not in cache:
        try:
            cache[path] = open(path, encoding='utf-8', errors='replace').read().split('\n')
        except OSError:
            cache[path] = None
    return cache[path]


def code_flag(src, entry, OOM):
    for e in [x.strip() for x in entry.split(';') if x.strip()]:
        m = re.match(r'(.+?):(\d+)', e)
        if not m:
            continue
        L = lines_of(os.path.join(src, m.group(1)))
        if not L:
            continue
        n = int(m.group(2))
        for i in range(max(0, n - 11), min(len(L), n + 10)):
            if OOM.search(L[i]):
                return f'{m.group(1)}:{i + 1}: {L[i].strip()[:140]}'
    return ''


def doc_flag(src, system, keys, OOM):
    files = [f for g in DOCS[system] for f in glob.glob(os.path.join(src, g), recursive=True)]
    for f in files:
        L = lines_of(f) or []
        for i, line in enumerate(L):
            if not any(k and re.search(r'(?<![\w.])' + re.escape(k) + r'(?![\w])', line) for k in keys):
                continue
            for j in range(max(0, i - 15), min(len(L), i + 16)):
                if OOM.search(L[j]):
                    return f'{os.path.relpath(f, src)}:{j + 1}: {L[j].strip()[:140]}'
    return ''


def main(ref_csv, src_root, ext_csv, base_csv, out_md):
    R = [r for r in csv.DictReader(open(ref_csv, encoding='utf-8')) if r['set'] == 'R']
    flags = {'strict': {}, 'broad': {}}
    rows = []
    for r in R:
        s = r['system']; src = os.path.join(src_root, s)
        keys = {os.path.basename(f).split('-')[0] for f in r['phase1_case_file'].split(';') if f}
        row = [s, r['case'], ';'.join(sorted(keys))]
        for name, rx in (('strict', STRICT), ('broad', BROAD)):
            if not r['entry'] and not keys:
                flags[name][(s, r['case'])] = 'unknown'; row += ['unknown', '']; continue
            c = code_flag(src, r['entry'], rx) if r['entry'] else ''
            d = '' if c else doc_flag(src, s, keys, rx)
            flags[name][(s, r['case'])] = 'warned' if (c or d) else 'not warned'
            row += [flags[name][(s, r['case'])], c or d]
        rows.append(row)
    hit = collections.defaultdict(set)
    for t in csv.DictReader(open(base_csv, encoding='utf-8')):
        if t['final'] == 'M':
            for c in t['r_rows'].split(';'):
                if c:
                    hit['r1–r3'].add((t['system'], c)); hit['r1–r10'].add((t['system'], c))
    for t in csv.DictReader(open(ext_csv, encoding='utf-8')):
        if t['final'] == 'M':
            for c in t['r_rows'].split(';'):
                if c:
                    hit['r1–r10' if t['kind'] == 'E' else 'BL1-b (holder)'].add((t['system'], c))
    md = ['# Does BL1 find what the source already warns about? (generated by `tools/bl1_warned.py`)', '',
          'Post-hoc and descriptive (owner, 2026-12-17). A row is *warned* when the shipped source ties its '
          'constraint to running out of memory by the fixed text test in the script\'s docstring (an OOM term '
          'within ±10 lines of an entry pointer, or next to the key in the shipped config docs). Per-row flags and the '
          'line that set them: `results/bl1-warned.csv`.', '',
          '']
    for vname, flag in flags.items():
        md += [f'## Vocabulary: {vname}' + (' (record only; see the end)' if vname == 'broad' else ''), '', '| System | warned | not warned | unknown |', '|---|---|---|---|']
        for s in SYSTEMS:
            c = collections.Counter(v for k, v in flag.items() if k[0] == s)
            md.append(f'| {s} | {c["warned"]} | {c["not warned"]} | {c["unknown"]} |')
        md += ['', '| Recall (cases) | warned | not warned | unknown |', '|---|---|---|---|']
        for name in ('r1–r3', 'r1–r10', 'BL1-b (holder)'):
            cells = []
            for f in ('warned', 'not warned', 'unknown'):
                ks = [k for k, v in flag.items() if v == f]
                n = sum(k in hit[name] for k in ks)
                cells.append(f'{n}/{len(ks)} ({100 * n / len(ks):.0f}%)' if ks else '—')
            md.append(f'| {name} | ' + ' | '.join(cells) + ' |')
        md += ['', '| Recall (cases), per system, r1–r10 | warned | not warned |', '|---|---|---|']
        for s in SYSTEMS:
            cells = []
            for f in ('warned', 'not warned'):
                ks = [k for k, v in flag.items() if v == f and k[0] == s]
                n = sum(k in hit['r1–r10'] for k in ks)
                cells.append(f'{n}/{len(ks)}' if ks else '—')
            md.append(f'| {s} | ' + ' | '.join(cells) + ' |')
        md.append('')
    md += ['## How the answers say they searched', '',
           f'{len(METHOD)} of the 30 original-prompt answers (r1–r10) describe their own method as following OOM '
           'mentions in the code or the shipped docs (hand-classified; quoted from each answer):', '',
           '| Run | The answer\'s words |', '|---|---|']
    md += [f'| {k} | "{v}" |' for k, v in sorted(METHOD.items())]
    md += ['', 'The broad vocabulary is reported for the record only: a spot check found it flags sizing comments '
           '("Defaults to the smaller of 1/16 of heap ..."), not warnings.']
    open(out_md, 'w', encoding='utf-8').write('\n'.join(md) + '\n')
    with open(os.path.splitext(out_md)[0] + '.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['system', 'case', 'keys', 'strict', 'strict_evidence', 'broad', 'broad_evidence', 'matched_r1_r3', 'matched_r1_r10', 'matched_bl1b'])
        for r in rows:
            r = r + [str(int((r[0], r[1]) in hit['r1–r3'])), str(int((r[0], r[1]) in hit['r1–r10'])),
                     str(int((r[0], r[1]) in hit['BL1-b (holder)']))]
            w.writerow(r)
    print('\n'.join(md))


if __name__ == '__main__':
    a = sys.argv[1:]
    out = 'results/bl1-warned.md'
    if '--out' in a:
        i = a.index('--out'); out = a[i + 1]; del a[i:i + 2]
    main(*a, out)
