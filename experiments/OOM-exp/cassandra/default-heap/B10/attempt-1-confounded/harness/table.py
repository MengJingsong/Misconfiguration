#!/usr/bin/env python3
"""Post-hoc reporting helper (not frozen, no verdict logic): per-run table rows for RESULTS.md from run/<id>/run.json,
run/<id>/verdict.txt, run/<id>/gcinspector-stw.txt and the 2-s sampler gaps in run/<id>/cg-poll.csv.gz."""
import json, gzip, sys, os
B = os.path.expanduser('~/a11-runs/B10/run')
def gaps(r, t0):
    prev = None; g = []
    for ln in gzip.open(f'{B}/{r}/cg-poll.csv.gz', 'rt'):
        p = ln.split(',')
        try: t = int(p[0])
        except ValueError: continue
        if prev and t - prev > 6000: g.append((t - prev) / 1000)
        prev = t
    return len(g), sum(g), max(g or [0])
print('| Run | Endpoint (frozen verdict) | QM peak (t) / *N*·*W* | U(D1)/*K_N* | K max (B) | NTR pending max | heap used max / post-Full-GC max | Full GCs (log from t) | STW max60 frozen excl / all | STW max60 GCInspector (t), longest GC | sampler stalls > 6 s (n, total, max) | client RSS sum max | ok, ok/s, warned, ovl_other, err | scope max / events |')
print('|' + '---|' * 14)
for r in sys.argv[1:]:
    d = json.load(open(f'{B}/{r}/run.json')); v = open(f'{B}/{r}/verdict.txt').read().split()
    gi = dict(kv.split('=') for kv in open(f'{B}/{r}/gcinspector-stw.txt').read().split())
    t0 = json.load(open(f'{B}/{r}/meta.json'))['t0']
    qmh = max(d['histos'], key=lambda h: h['qm'])
    n, tot, mx = gaps(r, t0); c = d['client']; se = d['scope_events']
    print(f"| {r} | `{v[2]}` | {d['qm_max']:,} ({qmh['t']:.0f} s) / {d['qm_over_NW']:.2f} | {d['U_over_KN']:.1f} | {int(d['global_in_use_max']):,} | "
          f"{int(d['ntr_pending_max']):,} | {d['heap_used_max']/1e9:.2f} GB / {d['full_gc_after_MB_max']:,} MB | {d['gc_full_n']} ({d['gc_log_first_t_s']:.0f} s) | "
          f"{d['stw_max60_excl']:.2f} / {d['stw_max60_all']:.2f} | {float(gi['max60_share']):.2f} ({float(gi['at_t']):.0f} s), {float(gi['longest_s']):.1f} s | "
          f"{n}, {tot:.0f} s, {mx:.0f} s | {d['client_rss_sum_max_GiB']:.1f} GiB ({d['client_rss_per_jvm_max_GiB']:.2f}/JVM) | "
          f"{c['ok']:,}, {d['ok_per_s']:.1f}, {c['warned']}, {c['ovl_other']:,}, {c['err']:,} | {d['scope_mem_max']/1e9:.1f} GB / max {se['max']}, oom_kill {se['oom_kill']} |")
