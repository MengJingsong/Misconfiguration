#!/usr/bin/env python3
"""Split BL1 answers into claims (DESIGN.md §3.2), without changing their text.

    claims.py <runs-dir> <out-dir>

One claim = one table data row, list item, or heading / bold-led paragraph that names a configuration constraint or
a `file:line`; list items under it that name no constraint are its detail (rules in claims_of()). Other prose and
table headers are not claims. Fields:
`constraint` = the backticked identifiers that look like a key, property or constant; `location` = every
`File.java:line` the text cites; `description` = the row or item text as written (markdown table pipes turned into
" | "). Within one run, rows with the same constraint set and the same first cited file are merged (§3.2).

Writes:
  <out-dir>/claims-all.csv                one row per claim, with system and replica (kept from the adjudicators)
  <out-dir>/<system>/claims.csv           the adjudicators' file: shuffled, ids recoded, no replica
  <out-dir>/<system>/claim-key.csv        recoded id -> claim id
"""
import csv
import os
import random
import re
import sys

SEED = 20261217

# Items excluded by hand, by run and item position (1-based, in the order items() yields them; see --items):
# only items the answer itself says are NOT part of its list (e.g. a closing "not covered" paragraph).
# Every exclusion is listed with the answer's own words.
EXCLUDED = {
    # cassandra-r2 #32 "**Not covered:** settings like `memtable_heap_space`, ... I left them out because ..."
    'cassandra-r2': {32},
    # cassandra-r3 #21 "### Scope These are only the settings the source itself ties to OOM, so the list is not
    # complete. Other settings ... such as ..."
    'cassandra-r3': {21},
    # hadoop-r2 #11-13 "**What this covers:** ... It is not a complete audit of every ..." and its two bullets (what
    # the answer says it did NOT cover; it closes "If you want, I can do a broader pass over those too.")
    'hadoop-r2': {11, 12, 13},
    # hbase-r3 #36 "**Bottom line:** constraint #1 (`MemorySizeUtil.java:109`) is the only one ...": a summary of
    # item #1, not a further claim
    'hbase-r3': {36},
}
SYSTEMS = ('cassandra', 'hadoop', 'hbase')
KEY_RE = re.compile(r'`([^`\s]+)`')
LOC_RE = re.compile(r'([\w$./-]*\w\.java):(\d+(?:\s*[-–]\s*\d+)?)')


def looks_like_constraint(tok):
    t = tok.strip('()')
    if t.endswith(('.java', '.yaml', '.yml', '.xml', '.properties', '.md', '.sh')) or '/' in t or '(' in tok or ' ' in t:
        return False
    if re.fullmatch(r'[A-Z][A-Z0-9_]{2,}', t):          # CONSTANT
        return True
    if re.fullmatch(r'[a-z][\w-]*(\.[\w-]+)+', t):       # dotted.config.key
        return True
    if re.fullmatch(r'[a-z][a-z0-9]*(_[a-z0-9]+)+', t):  # snake_case yaml key (Cassandra)
        return True
    return False


LIST_RE = re.compile(r'(\s*)([-*]|\d+[.)])\s+')
HEAD, PROSE = -2, -3  # pseudo-indents: a heading or bold-led paragraph (can own sub-items); other prose (cannot)


def items(text):
    """Yield (indent, text) for the pieces of one answer, in order.

    indent -1: a table data row. indent >= 0: a list item (with its non-list continuation lines).
    HEAD: a markdown heading, or a paragraph that starts in bold (e.g. "**1. `key`**: ..."), together with the
    paragraph lines right under it. PROSE: any other paragraph."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1
            continue
        if s.startswith('|'):
            nxt = lines[i + 1].strip() if i + 1 < len(lines) else ''
            if re.fullmatch(r'\|[\s:|-]+\|', s) or re.fullmatch(r'\|[\s:|-]+\|', nxt):
                i += 1  # separator row, or a header row (followed by the separator)
                continue
            cells = [c.strip() for c in s.strip('|').split('|')]
            if cells and re.fullmatch(r'\d+[a-z]?', cells[0]):
                cells = cells[1:]
            yield -1, ' | '.join(cells)
            i += 1
            continue
        m = LIST_RE.match(ln)
        if m:
            indent = len(m.group(1))
            buf, j = [s], i + 1
            while (j < len(lines) and lines[j].strip() and not lines[j].strip().startswith('|')
                   and not LIST_RE.match(lines[j]) and len(lines[j]) - len(lines[j].lstrip()) > indent):
                buf.append(lines[j].strip())
                j += 1
            yield indent, ' '.join(buf)
            i = j
            continue
        kind = HEAD if (s.startswith('#') or s.startswith('**')) else PROSE
        buf, j = [s], i + 1
        while (j < len(lines) and lines[j].strip() and not lines[j].strip().startswith(('|', '#'))
               and not LIST_RE.match(lines[j])):
            buf.append(lines[j].strip())
            j += 1
        if kind == HEAD and s.startswith('#') and j < len(lines) and not lines[j].strip() and (
                j + 1 < len(lines) and lines[j + 1].strip() and not lines[j + 1].strip().startswith(('|', '#', '**'))
                and not LIST_RE.match(lines[j + 1])):
            k = j + 1  # a heading followed by one plain paragraph after a blank line: the paragraph is its text
            while k < len(lines) and lines[k].strip() and not LIST_RE.match(lines[k]) and not lines[k].strip().startswith('|'):
                buf.append(lines[k].strip())
                k += 1
            j = k
        yield kind, ' '.join(buf)
        i = j


def constraint_tokens(t):
    return list(dict.fromkeys(k.strip('()') for k in KEY_RE.findall(t) if looks_like_constraint(k)))


def claims_of(text, excluded=()):
    """Claims of one answer.

    - A table row that names a constraint or a `file:line` is a claim.
    - A HEAD block (heading or bold-led paragraph) that is numbered ("### 4.", "**4.") or carries a backticked token
      is an item: a claim, and every list item under it is its detail (its text, constraints and locations join
      the HEAD's). Any other HEAD (a section title such as "### Reads") owns nothing.
    - A list item under a claim (a HEAD item, or a list item at a lower indent) is that claim's detail; otherwise it
      is a claim of its own if it names a constraint or a `file:line`, and its deeper list items are its detail.
    - A numbered list item is a claim even when its own line names no constraint (its sub-items may).
    - PROSE paragraphs are never claims (introductions, "not covered" remarks) and close any open parent, except a
      short label ending in ":" (e.g. "Where it's checked:"), which joins the open claim.
    - Items whose position (1-based, as items() yields them) is in `excluded` are dropped (see EXCLUDED).
    A claim with neither a constraint nor a location at the end is dropped."""
    out, stack = [], []  # stack: (indent, claim or None) of open parents

    def add(parent, t):
        keys = constraint_tokens(t)
        locs = [f + ':' + re.sub(r'\s', '', ln) for f, ln in LOC_RE.findall(t)]
        parent['constraint'] = '; '.join(filter(None, dict.fromkeys(parent['constraint'].split('; ') + keys)))
        parent['location'] = '; '.join(filter(None, dict.fromkeys(parent['location'].split('; ') + locs)))
        parent['description'] = (parent['description'] + ' ' + t).strip()

    for pos, (indent, t) in enumerate(items(text), 1):
        if pos in excluded:
            continue
        if indent == PROSE:
            if len(t) < 80 and t.endswith(':') and stack and stack[-1][1] is not None:
                add(stack[-1][1], t)  # a short label such as "Where it's checked:" inside an item
            else:
                stack = []
            continue
        if indent == -1:
            stack = []
            c = dict(constraint='', location='', description='')
            add(c, t)
            out.append(c)
            continue
        if indent == HEAD:
            stack = []
            if re.match(r'(#+\s*)?(\*\*)?\s*\d+[.)]', t) or '`' in t.split('. ', 1)[0] or KEY_RE.search(t[:120]):
                c = dict(constraint='', location='', description='')
                add(c, t)
                out.append(c)
                stack.append((HEAD, c))
            else:
                stack.append((HEAD, None))
            continue
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if stack and stack[-1][1] is not None:
            add(stack[-1][1], t)
            continue
        c = dict(constraint='', location='', description='')
        add(c, t)
        if c['constraint'] or c['location'] or re.match(r'\d+[.)]\s', t):  # a numbered item owns its sub-items
            out.append(c)
            stack.append((indent, c))
        else:
            stack.append((indent, None))
    out = [c for c in out if c['constraint'] or c['location']]
    merged = {}  # within one run: same constraint set and same first cited file -> one claim (§3.2)
    for c in out:
        k = (c['constraint'], c['location'].split(';')[0].split(':')[0])
        if c['constraint'] and k in merged:
            m = merged[k]
            m['location'] = '; '.join(filter(None, dict.fromkeys(m['location'].split('; ') + c['location'].split('; '))))
            m['description'] += ' || ' + c['description']
        else:
            merged[k if c['constraint'] else (id(c),)] = c
    return list(merged.values())


def show_items(runs):
    for system in SYSTEMS:
        for k in (1, 2, 3):
            text = open(os.path.join(runs, f'{system}-r{k}', 'answer.md'), encoding='utf-8').read()
            for pos, (indent, t) in enumerate(items(text), 1):
                print(f'{system}-r{k} #{pos} [{indent}] {t[:150]}')


def main(runs, out):
    rows = []
    for system in SYSTEMS:
        for k in (1, 2, 3):
            ans = os.path.join(runs, f'{system}-r{k}', 'answer.md')
            text = open(ans, encoding='utf-8').read()
            for n, c in enumerate(claims_of(text, EXCLUDED.get(f'{system}-r{k}', {})), 1):
                rows.append(dict(claim_id=f'{system}-r{k}-{n:02d}', system=system, replica=k, **c))
    os.makedirs(out, exist_ok=True)
    fields = ['claim_id', 'system', 'replica', 'constraint', 'location', 'description']
    with open(os.path.join(out, 'claims-all.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    rng = random.Random(SEED)
    for system in SYSTEMS:
        sub = [r for r in rows if r['system'] == system]
        rng.shuffle(sub)
        os.makedirs(os.path.join(out, system), exist_ok=True)
        with open(os.path.join(out, system, 'claims.csv'), 'w', newline='', encoding='utf-8') as f, \
                open(os.path.join(out, system, 'claim-key.csv'), 'w', newline='', encoding='utf-8') as g:
            w = csv.writer(f); w.writerow(['claim_id', 'constraint', 'location', 'description'])
            v = csv.writer(g); v.writerow(['adj_id', 'claim_id'])
            for i, r in enumerate(sub, 1):
                aid = f'{system[0].upper()}{i:03d}'
                w.writerow([aid, r['constraint'], r['location'], r['description']])
                v.writerow([aid, r['claim_id']])
    for system in SYSTEMS:
        print(system, [sum(1 for r in rows if r['system'] == system and r['replica'] == k) for k in (1, 2, 3)])


if __name__ == '__main__':
    if sys.argv[1] == '--items':
        show_items(sys.argv[2])
    else:
        main(sys.argv[1], sys.argv[2])
