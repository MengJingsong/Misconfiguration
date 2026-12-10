#!/usr/bin/env python3
"""A17 R20 (descriptive helper, added after D-T-1; no verdict depends on it): where the trigger requests are, from the
full thread dumps (threads-full.txt, R20_DIAG=1, every 10 s). Per dump: offset from load start, threads in
CBUtil.decodeString (event loops decoding a 16 MiB string), in ANTLRStringStream.<init> (parse copy), in
Lexer.nextToken (lexing), Netty event-loop threads; empty dumps (jcmd timed out under the GC thrash) are counted.
Usage: threadloc.py <run dir>"""
import os, re, sys
R = sys.argv[1]
s = open(os.path.join(R, 'threads-full.txt'), errors='replace').read()
tt = open(os.path.join(R, 'trigger.txt')).read()
m = re.search(r'^load_start (\d+)', tt, re.M); t0 = int(m.group(1)) / 1000 if m else 0
parts = s.split('=== ')[1:]; empty = 0
print('dumps %d' % len(parts))
for p in parts:
    ts = float(p.split('\n', 1)[0]); blocks = p.split('\n\n')
    if len(p) < 200:
        empty += 1; print('+%6.1f s  (empty: jcmd Thread.print timed out)' % (ts - t0)); continue
    c = lambda k: sum(1 for b in blocks if k in b)
    el = sum(1 for b in blocks if re.match(r'"(nio|epoll)EventLoopGroup', b))
    print('+%6.1f s  decodeString %d  ANTLRStringStream.<init> %d  Lexer.nextToken %d  event-loop threads %d' % (
        ts - t0, c('CBUtil.decodeString'), c('ANTLRStringStream.<init>'), c('Lexer.nextToken'), el))
print('empty dumps %d of %d' % (empty, len(parts)))
