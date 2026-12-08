#!/usr/bin/env bash
# U18 phase F (optional arms, 2026-12-08): I-P0 (patched build without the property, T-VM payload, 2,048 MiB, dumps off)
# and O-multi (31,744 MiB, k = 17 connections, one T-heap payload each, back to back; exploratory).
W=/mydata/s4/u18; H=$W/harness
echo $$ > /mydata/s4/DRIVER-u18.pid
exec >> $W/runs/queue.log 2>&1
[ -e $W/QUEUE-STOP ] && exit 0
echo "$(date +%s) $(TZ=America/New_York date +%T) start IP0_r1"; bash $H/run.sh IP0_r1 ivp0 2048 VM 0 0; bash $H/post.sh $W/runs/IP0_r1
echo "$(date +%s) $(TZ=America/New_York date +%T) end IP0_r1: $(grep class= $W/runs/IP0_r1/result.txt | tail -1)"
[ -e $W/QUEUE-STOP ] && exit 0
echo "$(date +%s) $(TZ=America/New_York date +%T) start OMULTI_r1"; CONNS=17 bash $H/run-o.sh OMULTI_r1 base 31744 HEAP 0 0; bash $H/post.sh $W/runs/OMULTI_r1
echo "$(date +%s) $(TZ=America/New_York date +%T) end OMULTI_r1: $(grep class= $W/runs/OMULTI_r1/result.txt | tail -1)"
echo "$(date +%s) PHASE-F-DONE"; rm -f /mydata/s4/DRIVER-u18.pid
