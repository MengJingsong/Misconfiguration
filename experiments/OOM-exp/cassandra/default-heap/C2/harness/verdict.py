#!/usr/bin/env python3
"""A11 C2 verdict (frozen with DESIGN.md).  verdict.py <runs-root> [DT-1 DT-2 DT-3 DC-1]  -> prints JSON, writes verdict.json
Reads <runs-root>/<run>/readings.json (from c2peaks.py). Per run:
  INVALID  budget flags not 31,744 / 15,872 MiB, no load sent, or no valid JMX samples (missing readings.json too)
  OOM      class NETTY-ENC or NETTY-OTHER
  COMPETING:<x>  class COMPETING:* (NIO, HEAP, VMLIMIT, OTHER-OOM, KILL)
  NONE     no OOM line; service_loss = gcwin.py 'service_loss(all STW)=MET' (>= 90 % STW over >= 60 s)
Category: yes = 3 valid D-T all OOM and D-C valid NONE without service loss;
  no – survives = 3 valid D-T all NONE without service loss (D-C valid NONE);
  no – service loss only = 3 valid D-T all NONE, >= 1 with service loss (D-C valid NONE);
  mixed / conditional = anything else."""
import json, os, sys

root = sys.argv[1]; names = sys.argv[2:] or ['DT-1', 'DT-2', 'DT-3', 'DC-1']
res = {}
for n in names:
    try: r = json.load(open(os.path.join(root, n, 'readings.json')))
    except (OSError, ValueError): res[n] = {'verdict': 'INVALID', 'why': 'no readings.json'}; continue
    why = [w for w, bad in (('budget', not r.get('budget_ok')), ('no load sent', not r.get('load_sent')),
                            ('no samples', not r.get('samples_valid'))) if bad]
    if why: v = 'INVALID'
    elif r.get('class') in ('NETTY-ENC', 'NETTY-OTHER'): v = 'OOM'
    elif str(r.get('class', '')).startswith('COMPETING'): v = r['class']
    else: v = 'NONE'
    res[n] = {'verdict': v, 'class': r.get('class'), 'oom_at_s': r.get('oom_at_s'),
              'service_loss': bool(r.get('service_loss')) if v == 'NONE' else None, 'why': ', '.join(why) or None}
dt = [res.get(n, {'verdict': 'INVALID'}) for n in names if n.startswith('DT')]
dc = [res.get(n, {'verdict': 'INVALID'}) for n in names if n.startswith('DC')]
dc_ok = len(dc) == 1 and dc[0]['verdict'] == 'NONE' and not dc[0]['service_loss']
dc_none = len(dc) == 1 and dc[0]['verdict'] == 'NONE'
n_oom = sum(1 for r in dt if r['verdict'] == 'OOM')
valid3 = len(dt) == 3 and all(r['verdict'] != 'INVALID' for r in dt)
if valid3 and n_oom == 3 and dc_ok: cat = 'yes'
elif valid3 and all(r['verdict'] == 'NONE' for r in dt) and dc_none:
    cat = 'no – service loss only' if any(r['service_loss'] for r in dt) else 'no – survives'
else: cat = 'mixed / conditional'
out = {'runs': res, 'dt_oom': f'{n_oom}/{len(dt)}', 'dc': dc[0]['verdict'] if dc else None, 'category': cat}
try: json.dump(out, open(os.path.join(root, 'verdict.json'), 'w'), indent=1, ensure_ascii=False)
except OSError: pass
print(json.dumps(out, indent=1, ensure_ascii=False))
