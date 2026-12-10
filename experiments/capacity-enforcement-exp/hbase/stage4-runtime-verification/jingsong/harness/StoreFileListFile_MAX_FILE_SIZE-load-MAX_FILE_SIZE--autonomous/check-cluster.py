#!/usr/bin/env python3
"""o102 cluster-tier band check and verdict (frozen with the design; A7 of case-amended.md).

Usage: check-cluster.py <cluster dir (holds trials.tsv, count-before.txt, trials/<label>/sft.txt)> <instcheck|run>
Prints one line per band (PASS/FAIL/MISSING) and 'VERDICT: <...>'.
Roles: below = unpatched, L <= cap; above = unpatched, L > cap; pctl_open = patched jar, L > 16 MiB, fits the heap;
pctl_oom = patched jar, L > heap.
"""
import os
import re
import sys

PLAN = {
    'run': [('L8M', 8_388_608, 'below'), ('L16M', 16_777_216, 'below'), ('L16Mp1', 16_777_217, 'above'),
            ('L1536M', 1_610_612_736, 'above'), ('CP32M', 33_554_432, 'pctl_open'),
            ('CP1536M', 1_610_612_736, 'pctl_oom')],
    'instcheck': [('I4M', 4_194_304, 'below'), ('I20M', 20_971_520, 'above'),
                  ('I24Mp', 25_165_824, 'pctl_open'), ('I1250Mp', 1_310_720_000, 'pctl_oom')],
}
ROWS = {'run': 1000, 'instcheck': 100}


def read_tsv(path):
    out = {}
    if not os.path.exists(path):
        return out
    for line in open(path, encoding='utf-8', errors='replace'):
        parts = line.rstrip('\n').split('\t')
        if not parts or not parts[0]:
            continue
        kv = {}
        for p in parts[1:]:
            if '=' in p:
                k, v = p.split('=', 1)
                kv[k] = v
        out[parts[0]] = kv   # a repeated label keeps the last line
    return out


def text(path):
    return open(path, encoding='utf-8', errors='replace').read() if os.path.exists(path) else None


def main():
    cdir, mode = sys.argv[1], sys.argv[2]
    rows = ROWS[mode]
    trials = read_tsv(os.path.join(cdir, 'trials.tsv'))
    before = text(os.path.join(cdir, 'count-before.txt')) or ''
    res = {}

    def band(name, ok, note):
        res[name] = ok
        print(f"{'PASS' if ok else ('MISSING' if ok is None else 'FAIL')} {name}: {note}")

    valid = re.search(r'^%d row\(s\)' % rows, before, re.M) is not None
    band('validity: workload rows visible before the trials', valid, f'count-before has "{rows} row(s)": {valid}')
    roles = {}
    for label, L, role in PLAN[mode]:
        t = trials.get(label)
        roles.setdefault(role, []).append(label)
        if t is None:
            band(f'{label} present', None, 'no trials.tsv line')
            valid = False
            continue
        sft = text(os.path.join(cdir, 'trials', label, 'sft.txt')) or ''
        alive = t.get('alive') == '1'
        jok = t.get('jfr_ok') == '1'
        big = t.get('load_big_events', 'NA')
        sizes = [int(x) for x in t.get('load_big_sizes', '-').split(',') if x not in ('-', 'NA', '')]
        lines = [x for x in t.get('load_big_lines', '-').split(',') if x not in ('-', 'NA', '')]
        inval = int(t.get('invalid_lines', '0') or 0)
        oom = int(t.get('oom_lines', '0') or 0)
        cnt = t.get('count')
        note = (f"alive={t.get('alive')} jfr_ok={t.get('jfr_ok')} load_big_events={big} sizes={sizes} lines={lines} "
                f"invalid_lines={inval} oom_lines={oom} count={cnt} sft_exit={t.get('sft_exit')}")
        if role in ('below', 'pctl_open'):
            if not jok:
                valid = False
            band(f'{label} [{role}] JFR: >=1 load event >= 1 MiB, each exactly L+16 at line 117',
                 jok and len(sizes) >= 1 and all(s == L + 16 for s in sizes) and all(x == '117' for x in lines), note)
            band(f'{label} [{role}] no "Invalid file length {L}," log line; daemon alive; count = {rows}',
                 inval == 0 and alive and oom == 0 and cnt == str(rows), note)
            band(f'{label} [{role}] hbase sft: EOFException, no OOM',
                 'java.io.EOFException' in sft and 'OutOfMemoryError' not in sft, f'sft_exit={t.get("sft_exit")}')
        elif role == 'above':
            if not jok:
                valid = False
            band(f'{label} [above] JFR: no load event >= 1 MiB', jok and big == '0', note)
            band(f'{label} [above] >= 1 "Invalid file length {L}," log line; daemon alive; no OOM',
                 inval >= 1 and alive and oom == 0, note)
            band(f'{label} [above] hbase sft: "Invalid file length {L}," and no OOM',
                 f'Invalid file length {L},' in sft and 'OutOfMemoryError' not in sft, f'sft_exit={t.get("sft_exit")}')
        elif role == 'pctl_oom':
            band(f'{label} [pctl_oom] daemon killed by OOM (dead; oom_lines >= 1: java_pid<PID>.hprof or OutOfMemoryError in log/.out)',
                 (not alive) and oom >= 1, note)
            band(f'{label} [pctl_oom] hbase sft (patched jar, 256m): OOM',
                 'OutOfMemoryError' in sft or t.get('sft_exit') == '137', f'sft_exit={t.get("sft_exit")}')
    # verdict
    refuted = False
    for label, L, role in PLAN[mode]:
        t = trials.get(label)
        if role == 'above' and t:
            sizes = [int(x) for x in t.get('load_big_sizes', '-').split(',') if x not in ('-', 'NA', '')]
            if any(s >= L for s in sizes) or t.get('alive') != '1' or int(t.get('oom_lines', '0') or 0) >= 1:
                refuted = True

    def ok_role(role):
        names = [n for n in res if any(n.startswith(f'{lab} [{role}]') for lab in roles.get(role, []))]
        return bool(names) and all(res[n] is True for n in names)

    below_reached = all(
        (trials.get(lab) or {}).get('load_big_events') not in (None, 'NA', '0') for lab in roles.get('below', []))
    if not valid:
        verdict = 'Invalid — run not valid (see validity / JFR lines)'
    elif refuted:
        verdict = 'Refuted — does not cap'
    elif not below_reached:
        verdict = 'Not confirmed — trigger did not reach the reader (no below-cap allocation event)'
    elif not (ok_role('pctl_open') and ok_role('pctl_oom')):
        verdict = 'Not confirmed — positive control (C-patch) did not move'
    elif ok_role('above') and ok_role('below'):
        verdict = 'Confirmed — caps'
    elif ok_role('above'):
        verdict = 'Partial — cap side and controls hold, a below-cap band missed'
    else:
        verdict = 'Not confirmed — a cap-side band missed without refutation'
    print('VERDICT: ' + verdict)


if __name__ == '__main__':
    main()
