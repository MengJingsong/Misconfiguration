#!/usr/bin/env python3
"""B10-r2 reporting helper (not a verdict input): per-run table from run/<id>/run.json + verdict.txt (frozen outputs).
usage: table.py <run dir> <id>...   -> markdown rows on stdout"""
import json, sys

M, W = 125074, 1024
d = sys.argv[1]
print('| Run | Endpoint (frozen verdict) | flags | QM peak (t) / N·W | U/K_N | K max (B) | NTR pending max | heap used max / post-Full-GC max (MB) | Full GCs in load | STW max60: verdict source, GC log excl / all, GCInspector | client tx mean / max (GB/s) | sent/s, ok/s | ok, ovl_other, err | client RSS sum max (GiB) | pc89 MemAvailable min (GiB), sampler stalls > 6 s | pc85 MemAvailable min (GiB) | scope max (GB) / events |')
print('|' + '---|' * 17)
for rid in sys.argv[2:]:
    r = json.load(open(f'{d}/{rid}/run.json'))
    v = open(f'{d}/{rid}/verdict.txt').read().split()
    ep = v[2] if len(v) > 2 else '?'
    hs = r.get('histos') or []
    pk = max(hs, key=lambda h: h['qm']) if hs else {'qm': 0, 't': None}
    hv, hc = r.get('host_victim') or {}, r.get('host_client') or {}
    c = r.get('client') or {}
    end = r.get('load_end_t_s') or 1
    ev = r.get('scope_events') or {}
    f = lambda x, n=3: ('%.*f' % (n, x)) if isinstance(x, (int, float)) else str(x)
    print(f"| {rid} | `{ep}` | {','.join(r.get('flags') or []) or '–'} | {pk['qm']:,} ({pk['t']} s) / {r['qm_over_NW']:.2f} | "
          f"{f(r.get('U_over_KN'), 1)} | {int(r.get('global_in_use_max') or 0):,} | {int(r.get('ntr_pending_max') or 0):,} | "
          f"{(r.get('heap_used_max') or 0) / 1e6:,.0f} / {r.get('full_gc_after_MB_max')} | {r.get('full_gc_n_in_load')} | "
          f"{r.get('stw_source')}: {f(r.get('stw_max60_excl'))} / {f(r.get('stw_max60_all'))}, {f(r.get('gci_max60'))} | "
          f"{hc.get('tx_mean_GBps')} / {hc.get('tx_max_GBps')} | {c.get('sent', 0) / end:,.0f}, {c.get('ok', 0) / end:.1f} | "
          f"{c.get('ok', 0):,}, {c.get('ovl_other', 0):,}, {c.get('err', 0):,} | {r.get('client_rss_sum_max_GiB')} | "
          f"{hv.get('memavail_min_GiB')}, {hv.get('stalls_gt6s')} ({hv.get('stall_total_s')} s) | {hc.get('memavail_min_GiB')} | "
          f"{(r.get('scope_mem_max') or 0) / 1e9:.1f} / max {ev.get('max')}, oom_kill {ev.get('oom_kill')} |")
