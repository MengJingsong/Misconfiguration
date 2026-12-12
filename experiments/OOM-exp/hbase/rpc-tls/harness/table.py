#!/usr/bin/env python3
"""U12 RPC-TLS (added after the freeze; changes no reading): result rows from ../run/<RUN>/readings.json.
Usage: table.py <run dir> RUN...   -> Markdown rows."""
import json, os, sys


def ok(d, ops=None):
    if not d:
        return '—'
    keys = ops or sorted(d)
    n = sum(d[k]['n'] for k in keys if k in d)
    k_ = sum(d[k]['ok'] for k in keys if k in d)
    return f'{k_}/{n}'


def vm(run_dir):
    p = os.path.join(run_dir, 'rs-vm-hits.txt')
    if not os.path.exists(p):
        return ''
    for ln in open(p):
        if 'OutOfMemoryError' in ln:
            return ln.split(': ', 1)[1].strip().lstrip('# ').strip()
    return ''


base = sys.argv[1]
print('| Run | Outcome | Attempts / connection states | TLS | First error | Fill (s) | RS gone after last byte (s) | '
      'Victim ok: B / attack→end+60 s / after RS exit | Netty idle / peak in attack (MB) |')
print('|---|---|---|---|---|---|---|---|---|')
for r in sys.argv[2:]:
    d = json.load(open(os.path.join(base, r, 'readings.json')))
    tls = d['tls_ok'][0].split(' peer')[0].split(' ', 1)[1] if d['tls_ok'] else ('none (plaintext)' if d['arm'] == 'P-PT' else 'handshake refused')
    err = vm(os.path.join(base, r)) or (d['attacker_errors'][0] if d['attacker_errors'] else (d['replies'][0] if d['replies'] else '—'))
    st = ', '.join(f'{k} {v}' for k, v in d['conn_states'].items())
    print(f"| {r} | **{d['outcome']}** | {d['attempts']}: {st} | {tls} | `{err[:110]}` | {d['fill_s'] if d['fill_s'] is not None else '—'} | "
          f"{d['rs_exit_after_last_byte_s'] if d['rs_exit_after_last_byte_s'] is not None else '— (RS up)'} | "
          f"{ok(d['victim_B'])} / {ok(d['victim_attack'])} / {ok(d['victim_after_exit'])} | "
          f"{d['netty_BN'] / 1e6:.1f} / {(d['netty_peak_attack'] or 0) / 1e6:.1f} |")
