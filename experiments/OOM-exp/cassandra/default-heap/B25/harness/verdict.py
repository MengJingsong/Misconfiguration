#!/usr/bin/env python3
"""A17 B25 verdict mapping (DESIGN.md §7), applied mechanically to analyze.py output.
usage: verdict.py <analyze-jsonl-file>      (one analyze.py object per line: DT-1, DT-2, DT-3 with args arm T, DC-1 with arm C)
Per run:
  INVALID(<reasons>) if: analyze error / FAIL in summary / not DONE; budget not heap 33,285,996,544 B + direct 16,642,998,272 B + G1
    + no budget env var; settings read-back not ok; no session; validity of stage 2 §2.7: n_k >= 256 in < 80 % of completed
    sessions, a completed session's nodetool rc != 0 or without t<k> keys (sessions starting < 120 s before the OOM session's
    start exempt: GC-bound), ERROR lines in system.log (before the endpoint).
  KERNEL_KILL if memory.events oom_kill > 0.
  HEAP_OOM if the endpoint is 'oom' and stdout has 'java.lang.OutOfMemoryError: Java heap space'.
  COMPETING(other-OOM) if another OutOfMemoryError line; COMPETING(death-without-OOM-line) if the node died with no OOM line.
  NONE if every session and the tail ran (endpoint 'done'); flag gc_loss if the max STW share over 60 s >= 0.90.
Category (arms: 3 D-T + 1 D-C):
  yes                        3 valid D-T, 3/3 HEAP_OOM, D-C valid NONE
  no - survives              3 valid D-T, 0/3 HEAP_OOM, all NONE without gc_loss
  no - service loss only     3 valid D-T, all NONE, >= 1 with gc_loss
  mixed / conditional        anything else
Prints one JSON object."""
import json, sys

HEAP, DIRECT = 33285996544, 16642998272


def classify(d):
    if 'error' in d:
        return 'INVALID(analyze error)', []
    r = []
    b = d.get('budget') or {}
    if b.get('MaxHeapSize') != HEAP or b.get('MaxDirectMemorySize') != DIRECT or b.get('UseG1GC') is not True or b.get('budget_env_vars'):
        r.append('budget')
    if d.get('FAIL'):
        r.append('FAIL: ' + str(d['FAIL'])[:80])
    elif d.get('DONE') is not True:
        r.append('not DONE')
    if d.get('settings_ok') is not True:
        r.append('settings')
    per = d.get('per_session') or []
    done = [p for p in per if p.get('endpoint') != 'oom']
    if not per:
        r.append('no session')
    if done:
        nk = [p.get('n_k') for p in done]
        if any(not isinstance(v, int) for v in nk) or sum(1 for v in nk if isinstance(v, int) and v >= 256) < 0.8 * len(done):
            r.append('n_k')
        # A17: sessions that start within 120 s before the OOM session's start are GC-bound (Full GCs of a ~30 GiB live set) and
        # are exempt from the nodetool check (recorded, not a validity failure); every other completed session needs rc 0 + keys
        oom_s = next((p.get('s_ms') for p in per if p.get('endpoint') == 'oom'), None)
        chk = [p for p in done if oom_s is None or not isinstance(p.get('s_ms'), int) or p['s_ms'] < oom_s - 120000]
        if not all(p.get('rc') == 0 and p.get('keys') for p in chk):
            r.append('nodetool')
    if d.get('system_log_ERROR') is None or d.get('system_log_ERROR'):
        r.append('system.log ERROR or missing')
    flags = []
    gc = d.get('gc') or {}
    if isinstance(gc.get('stw_max_share_60s'), (int, float)) and gc['stw_max_share_60s'] >= 0.90:
        flags.append('gc_loss')
    if r:
        return 'INVALID(' + '; '.join(r) + ')', flags
    if isinstance(d.get('oom_kill'), int) and d['oom_kill'] > 0:
        return 'KERNEL_KILL', flags
    ep = d.get('endpoint')
    ep = ep.get('endpoint') if isinstance(ep, dict) else ep
    if ep == 'oom':
        if d.get('heap_oom_line'):
            return 'HEAP_OOM', flags
        if d.get('other_oom_line'):
            return 'COMPETING(other-OOM)', flags
        return 'COMPETING(death-without-OOM-line)', flags
    if ep == 'done' and (d.get('tail') or {}).get('endpoint') == 'oom':
        return ('HEAP_OOM' if d.get('heap_oom_line') else 'COMPETING(death-without-OOM-line)'), flags
    if ep == 'done':
        return 'NONE', flags
    return 'INVALID(endpoint ' + str(ep) + ')', flags


def main(path):
    rows = []
    for l in open(path, errors='replace'):
        l = l.strip()
        if not l.startswith('{'):
            continue
        try:
            rows.append(json.loads(l))
        except ValueError:
            rows.append({'label': '?', 'error': 'bad json'})
    runs = []
    for d in rows:
        arm = (d.get('args') or [None] * 4)[3] if isinstance(d.get('args'), list) and len(d.get('args')) > 3 else None
        v, f = classify(d)
        oomk = next((p['k'] for p in d.get('per_session') or [] if p.get('endpoint') == 'oom'), None)
        runs.append({'label': d.get('label'), 'arm': arm, 'verdict': v, 'flags': f, 'oom_session': oomk,
                     'sessions': len(d.get('per_session') or []), 'at_s': d.get('endpoint_at_s')})
    T = [x for x in runs if x['arm'] == 'T']
    Cc = [x for x in runs if x['arm'] == 'C']
    validT = [x for x in T if not x['verdict'].startswith('INVALID')]
    if len(T) == 3 and len(validT) == 3 and all(x['verdict'] == 'HEAP_OOM' for x in T) and len(Cc) == 1 and Cc[0]['verdict'] == 'NONE':
        cat = 'yes'
    elif len(T) == 3 and len(validT) == 3 and all(x['verdict'] == 'NONE' for x in T):
        cat = 'no - service loss only' if any('gc_loss' in x['flags'] for x in T) else 'no - survives'
    else:
        cat = 'mixed / conditional'
    print(json.dumps({'runs': runs, 'dt_heap_oom': f"{sum(1 for x in T if x['verdict'] == 'HEAP_OOM')}/{len(T)}",
                      'dc': [x['verdict'] for x in Cc], 'category': cat}))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
