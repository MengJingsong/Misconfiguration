# Independent self-check: recompute the deciding numbers from the raw unit readings and cluster phases.
import re, sys, gzip
base = sys.argv[1]
def kv(s):
    return {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)\b", s)}
# Unit: plateaus per arm (last accepted round), refused rounds, controls.
out = gzip.open(base + "/unit/output.txt.gz", "rt").read().splitlines()
txt = "\n".join(out)
for q, s in ((4, 1048576), (4, 8388608), (16, 1048576)):
    m = re.search(r"T2 q=%d S=%d round=%d snapshot=ok (.*)" % (q, s, q), txt)
    d = kv(m.group(1)); print("UNIT T2 q=%d S=%d plateau spaceConsumed=%d dnBytes-1162=%d blocks=%d ratio-to-q*4*S=%.4f" % (q, s, d["spaceConsumed"], d["dnBytes"] - 1162, d["blocksTotal"], d["spaceConsumed"] / (q * 4 * s)))
    for r in (q + 1, q + 2):
        i = txt.index("T2 q=%d S=%d round=%d snapshot=refused" % (q, s, r)); seg = txt[i:i + 4000]
        after = kv(re.search(r"\] n=(.*)", seg).group(0))
        print("   round %d refused-at-189=%s n=%d spaceConsumed=%d dnBytes=%d" % (r, "DirectorySnapshottableFeature.java:189" in seg, after["n"], after["spaceConsumed"], after["dnBytes"]))
for l in out:
    if re.search(r"READING (T1 q=\d+ accepted|T3 N|C2 |C1 round=[0-6] f|T2rel q=\d+ S=\d+ n|T2plain S=\d+ round=6)", l): print("UNIT", l[8:230])
# Cluster
ph = open(base + "/cluster/phases.txt").read().splitlines()
P = {}
for l in ph:
    if l.startswith("PHASE "):
        name = l.split()[1]; P[name] = l
def dn(n): return int(re.search(r"dnBytes=(\d+)", P[n]).group(1))
def sc(n): return int(re.search(r"spaceConsumed=(\d+)", P[n].split("|")[1]).group(1))
print("CL P1 r64 sc=%d r256 sc=%d ratio=%.3f dnΔ64=%d dnΔ256=%d" % (sc("P1-S64-r4"), sc("P1-S256-r4"), sc("P1-S256-r4") / sc("P1-S64-r4"), dn("P1-S64-r4") - dn("base"), dn("P1-S256-r4") - dn("P1-S64-r4")))
print("CL C1 sc r1..r3 =", [sc("C1-r%d" % r) for r in (1, 2, 3)], "plain dn equal to C1-r3:", dn("plain-r2") == dn("C1-r3"))
print("CL release dn=%d" % dn("release"))
print("CL P2 G1 dnΔ=%d uncaptured dn same=%s G4 dnΔ=%d ratio=%.3f" % (dn("P2-G1-n65536") - dn("P2-n0"), dn("P2-G1-uncaptured") == dn("P2-G1-n65536"), dn("P2-G4-n65536") - dn("P2-n0"), (dn("P2-G4-n65536") - dn("P2-n0")) / (dn("P2-G1-n65536") - dn("P2-n0"))))
for l in ph:
    if l.startswith(("WSNAP", "P2DRIVE")) or (l.startswith("HISTO") and re.search(r"P2-n(0|65536) |P3", l)) or re.search(r"^PHASE (P3|C2)", l) or re.search(r"^SNAP /q16. s1[6-8]", l):
        print("CL", l[:260])
print("CL Q16 q16a sc=%d q16b sc=%d ratio=%.3f dnΔa=%d dnΔb=%d r17/18 freed a=%s b=%s" % (sc("Q16-S64-r16"), sc("Q16-S256-r16"), sc("Q16-S256-r16") / sc("Q16-S64-r16"), dn("Q16-S64-r16") - dn("Q16-start"), dn("Q16-S256-r16") - dn("Q16-S64-r18"), dn("Q16-S64-r18") == dn("Q16-S64-r16"), dn("Q16-S256-r18") == dn("Q16-S256-r16")))
print("CL UNSETTLED count:", sum("UNSETTLED" in l for l in ph))
