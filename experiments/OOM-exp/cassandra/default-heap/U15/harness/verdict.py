#!/usr/bin/env python3
"""A17 U15 verdict (DESIGN.md §7), applied mechanically to the analysis.json of each run.
usage: python3 -I verdict.py <runs dir> [DT-1 DT-2 DT-3 DC-1]   -> JSON on stdout (per run + category)

Per run:
  INVALID(<why>)  budget flags not heap 33,285,996,544 B / direct 16,642,998,272 B / G1; a frozen setting read back differently;
                  no W window; no data load issued; a D-T run without the stall at its check and without an OOM ('invalid-T (no stall)')
  HEAP_OOM        stdout has 'java.lang.OutOfMemoryError: Java heap space' and the window ended by node death   (claimed endpoint)
  COMPETING:<x>   another OOM line first / node killed by the kernel / hung (silent 180 s)
  NONE            no endpoint in the window; flags: write_loss (stall check stalled=yes, i.e. 0 applied writes while load
                  issued), gc_loss (>= 90 % STW over some 60 s)
Category: yes = 3 valid D-T, 3/3 HEAP_OOM, D-C valid NONE without service loss; no - survives = 3 valid D-T, 0/3 OOM, no
competing, no service loss; no - service loss only = 3 valid D-T, 0/3 OOM, >= 1 with service loss, no competing;
mixed / conditional = anything else."""
import json, os, sys

HEAP_B = 33285996544      # 31,744 MiB
DIRECT_B = 16642998272    # 15,872 MiB
SETTINGS = {'memtable_heap_space': '7936MiB', 'memtable_allocation_type': 'heap_buffers', 'memtable_cleanup_threshold': '0.33333334',
            'memtable_flush_writers': '2', 'concurrent_writes': '32', 'write_request_timeout': '2000ms',
            'native_transport_max_threads': '128', 'commitlog_total_space': '8192MiB', 'commitlog_segment_size': '32MiB',
            'max_mutation_size': '16384KiB', 'native_transport_max_frame_size': '16MiB',
            'native_transport_rate_limiting_enabled': 'false', 'storage_compatibility_mode': 'CASSANDRA_4'}


def run_verdict(a, arm):
    v = {'run': a.get('run'), 'arm': arm}
    if not isinstance(a, dict) or a.get('error'):
        v['verdict'] = 'INVALID(no W: %s)' % (a.get('error') if isinstance(a, dict) else 'no analysis')
        return v
    if a.get('vmflag_MaxHeapSize') != HEAP_B or a.get('vmflag_MaxDirectMemorySize') != DIRECT_B or not a.get('vmflag_G1'):
        v['verdict'] = 'INVALID(budget %s/%s G1=%s)' % (a.get('vmflag_MaxHeapSize'), a.get('vmflag_MaxDirectMemorySize'), a.get('vmflag_G1'))
        return v
    st = a.get('settings') or {}
    bad = {k: st.get(k) for k, want in SETTINGS.items() if str(st.get(k)) != want}
    if bad:
        v['verdict'] = 'INVALID(settings %s)' % json.dumps(bad, sort_keys=True)
        return v
    issued = (a.get('data_totals') or {}).get('issued') or 0
    if issued <= 0:
        v['verdict'] = 'INVALID(no load)'
        return v
    stop = a.get('W_stop')
    heap_oom = bool(a.get('hotspot_oom_stdout')) and stop == 'node death'
    if heap_oom:
        v['verdict'] = 'HEAP_OOM'
        v['at_W_s'] = a.get('death_W_rel_s')
    elif a.get('oom'):
        v['verdict'] = 'COMPETING:other-OOM'
    elif stop == 'hung':
        v['verdict'] = 'COMPETING:hung'
    elif stop == 'node death':
        v['verdict'] = 'COMPETING:death-without-OOM-line'
    else:
        v['verdict'] = 'NONE'
    v['write_loss'] = a.get('stalled') == 'yes'
    v['gc_loss'] = (a.get('stw_max_share_60s') or 0) >= 0.90
    v['failed_flushes'] = a.get('assert_65535_n')
    if arm == 'T' and not heap_oom and a.get('stalled') != 'yes':
        v['verdict'] = 'INVALID(invalid-T: no stall)'
    return v


def category(dts, dc):
    valid = [d for d in dts if not d['verdict'].startswith('INVALID')]
    n_oom = sum(d['verdict'] == 'HEAP_OOM' for d in valid)
    comp = any(d['verdict'].startswith('COMPETING') for d in valid)
    dc_ok = dc is not None and dc['verdict'] == 'NONE' and not dc.get('write_loss') and not dc.get('gc_loss')
    if len(dts) == 3 and len(valid) == 3 and n_oom == 3 and dc_ok:
        return 'yes'
    if len(dts) == 3 and len(valid) == 3 and n_oom == 0 and not comp:
        if any(d.get('write_loss') or d.get('gc_loss') for d in valid):
            return 'no – service loss only'
        return 'no – survives'
    return 'mixed / conditional'


def main():
    base = sys.argv[1]
    names = sys.argv[2:] or ['DT-1', 'DT-2', 'DT-3', 'DC-1']
    out = {'runs': []}
    for n in names:
        arm = 'C' if n.startswith('DC') else 'T'
        try:
            a = json.load(open(os.path.join(base, n, 'analysis.json')))
        except Exception as e:
            a = {'run': n, 'error': 'unreadable analysis.json: %s' % type(e).__name__}
        out['runs'].append(run_verdict(a, arm))
    dts = [r for r in out['runs'] if r['arm'] == 'T']
    dcs = [r for r in out['runs'] if r['arm'] == 'C']
    out['dt_n_oom'] = '%d/%d' % (sum(r['verdict'] == 'HEAP_OOM' for r in dts), len(dts))
    out['category'] = category(dts, dcs[0] if dcs else None)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
