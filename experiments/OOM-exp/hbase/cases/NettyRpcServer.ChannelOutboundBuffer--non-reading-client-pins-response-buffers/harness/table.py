#!/usr/bin/env python3
"""One line per run from runs/*/summary.txt (+ dump-analysis.txt): the §3.1 readings. Usage: table.py <runs dir>"""
import glob, json, os, re, sys
for R in sorted(glob.glob(sys.argv[1] + '/*/')):
    try: d = json.loads(open(R + 'summary.txt').read().strip().splitlines()[-1])
    except Exception: continue
    n = os.path.basename(R.rstrip('/')); c = d['client'].get('m') or d['client'].get('b') or {}
    da = open(R + 'dump-analysis.txt').read() if os.path.exists(R + 'dump-analysis.txt') else ''
    calls = re.search(r'NettyServerCall +(\d+) +\d+$', da, re.M); b66 = re.search(r'byte\[66560\]: (\d+) arrays, (\d+) bytes \(([\d.]+)%', da)
    oomt = re.search(r'\[ALLOC\] "([^"]+)" frames=\d+\n\s+at java/lang/OutOfMemoryError', da)
    oomt = oomt or re.search(r'\[ALLOC\] "([^"]+)"', da)
    h = d.get('histo_last') or {}
    out = [n, d.get('arm'), d.get('heap'), 'sent=%s' % c.get('sent'), 'read=%s' % c.get('read'),
           'ep=%s@%s' % (d.get('endpoint_m') or d.get('endpoint_b'), d.get('endpoint_s_after_first_frame')),
           'exit@%s' % d.get('exit_s_after_first_frame'), 'oom=%s' % d.get('oom_out'),
           'dump_calls=%s' % (calls.group(1) if calls else '-'), 'b66=%s' % ('%s(%s%%)' % (b66.group(1), b66.group(3)) if b66 else '-'),
           'oomthread=%s' % (oomt.group(1) if oomt else '-'),
           'pend_max=%s' % d.get('max_nettyMaxPendingOutboundBytes'), 'pend_last=%s' % d.get('pending_last'),
           'histo_last_calls=%s entries=%s' % (h.get('calls'), h.get('entries')), 'cqtb=%s' % d.get('callQueueTooBig_delta'),
           'recv=%s' % d.get('receivedBytes_delta'), 'sendq=%s' % d.get('max_server_sendq'),
           'nettyDM %s->%s max %s' % (d.get('nettyDM_base'), d.get('nettyDM_last'), d.get('max_nettyDirectMemoryUsage')),
           'jdkdirect_max=%s' % d.get('max_MemoryUsed'),
           'B=%s' % (d.get('baseline') or {}).get('total'), 'after_close=%s' % (d.get('after-close-30') or {}).get('total'),
           'stw60=%s' % d.get('worst60_stw_s'), 'cmf=%s' % d.get('cms_cmf'), 'swap=%s' % d.get('max_swap_kB'),
           'probe=%s' % d.get('probe'), 'first_fail=%s' % d.get('probe_first_fail'), 'fails=%s' % d.get('probe_fail_classes'),
           'direct_oom_lines=%s' % d.get('direct_oom_lines')]
    print(' | '.join(str(x) for x in out))
