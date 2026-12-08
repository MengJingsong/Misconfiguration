#!/bin/bash
# U34 step G (design §2.6, once): format (CID-u34) -> fsimage_0; NN (4 GiB) + DN; /user/victim (victim), keep.bin 1 MiB
# random as victim; safemode enter / saveNamespace / leave -> fsimage_G; stop both; remove fsimage_0 + .md5 (A1 item 3);
# listing; check: a fresh copy starts and keep.bin matches.
set -u
source /mydata/jingsong-oom/U34/harness/lib.sh
[ -e $G/name ] && { echo "$G/name exists"; exit 2; }
mkdir -p $G; LOGF=$G/g.log
setup_env $G base
log "G start H=$H java $($J8/bin/java -version 2>&1 | head -1) hdfs jar $(sha256sum $HD/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar | cut -c1-16)"
{ uname -a; free -m; swapon --show; nproc; df -h /mydata; $J8/bin/java -version 2>&1; python3 --version; curl --version | head -1; } > $G/env.txt 2>&1
hdfs namenode -format -clusterid CID-u34 -nonInteractive > $G/format.log 2>&1 || { log "format failed"; exit 3; }
log "format: $(ls $G/name/current | tr '\n' ' ')"
nn_start $G/s-build 4g; nn_wait $G/s-build 180; log "NN build start: $OUT"
[ $OUT = ready ] || exit 4
dn_start; wait_live_dn && log "1 live DN" || { log "no live DN"; exit 5; }
hdfs dfs -mkdir -p /user/victim && hdfs dfs -chown victim /user/victim
head -c 1048576 /dev/urandom > $G/keep.bin; sha256sum $G/keep.bin | cut -c1-64 > $G/keep.sha256
HADOOP_USER_NAME=victim hdfs dfs -put $G/keep.bin /user/victim/keep.bin
rm -f $G/keep.bin; KEEPSHA=$(cat $G/keep.sha256)
log "keep.bin sha256 $KEEPSHA; read back $(catsha)"
hdfs dfs -ls -R / >> $G/g.log 2>&1
hdfs dfsadmin -safemode enter >> $G/g.log 2>&1
hdfs dfsadmin -saveNamespace >> $G/g.log 2>&1
hdfs dfsadmin -safemode leave >> $G/g.log 2>&1
hdfs fsck / > $G/fsck.txt 2>&1; log "fsck: $(grep -E 'Status|Total blocks' $G/fsck.txt | tr -s ' \n' ' ')"
dn_stop; nn_stop $G/s-build; sleep 2
log "after stop: $(cat $G/s-build/exit); $(ls $G/name/current | tr '\n' ' ')"
rm -f $G/name/current/fsimage_0000000000000000000 $G/name/current/fsimage_0000000000000000000.md5
R=$G; listing $G/listing.txt
GI=$(ls $G/name/current | grep -E '^fsimage_[0-9]+$'); echo "${GI#fsimage_}" | sed 's/^0*//' > $G/G.txt
log "golden: images $GI (G=$(cat $G/G.txt)), seen_txid $(cat $G/name/current/seen_txid); name $(du -sh $G/name | cut -f1) data $(du -sh $G/data | cut -f1)"
cat $G/listing.txt | tee -a $G/g.log
# check: a fresh copy starts and keep.bin matches
C=$BASE/runs/golden-check; mkdir -p $C; cp -r $G/name $G/data $C/; setup_env $C base
nn_start $C/s0 2g; nn_wait $C/s0 180; log "check start: $OUT ($(grep -m1 -o 'Loaded image for txid [0-9]*' $C/s0/nn.out))"
dn_start; wait_live_dn; for i in $(seq 60); do s=$(catsha); [ "$s" = "$KEEPSHA" ] && break; sleep 2; done
log "check keep.bin: $s ($( [ "$s" = "$KEEPSHA" ] && echo match || echo MISMATCH))"
dn_stop; nn_stop $C/s0; sleep 2
rm -rf $C/name $C/data $C/tmp
log "G done; leftover: $(no_hadoop_left | wc -l)"
