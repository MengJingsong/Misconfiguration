#!/usr/bin/env python3
"""Build the blind mechanism-rating kits (DESIGN.md Amendment 14; brief: prompts/MECH-BRIEF.md).

    mech_kit.py build <reference.csv> <mech-dir>
    mech_kit.py a3    <mech-dir>

build: every (claim, matched R row) pair of a final M in every kit (r1-r3 `results/bl1-rulings.csv`; E and B
`results/bl1-ext-rulings.csv`; D `results/bl1-deep-rulings.csv`) is a unit. Per system the pairs of all kits are pooled,
shuffled (random.Random(20261218), pairs sorted by (kit, adj_id, case) first) and relabelled: pair ids Q001..., claim
ids X001... in order of first appearance after the shuffle (one claim keeps one X id across its pairs). The rater sees
<mech-dir>/<system>/kit/: pairs.csv (pair_id, claim_id, constraint, location, description, case, group, title,
case_file, phase1_case_file), cases/ (copies of every case file those rows name), src -> /mydata/baselines/src/<system>.
No kit, run, adjudicator id or ruling is in the kit. The key (pair -> kit, adj_id, original claim id, case) is written
to <mech-dir>/key.csv, outside every kit. Output directories a1/, a2/, a3/ and brief-a1.md, brief-a2.md are created.

a3: after a1 and a2 have written <mech-dir>/<system>/a{1,2}/ratings.csv, writes kit/pairs-a3.csv with only the pairs
whose two ratings differ (same columns as pairs.csv, no rating shown) and brief-a3.md.
"""
import csv
import os
import random
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(BASE))
SRC = '/mydata/baselines/src'
SYSTEMS = ('cassandra', 'hadoop', 'hbase')
SEED = 20261218
NAMES = {'cassandra': 'Cassandra', 'hadoop': 'Hadoop', 'hbase': 'HBase'}
# kit tag -> (rulings file, column holding the kit or None, claims dir)
KITS = (('C', 'results/bl1-rulings.csv', None, 'claims'),
        ('E', 'results/bl1-ext-rulings.csv', 'E', 'claims-ext/e'),
        ('B', 'results/bl1-ext-rulings.csv', 'B', 'claims-ext/b'),
        ('D', 'results/bl1-deep-rulings.csv', 'D', 'claims-ext/d'))


def m_pairs():
    """[(system, kit, adj_id, claim_id, case)] for every final M and every R row it matched."""
    out = []
    for tag, rulings, kind, _ in KITS:
        for r in csv.DictReader(open(os.path.join(BASE, rulings), encoding='utf-8')):
            if kind and r['kind'] != kind:
                continue
            if r['final'] != 'M':
                continue
            for case in [x for x in r['r_rows'].split(';') if x]:
                out.append((r['system'], tag, r['adj_id'], r['claim_id'], case))
    return out


def claim_text(system):
    """adj_id -> claims.csv row (constraint, location, description) over all kits."""
    text = {}
    for _, _, _, cdir in KITS:
        for r in csv.DictReader(open(os.path.join(BASE, cdir, system, 'claims.csv'), encoding='utf-8')):
            assert r['claim_id'] not in text, r['claim_id']
            text[r['claim_id']] = r
    return text


def brief_text(mech_dir, system, a, pairs_file):
    brief = open(os.path.join(BASE, 'prompts', 'MECH-BRIEF.md'), encoding='utf-8').read()
    base = os.path.join(mech_dir, system)
    return (brief.replace('{KIT}', os.path.join(base, 'kit')).replace('{SYSTEM}', NAMES[system])
            .replace('{OUT}', os.path.join(base, a)).replace('{PAIRS}', pairs_file))


def build(ref_csv, mech_dir):
    ref = {(r['system'], r['case']): r for r in csv.DictReader(open(ref_csv, encoding='utf-8')) if r['set'] == 'R'}
    pairs = m_pairs()
    key_rows = []
    for system in SYSTEMS:
        base = os.path.join(mech_dir, system)
        kit = os.path.join(base, 'kit')
        if os.path.exists(kit):
            shutil.rmtree(kit)
        os.makedirs(os.path.join(kit, 'cases'))
        os.symlink(os.path.join(SRC, system), os.path.join(kit, 'src'))
        text = claim_text(system)
        mine = sorted(p for p in pairs if p[0] == system)
        random.Random(SEED).shuffle(mine)
        xid, rows, ncase = {}, [], 0
        for i, (_, tag, adj_id, claim_id, case) in enumerate(mine, 1):
            if (tag, adj_id) not in xid:
                xid[(tag, adj_id)] = f'X{len(xid) + 1:03d}'
            r = ref[(system, case)]
            files = []
            for f in [r['case_file']] + [x for x in r['phase1_case_file'].split(';') if x]:
                if f and f not in files:
                    files.append(f)
            kit_files = []
            for f in files:
                dst = os.path.join('cases', f.replace('/', '__'))
                if not os.path.exists(os.path.join(kit, dst)):
                    shutil.copy(os.path.join(REPO, f), os.path.join(kit, dst))
                    ncase += 1
                kit_files.append(dst)
            c = text[adj_id]
            pid = f'Q{i:03d}'
            rows.append(dict(pair_id=pid, claim_id=xid[(tag, adj_id)], constraint=c['constraint'],
                             location=c['location'], description=c['description'], case=case, group=r['group'],
                             title=r['title'], case_file=kit_files[0], phase1_case_file=';'.join(kit_files[1:])))
            key_rows.append(dict(system=system, pair_id=pid, x_id=xid[(tag, adj_id)], kit=tag, adj_id=adj_id,
                                 claim_id=claim_id, case=case, group=r['group']))
        with open(os.path.join(kit, 'pairs.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        for a in ('a1', 'a2', 'a3'):
            os.makedirs(os.path.join(base, a), exist_ok=True)
        for a in ('a1', 'a2'):
            open(os.path.join(base, f'brief-{a}.md'), 'w', encoding='utf-8').write(
                brief_text(mech_dir, system, a, 'pairs.csv'))
        print(f'{system}: {len(rows)} pairs, {len(xid)} claims, {ncase} case files')
    with open(os.path.join(mech_dir, 'key.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(key_rows[0])); w.writeheader(); w.writerows(key_rows)


def read_ratings(path):
    return {r['pair_id']: r['rating'].strip().lower() for r in csv.DictReader(open(path, encoding='utf-8'))}


def a3(mech_dir):
    for system in SYSTEMS:
        base = os.path.join(mech_dir, system)
        kit = os.path.join(base, 'kit')
        r1 = read_ratings(os.path.join(base, 'a1', 'ratings.csv'))
        r2 = read_ratings(os.path.join(base, 'a2', 'ratings.csv'))
        rows = list(csv.DictReader(open(os.path.join(kit, 'pairs.csv'), encoding='utf-8')))
        assert set(r1) == set(r2) == {r['pair_id'] for r in rows}, system
        diff = [r for r in rows if r1[r['pair_id']] != r2[r['pair_id']]]
        if diff:
            with open(os.path.join(kit, 'pairs-a3.csv'), 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(diff)
            open(os.path.join(base, 'brief-a3.md'), 'w', encoding='utf-8').write(
                brief_text(mech_dir, system, 'a3', 'pairs-a3.csv'))
        print(f'{system}: {len(diff)} of {len(rows)} pairs differ')


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == 'a3':
        a3(sys.argv[2])
    else:
        sys.exit(__doc__)
