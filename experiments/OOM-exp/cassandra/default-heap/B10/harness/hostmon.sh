#!/usr/bin/env bash
# B10-r2 host sampler (both nodes; first attempt's lesson: make a host stall or a link limit visible). Every 2 s:
# ms, MemTotal/MemAvailable/MemFree/SwapFree (kB), load1, PSI memory some/full avg10, rx/tx bytes of the LAN NIC.
# usage: hostmon.sh <out.csv> <stopfile> <nic>   (stops when <stopfile> exists)
O=$1; S=$2; NIC=$3
echo ms,memtotal_kb,memavail_kb,memfree_kb,swapfree_kb,load1,psi_some10,psi_full10,rx_bytes,tx_bytes > $O
while [ ! -e $S ]; do
  m=$(awk '/^MemTotal:/{t=$2}/^MemAvailable:/{a=$2}/^MemFree:/{f=$2}/^SwapFree:/{s=$2}END{print t","a","f","s}' /proc/meminfo)
  l=$(cut -d' ' -f1 /proc/loadavg)
  p=$(awk '/^some/{split($2,a,"=");s=a[2]}/^full/{split($2,b,"=");f=b[2]}END{print s","f}' /proc/pressure/memory 2>/dev/null)
  echo "$(date +%s%3N),$m,$l,${p:-,},$(cat /sys/class/net/$NIC/statistics/rx_bytes),$(cat /sys/class/net/$NIC/statistics/tx_bytes)" >> $O
  sleep 2
done
