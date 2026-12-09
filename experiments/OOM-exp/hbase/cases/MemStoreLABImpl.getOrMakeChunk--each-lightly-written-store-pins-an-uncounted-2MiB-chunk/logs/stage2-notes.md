# hbase:S8 stage 2 — running notes (for a resumed agent)

Times are pc72's clock (MST, UTC−7) unless marked.

- 2026-12-08 22:38 MST (= 2026-12-09 05:38 UTC): freeze check OK (sha256 §1–§2 = `57e9b643…1823a3b`, the stated hash).
- 22:38 MST: node lock taken on `pc72`: `/mydata/s4/NODE-LOCK/owner` = `jingsong-hbase-oom S8 MemStoreLABImpl.getOrMakeChunk--each-lightly-written-store-pins-an-uncounted-2MiB-chunk Tue Dec  8 10:38:46 PM MST 2026`.
  Before: no java process, no listener on 2181/16000–16030. Node: 40 cores, 125 GiB, swap 8 GiB partition (`/dev/sda99`,
  1.3 MB used); the RS will run in a systemd user scope with `MemorySwapMax=0`.
- 22:39: `/mydata/jingsong-oom-hbase/S8/` created; source copied with HBase `jingsong/copy-source.sh` →
  `pc72:/mydata/jingsong-oom-hbase/S8/src` (git baseline tag `rel/2.6.7`).
- Other folders under /mydata on pc72 (`s4` other than NODE-LOCK, `jingsong-s4*`, `jingsong-cass-s4`, `jingsong-oom`) are not ours.
- 22:39–22:41: I2 build: design §2.8 diff applied to `S8/src` (exact diff `harness/S8-I2-charge-chunk.diff`, = `git diff`
  in the source copy); `mvn -B -o -pl hbase-server package -DskipTests -Dmaven.javadoc.skip=true -Dhadoop.profile=3.0`
  BUILD SUCCESS 57 s (log `S8/build-patched.log`); `S8/dist-patched` = `cp -a` of the base distribution with the rebuilt
  `lib/hbase-server-2.6.7.jar` (sha256 base `c28a65af…a507`, patched `9d5bf8cb…dc0`; `S8/jars.sha256`;
  `MemStoreLABImpl.class` 11,071 → 11,388 B, `Segment.class` 13,864 → 14,000 B).
- Harness on node: `/mydata/jingsong-oom-hbase/S8/harness/` (rsync of `harness/` here; `classes/` compiled with JDK 8
  javac against `bin/hbase classpath`). Runs: `S8/runs/<run>/` (`run.log` = the run's console; `summary.txt`,
  `endpoint.txt`, `read/*.histo`). Driver `batch.sh <spec>` (sequential; started with `ssh -n pc72 'setsid -f …'`,
  PID in `S8/DRIVER.pid`, log `S8/batch.log`). To stop: `touch S8/STOP` (ends before the next run). To resume: rerun
  batch with the same spec; existing run folders are skipped (rename a half-done one `*-invalid` first).
- 22:45–22:48: harness smoke run `runs/smoke` (2 GiB, R = 20, spread 20; not a design reading): bring-up 19 s, 20
  regions online 11 s, baseline OnheapChunk 4, +60 written stores → OnheapChunk 64 (+60), memStoreHeapSize +7,680 B
  (128 B per cell); log lines `globalMemStoreLimit=791.9 M`, pool `max count 356`, `maxLogs=49`; scope
  `MemorySwapMax=0`; nothing left running. Cell serialized size is **50 B** (design text says 46 B: an arithmetic slip
  in §2.5, row 12 B + family 1 + qualifier 1 + value 16; no effect on the design).
- 22:49: CAL started (spec `harness/spec-cal.txt`, driver PID 948729).
- 22:49–22:53 **CAL** (2 GiB, R = 400, step 25 regions): 400 regions online in 11.3 s; baseline B = 51,836,160 B live
  (49.4 MiB; OnheapChunk 4); steps 1–12 OnheapChunk 79 → 904 (+75 per step exactly), live total 209.2 → 1,939.8 MB:
  slope (1,939,841,192 − 209,215,376)/825 = **2,097,728 B per written store** (2.0005 MiB, = u predicted);
  r = (51,836,160 − 38,067,448)/380 = 36.2 KB per open region (smoke R = 20 vs CAL R = 400); JMX memStoreHeapSize
  1,213,120 → 1,222,720 B (the metrics wrapper refreshes every ≈ 5 s, so it lags 1-s steps; per cell 128 B from smoke).
  RS died during step 13: `java.lang.OutOfMemoryError: Java heap space` → `kill -9 949295` (rs.stdout), 16.9 s after
  write start; last pre-full-GC histogram OnheapChunk 969 (965 new), `[B` 98.0 % of 2,072.8 MB; 17 full GCs; no flush
  line; victim 214 OK / 0 fail before the kill. VM.flags: MaxHeapSize 2,147,483,648, MaxNewSize 715,784,192 (683 MiB,
  S = 68 MiB), CMS+ParNew; scope memory.max=max, memory.swap.max=0.
  **Band recomputed before T-2G** (design §2.4 formula, measured B = 49.4 MiB, S = 68.3 MiB, u = 2.0005 MiB):
  (2,048 − 68.3 − 49.4)/2.0005 = **965**; band **[820, 965]** written stores (design's 774–970).
- 22:53: batch A started: `harness/spec-a.txt` (driver PID 959428): T-2G ×3 (dump), UP-4G, UP-8G, T-def-1, UP-16G,
  T-def-2, T-def-3 (dump), CA-2G ×3, CB-2G ×3, I1-2G ×3, I2-2G ×3, CA-def, I1-def. If T-def-1's setup times out
  (> 30 min, O8), stop the batch and switch the default-heap and 16 GiB runs to the pre-declared 6-family fallback.
- 22:53–23:06 **T-2G-1..3**: each RS killed (`OutOfMemoryError: Java heap space` → `kill -9`) 11.0 / 10.8 / 11.0 s after
  write start, during batch 4 (900 stores acked); last pre-full-GC histogram OnheapChunk 969 (all three), `[B` 98.0 %;
  dumps: 968 × byte[2,097,152] = 2,030,058,624 B (97.9–98.0 % of 2.07 GB), first-OOM thread
  `RpcServer.default.FPBQ.Fifo.handler=29` in `OnheapChunk.allocateDataBuffer` ← `ChunkCreator.getChunk` ←
  `MemStoreLABImpl.getOrMakeChunk(335)` ← `HStore.add` ← `HRegion.applyToMemStore` (all three). Dump sizes 2,108,402,102
  (T-2G-1, kept for now, sha256 6b1040cb…), 2,106,925,721 (T-2G-2, 0d924420…, deleted), 2,106,971,054 (T-2G-3,
  6c61922e…, deleted). B = 51.88 / 51.98 / 51.91 MB. No flush line. Victim: last OK ≈ 5 s before the kill, one 5 s
  timeout during the full GCs (T-2G-1), then its next Get never returned before the run stopped it (≈ 80 s).
- 23:06–23:14 **UP-4G** (R = 800): RS killed 12.4 s after write start, histogram OnheapChunk 1,637 (1,633 written stores;
  band 1,582–1,956), `[B` 98.3 %; `globalMemStoreLimit=1.5 G`, pool max 712, maxLogs 98; B = 70.7 MB.
  **UP-8G** (R = 1,600): killed 28.6 s after write start, OnheapChunk 3,929 (3,925; band 3,215–3,969), `[B` 98.8 %;
  `globalMemStoreLimit=3.1 G`, pool max 1,432; B = 108.2 MB; JMX memStoreHeapSize ≤ 4.8 MB.
- 23:14: T-def-1 started (R = 6,100 × 3 at the default heap).
- 23:14–23:21 **T-def-1** (default heap: no `-Xmx`, MaxHeapSize 32,210,157,568, MaxNewSize 2,442,723,328): 6,100 regions
  × 3 online in **81.5 s** (no fallback needed: the 6-family shape is not used); B = 330.7 MB (OnheapChunk 7);
  `globalMemStoreLimit=11.9 G`, pool max 5,487, maxLogs 762. RS killed (`Java heap space` → `kill -9 1032617`) 77.7 s
  after write start, after batch 50 acked (15,000 stores); last pre-full-GC histogram OnheapChunk 15,083 (15,076 written
  stores; band 12,413–15,185), `[B` 99.0 % of 31.96 GB; peak RSS 30.64 GiB; JMX memStoreHeapSize ≤ 18.3 MB (0.15 % of
  C); no flush line; victim 4 failures (≤ 8 s latency) in the last full GCs, then no reply.
- 23:32–(≈ 00:00) **T-def-3** (default heap, dump on): first OOM ≈ 23:37:42–50 (last allocation-failure full GC 23:37:42);
  `HeapDumpOnOutOfMemoryError` wrote a 32,137,254,190-B dump in 562.9 s, so the `kill -9` came only at 23:48:18
  (741.7 s after write start; the runner's 10-min write budget fired first, `WRITE_TIMEOUT`, and its post-write
  `GC.class_histogram` ran in the stopped VM after the dump: OnheapChunk 15,083, 85.8 s). The delay is the dump
  instrument's, not the mechanism's. The 32 GB of dirty page cache then stalled the node's disk for minutes
  (`grep` of the RS log in state D); run continued.
- 23:21–23:26 **UP-16G** (R = 3,250): 3,250 regions online 38.9 s; RS killed 59.1 s after write start; histogram
  OnheapChunk 7,987 (7,982 written; band 6,559–8,048), `[B` 98.9 %; `globalMemStoreLimit=6.3 G`, pool max 2,907; no flush.
- 23:26–23:33 **T-def-2**: 6,100 regions online 66.7 s; killed 104.7 s after write start; OnheapChunk 15,082 (15,075
  written), `[B` 99.0 %; JMX memStoreHeapSize ≤ 18.7 MB; no flush.
- **T-def-3** result: OnheapChunk 15,083 (15,076 written), dump 15,082 × byte[2,097,152] = 31,629,487,776 B = 99.0 % of
  31.96 GB, first-OOM thread `RpcServer.default.FPBQ.Fifo.handler=29` in `OnheapChunk.allocateDataBuffer` ←
  `MemStoreLABImpl.getOrMakeChunk(335)`; dump 32,137,254,190 B sha256 c84c2f7a…, deleted after the scan; run ended
  00:18 (disk-bound sha256 + scan). Batch continues with CA-2G-1.
- Arithmetic check (O6) from the GC logs: the committed heap at the OOM was old max + the young gen as committed; the
  young gen stayed at its initial 604 MiB (618,752 K, from NewSize 703,922,176 B) at 2 and 4 GiB, and grew to 2,097 MiB
  (2,146,944 K) at 8 GiB, 16 GiB and the default. Totals at the OOM: 2 GiB 2,027,264 K; 4 GiB 3,414,976 K (only
  3,335 MiB of 4,096 committed: young never expanded, so UP-4G's 1,633 sits 1.3 % under the design band's 0.85 edge);
  8 GiB 8,150,080 K; 16 GiB 16,538,688 K; default 31,216,704 K. n = (total − B)/u reproduces every run within ±2 stores.
  r (per open 3-family region) from B across R = 400…6,100: 47–50 KB.
- 00:18–00:40 **CA-2G-1**: alive 1,201 s after the write; OnheapChunk 4 → 7 (+3); live 52.2 → 58.6 → 62.0 MB; victim
  6,013 OK / 0 fail; no trickle flush (4 flushes of system tables by their 5-min periodic flush).
- 00:4x: §3.1–§3.3 drafted in the case file (T arms complete); §3.4 controls pending.
- 00:40–01:25 **CA-2G-2, CA-2G-3**: as CA-2G-1 (alive 1,201 s; OnheapChunk 4 → 7; victim 6,012 OK / 0 fail each; no trickle flush). 01:25 CB-2G-1 started.
- 01:25–01:47 **CB-2G-1** (129 regions, 387 stores): OnheapChunk 4 → 391 (+387), live 863.8 MB (0.40 H) post-write and 866.1 MB after 1,201 s; RS alive; K ≤ 1.26 MB.
- 02:3x: harness fix: RS flush lines name the encoded region, so run.sh's `trickle=` flush counts are always 0; added `harness/flushes.py` (maps encoded names to tables from the RS's `Open <table>,…` lines, separates flushes before the RS's `STOPPED` line from flush-on-close at shutdown) and a call in run.sh for later runs; applied post hoc to every finished run: **no flush of a trickle region before shutdown in any run so far** (CA/CB: only the 5-min periodic flushes of hbase:meta and hbase:namespace).
- 01:47–02:32 **CB-2G-2, CB-2G-3**: as CB-2G-1 (OnheapChunk 391, live 864.0 / 863.8 MB post-write, 866.0 / 866.1 MB after 1,201 s, alive; victim 6,010 / 6,013 OK, 0 fail). 02:32 **I1-2G-1** started: no `MemStoreChunkPool` line, OnheapChunk 0, live 43.8 → 44.4 MB after all 1,200 stores acked (in progress).
- 02:32–03:40 **I1-2G-1..3**: all alive 1,201 s after the write; OnheapChunk 0; live 44.4 MB post-write, 47.0–47.2 MB at the end; all 1,200 stores acked (first ACK 2.3–2.4 s, last 3.9–4.0 s after start: same pace as T); victim 6,023–6,025 OK / 0 fail. 03:40 I2-2G-1 started.
- 03:40 **I2-2G-1** (patched build): baseline K_0 = 9,601,728 B (the 4 idle chunks now charged); write of 1,200 stores took 38.1 s (batches 1.7 / 9.7 / 12.7 / 13.1 s; T: ≈ 4 s total), all acked; global-pressure flushes from 10:42:48 UTC (`Flush of region trickle,… due to global heap pressure. Flush type=ABOVE_ONHEAP_LOWER_MARK, Total Memstore Heap size=759.2 M`), `Blocking updates: global memstore heapsize 795.2 M is >= blocking 791.9 M`; by write end 277 trickle flushes, 278 pressure flushes, 269 blocking lines; post-write OnheapChunk 397, live 997.1 MB (B + 0.44 H), JMX memStoreHeapSize 827.5 MB (in progress).
- I2-2G-1 result: alive 1,202 s after the write; 277 trickle flushes + 278 `due to global heap pressure` + 269 `Blocking updates` before shutdown; JMX memStoreHeapSize max 833.8 MB, final 776.4 MB (< low mark 752.3 MiB); OnheapChunk 397 (in use + pooled); live 1,002.3 MB at the end; no allocation-failure full GC (old gen ≤ 980 MB after GC); victim 6,184 OK / 0 fail (max 1.4 s). 04:03 I2-2G-2 started.
- 04:50: §3.4 drafted (2 GiB controls complete: CA 3/3, CB 3/3, I1 3/3, I2 3/3 alive). CA-def running; I1-def last.
- 04:50–05:13 **CA-def**: 6,100 regions online 66.4 s; OnheapChunk 7 → 10; live 330.2 / 338.0 / 366.9 MB; K ≤ 19.2 MB; alive 1,203 s; victim 5,998 OK / 0 fail. 05:13 I1-def (last run) started.
- 05:13–05:38 **I1-def**: 6,100 regions online 67.5 s; MSLAB off: OnheapChunk 0; all 18,300 stores acked (last ACK
  18.1 s); live 318.7 / 326.1 / 345.6 MB; K ≤ 20.4 MB; alive 1,202 s; victim 6,077 OK / 0 fail. Batch done 05:38.
- 05:38–05:39 cleanup: no java, no HBase listener; deleted T-2G-1's dump (2,108,402,102 B, sha256 6b1040cb…), the I2
  distribution copy and the patched source copy; run folders trimmed by the runner (no distribution, table or ZK data).
  Left: `pc72:/mydata/jingsong-oom-hbase/S8/` 488 MB. Lock removed 05:39 (owner line was ours).
- §3, §4, Summary, header rows filled. **Stage 2 complete; nothing to resume.**
