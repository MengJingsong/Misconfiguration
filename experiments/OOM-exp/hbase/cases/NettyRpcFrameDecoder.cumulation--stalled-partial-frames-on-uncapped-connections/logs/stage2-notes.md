# C10 stage 2 — running notes (resume aid)

- 2026-12-09 08:53 UTC (01:53 MST node time): freeze hash recomputed = `9fc42ff5…854a` (match). Node `pc82`
  (node1.jason92-326665…, FQDN pc82.cloudlab.umass.edu, 40 CPUs, 125 GiB, 8 GiB swap partition ≈ 1 MB used, ulimit -n
  1024/1048576, 655 GB free). No lock, no java, no listener on 2181/16000–16030 before. Lock `/mydata/s4/NODE-LOCK` taken,
  owner line `jingsong-hbase-oom C10 NettyRpcFrameDecoder.cumulation--stalled-partial-frames-on-uncapped-connections Wed Dec  9 01:53:19 AM MST 2026`.
- Run folder `/mydata/jingsong-oom-hbase/C10/` (parent existed; B3/ there is another case's data, untouched).
- Harness (repo `harness/`, copied to `$B/harness/` on pc82, `$B=/mydata/jingsong-oom-hbase/C10`): `run.sh` (one run,
  clean start, private copy per run in `$B/runscripts/`), `batch.sh` + `spec-1.txt` (T-S×3, C-S×3, I-S×3) and
  `spec-2.txt` (T-D×3, C-D×3), `c10_attacker.py`, `C10Control.java` (classes in `$B/harness/classes`), `c10_sampler.py`,
  `summarize.py`, `build-patched.sh` + `c10-stall-close.diff`.
- 08:59 UTC: patched build `$B/hbase-patched` made (pinned source sha256 21728… → patched 69ebef…; hbase-server jar
  base c28a65af… → patched ec44818e…; javap shows the c10 members). Build classpath needed `lib/client-facing-thirdparty/*`
  too (= `hbase classpath`; harness fix, no design change).
- 08:59 UTC: batch 1 started: `setsid bash harness/batch.sh harness/spec-1.txt` (batch pid in `$B/batch.pid`, log
  `$B/batch.log`). Stop between runs: `touch $B/STOP`. Each run: `$B/runs/<id>/` (run.log, out/, s/, logs/).
- 09:00–09:03 UTC T-S-1 first attempt INVALID (harness defect H1: liveness peek blocked 60 s on a socket with timeout;
  only bulk #1 held, 255 MiB received, nettyDirect peak 548 MiB = transient ≈ 2×). Kept as `$B/runs-invalid/T-S-1a`.
  Found RS soft nofile = 1,048,576 (HotSpot MaxFDLimit) → amendment A1 (C_max per formula ≈ 628,807; attacker raises its
  own soft limit). Both written in `amendments.md` before any valid reading.
- 09:06 UTC batch 1 restarted (fixed attacker; batch.sh SPEC variable fix): T-S-1 … I-S-3.
- 09:06–09:14 UTC T-S-1 (valid): bulk 6 held, #7 closed during growth at 164 MiB sent (first OOM `failed to allocate
  167772160 byte(s) (used: 1908409166, max: 2075918336)` in RS-EventLoopGroup-1-33, stack through allocateHuge ←
  reallocate ← ByteToMessageDecoder cumulate); ladder 64M 3 held, 16M 4, 4M 0, 1M 90 (80-consec stop), 256K 209 (90 s cut),
  64K 201 (90 s cut); 513 held in H; 687 OOM WARN lines (last 09:10:19, 14 s into H); nettyDirect 1976 MiB = D through H;
  NMT Internal +1,908 MB; RS up; victims in H: all op types ≥ 94 % (put256k 94 %, failures only in the first ≈ 12 s of H
  until the reconnecting warm connection landed on an arena with free space). Ruling-1 criterion NOT met in T-S-1.
- 09:14–09:25 UTC T-S-2: same shape as T-S-1 (#7 fails at 165 MiB; 519 held; 644 OOM lines; victims in H ≥ 97 %).
- 09:36 UTC: chain started on pc82 (`setsid bash -c "while [ -e batch.pid ]…; bash harness/batch.sh harness/spec-2.txt"`):
  batch 2 (T-D×3, C-D×3) starts when batch 1 ends unless `$B/STOP` exists.
- 09:26–09:36 UTC T-S-3 (histo at H+170, 502 ms): same shape (#7 at 165 MiB; 518 held; 619 OOM lines; victims in H
  100 %). Histogram: 519 NettyServerRpcConnection / 519 NettyRpcFrameDecoder / 521 EpollSocketChannel, 59 PoolChunk
  (13 huge = 6×256 + 3×64 + 4×16 MiB, 46 pooled 4 MiB chunks → 1,792 + 184 = 1,976 MiB = nettyDirect), 80 DirectArena.
  Source check (why scan1m passes): `ServerCall.createHeaderAndMessageBytes` (ServerCall.java:421-452) writes the
  response header into the last cell-block buffer (direct, ByteBuffAllocator reservoir) when it fits → the response is
  all-direct and needs no Netty pooled copy on write.
- 09:36–09:56 UTC C-S-1..3: 3 held each, NMT Internal +800 MB after bulk, nettyDirect ≤ 1,028 MiB, 0 OOM lines,
  victims 100 % in H and R.
- 09:56–10:13 UTC I-S-1 (patched build): bulk ran to N_max 16 (each 255 MiB fill ≈ 5.4 s; every one closed by the patch
  1–2 s after its last byte), every rung ran 90 s, top-ups ran through H; 2,171 `C10-PATCH` closes, **0 OOM lines**,
  nettyDirect ≤ 660 MiB (A) / ≤ 444 MiB (H); victims 100 % in A, H, R.
- Overhead check (B window): 256/256 ok in every run; p99 excluding the first 6 s (first-connection/meta warm-up,
  ≈ 0.75–1 s) = 23–25 ms.
- 10:13–10:46 UTC I-S-2, I-S-3: as I-S-1 (2,171 / 2,172 C10-PATCH closes, 0 OOM lines, victims 100 %). Batch 1 done 10:46.
- 10:46 UTC batch 2 started by the chain (T-D-1 first).
- 10:46–11:07 UTC T-D-1 (default heap; D = 31,965,904,896 B = 30,485.1 MiB as §2.3 predicted for 40 cores): bulk 116
  held, #117 closed at 245 MiB sent (first OOM `failed to allocate 251658240 … (used: 31721521998, max: 31965904896)`
  in RS-EventLoopGroup-1-23) at +628.8 s; ladder 64M 6, 16M 4, 4M 4, 1M 162 (90 s cut), 256K 292 and 64K 289 (all held,
  90 s cut); 873 held in H; nettyDirect 30,484 MiB through H; NMT Internal +30,418 MB; RSS max 32.0 GiB; 143 OOM lines;
  victims 100 % in A and H. Ruling-1 criterion not met.
- 11:08–11:28 UTC T-D-2: as T-D-1 (116 held, #117 at 243 MiB; 874 held; 151 OOM lines; victims 100 % in H).
- 11:29–11:50 UTC T-D-3 (histo at H+170, 694 ms): as T-D-1/2 (116 held, #117 at 245 MiB; 873 held; 145 OOM lines, 0 in H;
  victims 100 %). Histogram: 874 decoders/connections, 211 PoolChunk (126 huge = 30,144 MiB + 85 pooled = 340 MiB).
- Draft of §3/§4 in `~/writeup-hbase/oom/scratch/C10-stage2/sec34.md` (placeholders `{{…}}` for C-D).
- 11:50–12:01 UTC C-D-1: 58 held, NMT +15,100 MB, nettyDirect 15,168 MiB in H, 0 OOM lines, victims 100 %.
- 12:01–12:13 UTC C-D-2: as C-D-1 (58 held, NMT +15,100 MB, 0 OOM lines, victims 100 %).
- 12:13–12:25 UTC C-D-3: as C-D-1/2. Batch 2 done 12:24:42. Optional arms E8 and M not run (not needed for the verdict).
- 12:25 UTC cleanup: no java/driver/client/listener/scope left; `hbase-patched/` and `src/out` removed (run copies and
  table data were removed per run); left `/mydata/jingsong-oom-hbase/C10/` = 30 MB; lock released (owner line ours).
- §3/§4, Summary and header rows filled in the case file; freeze hash re-checked unchanged (9fc42ff5…). Verdict: retry
  (`verified-gap · deployment`). DONE.
