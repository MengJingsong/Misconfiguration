#!/usr/bin/env python3
"""SUPPLEMENTARY known-answer test of analyze-supp.py (written 2026-12-08 after the frozen readings).
Builds inputs from the frozen known-answer generator and checks the SUPPLEMENTARY VERDICT prefix."""
import os, re, sys, shutil, subprocess
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, ".."))
import importlib.util
spec = importlib.util.spec_from_file_location("ka", os.path.join(H, "..", "known-answer.py")); ka = importlib.util.module_from_spec(spec); spec.loader.exec_module(ka)
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, "known-answer-supp"); shutil.rmtree(out, ignore_errors=True)
MIB = 1 << 20
def unit_case(name, mod):
    d = os.path.join(out, "unit-" + name)
    for r in (1, 2, 3):
        os.makedirs(os.path.join(d, "rep%d" % r))
        lines = []
        for l in ka.unit_lines(mod):
            if l.startswith("O45-HOLD"):
                m = re.search(r" heldTotalB=(\S+)", l)
                # direct part = all but 0.5 MiB of the frozen-pass held bytes; heap part 0.5 MiB
                tot = int(m.group(1)); l = re.sub(r" heldTotalB=\S+", " heldTotalB=%d" % (MIB // 2), l) + " heldAllB=%d" % tot
            if l.startswith("O45-"):
                l = "O45S-" + l[4:]
            lines.append(l)
        open(os.path.join(d, "rep%d" % r, "lines.txt"), "w").write("\n".join(lines) + "\n")
    return d
def cl_case(name, nmt_per_held):
    d = os.path.join(out, "cluster-" + name)
    def mod(arm, st):
        st["dB"] = st["dB2"] = 8 * MIB   # only the value copies on heap
    ka.write_cluster(d, mod)
    for arm, L, n, el, eb in ka.CL:
        p = os.path.join(d, arm, "mem.txt"); o = []
        for line in open(p):
            line = line.rstrip("\n"); lab = line.split()[1]
            nm = 50000 + (0 if lab in ("B0", "DRAIN") else int(nmt_per_held * n * 1024))
            o.append(line + " nmtInternalKB=%d" % nm)
        open(p, "w").write("\n".join(o) + "\n")
    return d
cases = [("unit", unit_case("pass", None), "Confirmed — caps"),
         ("unit", unit_case("flatlow", lambda t, l, c, h, f: h.update(heldTotalB=20 * MIB)), "Not confirmed (a control failed"),
         ("cluster", cl_case("pass", 2.0), "Confirmed — caps"),
         ("cluster", cl_case("nodirect", 0.0), "Not confirmed (a control failed")]
allok = True
for tier, d, exp in cases:
    r = subprocess.run([sys.executable, "-B", os.path.join(H, "analyze-supp.py"), tier, d], capture_output=True, text=True)
    v = [l for l in r.stdout.splitlines() if l.startswith("SUPPLEMENTARY VERDICT")]
    got = v[-1] if v else "NONE " + r.stderr[-300:]
    ok = got.split(": ", 1)[-1].startswith(exp); allok &= ok
    print("KAS %-20s expect=[%s] got=[%s] %s" % (os.path.basename(d), exp, got[:140], "OK" if ok else "FAIL"))
print("KAS ALL OK" if allok else "KAS FAILED")
