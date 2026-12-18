#!/usr/bin/env python3
"""A11 B10-r2 default heap (2026-12-17 rerun): frozen endpoint and category mapping (DESIGN.md §6).
  verdict.py run <run.json>                      -> one line: <run_id> <arm> <ENDPOINT> <detail>
  verdict.py category <dt1.json> <dt2.json> <dt3.json> <dc.json>   -> category line
Endpoints (first rule that applies):
  INVALID       DONE missing or not OK; budget readback not 31,744 / 15,872 MiB G1; yaml check not ok; no t0/clients;
                scope oom_kill > 0 or memory.events max > 0; client JVMs died before t = 60 s with the node alive
  heap_OOM      first OutOfMemoryError banner 'Java heap space' (stdout.txt) and the node gone
  OOM_vm_limit  'Requested array size exceeds VM limit' first and node gone (recorded, NOT counted: owner 2026-12-10)
  OOM_direct    'Direct buffer memory' / OutOfDirectMemoryError first and node gone (not the claimed endpoint)
  OOM_other     any other OutOfMemoryError banner and node gone
  dead_other    node gone without an OOM banner
  service_loss  node alive at the cap, STW >= 90 % over some 60 s window of the load phase. Source (B10-r2): the
                archived GC log when it covers the load phase (gc_cover_ok), pauses with cause 'Heap Inspection
                Initiated GC' (the jcmd histograms) excluded; otherwise Cassandra's GCInspector lines (merged)
Flags printed after the detail (not endpoints, they do not change the mapping): host_stall, link_saturated,
client_host_low_mem, gc_log_not_covering (analyze.py).
  none          node alive at the cap otherwise
"""
import json, sys

HEAP, DIRECT = 33285996544, 16642998272


def endpoint(r):
    if not r or r.get('done') != 'OK':
        return 'INVALID', 'DONE missing / %s' % (r or {}).get('done')
    b = r.get('budget') or {}
    if b.get('MaxHeapSize') != HEAP or b.get('MaxDirectMemorySize') != DIRECT or not b.get('UseG1GC'):
        return 'INVALID', 'budget %s / %s / G1 %s' % (b.get('MaxHeapSize'), b.get('MaxDirectMemorySize'), b.get('UseG1GC'))
    if not str(r.get('yaml_check') or '').startswith('yaml ok'):
        return 'INVALID', 'yaml check'
    if not r.get('client_jvms'):
        return 'INVALID', 'no client output'
    ev = r.get('scope_events') or {}
    try:
        if int(ev.get('oom_kill', 0)) > 0 or int(ev.get('max', 0)) > 0:
            return 'INVALID', 'scope events %s' % ev
    except ValueError:
        return 'INVALID', 'scope events unreadable %s' % ev
    gone = r.get('node_gone_t_s') is not None
    if r.get('client_died_before_60s'):
        return 'INVALID', 'client died before t = 60 s with the node alive'
    k = r.get('first_oom_kind')
    if gone and k:
        name = {'heap': 'heap_OOM', 'vm_limit': 'OOM_vm_limit', 'direct': 'OOM_direct'}.get(k, 'OOM_other')
        return name, 'first OOM %r at t=%s s (node gone t=%s s)' % (r.get('first_oom'), r.get('oom_t_s'),
                                                                   r.get('node_gone_t_s'))
    if gone:
        return 'dead_other', 'node gone at t=%s s without an OOM banner' % r.get('node_gone_t_s')
    src = r.get('stw_source', 'gc_log')
    f = r.get('stw_max60_verdict', r.get('stw_max60_excl'))
    if f is not None and f >= 0.9:
        return 'service_loss', 'STW %.3f over 60 s from t=%s s [%s] (GC log all pauses %s, GCInspector %s)' % (
            f, r.get('stw_max60_verdict_start_t_s'), src, r.get('stw_max60_all'), r.get('gci_max60'))
    return 'none', 'alive at the cap; STW max60 [%s] %s (GC log excl %s, all %s; GCInspector %s)' % (
        src, f, r.get('stw_max60_excl'), r.get('stw_max60_all'), r.get('gci_max60'))


def category(dts, dc):
    e = [endpoint(r)[0] for r in dts]
    c = endpoint(dc)[0] if dc else 'INVALID'
    if len(e) < 3 or 'INVALID' in e or c == 'INVALID':
        return 'incomplete', e, c
    if e.count('heap_OOM') == 3 and c != 'heap_OOM':
        return 'yes', e, c
    if c == 'heap_OOM':
        return 'mixed / conditional', e, c
    if all(x == 'none' for x in e):
        return 'no – survives', e, c
    if e.count('heap_OOM') == 0 and 'service_loss' in e and all(x in ('none', 'service_loss') for x in e):
        return 'no – service loss only', e, c
    return 'mixed / conditional', e, c


def load(p):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return None


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'run':
        r = load(a[1])
        ep, det = endpoint(r)
        print((r or {}).get('run_id'), (r or {}).get('arm'), ep, det, '| flags', ','.join((r or {}).get('flags') or []) or '-')
    elif a[0] == 'category':
        cat, e, c = category([load(p) for p in a[1:4]], load(a[4]) if len(a) > 4 else None)
        print('CATEGORY', cat, 'D-T', e, 'D-C', c)
