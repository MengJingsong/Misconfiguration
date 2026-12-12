#!/usr/bin/env python3
"""Deterministic jar: fixed timestamps, sorted entries, MANIFEST first. Usage: mkjar.py OUT.jar MANIFEST CLASSDIR"""
import os, sys, zipfile
out, manifest, root = sys.argv[1:4]
T = (2026, 12, 12, 0, 0, 0)
def add(z, name, data):
    zi = zipfile.ZipInfo(name, T); zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = 0o644 << 16
    z.writestr(zi, data)
files = []
for d, _, fs in os.walk(root):
    for f in fs:
        p = os.path.join(d, f); files.append(os.path.relpath(p, root).replace(os.sep, '/'))
with zipfile.ZipFile(out, 'w') as z:
    zi = zipfile.ZipInfo('META-INF/', T); zi.external_attr = 0o755 << 16 | 0x10; z.writestr(zi, b'')
    add(z, 'META-INF/MANIFEST.MF', open(manifest, 'rb').read())
    for name in sorted(files):
        add(z, name, open(os.path.join(root, name), 'rb').read())
