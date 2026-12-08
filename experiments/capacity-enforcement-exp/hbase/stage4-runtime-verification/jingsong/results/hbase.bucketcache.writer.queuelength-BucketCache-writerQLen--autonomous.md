# hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous — stage-4 results  <!-- file: results/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md -->

> **Case:** [`hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 10:32:59 EST; unit tier 08:33:03–08:33:44 MST; cluster load
> 08:49:06–08:54:04 MST (a first load attempt 08:33:57–08:48:52 MST was stopped for runbook defect D1, §3), runs A64, A16,
> A1024, A4096, C1-16, C1-64, C1-1024, C1-4096 08:54:24–09:27:44 MST; self-checked; no run 2. Clocks: session node `pc63`
> EST; node `pc99` MST = EST − 2 h; HBase and surefire log lines UTC = EST + 5 h; script lines carry Unix epoch seconds
> (freeze epoch 1796743979, unit start 1796743983, first cluster run 1796745264).
>
> **Outcome class:** **true positive** — estimate `positive`; both tiers Confirmed — caps: the RAM staging area held exactly
> the traced `T·(2Q+1)`-type ceiling and followed Q (unit: queue = Q, ramCache = T·Q / 2Q / ≤ 392 of 395 with the excess
> counted as failed inserts; cluster: 96 / 384 / 6,144 / 24,576 pinned `RAMQueueEntry` at Q = 16 / 64 / 1024 / 4096 with T = 3,
> +1.63 GB live heap at Q = 4096 against the agent-off control, every sample within T·(2Q+1)+53).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3–A4 and A7–A8. "§9b–§9e" means B2a–B2e
> or B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file belongs in `hbase/stage4-runtime-verification/jingsong/results/`; the case
file is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous/`](../harness/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous/).
- Raw excerpts: `hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous/run1/` (`unit/`, `cluster/`, `cluster/out/run-{A16,A64,A1024,A4096,C1-16,C1-64,C1-1024,C1-4096}/`, `cluster/out/load/`, `cluster/instcheck/`, `cluster/load-attempt1/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `289776589`; repository HEAD `83b1e202d` at the freeze. sha256 as filed: `271d9ca35bb7f37db8c7a7545a85dcdf6f51f817cf8be196436f095474673313`. After the audit's amendments A1–A8 the whole-file sha256 is **`db5cd33d6d075c498a95a34e7b8070476474fd23c3eb857ade00e4f57c4616e5`**, frozen **2026-12-08 10:32:59 EST** (epoch 1796743979) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Before the freeze only these ran: the unit precheck (test class copied, `hbase-server` `test-compile`, no test run), the cluster precheck (distribution copy, Byteman download, rule parse and type check), the cluster instrument check (throw-away start with Q = 8 and the agent on, no table, one histogram/JMX sample) and the known-answer check of `analyze.py`. |
| **Harness** | [`../harness/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous/`](../harness/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous/): `TestBucketWriterQueueLengthCap.java` (the B2e class as amended A1–A3: U0 wiring, Part 1–4), `unit-run.sh` (precheck / run), `cluster-run.sh` (precheck / instcheck / load / run / stopall), `cluster-all.sh` (sequencer of the eight A6 runs, added after the freeze before any cluster reading), `slow-writer.btm` (the filed Byteman rule), `analyze.py` (the frozen bands of A3 and A8), `analyze-selftest.py` (known-answer check), `amend.py` (writes A1–A8 into the case copy). md5 sums at the freeze, and of the two post-freeze harness changes (D1, D2, `cluster-all.sh`), in `run1/FREEZE.txt`. Uncommitted at run time. |
| **Tiers and values** | Unit (B2): U0 key → queue capacity (16 / unset / 1024); Part 1 T ∈ {1, 3} × Q ∈ {1, 16, 64, 1024}, N = 4TQ + 100, plus control T = 1, Q = 357, N = 356; Part 2 T = 1, Q ∈ {16, 64, 1024} with the writer stalled mid-drain; Part 3 T = 3, Q = 64, 8 producers for 5 s; Part 4 T = 3, Q ∈ {16, 1024} retained heap after a discarded warm-up arm. Cluster (B3): HBase 2.6.7 pseudo-distributed (ZooKeeper, HMaster 1 GiB; RegionServer `-Xms4g -Xmx4g -XX:MaxDirectMemorySize=3g -XX:+UseG1GC`), BucketCache `offheap` 2,048 MB, 3 writer threads, allocator pool off, 10-region `TestTable` of 4.2 GB (10 HFiles); `hbase.bucketcache.writer.queuelength` ∈ {16, 64 (default), 1024, 4096}, each with the Byteman slow-writer agent on (A runs) and off (C1 runs), 180 s of 10 concurrent PE scans per run. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer memory pinned by blocks waiting for the BucketCache writers; a count of `RAMQueueEntry` with a derivable byte size (one block each). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: Q ∈ {1, 16, 64, 1024} + control Q = N + 1; B3b: 16, 64 (default), 1024, 4096. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit Part 4 read `getHeapMemoryUsage().getUsed()` after `System.gc()` (TLAB/eden-inflated, orders 16, 26). **Amended** (A2: live class histogram). Cluster: `jcmd GC.class_histogram` (live) as filed. |
| A. Core question | usage driven to the limit and past it | Met | Unit N = 4TQ + 100 ≫ TQ; cluster: slow writer (50 ms/block) against ≈ 1,000+ block reads/s. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f H = "65,536 + overhead" for an 8 KB block (slip); Part 4 "± 5 MB GC noise" without an instrument resolution; B3f transient term "+10" counted client threads, not RegionServer handlers; heap "≈ count × 66 KB" without a band. **Amended** (A3, A7, A8). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no row for "direction holds but a band missed". **Amended** (A4, A8). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | `failedInserts` / `blockCacheFailedInsertionCount` (counted only at `BucketCache.java:628`). |
| B. Logic | alternative explanations and their controls | Met | Control Q = N + 1; T = 1 vs 3; Part 2 separates queue from batch; agent-off C1; restart per run; log line `writerQLen=<Q>`. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed runbook: `mvn install` (would overwrite the shared `~/.m2`), full cluster build, `start-hbase.sh` (needs ssh to localhost), `jps`, G1 with an empty `HBASE_OPTS` (bin/hbase adds CMS → conflicting collectors). **Amended** (A1, A5). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Compactions after the load left the file set open; restart of the RegionServer only; sample schedule. **Amended** (A6). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc99`; Byteman 4.0.23 on Maven Central. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 12,388 offers per arm, 64 MiB engine, 2.2 GB fork; cluster ≈ 64,000 data blocks ≥ 24,579 needed at Q = 4096, 1.6 GB pinned in a 4 GiB heap, 4.2 GB data, ≈ 45 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BucketCache.java:157, 297, 328-393, 452-469, 553-633, 1323-1361, 1376-1392, 1441-1573, 1846-1866, 1933-1944, 2113-2199, 2360-2400`; `BlockCacheFactory.java:53-66, 211-262`; `ByteBufferIOEngine.java:114-131`; `BucketAllocator.java:208-240, 295-347, 472-478`; `CombinedBlockCache.java:66-79`; `HFileReaderImpl.java:1311-1330, 1418-1460`; `HFileBlock.java:1699-1700, 1805`; `BlockCacheKey.java:125-127`; `HRegionServer.java:690-700`; `HConstants.java:1153-1175`; `bin/hbase:158-170, 642, 897`. All as cited; the line shifts are in A2/A3/A7. |

**Retained copies and noise counted before the freeze (A3, A7).** Unit: per accepted offer one `RAMQueueEntry`, one map
node, the key and its string, the `HFileBlock` with its buffer wrappers and context, and the 8,192-byte array;
`RAMCache.putIfAbsent` only retains (no data copy); rejected offers are garbage → [8,208, 10,240] B per entry, ±2 MiB.
Cluster: the block is read into one heap array of `onDiskSizeWithHeader + hdrSize`, `unpack` (no compression) and
`getBlockForCaching` reuse it, the writer's batch list and the queue hold the same entries → [64,000, 72,000] B per entry,
±48 MiB for arm differences that are not pinned blocks; transient term P = 53 RegionServer handlers. Bucket capacity for
unit Part 2 checked from `BucketAllocator` (2,048 items fit, no `freeSpace`).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Per-case copy on `pc99`, no `mvn install`, online Maven with `-Dhadoop.profile=3.0`, test records readings and `analyze.py` evaluates the bands (self-tested) | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; lessons of orders 15 and 16 |
| R2 (A2) | Live class histogram instead of `getUsed()`; discarded warm-up arm; U0 wiring run; control N fixed; per-queue offer split computed | Applied 2026-12-08 | Lessons of orders 7, 16, 26 |
| R3 (A3, A4) | H from the 8 KB block; exact unit bands with resolution; retained copies counted; verdict words | Applied 2026-12-08 | Slip in B2f; last-batch lesson |
| R4 (A5) | Use the built distribution; `hbase-daemon.sh` start/stop with pid waits; explicit non-empty `HBASE_OPTS` for G1; Byteman rule type check and instrument check | Applied 2026-12-08 | ssh to localhost fails; `bin/hbase:158-170`; order 26 lesson |
| R5 (A6) | `DisabledRegionSplitPolicy`, major compaction and a fixed 10-file set; full restart per run; fixed sample schedule | Applied 2026-12-08 | Stable read set; orders 5–6, 33 |
| R6 (A7, A8) | Transient term from RegionServer handlers (P = 53); per-entry byte range from source; frozen C-a–C-d bands with resolution; C1 counts recorded only | Applied 2026-12-08 | Caching runs in RS handlers; lessons of orders 26–30 |
| R7 | B1 says the area is capped at "`T·(2Q+1)` blocks plus one transient entry per concurrently caching thread": the concurrently caching threads are RegionServer RPC handlers (up to 53 by default), not client threads | Left for stage 3 (applied to the bands as A7) | Wording of the claim |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase/surefire logs UTC = EST + 5 h. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o36 throughout (`jingsong-hbase-s4 o36 …`, checked by every script run; not touched). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the test fork, daemons, PE and `jcmd`; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc99:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at commit `83b1e202d`; only the test class added (`git status`: one untracked path, `run1/unit/unit-run-run.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$B/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries (`run1/cluster/instcheck/cluster-run-precheck.log`) |
| Byteman | 4.0.23 from Maven Central (`byteman.jar` md5 `1c47cab7b0725c0ff237d959119d7e44`); rule parsed and type-checked (`TestScript: no errors`, same log) |
| Case-file commit / harness commit | case file `289776589`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: one surefire fork, `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,051,014,656 B (`ENV` line, `run1/unit/unit-O36.txt`). Cluster: RegionServer `InitialHeapSize = MaxHeapSize = 4294967296`, `MaxDirectMemorySize = 3221225472`, `UseG1GC` (`run1/cluster/out/run-*/vmflags.txt`); master and ZooKeeper `-Xmx1G`, JDK default collector (`HBASE_OPTS=-Djava.net.preferIPv4Stack=true`). |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); `hbase.rootdir=file://$B/cluster/data/hbase`; data loaded once and kept across the eight restarts |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen-run1/` (`unit/`: Maven logs and the gzipped surefire output; `cluster/out/run-*/`: daemon logs, RS GC log, gzipped full histograms, `/jmx` and `/conf` raw output, PE scan logs; `cluster/cluster-run-*.log`), trimmed after the run to 35 MB (§8). |

`$B` = `/mydata/jingsong-s4-hbase/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen-run1`.

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1 | B3e step 3 / A6 load wait | `cluster-run.sh load` waited for exactly 10 HFiles under family `info`; PE's family is `info0` (`FAMILY_NAME_BASE + 0`), so the count stayed 0 and the wait would have run 20 min (`run1/cluster/load-attempt1/cluster-run-load.log`: `storeFileCount=15 … filesOnDisk=0`). No reading had been taken. | Harness only: the path is `*/info0/*`. The load attempt was stopped, its data deleted, and the load rerun from empty (A6 text unchanged: "exactly 10 HFiles"). | Applied 2026-12-08 08:49 MST, before any cluster reading; cluster tier restarted from the load | none (harness md5 in `run1/FREEZE.txt`) |
| D2 | 1 | `cluster-run.sh stopall` (emergency stop used for D1) | The mode did not set `HBASE_PID_DIR`, so `hbase-daemon.sh stop zookeeper` looked in `/tmp` and the script's fallback killed the ZooKeeper JVM after 180 s (`run1/cluster/load-attempt1/cluster-run-stopall.log`). | `stopall` calls `setenv` first. Not used again. | Applied 2026-12-08, before any cluster reading | none |

None in the unit tier: every step of B2a–B2e as amended (A1–A4) ran as written on the first attempt (the precheck's first
`test-compile` failed on a mistyped import, `TestMethodOrderer`, fixed before the freeze; `run1/unit/unit-run-precheck.log`
is the passing precheck).

## 4. Run 1

**Scope:** both tiers as amended. Unit: `u0Wiring`, `u1Part1`, `u2Part2`, `u3Part3`, `u4Part4`. Cluster: load once, then A64,
A16, A1024, A4096, C1-16, C1-64, C1-1024, C1-4096. **Command logs:** `run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-load.log`, `run1/cluster/cluster-run-run-<label>.log`, `run1/cluster/cluster-all.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-O36.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`, 61 bands, 0 missed; surefire
`Tests run: 5, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/unit-counts.txt`). H (heapSize of every generated 8 KB block) = **8,440 B**,
serialized length 8,205.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U0: key → writer queues | key 16: 3 queues, `remainingCapacity` 16,16,16; unset: 64,64,64; 1024: 1024,1024,1024 | `unit-O36.txt` |
| Part 1, T = 1, Q = 1 / 16 / 64 / 1024 | queue = Q; ramCache 1 / 16 / 64 / 1,024; failed 103 / 148 / 292 / 3,172 (= N − Q); heapSize 8,440 / 135,040 / 540,160 / 8,642,560 (= Q·H) | `unit-O36.txt`, `analyze-unit.txt` |
| Part 1, T = 3, Q = 1 / 16 / 64 / 1024 | each queue = Q; ramCache 3 / 48 / 192 / 3,072; failed 109 / 244 / 676 / 9,316 (= N − 3Q); heapSize = 3Q·H (25,927,680 at Q = 1024) | same |
| Part 1 control T = 1, Q = 357, N = 356 | queue 356, ramCache 356, failed 0, heapSize 3,004,640 = 356·H | same |
| Part 2, Q = 16 / 64 / 1024 | stalled: Σqueue 0, ramCache Q, failed 0, heapSize Q·H; after +3Q: Σqueue Q, ramCache **2Q** (32 / 128 / 2,048), failed 2Q, heapSize 2Q·H; gate open: ramCache 0, failed 2Q, heapSize 0, backingMap 2Q; `entered=true` each | same |
| Part 3, T = 3, Q = 64, 8 producers, 5 s | 383,935 offers, 4,573 samples; **max ramCache 392** (band [195, 395]); max Σqueue 192; failed 383,551; final ramCache 384, each queue 64; all 3 writers stalled | same |
| Part 4 retained heap (live histogram) | warm-up arm (discarded): ΔTotal −1,044,824 B. Q = 16: 48 live `RAMQueueEntry`, ramCache 48, failed 244, **ΔTotal +413,312 B** (band [−1,703,168, 2,588,672]). Q = 1024: 3,072 live `RAMQueueEntry` and `HFileBlock`, ramCache 3,072, failed 9,316, **ΔTotal +28,935,080 B** (band [23,117,824, 33,554,432]) = 9,419 B per entry | same |

**Cluster tier** (per run `run1/cluster/out/run-<label>/samples.tsv` (S0–S13: live-histogram rows and `/jmx`), `check-writerQLen.txt`,
`check-byteman.txt`, `conf-effective.txt`, `vmflags.txt`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`, 37 bands, 0 missed).
Load: 10 HFiles of 422.6 MB (4.23 GB), `SPLIT_POLICY => DisabledRegionSplitPolicy`, family `info0`, `BLOCKSIZE` 65,536
(`run1/cluster/out/load/files.txt`, `describe.out`); 10 clients × 400,000 rows in 7.3 s each. Every run: master initialised in
16–18 s, `regionCount=12` within 3–4 s, 16 PE scan iterations ended in the 180 s loop (≈ 7.3 s per 400,000-row client pass).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all | all | knob, threads, engine, allocator | `Started bucket cache; ioengine=offheap, capacity=2 GB, blockSize=64 KB, writerThreadNum=3, writerQLen=<Q>` in every run; `/conf` `hbase.server.allocator.pool.enabled = false`, `queuelength = <Q>` | `run-*/check-writerQLen.txt`, `run-*/conf-effective.txt` |
| all | A runs / C1 runs | Byteman | A: `inserting trigger into …ByteBufferIOEngine.write(…ByteBuff,long)`, 7,614–10,545 `Rule.execute` lines per run; C1: no Byteman line | `run-A*/check-byteman.txt`, `run-C1-*/check-byteman.txt`, `cluster-run-run-*.log` |
| 16 | A16 | live `RAMQueueEntry` S0–S13 | 0, 96, 96, 0, 96, 54, 96, 96, 0, 96, 60, 96, 48, 0; max 96 (bound 152); **median S4–S12 = 96** ([48, 152]) | `run-A16/samples.tsv` |
| 16 | A16 | failed inserts | S12 − S1 = 927,397 | same |
| 64 | A64 | live `RAMQueueEntry` | 0, 349, 384, 256, 384, 192, 311, 384, 256, 379, 384, 384, 384, 192; max 384 (bound 440); **median = 384** ([192, 440]) | `run-A64/samples.tsv` |
| 64 | A64 | failed inserts | S2 − S0 = 173,306 (within 30 s); S12 − S1 = 900,219 | same |
| 1024 | A1024 | live `RAMQueueEntry` | 0, 5,516, then 6,144 at every sample except S8 and S13 (5,120); max 6,144 (bound 6,200); **median = 6,144** ([3,072, 6,200]) | `run-A1024/samples.tsv` |
| 1024 | A1024 | failed inserts | S12 − S1 = 838,402 | same |
| 4096 | A4096 | live `RAMQueueEntry` | 0, 16,860, then **24,576** at S2–S13; max 24,576 (bound 24,632); **median = 24,576** ([12,288, 24,632]) | `run-A4096/samples.tsv` |
| 4096 | A4096 | failed inserts | S12 − S1 = 589,962 | same |
| 16 / 64 / 1024 / 4096 | A vs C1 | live-heap `Total`, median S4–S12 | A: 51,358,464 / 71,761,264 / 456,332,680 / 1,686,038,328 B; C1: 57,056,104 / 56,522,768 / 56,816,216 / 57,068,664 B; **E = −5,697,640 / +15,238,496 / +399,516,464 / +1,628,969,664 B**; bands [−44.2 M, 57.2 M] / [−25.8 M, 78.0 M] / [342.9 M, 492.7 M] / [1,522.5 M, 1,819.8 M] B; E / N = 65,025 B (Q = 1024) and 66,283 B (Q = 4096) per pinned entry | `run-*/samples.tsv`, `analyze-cluster.txt` |
| 4096 | A4096 | `[B` bytes | 1,644,955,280 B at S5 vs 3,646,360 B at S0 (66,786 B per pinned entry) | `run-A4096/samples.tsv` |
| 16 / 64 / 1024 / 4096 | C1 (recorded only) | live `RAMQueueEntry`, failed inserts | median 0 in every C1 run (max 3 / 0 / 66 / 2); failed inserts at S12: 18,150 / 8,816 / 0 / 0; `l2CacheCount` ≈ 26,000–30,800 from S1 on (the 2 GB cache full and evicting) | `run-C1-*/samples.tsv` |
| all A runs | recorded only | `l2CacheCount` growth | ≈ 57–60 blocks/s written with the agent on (A64: 10,414 at S12) — the 3 × 20 blocks/s the rule allows | `run-A*/samples.tsv` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers valid. Unit: the cache was enabled in every arm, the writer reached the stall point in Part 2
   (`entered=true`) and Part 3 (`allWritersStalled=true`), and the limit was passed in every arm (failed inserts = N − TQ)
   [observed: `run1/unit/unit-O36.txt`]. Cluster: the knob reached the constructor in every run (`writerQLen=<Q>`), the
   agent was injected in the A runs and absent in the C1 runs, the allocator pool was off, the RS had a 4 GiB G1 heap, the
   same 10-file table was read, and failed inserts rose in every A run (the limit was reached and passed)
   [observed: `run-*/check-writerQLen.txt`, `check-byteman.txt`, `conf-effective.txt`, `vmflags.txt`, `samples.tsv`].
2. **Readings.** Nothing contradicts another reading. Unusual but expected: in A16 four samples read 0 (S0, S3, S8, S13):
   between PE iterations (a new client JVM every ≈ 11 s) no block is offered, and a 16-entry batch takes 0.8 s to write
   [observed: `run-A16/samples.tsv`; inferred: from the 16 iterations in 180 s in `cluster-run-run-A16.log`]. The A64 and
   A1024 samples alternate between T·Q and 2·T·Q (192/384, 5,120/6,144) as a batch finishes and is removed from `ramCache`
   (`BucketCache.java:1525-1546`) [observed: `run-A64/samples.tsv`, `run-A1024/samples.tsv`]. The RS histogram's `HFileBlock`
   row reads 0: the cached blocks are instances of the subclass `ExclusiveMemHFileBlock` built by `getBlockForCaching`
   (recorded-only column) [inferred: `BlockCacheUtil.getBlockForCaching` uses `HFileBlockBuilder.build()`]. In C1-16 and
   C1-64 the stock writers still rejected 18,150 and 8,816 inserts (recorded only) [observed: `run-C1-16/samples.tsv`,
   `run-C1-64/samples.tsv`].
3. **Matched row.** Unit, B2g rows 1–4 ("Queue sizes = Q, ramCache = T·Q, failedInserts = N − T·Q … values scale with Q";
   "Control Q = N+1 gives ramCache = N, failedInserts = 0"; "Part 2 reaches 2Q (not Q)"; "Part 3 max ≤ 395") with every A3
   band met → A4 **Confirmed — caps** [observed: `run1/unit/analyze-unit.txt`]. Cluster, B3g row 1 ("Count within
   [T·Q, T·(2Q+1)+10] [A7: +53], heap delta ≈ count × 66 KB, both scale with Q, failed inserts rise") with C-a–C-d and the
   validity checks met for every Q → A8 **Confirmed — caps** [observed: `run1/cluster/analyze-cluster.txt`].
4. **Excluded rows.** Unit: "any ramCache > T·(2Q+1)+producers, or a queue > Q" (Refuted) — max ramCache 392 ≤ 395 in Part 3,
   exactly T·Q in Part 1, 2Q in Part 2; no queue above Q [observed: `unit-O36.txt`]. "ramCache unchanged across Q while
   failedInserts > 0" (Refuted) — 48 vs 3,072 at T = 3 [observed]. "Part 4 heap delta does not scale" — +0.41 MB vs +28.9 MB
   [observed]. "Part 2 `entered` never fires" (Invalid) — fired for every Q [observed]. Cluster: "Count > T·(2Q+1)+10 at any
   sample" (Refuted) — max 96 / 384 / 6,144 / 24,576 against 109 / 397 / 6,157 / 24,589 even under the filed +10 term
   [observed: `run-A*/samples.tsv`]. "Agent on but count flat across Q" (Refuted) — medians 96 → 24,576 (256×) [observed].
   "Failed inserts stay 0 and count ≪ T·Q" (Not confirmed) — failed inserts rose by 589,962–927,397 per window [observed].
   "Count follows Q but heap delta does not" (Partial) — E follows N (65–66 KB per entry at 1024 and 4096) [observed].
   "RegionServer OOM at Q = 4096" — no OOM; 1.69 GB live in a 4 GiB heap [observed: `run-A4096/samples.tsv`].
5. **Observed vs. inferred.** The conclusion rests on observed counters and live-histogram counts. Inferred statements it
   uses: (a) the A16 zero samples are the gaps between PE iterations (does not affect any band: the median is 96);
   (b) the `HFileBlock` = 0 row is the subclass name (recorded-only column); (c) the 48 MiB allowance in C-d covers the
   arms' non-block differences — the readings are well inside it (A16 −5.7 MB, matching the C1 runs' larger `backingMap`).
6. **Deviations and gaps.** The cluster load ran twice (D1; the first attempt produced no reading). The C1 counts were made
   "recorded only" before the freeze (A8). The queue/batch split in the cluster is not observable (only their sum), as the
   file says; the unit Part 2 observes it directly. Rule-execution counts are lower bounds (the `.out` was read while the RS
   ran). No run 2.
7. **Core question.** Yes: usage followed the constraint and the constraint caps it. With writers slower than producers, the
   blocks pinned in the BucketCache RAM staging area were held at T·Q to T·(2Q+1) and the excess was refused (parts 1, 3, 4
   above); the pinned count and the RegionServer heap it holds grew with Q — 96 → 24,576 entries and ≈ 0 → +1.63 GB from Q = 16
   to 4096 (part 3), and the agent-off control kept ≈ 0 entries at every Q, so Q sets a ceiling, not a reservation (part 2).

**Conclusion (one line):** unit B2g rows 1–4 — **confirmed** (Confirmed — caps); cluster B3g row 1 — **confirmed** (Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/unit-O36.txt` (`entered=true` ×3, `allWritersStalled=true`, failed = N − TQ in all 8 arms) and, per run, `check-writerQLen.txt` (`writerQLen=16/64/1024/4096`, `writerThreadNum=3`, `ioengine=offheap`), `check-byteman.txt` (trigger lines only in A runs), `conf-effective.txt` (`pool.enabled = false`), `vmflags.txt` (`MaxHeapSize=4294967296`, `UseG1GC`). |
| 2. Readings | yes | Re-read A16/A64/A1024 `samples.tsv`: zeros in A16 at S0, S3, S8, S13; alternation 192/384 and 5,120/6,144. The 16 PE iterations per run in each `cluster-run-run-*.log`. |
| 3. Matched row | yes | `analyze-unit.txt`: 61 PASS, verdict row Confirmed; `analyze-cluster.txt`: 37 PASS, verdict row Confirmed. Spot-recomputed: A4096 median of S4–S12 = 24,576; E = 1,686,038,328 − 57,068,664 = 1,628,969,664 B ∈ [24,576·64,000 − 50,331,648, 24,576·72,000 + 50,331,648] = [1,522,532,352, 1,819,803,648]. Unit Part 4 Q = 1024: 28,935,080 ∈ [23,117,824, 33,554,432]. |
| 4. Excluded rows | yes | Every Refuted row checked against maxima (Part 3 392; cluster maxima per run) and medians; the Not confirmed row against the failed-insert deltas. |
| 5. Observed vs. inferred | yes | (a) A16 zeros: `pe-iteration-end` lines are in the node's `pe-scan.log`; the median band does not depend on them. (b) `HFileBlock` row: recorded only. (c) C-d allowance: E is 10–12 MB below N × 66.4 KB at Q = 16/64 (the C1 runs hold a larger `backingMap`, ≈ 28,000 entries, A7/A8) and within 0.2–2.1% of it at Q = 1024/4096. |
| 6. Deviations and gaps | yes | D1/D2 happened before any cluster reading (`run1/FREEZE.txt` lines appended at the fix, `load-attempt1/` logs). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's logic: ceiling follows Q (unit Part 1/2, cluster medians), disallow branch fired (failed inserts), real resource follows (unit live histogram, cluster `Total`), control shows the count comes from writer slowness (C1 ≈ 0). |

### 5.2 Run 2?

**No** — decided 2026-12-08. The conclusion rests on observed counters and exact live-object counts; every part of §5.1 is
settled from run 1's evidence, and the result confirms the case (no refutation or bypass).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps; both tiers Confirmed).

**Claim tested (B1):** With a BucketCache enabled and its writer threads slower than block producers, the number of blocks
pinned in the BucketCache RAM staging area (`ramCache` plus writer queues) stays at most `T·(2Q+1)` plus the number of
concurrently caching threads, where `Q = hbase.bucketcache.writer.queuelength` and `T = hbase.bucketcache.writer.threads`.
That count, and the memory it retains, scales with `Q`. Any further blocks are rejected (`failedInserts` rises) instead of
being held. "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows 1–4, every A3 band met: queue = Q, ramCache T·Q / 2Q / ≤ 392 of 395, failed = N − TQ, retained heap +0.41 MB vs +28.9 MB at Q = 16 vs 1024) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1, every A8 band met: pinned medians 96 / 384 / 6,144 / 24,576 at Q = 16 / 64 / 1024 / 4096, all samples ≤ T·(2Q+1)+53, failed inserts rising, +1.63 GB live heap at Q = 4096 vs control) | caps | run 1 + self-check | 2026-12-08 |

**Feedback filed:** the case file's section D "Stage-4 feedback" is written in `case-amended.md` (to be filed with A1–A8 by
the coordinator); no further section amended. Recommendation R7 (who the "concurrently caching threads" are) left for stage 3.

**Node state after the run:** no java process, no listener on 2181/16000/16010/16020/16030, no helper process of the user
on `pc99` (`run1/node-final-state.txt`); run folder trimmed (source copy, distribution copy, data, pids and the duplicate
surefire XML removed; surefire output gzipped) to **35 MB**. The node lock was left as the coordinator set it.
