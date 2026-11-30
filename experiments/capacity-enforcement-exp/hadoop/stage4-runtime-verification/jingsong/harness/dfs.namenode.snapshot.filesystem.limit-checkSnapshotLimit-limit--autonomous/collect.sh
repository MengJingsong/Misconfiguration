#!/usr/bin/env bash
# Copies the raw files the results cite from pc72 to ~/writeup-hadoop/out/o40/run1/cluster/<arm>/ (run on the session node).
R=/mydata/jingsong-s4/dfs.namenode.snapshot.filesystem.limit-checkSnapshotLimit-limit-run1
O=$HOME/writeup-hadoop/out/o40/run1/cluster
mkdir -p "$O"
scp -q pc72:$R/logs/cluster-driver.out "$O/"
for a in A B C D; do
  mkdir -p "$O/$a"
  rsync -a "pc72:$R/cluster/$a/out/" "$O/$a/"
  rm -f "$O/$a/resp.json"
  scp -q "pc72:$R/cluster/$a/conf/hdfs-site.xml" "$O/$a/hdfs-site-final.xml"
  # NameNode log excerpt: config line, retry cache, first and last refusals, restart replay region
  ssh pc72 "zcat -f $R/cluster/$a/logs/hadoop-*-namenode-*.log* | grep -E 'maxSnapshotFSLimit|Retry cache|ERROR.*snapshot limit|Failed to create snapshot' | awk '/Failed to create snapshot/{n++; if(n>3) next} {print}'; echo; echo \"refusals logged: \$(zcat -f $R/cluster/$a/logs/hadoop-*-namenode-*.log* | grep -c 'Failed to create snapshot')\"" > "$O/$a/nn-log-excerpt.txt"
done
du -sh "$O"
