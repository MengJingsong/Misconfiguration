#!/usr/bin/env bash
# A11 B27: widen / restore the ephemeral port range on the client nodes (sudo sysctl), recording before/after.
# usage: ports.sh set|restore|show     (run on this machine; prints one line per node)
# set: net.ipv4.ip_local_port_range 32768 60999 -> 1024 65535 (64,512 ports: 54,250 connections from one source address to
# one destination + TIME-WAIT within stage 2's 2,232-port headroom); restore: back to 32768 60999 (the value read on 2026-12-17).
for n in pc82; do   # amendment before the freeze: the only client node (pc72 out, pc75 is the victim)
  case $1 in
    set) ssh $n 'b=$(cat /proc/sys/net/ipv4/ip_local_port_range|tr "\t" " "); sudo sysctl -q -w net.ipv4.ip_local_port_range="1024 65535"; echo "$(hostname -s) $(date +%FT%T%z) before=[$b] after=[$(cat /proc/sys/net/ipv4/ip_local_port_range|tr "\t" " ")]"' ;;
    restore) ssh $n 'b=$(cat /proc/sys/net/ipv4/ip_local_port_range|tr "\t" " "); sudo sysctl -q -w net.ipv4.ip_local_port_range="32768 60999"; echo "$(hostname -s) $(date +%FT%T%z) restore before=[$b] after=[$(cat /proc/sys/net/ipv4/ip_local_port_range|tr "\t" " ")]"' ;;
    *) ssh $n 'echo "$(hostname -s) $(date +%FT%T%z) range=[$(cat /proc/sys/net/ipv4/ip_local_port_range|tr "\t" " ")]"' ;;
  esac
done
