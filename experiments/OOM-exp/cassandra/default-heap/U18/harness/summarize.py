#!/usr/bin/env python3
"""U18 (2026-12-08): one line per run from the raw run folders (result.txt, client.log, stdout-oom.txt, oome-thread.txt,
jfr-alloc.txt, gc-tail.txt, system-stack.txt, post.txt). Usage: python3 -I summarize.py /mydata/s4/u18/runs > summary.txt"""
import os, re, sys
root = sys.argv[1]
def rd(p):
    try: return open(p, errors='replace').read()
    except OSError: return ''
runs = sorted(d for d in os.listdir(root) if os.path.isfile(os.path.join(root, d, 'result.txt')))
for r in runs:
    R = os.path.join(root, r); res = rd(R + '/result.txt')
    g = lambda pat, s=res, d='': (re.search(pat, s) or [None, d])[1]
    cls = g(r'class=(\S+)'); heap = g(r'heap=(\d+)'); kind = g(r'kind=(\S+)'); build = g(r'build=(\S+)')
    dt = g(r'dt_ms=(\d+)', d='-'); post = g(r'post: (.*)', d='-'); probe = g(r'(probe all .*)', d='-')
    s12 = g(r'(S1=\S+ S2=\S+)')
    so = rd(R + '/stdout-oom.txt')
    banner = 'VM-limit' if 'Requested array size exceeds VM limit' in so else ('heap-space' if 'Java heap space' in so else 'none')
    ot = rd(R + '/oome-thread.txt').splitlines()
    top = next((l.strip()[3:] for l in ot if 'ByteBufferUtil.read(' in l), '-') if ot else '-'
    jf = rd(R + '/jfr-alloc.txt')
    big = re.findall(r'allocationSize=(\d+) class=\S+ thread=(\S+)\n\s+at (\S+) line (\d+)', jf)
    u = ';'.join('%s@%s:%s' % (a, m.split('.')[-1], ln) for a, t, m, ln in big if int(a) > 8 << 20) or ('-' if not jf else 'none>8MiB')
    gc = rd(R + '/gc-tail.txt')
    full = len(re.findall(r'Pause Full', gc)); hum = re.findall(r'Humongous regions: (\d+)->(\d+)', gc)
    hmax = max([int(a) for a, b in hum] + [0])
    eof = re.search(r'EOFException: (.*)', rd(R + '/system-stack.txt'))
    dump = re.search(r'size=(\d+) sha256=(\w+)', rd(R + '/post.txt'))
    print('%-14s %-5s %6s %-5s %-9s dt_ms=%-6s banner=%-10s oome=%s | %s | %s | post:%s | JFR>8MiB:%s | gc_tail Full=%d humongous_max=%d | EOF:%s | dump:%s'
          % (r, build, heap, kind, cls, dt, banner, top, s12, probe, post, u, full, hmax, eof.group(1) if eof else '-',
             ('%s B %s' % dump.groups()) if dump else '-'))
