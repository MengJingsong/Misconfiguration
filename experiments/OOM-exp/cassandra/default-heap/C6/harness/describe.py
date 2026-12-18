#!/usr/bin/env python3
"""C6 A11: descriptive timeline of one lifetime (written after DT-1's reading; NOT a verdict input, see RESULTS.md §4).
From acks.csv, gcpause.log, sampler.csv, summary.json and hist-s0-2 / hist-stall: first ack, the first Full GC caused by an
evacuation failure (the heap is full), rows acknowledged by then and in total, the last ack, the stall wait, STW share over
consecutive 60 s windows during the wait (min / median / max), the heap after Full GC at the start and end of the wait, and the
growth of byte[] between s0 and the stall histogram. usage: python3 -I describe.py <logs dir> <label>   (one JSON object)"""
import json, os, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402

MIB = 1 << 20


def hist_bb(path):
    try:
        for l in open(path):
            m = re.match(r'\s*\d+:\s+(\d+)\s+(\d+)\s+\[B\b', l)
            if m:
                return int(m.group(1)), int(m.group(2))
    except OSError:
        pass
    return None, None


def main(d, lab):
    L = os.path.join(d, lab)
    s = json.load(open(os.path.join(L, 'summary.json')))
    acks = analyze.rows(os.path.join(L, 'acks.csv'))
    ok = sorted(int(a['ms']) for a in acks if a.get('status') == 'ok')
    gp = analyze.gc_pauses(L)
    # first Full GC whose line names an evacuation pause (heap full), from the log text
    first_ev = None
    for l in open(os.path.join(L, 'gcpause.log'), errors='replace'):
        if 'Pause Full (G1 Evacuation Pause)' in l:
            m = analyze.PAUSE.search(l.rstrip('\n'))
            if m:
                first_ev = {'end_ms': analyze.iso_ms(m.group(1)), 'line': l.strip()[:200]}
                break
    r = {'label': lab, 'first_ack_ms': ok[0] if ok else None, 'last_ack_ms': ok[-1] if ok else None, 'acked_total': len(ok)}
    if first_ev and ok:
        r['first_evac_full'] = first_ev
        r['acked_at_first_evac_full'] = sum(1 for m in ok if m <= first_ev['end_ms'])
        r['s_first_ack_to_first_evac_full'] = round((first_ev['end_ms'] - ok[0]) / 1000, 1)
        r['acked_after_first_evac_full'] = sum(1 for m in ok if m > first_ev['end_ms'])
    sw, swe = s.get('stall_wait') or {}, s.get('stall_wait_end') or {}
    if sw.get('start_ms') and swe.get('end_ms'):
        a, b = sw['start_ms'], swe['end_ms']
        r['stall_wait_s'] = round((b - a) / 1000)
        shares = []
        t = a
        while t + 60000 <= b:
            shares.append(sum(max(0.0, min(p['end_ms'], t + 60000) - max(p['end_ms'] - p['ms'], t)) for p in gp) / 60000)
            t += 60000
        if shares:
            r['stw_share_60s_windows_in_wait'] = {'n': len(shares), 'min': round(min(shares), 3), 'median': round(statistics.median(shares), 3),
                                                  'max': round(max(shares), 3)}
        fw = [p for p in gp if p['kind'] == 'Full' and a <= p['end_ms'] <= b]
        if fw:
            r['full_gcs_in_wait'] = len(fw)
            r['heap_after_full_wait_first_last_MiB'] = [fw[0]['after_M'], fw[-1]['after_M']]
            r['full_gc_ms_median_in_wait'] = round(statistics.median(p['ms'] for p in fw), 1)
    n0, b0 = hist_bb(os.path.join(L, 'hist-s0-2.txt'))
    n1, b1 = hist_bb(os.path.join(L, 'hist-stall.txt'))
    if b0 and b1:
        r['byte_arrays_s0_to_stall'] = {'s0_MiB': round(b0 / MIB, 1), 'stall_MiB': round(b1 / MIB, 1), 'delta_MiB': round((b1 - b0) / MIB, 1),
                                        'delta_per_acked_table_MiB': round((b1 - b0) / MIB / max(1, len(ok)), 3)}
    sh = s.get('stall_hist') or {}
    if sh.get('total'):
        r['stall_hist_total_MiB'] = round(sh['total'] / MIB, 1)
    print(json.dumps(r))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
