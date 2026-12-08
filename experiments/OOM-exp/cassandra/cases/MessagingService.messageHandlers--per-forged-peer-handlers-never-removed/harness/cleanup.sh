#!/usr/bin/env bash
# U20 stage-2 cleanup on pc89 (design §2.7 "Cleanup"). Run only after every queue printed QUEUE_DONE. Prints the final state.
# Restores the values recorded in phase A (PROGRESS 01:19 EST): tcp_tw_reuse 2, ip_local_port_range "32768 60999", no OUTPUT rules.
set -u
W=/mydata/s4/u20; U=$(id -u)
echo "== processes of $(id -un) (before)"; ps -u $(id -un) -o pid=,args= | awk '!/sshd|bash -c|ps -u|awk|cleanup.sh|systemd --user|sd-pam/' | cut -c1-120
# tcpdump (root)
if [ -f /mydata/s4/DRIVER-u20-tcpdump.pid ]; then sudo -n kill "$(cat /mydata/s4/DRIVER-u20-tcpdump.pid)" 2>/dev/null; sleep 1; fi
pgrep -a tcpdump
# iptables: delete the five rules with the same arguments until none is left
for i in 1 2 3; do
  sudo -n iptables -D OUTPUT -d 192.0.2.0/24    -m comment --comment u20-testnet -j REJECT 2>/dev/null
  sudo -n iptables -D OUTPUT -d 198.51.100.0/24 -m comment --comment u20-testnet -j REJECT 2>/dev/null
  sudo -n iptables -D OUTPUT -d 203.0.113.0/24  -m comment --comment u20-testnet -j REJECT 2>/dev/null
  sudo -n iptables -D OUTPUT -p udp --dport 53 -m owner --uid-owner $U -m comment --comment u20-dns 2>/dev/null
  sudo -n iptables -D OUTPUT -p tcp --dport 53 -m owner --uid-owner $U -m comment --comment u20-dns 2>/dev/null
done
echo "== iptables u20 rules left: $(sudo -n iptables -S OUTPUT | grep -c u20)"; sudo -n iptables -S OUTPUT
sudo -n sysctl -w net.ipv4.tcp_tw_reuse=2 net.ipv4.ip_local_port_range="32768 60999"
# trim the run folder: delete run copies of the tree, full logs, dumps; keep small per-run files, harness, DNS capture
rm -rf $W/cassandra $W/cassandra-iv
for r in $W/runs/*/; do rm -rf "$r/logs" "$r"/*.hprof "$r/stdout.log" "$r/jmx.stop" "$r/probe.stop" "$r/sampler.stop" "$r/flood.stop" "$r/go"; done
rm -f /mydata/s4/DRIVER-u20*.pid
echo "== ports"; ss -ltn | grep -E ':(7000|7199|9042) ' || echo "7000/7199/9042 free"
echo "== java"; pgrep -af java || echo "no java"
echo "== sizes"; du -sh $W $W/runs $W/harness $W/dns 2>/dev/null; du -sh /mydata/s4/* 2>/dev/null; df -h /mydata | tail -1
echo "== sysctl"; sysctl net.ipv4.tcp_tw_reuse net.ipv4.ip_local_port_range
