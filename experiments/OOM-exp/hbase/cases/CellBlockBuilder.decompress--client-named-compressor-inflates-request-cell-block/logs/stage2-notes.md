# B3 stage 2 — running notes (resume aid)

- 2026-12-09 ≈ 05:38 UTC (22:38 MST 12-08 node time): freeze hash checked (match, c54e26b0…). Node `pc82`
  (hostname node1.jason92-326665…, 40 CPUs, 125 GiB, swap 8 GiB partition present, ~0 used). Lock
  `/mydata/s4/NODE-LOCK` taken, owner line `jingsong-hbase-oom hbase:B3 CellBlockBuilder.decompress--… Tue Dec  8 10:38:41 PM MST 2026`.
- Run folder: `/mydata/jingsong-oom-hbase/B3/` (created with sudo, chowned to jason92). Per-run trees `runs/<run>/`.
- Harness source: `harness/` here, copied to `/mydata/jingsong-oom-hbase/B3/harness/` on pc82.
- 05:45 UTC: payloads made on pc82 `/mydata/jingsong-oom-hbase/B3/payload/`: bomb.bin C = 2,088,284 B (D = 2,148,532,224,
  verify OK; sha256 53f10690…); raw control ctl-raw-R0.bin (C_ctl 2,088,930). Patched classes in `$B/patch/`
  (from `$B/src-i/CellBlockBuilder.java`, sha256 574dba83…; diff = harness/intervention-B3.diff).
- 05:46–05:52 R0 (8 GiB): bomb → BufferOverflowException WARN on RS-EventLoopGroup-1-7 at +10.3 s, OU peak 3,607.8 MiB;
  raw control got NO reply (server echoes request cells into the response; random block fails KeyValue decode) →
  amendment A1 (amendments.md), control = valid KeyValue cells (payload/ctl.bin, C_ctl 2,088,930, sha256 25679980…).
- 05:54–05:59 R0b (8 GiB, rerun of R0 with A1 control): bomb as R0 (+11.3 s, OU 3,607.7 MiB); control OK in 0.18 s.
- 05:59 UTC: batch 1 started (`harness/batch.sh harness/spec-batch1.txt`, pid in `$B/batch.pid`, log `$B/batch.log`):
  T-2G ×3, C-2G ×3, I-2G ×3, S1, M-1. Stop between runs: `touch $B/STOP`. Each run: `$B/runs/<id>/` (RESULT, out/, samples/, logs/).
- 06:01 T-2G-1 endpoint (RS killed +5.6 s); found A2 instrument defects (zkcli overwrote gc log; .out overwritten by the
  daemon shell's "Killed"); A2 written ≈ 06:03 and deployed before T-2G-3 (run.sh replaced with mv; running bash unaffected).
  hprof_summary thread names fixed (name field resolved via String). T-2G-1/2/3 all endpoint; dumps analysed and deleted
  (`$B/deleted-dumps.txt`).
- 06:11 fixed OOM flag grep in run.sh (vm log echoes the command line with -XX:OnOutOfMemoryError); C-2G-1/2 RESULT flags
  corrected by hand (annotated). C-2G ×3: OK, no OOM.
- Batch 2 spec ready: `harness/spec-batch2.txt` (T-def ×3 dump in 1, C-def ×3, I-def ×3, S2). Start after batch 1 ends:
  `ssh -n pc82 'cd $B; setsid -f bash harness/batch.sh harness/spec-batch2.txt > batch2.out 2>&1 < /dev/null'`.
- 06:22–06:41: I-2G ×3 no OOM (patch rejection + ctl OK); S1: 4G OOM (dump c8 live), 6G survives (WARN), 5G OOM (no dump;
  vm log prints "# java.lang.OutOfMemoryError" only → OOM flag grep widened 06:42, S1-5G RESULT corrected by hand);
  M-1 HMaster killed (dump c7, RS-EventLoopGroup-1-7). Batch 1 done 06:41.
- 06:42 batch 2 started (spec-batch2.txt). T-def-1: OOM ≈ +158–163 s, RS exit +245 s (82 s dump, 30.6 GB, deleted);
  dump 32 D1 arrays (6 c8 + 26 c7) on 32 distinct event loops.
- 06:42–07:36 batch 2: T-def ×3 OOM (+≈160, +138, +26.7 s); C-def ×3 no OOM (5/384 CallQueueTooBig); I-def ×3 no OOM;
  S2: k4 survives, k8 OOM +24.7 s, k12 OOM +73.8 s (stopped after two failing steps). D-def not needed.
- 07:36 UTC: all 27 runs done; excerpts copied to logs/<run>/; no java/listener left; lock released (owner line ours);
  `/mydata/jingsong-oom-hbase/B3/` = 43 MB left. §3/§4, Summary and header rows filled; freeze hash unchanged. DONE.
