#!/usr/bin/env python3
"""List the stage-1/2/3/4 record of every Hadoop CodeQL unit that falls in an ablation scope.

Usage: paper/ablation-codeql/tools/scope_units.py <scope-dir> [<scope-dir> ...] [--csv]
  <scope-dir>: a source directory relative to systems/hadoop/source/, e.g.
  hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3
  A scope is the .java files directly in the directory and below it.

A unit is in scope when its file is in scope (row, E:, C: units), or when any call site of a
helper unit, or any use site of a verdict unit, is in scope (the same rule make-stage2-batches.py
uses to scope helpers). Reads only: bands.csv, queue-abc.csv, queue-d.csv and the gitignored
stage-1 CSVs in codeql-queries/results/hadoop/. Writes nothing.
(Written 2026-12-07 for the CodeQL-preprocessing ablation; paper/ablation-codeql/DESIGN.md.)
"""
import collections, csv, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
H = os.path.join(ROOT, 'experiments/capacity-enforcement-exp/hadoop')
RES = os.path.join(ROOT, 'codeql-queries/results/hadoop')


def load(p):
    return list(csv.DictReader(open(p)))


def main(argv):
    as_csv = '--csv' in argv
    scopes = [a.rstrip('/') + '/' for a in argv if not a.startswith('--')]
    if not scopes:
        sys.exit(__doc__)
    inscope = lambda path: any(path.startswith(s) for s in scopes)

    helper_sites = collections.defaultdict(set)
    for r in load(os.path.join(RES, 'HelperGuardedIfStatements.csv')):
        helper_sites[r['helper']].add(r['path'])
    verdict_sites = collections.defaultdict(set)
    for r in load(os.path.join(RES, 'EnforcementPlaces.csv')):
        if r['pattern'].startswith('verdict-'):
            verdict_sites[r['detail'].split(' ')[0]].add(r['path'])

    def unit_paths(uid, kind):
        if kind == 'helper':
            return helper_sites.get(uid[len('helper:'):], set())
        if kind == 'verdict':
            return verdict_sites.get(uid[len('E:verdict:'):], set())
        u = uid[2:] if uid[:2] in ('E:', 'C:') else uid
        return {u.rsplit(':', 1)[0]}

    qa = {r['uid']: r for r in load(os.path.join(H, 'stage3-ai-deep-read/queue-abc.csv'))}
    qd = {r['uid']: r for r in load(os.path.join(H, 'stage3-ai-deep-read/queue-d.csv'))}
    out = []
    for b in load(os.path.join(H, 'stage2-ai-preprocessing/bands.csv')):
        if not any(inscope(p) for p in unit_paths(b['uid'], b['kind'])):
            continue
        a, d = qa.get(b['uid'], {}), qd.get(b['uid'], {})
        out.append({
            'uid': b['uid'], 'kind': b['kind'], 'band': b['band'], 'stage2_reason': b['reason'],
            'queue': 'abc' if a else ('d' if d else ''),
            'order': a.get('order') or d.get('order', ''),
            'anchor': a.get('anchor', ''),
            'd_tier': d.get('tier', ''), 'recheck': d.get('recheck', ''),
            'case_file': a.get('case_file') or d.get('case_file', ''),
            'estimate': a.get('estimate', ''),
            'stage4': a.get('stage4') or d.get('stage4', ''),
        })
    if as_csv:
        w = csv.DictWriter(sys.stdout, fieldnames=list(out[0].keys()) if out else ['uid'])
        w.writeheader()
        w.writerows(out)
        return
    C = collections.Counter
    print('scope:', ' + '.join(scopes))
    print('units: %d  bands %s  kinds %s' % (len(out), dict(sorted(C(u['band'] for u in out).items())),
                                           dict(C(u['kind'] for u in out))))
    abc = [u for u in out if u['band'] in 'ABC']
    read = [u for u in abc if u['case_file']]
    print('A-C units: %d  read by stage 3: %d  anchors: %d' % (len(abc), len(read), sum(1 for u in abc if u['anchor'])))
    print('D units: %d  rechecked (Yang): %d  promoted: %d' % (
        sum(1 for u in out if u['band'] == 'D'), sum(1 for u in out if u['recheck']),
        sum(1 for u in out if u['recheck'] and u['recheck'] != 'D')))
    print('estimates %s  stage 4 %s' % (dict(C(u['estimate'] for u in read)), dict(C(u['stage4'] for u in read))))
    for u in out:
        if u['band'] != 'D' or u['case_file']:
            print('  %-4s %s %-12s %-5s %s | %s | %s %s' % (u['order'], u['band'], u['kind'], u['anchor'] or '',
                                                     u['uid'], u['case_file'] or '-', u['estimate'], u['stage4']))


if __name__ == '__main__':
    main(sys.argv[1:])
