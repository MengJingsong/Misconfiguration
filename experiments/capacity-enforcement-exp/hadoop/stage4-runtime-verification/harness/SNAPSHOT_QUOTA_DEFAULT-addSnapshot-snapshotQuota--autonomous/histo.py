# Summarise a GC.class_histogram file: instance counts and bytes of the snapshot/inode/block classes, and the total.
import sys, re
want = {"org.apache.hadoop.hdfs.server.namenode.snapshot.Snapshot": "Snapshot",
        "org.apache.hadoop.hdfs.server.namenode.snapshot.Snapshot$Root": "SnapshotRoot",
        "org.apache.hadoop.hdfs.server.namenode.snapshot.DirectoryWithSnapshotFeature$DirectoryDiff": "DirectoryDiff",
        "org.apache.hadoop.hdfs.server.namenode.INodeFile": "INodeFile",
        "org.apache.hadoop.hdfs.server.blockmanagement.BlockInfoContiguous": "BlockInfoContiguous",
        "org.apache.hadoop.hdfs.server.namenode.INodeDirectory": "INodeDirectory"}
got = {v: (0, 0) for v in want.values()}; total = None
for line in open(sys.argv[1]):
    f = line.split()
    if len(f) >= 4 and f[3] in want: got[want[f[3]]] = (int(f[1]), int(f[2]))
    if f and f[0] == "Total": total = (int(f[1]), int(f[2]))
print(" ".join("%s=%d/%dB" % (k, v[0], v[1]) for k, v in got.items()) + " TotalLive=%d/%dB" % total)
