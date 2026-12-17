#!/usr/bin/env python3
"""Build one adjudication kit per system (DESIGN.md §3.3; brief: prompts/ADJ-BRIEF.md).

    adj_kit.py <reference.csv> <claims-dir> <adj-dir>

<adj-dir>/<system>/kit/ gets: claims.csv (copied from <claims-dir>/<system>/claims.csv: shuffled, recoded, no
replica), reference.csv (the system's R and R1 rows; case-file paths made kit-relative), cases/ (copies of every
case file those rows name), src -> /mydata/baselines/src/<system>. Output directories a1/, a2/ (and a3/ for a third
adjudicator) are created empty, plus brief-a1.md, brief-a2.md with the kit path filled in.
"""
import csv
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SRC = '/mydata/baselines/src'


def main(ref_csv, claims_dir, adj_dir):
    ref = list(csv.DictReader(open(ref_csv, encoding='utf-8')))
    brief = open(os.path.join(REPO, 'paper', 'baselines', 'prompts', 'ADJ-BRIEF.md'), encoding='utf-8').read()
    for system in ('cassandra', 'hadoop', 'hbase'):
        base = os.path.join(adj_dir, system)
        kit = os.path.join(base, 'kit')
        if os.path.exists(kit):
            shutil.rmtree(kit)
        os.makedirs(os.path.join(kit, 'cases'))
        shutil.copy(os.path.join(claims_dir, system, 'claims.csv'), os.path.join(kit, 'claims.csv'))
        os.symlink(os.path.join(SRC, system), os.path.join(kit, 'src'))
        rows, n = [], 0
        for r in ref:
            if r['system'] != system:
                continue
            files = []
            for f in [r['case_file']] + [x for x in r['phase1_case_file'].split(';') if x]:
                if not f or f in files:
                    continue
                files.append(f)
            kit_files = []
            for f in files:
                dst = os.path.join('cases', f.replace('/', '__'))
                if not os.path.exists(os.path.join(kit, dst)):
                    shutil.copy(os.path.join(REPO, f), os.path.join(kit, dst))
                    n += 1
                kit_files.append(dst)
            rows.append(dict(set=r['set'], case=r['case'], group=r['group'], title=r['title'],
                             case_file=kit_files[0], phase1_case_file=';'.join(kit_files[1:])))
        with open(os.path.join(kit, 'reference.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
        for a in ('a1', 'a2', 'a3'):
            os.makedirs(os.path.join(base, a), exist_ok=True)
            text = brief.replace('{KIT}', kit).replace('{SYSTEM}', system.capitalize() if system != 'hbase'
                                                         else 'HBase').replace('{OUT}', os.path.join(base, a))
            open(os.path.join(base, f'brief-{a}.md'), 'w', encoding='utf-8').write(text)
        print(f'{system}: {sum(1 for _ in open(os.path.join(kit, "claims.csv"))) - 1} claims, {len(rows)} reference rows, '
              f'{n} case files')


if __name__ == '__main__':
    main(*sys.argv[1:4])
