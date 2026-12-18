#!/usr/bin/env python3
"""C6 A11 verdict mapping (DESIGN.md §7), applied mechanically to analyze.py output.
usage: python3 -I verdict.py <analyze.jsonl> <D-T label> <D-T label> <D-T label> <D-C label>
Prints one JSON object: per-lifetime class and flags, and the category."""
import json, sys

HEAP, DIRECT = 31744, 15872


def classify(r, want_arm):
    why = []
    if 'error' in r:
        return 'INVALID', ['analyze error: ' + str(r['error'])[:120]], {}
    v = r.get('validity') or {}
    if r.get('FAIL'):
        why.append('FAIL: ' + str(r['FAIL'])[:120])
    if not r.get('DONE'):
        why.append('no DONE')
    if r.get('heap_MiB') != HEAP or r.get('direct_MiB') != DIRECT or v.get('vmflags_ok') is not True:
        why.append(f"budget {r.get('heap_MiB')}/{r.get('direct_MiB')} MiB")
    if v.get('flags_ok') is not True or v.get('scope_ok') is not True or v.get('budget_vars'):
        why.append('flags/scope/budget variables')
    if v.get('settings_ok') is not True:
        why.append('settings read-back')
    if r.get('arm') != want_arm:
        why.append(f"arm {r.get('arm')} != {want_arm}")
    if r.get('M') is None or v.get('tables') != r.get('M'):
        why.append(f"tables {v.get('tables')} != M {r.get('M')}")
    if (r.get('acked_first_10s') or 0) < 50:
        why.append(f"first-trigger check: {r.get('acked_first_10s')} acks in 10 s")
    if r.get('flush_lines_ks'):
        why.append(f"{r['flush_lines_ks']} ks. flush lines before the endpoint")
    if r.get('errors_before_ref') is None:
        why.append('system.log missing')
    elif r['errors_before_ref'] > 0:
        why.append(f"{r['errors_before_ref']} ERROR lines before the endpoint")
    flags = {'gc_loss': bool(r.get('gc_loss')), 'vm_limit_line': bool(r.get('stdout_vm_limit'))}
    if why:
        return 'INVALID', why, flags
    if (r.get('cg_oom_kill_max') or 0) > 0:
        return 'KERNEL_KILL', [], flags
    if r.get('oom') is not None or r.get('stdout_heap_oom') or r.get('stdout_vm_limit') or r.get('stdout_other_oom'):
        if r.get('stdout_heap_oom') and r.get('oom') is not None:
            return 'HEAP_OOM', [], flags
        if r.get('stdout_vm_limit') and not r.get('stdout_heap_oom'):
            return 'COMPETING', ['VM-limit error (not a heap OOM, owner 2026-12-10)'], flags
        if r.get('stdout_other_oom'):
            return 'COMPETING', ['other OOM: ' + r['stdout_other_oom'][0][:100]], flags
        return 'COMPETING', ['death without an OOM line'], flags
    c = r.get('client') or {}
    flags['all_written'] = c.get('stopped') == 'end' and not c.get('unacked_at_end')
    flags['stalled'] = bool(r.get('stall_wait'))
    return 'NONE', [], flags


def main(path, labels):
    rs = {}
    for l in open(path):
        l = l.strip()
        if l.startswith('{'):
            o = json.loads(l)
            rs[o.get('label')] = o
    out = {'runs': {}}
    dt = labels[:3]
    dc = labels[3]
    for lab, arm in [(x, 'T') for x in dt] + [(dc, 'C')]:
        r = rs.get(lab, {'error': 'no analyze line'})
        cls, why, flags = classify(r, arm)
        out['runs'][lab] = {'class': cls, 'why': why, 'flags': flags}
    T = [out['runs'][x] for x in dt]
    D = out['runs'][dc]
    valid_T = all(t['class'] != 'INVALID' for t in T)
    if valid_T and all(t['class'] == 'HEAP_OOM' for t in T) and D['class'] == 'NONE':
        cat = 'yes'
    elif valid_T and all(t['class'] == 'NONE' for t in T) and not any(t['flags'].get('gc_loss') for t in T):
        cat = 'no – survives'
    elif valid_T and all(t['class'] == 'NONE' for t in T) and any(t['flags'].get('gc_loss') for t in T):
        cat = 'no – service loss only'
    else:
        cat = 'mixed / conditional'
    out['dt_heap_oom'] = f"{sum(1 for t in T if t['class'] == 'HEAP_OOM')}/3"
    out['dc'] = D['class']
    out['category'] = cat
    print(json.dumps(out, ensure_ascii=False))


if __name__ == '__main__':
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
