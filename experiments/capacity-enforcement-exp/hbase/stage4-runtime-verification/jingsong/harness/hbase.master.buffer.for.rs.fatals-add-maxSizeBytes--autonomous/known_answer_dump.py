#!/usr/bin/env python3
"""Known-answer inputs for parse_dump.py (order 60). Usage: known_answer_dump.py <out-dir> <parse_dump.py>"""
import os, subprocess, sys
X = 'x' * 50
PAGE = ("Master status for pc85\n\nRecent regionserver aborts:\n" + "=" * 61 + "\n"
        "2026-12-09T03:43:10 warmup-rs,16020,1 reported a fatal error:\nwarmup\n"
        "2026-12-09T03:43:32 fake-rs,16020,1 reported a fatal error:\n00000098" + X + "\n"
        "2026-12-09T03:43:33 fake-rs,16020,1 reported a fatal error:\n00000099" + X + "\n"
        "\n\nLogs\n" + "=" * 61 + "\n"
        "2026-12-09T03:43:32,728 WARN [h] master.MasterRpcServices: fake-rs,16020,1 reported a fatal error:\n"
        "00000001" + X + "\n2026-12-09 fake-rs,16020,1 reported a fatal error:\n\nRS Queue:\n")
CASES = {
    'normal': (PAGE, {'section': 'found', 'section_closed': 'yes', 'fake_headers': '2', 'warmup_headers': '1',
                      'index_lines': '2', 'min_index': '98', 'max_index': '99', 'contiguous': 'yes'}),
    'empty-buffer': ("Recent regionserver aborts:\n====\n\n\nLogs\n====\n00000001" + X + "\n",
                     {'section': 'found', 'section_closed': 'yes', 'fake_headers': '0', 'index_lines': '0',
                      'min_index': 'NA', 'contiguous': 'NA'}),
    'missing-section': ("HTTP ERROR 500\n00000001" + X + "\n", {'section': 'missing', 'fake_headers': '0'}),
    'gap': (PAGE.replace('00000098', '00000097'), {'min_index': '97', 'contiguous': 'no'}),
    'unclosed': ("Recent regionserver aborts:\n====\n2026 fake-rs,16020,1 reported a fatal error:\n00000003" + X,
                 {'section_closed': 'no', 'fake_headers': '1', 'min_index': '3'}),
}
ok = True
os.makedirs(sys.argv[1], exist_ok=True)
for name, (page, want) in CASES.items():
    open(os.path.join(sys.argv[1], name + '.txt'), 'w').write(page)
    r = subprocess.run([sys.executable, sys.argv[2]], input=page, capture_output=True, text=True)
    got = dict(l.split('=', 1) for l in r.stdout.splitlines() if '=' in l)
    bad = {k: (v, got.get(k)) for k, v in want.items() if got.get(k) != v}
    print('%-16s %s' % (name, 'OK' if not bad else 'MISMATCH %s' % bad))
    ok &= not bad
print('KA-DUMP ' + ('ALL OK' if ok else 'MISMATCH'))
