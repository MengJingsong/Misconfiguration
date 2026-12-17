#!/usr/bin/env python3
"""C9 A11 verdict mapping (DESIGN.md §7), applied mechanically. usage: verdict.py <runs-dir>
Uses the run folders DT-1, DT-2, DT-3 and DC-1 (analysed with c9a.py; c9a.json is recomputed). Prints a table and the
category; exit 0."""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c9a


def load(d):
    if not os.path.isdir(d):
        return {'run': os.path.basename(d), 'outcome': 'INVALID', 'problems': ['missing run folder'], 'service_loss': False}
    return c9a.analyse(d)


def category(dt, dc):
    valid = [r for r in dt if r['outcome'] != 'INVALID']
    n_oom = sum(1 for r in dt if r['outcome'] == 'OOM')
    comp = [r for r in dt if r['outcome'].startswith('COMPETING')]
    sl = [r for r in dt if r['outcome'] == 'NONE' and r.get('service_loss')]
    dc_ok = dc['outcome'] == 'NONE'
    if len(valid) == 3 and n_oom == 3 and dc_ok:
        return 'yes'
    if len(valid) == 3 and n_oom == 0 and not comp and dc['outcome'] != 'INVALID':
        return 'no – service loss only' if sl else 'no – survives'
    return 'mixed / conditional'


def main(runs):
    dt = [load(os.path.join(runs, f'DT-{i}')) for i in (1, 2, 3)]
    dc = load(os.path.join(runs, 'DC-1'))
    for r in dt + [dc]:
        print(f"{r['run']}: outcome={r['outcome']} class={r.get('endpoint_class')} oom_s={r.get('first_oom_s')} "
              f"gone_s={r.get('node_gone_s')} peak={r.get('peak_direct_mib')} MiB ({r.get('peak_frac_of_D')}) A_max={r.get('A_max')} "
              f"stw60={r.get('stw_max_frac_60s')} service_loss={r.get('service_loss')} problems={r.get('problems')}")
    n_oom = sum(1 for r in dt if r['outcome'] == 'OOM')
    cat = category(dt, dc)
    print(f'D-T OOM {n_oom}/3; D-C {dc["outcome"]}; category: {cat}')
    return cat


if __name__ == '__main__':
    main(sys.argv[1])
