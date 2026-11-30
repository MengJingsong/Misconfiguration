# Extract the rows of interest from a jcmd GC.class_histogram file. Usage: histo.py <file>
import sys, re
rows = {"org.apache.hadoop.hdfs.server.namenode.AclFeature": "AclFeature", "[I": "intArr",
        "[Lorg.apache.hadoop.hdfs.server.namenode.INode$Feature;": "FeatureArr",
        "org.apache.hadoop.hdfs.server.namenode.INodeDirectory": "INodeDirectory"}
out = {v: (0, 0) for v in rows.values()}
total = None
for line in open(sys.argv[1]):
    m = re.match(r"\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)", line)
    if m and m.group(3) in rows:
        out[rows[m.group(3)]] = (int(m.group(1)), int(m.group(2)))
    t = re.match(r"Total\s+(\d+)\s+(\d+)", line)
    if t: total = (int(t.group(1)), int(t.group(2)))
print(" ".join("%s_inst=%d %s_bytes=%d" % (k, v[0], k, v[1]) for k, v in out.items()),
      "total_inst=%d total_bytes=%d" % total if total else "total=?")
