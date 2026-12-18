#!/usr/bin/env python3
"""A11 B27 at the shipped default (2026-12-17): category from the four class.json files (DESIGN.md §7), applied mechanically.
usage: verdict.py DT-1=<class.json> DT-2=<class.json> DT-3=<class.json> DC-1=<class.json>   (prints JSON)
Per run: INVALID (class.json 'invalid' non-empty or unreadable), else HEAP-OOM (counted) / VMLIMIT / DIRECT-OOM / OTHER-OOM /
KILL / DIED (competing, not counted) / NONE (+ service_loss).
Category: yes = 3 valid D-T HEAP-OOM and a valid D-C NONE without service loss;
no - survives = 3 valid D-T NONE, none with service loss, D-C valid NONE;
no - service loss only = 3 valid D-T NONE, >= 1 with service loss, D-C valid NONE without service loss;
mixed / conditional = anything else.
"""
import json, sys


def load(p):
    try:
        c = json.load(open(p))
    except (OSError, ValueError):
        return dict(outcome='INVALID', cls='INVALID', sl=False, why=['unreadable'])
    if c.get('invalid'):
        return dict(outcome='INVALID', cls='INVALID', sl=False, why=c['invalid'])
    return dict(outcome=c.get('outcome'), cls=c.get('class'), sl=bool(c.get('service_loss')), why=[],
                t=c.get('t_endpoint_s'))


def main(args):
    runs = {}
    for a in args:
        k, v = a.split('=', 1)
        runs[k] = load(v)
    dt = [runs.get(f'DT-{i}', dict(cls='INVALID', sl=False, outcome='INVALID', why=['missing'])) for i in (1, 2, 3)]
    dc = runs.get('DC-1', dict(cls='INVALID', sl=False, outcome='INVALID', why=['missing']))
    n_oom = sum(1 for r in dt if r['cls'] == 'HEAP-OOM')
    dc_ok = dc['cls'] == 'NONE' and not dc['sl']
    if n_oom == 3 and dc_ok:
        cat = 'yes'
    elif all(r['cls'] == 'NONE' for r in dt) and dc_ok:
        cat = 'no – service loss only' if any(r['sl'] for r in dt) else 'no – survives'
    else:
        cat = 'mixed / conditional'
    return dict(runs=runs, dt_heap_oom=f'{n_oom}/3', dt_service_loss=sum(1 for r in dt if r['sl']), category=cat)


if __name__ == '__main__':
    print(json.dumps(main(sys.argv[1:]), indent=1, ensure_ascii=False))
