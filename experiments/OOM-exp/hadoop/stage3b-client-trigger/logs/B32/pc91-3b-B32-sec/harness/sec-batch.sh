#!/bin/bash
# B32-sec (3-b, no KDC): two security arms on one node at 2 GiB, attacker local (as stage 2). Runs on pc91.
#  TOK-1: dfs.block.access.token.enable=true; control: one complete READ_BLOCK with no token; then the T-2G stall (trickle 20 s)
#  ENC-1: + dfs.encrypt.data.transfer=true; controls: one plain op-header stall (expect magic-number refusal) and one SASL
#         step-1 stall of 1 MiB with no trickle held 150 s; then the SASL step-1 stall (mode enc), no trickle
B=/mydata/s4/3b-B32-sec; cd $B || exit 1
echo $$ > $B/batch.pid
echo "$(date +%T) TOK-1 start" >> $B/batch.log
BASE=$B ATKHOST=local RUN=TOK-1 ARM=TOK HEAP=2g MODE=stall CAP=32 X=134217728 TRICKLE=20 POST=300 TCAP=600 CTL=tok \
  EXTRA_HDFS="dfs.block.access.token.enable=true" bash harness/run-net.sh > runs/TOK-1.console 2>&1 < /dev/null
echo "$(date +%T) TOK-1 end rc=$? leftover=$(pgrep -fc 'proc_(namenode|datanode)|DnProbe|HeaderStall')" >> $B/batch.log
echo "$(date +%T) ENC-1 start" >> $B/batch.log
BASE=$B ATKHOST=local RUN=ENC-1 ARM=ENC HEAP=2g MODE=enc CAP=32 X=134217728 TRICKLE=0 POST=300 TCAP=600 CTL=enc,enchold \
  EXTRA_HDFS="dfs.block.access.token.enable=true dfs.encrypt.data.transfer=true" bash harness/run-net.sh > runs/ENC-1.console 2>&1 < /dev/null
echo "$(date +%T) ENC-1 end rc=$? leftover=$(pgrep -fc 'proc_(namenode|datanode)|DnProbe|HeaderStall')" >> $B/batch.log
echo "$(date +%T) batch done" >> $B/batch.log
rm -f $B/batch.pid
