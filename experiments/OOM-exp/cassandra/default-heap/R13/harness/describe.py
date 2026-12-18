#!/usr/bin/env python3
"""R13 A11 describe.py (added AFTER the readings, descriptive only; changes no label, band or mapping):
describe.py <run dir>... -> per run: first Full GC leaving >= 90 % of the heap, first 60 s window with STW >= 90 %, number
of Full GCs after that, mean Full GC length, heap after the last Full GC, U/K at the end (heap after Full GC minus the
baseline live heap, over K = 225 x 14,736,433 B)."""
import importlib.util, json, os, sys
spec = importlib.util.spec_from_file_location('verdict', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'verdict.py'))
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
for R in sys.argv[1:]:
    o = json.load(open(os.path.join(R, 'verdict.json'))); t0 = o['t0']
    ev, last, hd = v.gc_events(R)
    cap = max(e[4] for e in ev)
    full = [e for e in ev if 'Full' in e[1] and e[0] >= t0]
    f90 = next((e for e in full if e[3] >= 0.9 * cap), None)
    end = t0 + (o.get('t_oom_rel') or o['t_end_rel'])
    first = None; s = t0
    while s + 60 <= end + 1e-9:
        if sum(max(0.0, min(t, s + 60) - max(t - d, s)) for t, _k, _a, _b, _c, d in ev) / 60 >= 0.9:
            first = s; break
        s += 1.0
    base = json.load(open(os.path.join(R, 'snapshot-base.json')))['heap']['live_bytes']
    after = full[-1][3] if full else None
    gc_after = [e for e in full if first is not None and e[0] >= first]
    print(json.dumps({'run': o['run'], 'label': o['label'], 't_oom_rel': o.get('t_oom_rel'), 'first_full_ge90_rel': round(f90[0] - t0, 1) if f90 else None,
                      'first_full_ge90_after_MiB': f90[3] if f90 else None, 'first_stw90_window_start_rel': round(first - t0, 1) if first is not None else None,
                      'full_gcs_in_load': len(full), 'full_gcs_from_stw90': len(gc_after),
                      'full_gc_mean_s': round(sum(e[5] for e in full) / len(full), 2) if full else None,
                      'last_full_after_MiB': after, 'baseline_live_B': base,
                      'U_over_K_end': round((after * 1048576 - base) / (225 * 14736433), 2) if after else None}))
