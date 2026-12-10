#!/usr/bin/env python3
"""Markdown result rows from run/<RUN>/readings.json (+ hprof.txt, first-oom.txt).  table.py <run-dir-parent> RUN..."""
import json, os, sys

base = sys.argv[1]
f = lambda x, d=1: '—' if x is None else (('%.' + str(d) + 'f') % x if isinstance(x, float) else str(x))
for r in sys.argv[2:]:
    d = json.load(open(os.path.join(base, r, 'readings.json')))
    p = d['probe']
    pw = lambda w: '—' if not w else '%d/%d' % (w['ok'], w['n'])
    cl = d['client']
    if d['case'] == 'u2':
        cli = ('%s ok of %s; ok before first OOM %s' % (cl.get('ok'), cl.get('attempted'), cl.get('ok_before_first_oom', '—'))
               if d['arm'] == 'cn' else '0 of %s completed; max %s B written before the refusal; %s' % (
                   cl.get('attempted'), cl.get('max_bytes_sent_on_failed_conn'), '; '.join('%s ×%d' % (k, v) for k, v in cl['err_kinds'].items())))
    else:
        cli = ('%s refused requests sent by the first OOM' % format(cl.get('sent_by_first_oom', 0), ',') if d['arm'] == 'cn'
               else '%s attempts, %s with any reply byte; %s' % (cl.get('attempts'), cl.get('attempts_with_reply_bytes'),
                                                               '; '.join('%s ×%d' % (k, v) for k, v in cl['outcome_kinds'].items())))
    line = (d['first_oom_line'] or '').split('|| ')[-1]
    thread = ''
    if d['first_oom_line']:
        import re
        m = re.search(r'\[([^\]]+)\]', d['first_oom_line']); thread = m.group(1) if m else ''
    hp = ', '.join('%.1f GB' % (b / 1e9) for b in d['hprof_bytes']) or 'none'
    print('| %s | **%s** | %s | %s | %s | %s / %s / %s | %s / %s | %s | %s | %s | %s | %s |' % (
        r, d['outcome'], f(d['t_first_error_s']), (d['first_oom_class'] + (' — `' + line[:150] + '` (' + thread + ')' if line else '')),
        f(d['t_process_gone_s']), pw(p['before']), pw(p['attack_to_first_oom']), pw(p['first_oom_to_end']),
        f(d['jmx']['direct_idle_mib']), f(d['jmx']['direct_peak_before_oom_mib']), f(d['jmx']['net_overflow_peak_mib']),
        f(d['jmx']['heap_used_peak_before_oom_mib']), f(d['rss']['rss_anon_growth_mib']), hp, cli))
