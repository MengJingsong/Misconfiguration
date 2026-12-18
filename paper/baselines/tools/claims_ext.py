#!/usr/bin/env python3
"""Claims and adjudication kits for the BL1 sensitivity runs (DESIGN.md §9, Amendments 11 and 12).

    claims_ext.py --items <runs-dir> E|B|D                   list each run's items with their positions
    claims_ext.py <runs-dir> <claims-out> <reference.csv> <adj-out> E|B|D

E = the effort replicas <system>-r4..r10 (original prompt, prompts/ADJ-BRIEF.md);
B = the prompt variant <system>-b1..b3 (prompts/BL1B-PROMPT.txt, prompts/ADJ-BRIEF-B.md);
D = the effort-scaled agent <system>-d2 (prompts/BL1D-PROMPT.txt, prompts/ADJ-BRIEF.md; Amendments 12, 13: d1 lost
    its sub-agents and is reported, not scored).

Claims come from claims.py's claims_of() unchanged. Writes, like claims.py:
  <claims-out>/claims-all.csv            one row per claim, with system and run tag
  <claims-out>/<system>/claims.csv       the adjudicators' file: shuffled (seed 20261217), ids E001.., B001.. or D001..
  <claims-out>/<system>/claim-key.csv    adjudicator id -> claim id
and then builds <adj-out>/<system>/{kit,a1,a2,a3,brief-a*.md} with adj_kit.py's main(), the B kits with
ADJ-BRIEF-B.md as their brief.
"""
import csv
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from claims import SEED, SYSTEMS, claims_of, items  # noqa: E402
import adj_kit  # noqa: E402

TAGS = {'E': [f'r{k}' for k in range(4, 11)], 'B': ['b1', 'b2', 'b3'], 'D': ['d2']}

# Items excluded by hand, by run and item position (1-based, as --items lists them): only passages where the answer
# says the items are NOT part of its list. Each one is quoted here and listed in results/bl1-ext.md.
# Two kinds occur: "not covered / not checked" sections (as cassandra-r2 #32 in claims.py) and sections the answer
# sets apart as already guarded or safe, outside its own count of paths.
EXCLUDED = {
    # r4-r10
    # "**Not covered:** YARN retention caches (...), JobHistory caches, and compression codec buffer sizes. I can go
    # through those next if you want."
    'hadoop-r4': {34},
    # "I left out settings that size memory but aren't labelled as OOM risks in the source, such as ..."
    'cassandra-r5': {10},
    # "**Scope:** I counted only settings that the source itself documents as an OOM or heap risk. Other ... I can
    # trace where the code uses those too."
    'cassandra-r7': {34},
    # "The yaml also lists other memory limits, such as ... Its comments don't tie these to OOM as directly, so I
    # left them out."
    'cassandra-r8': {8},
    # "**Related settings I left out of the table:**" and its items (#10-15), closed by "All of these ... but the
    # source doesn't flag them as OOM guards the way it does the 8 above." (#16)
    'cassandra-r9': set(range(10, 17)),
    # "Many other settings also size memory pools, such as ... so I left them out."
    'cassandra-r10': {18},
    # BL1-b
    # "## 3. Checked and found safe" (#34-37) and "## What I didn't cover I haven't checked these:" (#38-40)
    'cassandra-b1': set(range(34, 41)),
    # "### Paths that already have a guard (for comparison)" (#23-29)
    'hadoop-b1': set(range(23, 30)),
    # "## Not checked The Thrift non-blocking servers ... Whether that ..." (#33)
    'hbase-b1': {33},
    # "## Checked and already bounded" (#27-30) and "## Not covered I didn't audit ..." (#31)
    'hadoop-b2': set(range(27, 32)),
    # "## Not examined These are all plausible but I didn't trace them:" (#24-28)
    'hbase-b2': set(range(24, 29)),
    # "## Paths that are already guarded" (#24-32) and "## Not covered" (#33-36)
    'cassandra-b3': set(range(24, 37)),
    # "### Not covered" (#21-24)
    'hadoop-b3': set(range(21, 25)),
    # "**Correctly bounded (for contrast):** ..." (#22) and "## Already guarded" (#31-34)
    'hbase-b3': {22, 31, 32, 33, 34},
    # BL1-d (Amendments 12, 13; d2 only)
    # "The heap-dump and exit-on-OOM settings only react to an OOM after it happens ..., so I left them out. I also
    # left out the long list of settings the sub-agents checked and found to have no memory path" (#304)
    'cassandra-d2': {304},
    # "## Related unbounded allocations with no configuration knob These are not configuration constraints, but ..."
    # (#998-1002), "## What is not fully covered The auditors flagged these as only partly traced:" (#1003-1007) and
    # the closing offer (#1008)
    'hadoop-d2': set(range(998, 1009)),
    # "## Validation that does exist" (#225-246), "## What wasn't covered" (#247-251) and "The auditors also flagged
    # two non-OOM bugs that I did not re-check:" (#252-254)
    'hbase-d2': set(range(225, 255)),
}


def show_items(runs, kind):
    for system in SYSTEMS:
        for tag in TAGS[kind]:
            text = open(os.path.join(runs, f'{system}-{tag}', 'answer.md'), encoding='utf-8').read()
            for pos, (indent, t) in enumerate(items(text), 1):
                print(f'{system}-{tag} #{pos} [{indent}] {t[:150]}')


def main(runs, out, ref_csv, adj_out, kind):
    rows = []
    for system in SYSTEMS:
        for tag in TAGS[kind]:
            text = open(os.path.join(runs, f'{system}-{tag}', 'answer.md'), encoding='utf-8').read()
            for n, c in enumerate(claims_of(text, EXCLUDED.get(f'{system}-{tag}', {})), 1):
                rows.append(dict(claim_id=f'{system}-{tag}-{n:02d}', system=system, replica=tag, **c))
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
                aid = f'{kind}{i:03d}'
                w.writerow([aid, r['constraint'], r['location'], r['description']])
                v.writerow([aid, r['claim_id']])
        print(system, {t: sum(1 for r in rows if r['system'] == system and r['replica'] == t) for t in TAGS[kind]})
    adj_kit.main(ref_csv, out, adj_out)
    if kind == 'B':
        brief = open(os.path.join(HERE, '..', 'prompts', 'ADJ-BRIEF-B.md'), encoding='utf-8').read()
        for system in SYSTEMS:
            base = os.path.join(adj_out, system)
            for a in ('a1', 'a2', 'a3'):
                text = brief.replace('{KIT}', os.path.join(base, 'kit')).replace(
                    '{SYSTEM}', system.capitalize() if system != 'hbase' else 'HBase').replace(
                    '{OUT}', os.path.join(base, a))
                open(os.path.join(base, f'brief-{a}.md'), 'w', encoding='utf-8').write(text)


if __name__ == '__main__':
    if sys.argv[1] == '--items':
        show_items(sys.argv[2], sys.argv[3])
    else:
        main(*sys.argv[1:6])
