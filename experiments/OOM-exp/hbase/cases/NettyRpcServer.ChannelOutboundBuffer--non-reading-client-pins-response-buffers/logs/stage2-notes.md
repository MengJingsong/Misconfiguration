# U5 stage-2 running notes (for a restarted agent)

- 2026-12-08 22:00 MST (pc89 clock; = 2026-12-09 00:00 EST): fresh stage-2 agent started. Freeze check OK
  (sha256 3f9f6ece…606f = stated).
- 22:01 MST: node lock `/mydata/s4/NODE-LOCK` taken on pc89, owner line
  `jingsong-hbase-oom U5 NettyRpcServer.ChannelOutboundBuffer--non-reading-client-pins-response-buffers Tue Dec  8 10:01:24 PM MST 2026`.
  Before: no java process, no listener on 2181/16000–16030. `/mydata/jingsong-oom-hbase/` created with sudo (owned
  jason92). Node: 32 cores, 125 GiB, swap partition 8 GiB (0 used), tcp_rmem 4096 131072 6291456, tcp_wmem 4096 16384
  4194304, rmem_max = wmem_max = 212992.
- Run folder: `/mydata/jingsong-oom-hbase/U5/` (dist copy `hbase-2.6.7/`, harness `harness/`, runs `runs/<run>/`,
  batch driver log `batch.log`, driver PID file `/mydata/jingsong-oom-hbase/U5/DRIVER.pid`, stop file `STOP`).
- 22:10 MST: harness check `runs/hc1` (not an arm; amendments.md "HC"). Two harness defects fixed.
- 22:15 MST: batch started on pc89: `setsid -f nohup bash harness/batch.sh harness/spec.txt > batch.log` (driver PID
  2033718, in `DRIVER.pid`). Spec = amendments A3 order. Resume: rerun the same command; finished run folders are
  skipped (delete a half-finished `runs/<name>` first, after stopping its daemons). CA waits for `/mydata/jingsong-oom-hbase/U5/CA_N`
  (= ⌊0.7 k₁⌋ + k₀, written by the agent after T-2G-1). Stop: `touch /mydata/jingsong-oom-hbase/U5/STOP`.
- 22:23 R0 done (r = 155 B, h ≈ 68 kB, k₀ ≈ 10.4 k, release on close OK). 22:28 T-2G-1 done (VM heap OOM, exit at
  +28 s; dump lost to an hprof.py defect, A4). hprof.py and run.sh fixed and redeployed by `mv` (running bash keeps
  its old inode). D-oom started 22:28 with the old run.sh but the fixed hprof.py.
- 22:41 MST: k₁ = 31,912 (T-2G-2 dump NettyServerCall); k₀ = 10,403 (R0: 23,000 frames − 12,597 held); CA_N = ⌊0.7 k₁⌋ + k₀ = 22,338 + 10,403 = 32,741 written to /mydata/jingsong-oom-hbase/U5/CA_N.
- 23:45 MST: R0, T-2G ×3, D-oom, CB ×3, CA, I1 ×3, I1-CB done (all as predicted). T-def-1 running.
- 01:50 MST: BATCH DONE (29 runs + hc1). Condition L, I1-L, T-4G/8G/16G and I2 all ran within budget (§3.2, §3.3).
- 01:51 MST: excerpts copied to logs/; no java, no listener on 2181/16000–16030; hbase-2.6.7 copy deleted;
  /mydata/s4/NODE-LOCK (owner line ours) removed. /mydata/jingsong-oom-hbase/U5 = 134 MB. §3–§4, Summary and header filled.
