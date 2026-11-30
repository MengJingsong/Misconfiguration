#!/usr/bin/env bash
# o202 stage 4: node setup on pc91 (S4-A1, S4-A6). Logs every command.
set -euxo pipefail
W=/mydata/jingsong-cass-s4/o202
mkdir -p $W/logs
hostname; uname -m; uname -r; java -version 2>&1 | head -1; ant -version; id
df -B1 /mydata
# loop filesystem of fixed size (16 GiB)
if ! mountpoint -q $W/vol; then
  [ -e $W/vol.img ] || fallocate -l 16G $W/vol.img
  mkfs.ext4 -q -F $W/vol.img
  mkdir -p $W/vol
  sudo mount -o loop $W/vol.img $W/vol
  sudo chown jason92:misconfiguration $W/vol
fi
df -B1 $W/vol; findmnt $W/vol
cp -a /mydata/s4/cassandra-base $W/vol/unit-cassandra-copy
mkdir -p $W/vol/unit $W/vol/cl
mv $W/vol/unit-cassandra-copy $W/vol/unit/cassandra
cp -a /mydata/s4/cassandra-base $W/vol/cl/cassandra
du -sh $W/vol/unit/cassandra $W/vol/cl/cassandra
df -B1 $W/vol
