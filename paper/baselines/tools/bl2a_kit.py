#!/usr/bin/env python3
"""Build the BL2a adjudication kits (DESIGN.md §5.1).

Usage: bl2a_kit.py <match-dir> <bl1-adj-dir> <out-dir>

For each system: <out-dir>/<system>/kit/ with candidates.csv (from bl2a_match.py, <match-dir>/<system>/) and links to
the BL1 kit's reference.csv, cases/ and src (<bl1-adj-dir>/<system>/kit/); empty output folders b1/, b2/, b3/; and
brief-b<k>.md from prompts/BL2A-BRIEF.md with the placeholders filled in.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BRIEF = os.path.join(HERE, '..', 'prompts', 'BL2A-BRIEF.md')
NAMES = {'cassandra': 'Cassandra', 'hadoop': 'Hadoop', 'hbase': 'HBase'}


def main(match_dir, bl1_adj, out_dir):
    brief = open(BRIEF, encoding='utf-8').read()
    for s, name in NAMES.items():
        kit = os.path.join(out_dir, s, 'kit')
        os.makedirs(kit, exist_ok=True)
        shutil.copy(os.path.join(match_dir, s, 'candidates.csv'), kit)
        for f in ('reference.csv', 'cases', 'src'):
            link = os.path.join(kit, f)
            if not os.path.lexists(link):
                os.symlink(os.path.realpath(os.path.join(bl1_adj, s, 'kit', f)), link)
        for k in ('b1', 'b2', 'b3'):
            o = os.path.join(out_dir, s, k)
            os.makedirs(o, exist_ok=True)
            open(os.path.join(out_dir, s, f'brief-{k}.md'), 'w', encoding='utf-8').write(
                brief.replace('{SYSTEM}', name).replace('{KIT}', kit).replace('{OUT}', o))
        print(s, kit)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
