#!/usr/bin/env python3
"""A11 B27: per-run table for RESULTS.md from each run folder's class.json + run.json (reporting only; written after
the freeze, it computes no class, band or verdict: those come from the frozen b27class.py / verdict.py).
usage: tabulate.py <logs-dir> RUN-ID ..."""
import json, os, sys

logs = sys.argv[1]
print('| Run | Arm | N (connected) | Class | t endpoint (s) | max60 excl / all | longest pause ms | heap used max GB | '
      'QM max (hist) | ntr pending max | client ok / ovl_other / err | NIC rx GB | hprof byte[125000] share | invalid |')
print('|' + '---|' * 14)
for rid in sys.argv[2:]:
    d = os.path.join(logs, rid)
    try:
        c = json.load(open(d + '/class.json'))
    except Exception as e:
        print(f'| {rid} | ? | | class.json missing ({e}) |'); continue
    try:
        r = json.load(open(d + '/run.json'))
    except Exception:
        r = {}
    cl = r.get('client', {})
    hp = c.get('hprof') or {}
    rx = None
    try:
        rows = [l.strip().split(',') for l in open(d + '/cg-poll.csv')][1:]
        hdr = open(d + '/cg-poll.csv').readline().strip().split(',')
        i = hdr.index('nic_rx_bytes'); t0, end = r['t0'], r['end_ms']
        v = [int(x[i]) for x in rows if len(x) == len(hdr) and t0 <= int(x[0]) <= end + 2000 and x[i].isdigit()]
        rx = v[-1] - v[0] if len(v) > 1 else None
    except Exception:
        pass
    print(f"| {rid} | {r.get('arm', '?')} | {r.get('N', c.get('N'))} ({c.get('connected')}) | {c['outcome']} | "
          f"{c.get('t_endpoint_s')} | {c.get('max60_excl')} / {c.get('max60_all')} | {c.get('longest_pause_ms')} | "
          f"{(r.get('heap_used_max') or 0) / 1e9:.1f} | {r.get('qm_max')} | {r.get('ntr_pending_max')} | "
          f"{cl.get('ok')} / {cl.get('ovl_other')} / {cl.get('err')} | {rx if rx is None else round(rx / 1e9, 1)} | "
          f"{hp.get('value_share')} | {c.get('invalid')} |")
