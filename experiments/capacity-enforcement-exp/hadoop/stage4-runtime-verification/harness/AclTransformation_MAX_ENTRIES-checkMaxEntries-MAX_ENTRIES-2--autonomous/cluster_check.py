# Per-k deltas (ACL phase minus mkdir phase of the same k) from phases.txt (B3f). Usage: cluster_check.py <phases.txt>
# Written 2026-11-25 by the rerun agent after the run, as an arithmetic aid only (no prediction changed).
import sys, re
P = {}
for line in open(sys.argv[1]):
    m = re.match(r"PHASE (\S+)-(mkdir|acl) (.*)", line)
    if not m: continue
    P[(m[1], m[2])] = {k: float(v) for k, v in re.findall(r"(\w+)=([0-9.]+)(?=\s|$)", m[3])}
cols = [("AclFeature_inst", "dAclFeature"), ("intArr_bytes", "dIntArrBytes"), ("intArr_inst", "dIntArrInst"),
        ("FeatureArr_inst", "dFeatureArrInst"), ("total_bytes", "dHistoTotalBytes"), ("OU_kB", "dOU_kB"),
        ("jmxHeapUsed", "dJmxHeapUsed"), ("fsimageBytes", "dFsimageBytes")]
d = {}
for k in ["k8", "k16", "k28", "k29", "k32", "k33", "k28same"]:
    a, b = P[(k, "mkdir")], P[(k, "acl")]
    d[k] = {n: b[c] - a[c] for c, n in cols}
    print(k, " ".join("%s=%g" % (n, v) for n, v in d[k].items()),
          "fsimageBytesPerDir=%.2f" % (d[k]["dFsimageBytes"] / 20000))
print("slope dIntArrBytes(k28)-dIntArrBytes(k8) = %g (predicted ~ 20000*4*20 = 1600000)" % (d["k28"]["dIntArrBytes"] - d["k8"]["dIntArrBytes"]))
