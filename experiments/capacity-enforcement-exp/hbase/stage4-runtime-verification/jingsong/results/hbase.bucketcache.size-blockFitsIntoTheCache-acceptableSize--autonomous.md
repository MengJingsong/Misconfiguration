# hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous — stage-4 results  <!-- file: results/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md -->

> **Case:** [`hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 11:49:25 EST; unit tier attempt 1 stopped on a probe defect
> (A6, no reading printed), fixed 11:51 EST; unit tier 11:51:50–11:52:42 EST; cluster tier 11:53:43–12:09:37 EST (load, then
> arms R1, R2, R3, C1, C2); self-checked; no run 2. Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase,
> surefire and Maven logs UTC = EST + 5 h; readings carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: prefetch-on-open
> stopped with the WARN "Interrupting prefetch" at the first block for which `usedSize + b ≥ acceptableSize()`, so the blocks
> prefetch cached followed `hbase.bucketcache.size` and `acceptfactor` (unit 863 / 455 / 430 inserted for n_stop 862 / 454 /
> 429; cluster 6,919 / 13,946 / 7,284 for k = 6,916 / 13,832 / 7,280, cache-file physical 481.6 / 970.6 / 507.0 MB), while the
> same file was cached whole when the limit did not bind (2,032 and 23,814 blocks) and passed the stop point with the check
> bypassed by IN_MEMORY (2,032 and 23,813 inserted, 1,224 and 17,361 evicted, no WARN).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and A5
> (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results
> file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous/`](../harness/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous/).
- Raw excerpts: `hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous/run1/` (`unit/`, `unit-attempt1/`, `cluster/`, `known-answer/`, `known-answer-results.txt`, `FREEZE.txt`, `case-amended.FROZEN.md`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).
- Full raw logs: on `pc99` in `/mydata/jingsong-s4-hbase/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize-run1/` (`unit/`, `unit-attempt1/`, `cluster/out/<arm>/`, `cluster/cluster-run-all.log`), trimmed after the run (§2).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `83b1e202d` (last changed in `289776589`); sha256 as filed `b6842d7e880507ee69bf05966da2c25ccc004bb832d4be1b221ef8c74b85ae03`. After the audit's amendments A1–A5 the whole-file sha256 is **`8cf8cb10c66b37abd7e7496e1aa1f493aa4379ec2e4eba6fb881583d36e5a2b0`**, frozen **2026-12-08 11:49:25 EST** (epoch 1796748565) before any reading (read-only copy `run1/case-amended.FROZEN.md`; hashes and harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe, `cluster-run.sh precheck` (distribution copy, conf, sparse check; no daemon) and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed; never-stops → Refuted; overshoot / late stop → Partial; failed control → Not confirmed; a log line echoing the probe's text → still Confirmed). **After the freeze, one runbook fix:** A6 (11:51 EST, the probe's file walk, §3; predictions and bands unchanged), sha256 then `c7e9c3d39b0a59a879f4b479eb8b867f14718760faaf9e1e889961539d1d7151`; the unit tier restarted and the cluster tier ran on that version. Section D was added after the verdict, so the final file's hash differs again. |
| **Harness** | [`../harness/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous/`](../harness/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous/): `TestPrefetchCapacityBound.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.io.hfile`; A2 + A6), `unit-run.sh`, `cluster-run.sh` (precheck / load / arms / all), `sample.py` (cache-file stat + RegionServer JMX, one-shot, 1-s loop, bean dump), `analyze.py` (the frozen bands of A3 and A5), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`, before and after A6); the coordinator files it. |
| **Tiers and values** | Unit (B2): `file:` BucketCache, one bucket size 73,728 B, 1 writer, queue length 1, blocking offer 10 s; one HFile of 2,032 data blocks (130,000 × 1,000-B KVs); U1 64 MB / 0.95, U2 64 MB / 0.50, U3 32 MB / 0.95, controls C-fit 256 MB and C-inmem 64 MB IN_MEMORY; discarded warm-up first. Cluster (B3): pseudo-distributed HBase 2.6.7 on the local FS, RegionServer `-Xmx2G` (CMS), `file:` BucketCache with one bucket size 73,728, default 3 writers × 64-entry queues, queue wait 5 s; one major-compacted TestTable HFile of 1,586,334,486 B with D = 23,810 data blocks, `PREFETCH_BLOCKS_ON_OPEN`; R1 512 MB / 0.95, R2 1024 / 0.95, R3 1024 / 0.50, controls C1 2048 / 0.95 and C2 512 / 0.95 IN_MEMORY. O1 (optional, offheap) not run (A4). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the BucketCache's allocated bytes (`usedSize`, whole 73,728-B items) and, for the `file:` engine, the cache file's physical disk bytes. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | `hbase.bucketcache.size` has no default (cache off unless set); it is varied 32/64/256 (unit) and 512/1024/2048 (cluster), and `acceptfactor` at its default 0.95 and at 0.50 (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | The unit tier measured only `usedSize` (a counter). **Amended** A2/A3: physical bytes of the sparse cache file at time 0 and after the drain, banded per slot (17 pages). Cluster B3d had `du` (kept, banded in A5). |
| A. Core question | usage driven to the limit and past it | Met | 2,032 blocks vs n_stop ≤ 862 (unit); D = 23,810 vs k ≤ 13,832 (cluster). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f give numbers, but the C-inmem HWM "≈ T" is wrong by source (with one writer `doDrain` calls `freeSpace` after every drain above A, so the HWM is ≈ A + 1 item), the cluster lag "expected < 10" has no source basis (queues of 64 per writer), and the unit physical bytes were not predicted. **Amended** A3, A5 (bands in bytes and items, with allowances). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Missing: the race in which a writer's `freeSpace` lowers `usedSize` before the prefetch thread's next check (the check runs only after a successful `offer`, which for a full queue returns after that writer's `doDrain`, `freeSpace` included) — prefetch would stop late or never. **Amended** A3 (unit: the filed overshoot row) and A5 (cluster rows added), with verdict words. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | The WARN "Interrupting prefetch for file …" is the false branch of the check itself (`HFilePreadReader.java:109-115`); counted per arm (unit, by file path; cluster, RS log). |
| B. Logic | alternative explanations and their controls | Met | C-fit/C1 (limit not binding: whole file cached), C-inmem/C2 (check bypassed: prefetch passes the stop point); dropped inserts ruled out by `failedInserts`/`blockCacheFailedInsertionCount` = 0; B0 allowance for other tables. A3 notes that the bypass control separates the check from `freeSpace` by blocks inserted and evicted, not by a higher HWM. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2a `mvn install` and B3a's full build would overwrite the node's shared `~/.m2`; `start-hbase.sh`/`jps`; restart of the RS only; when to set C2's IN_MEMORY. **Amended** A1, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | The 1.6 GB region would split at 256 MiB; `D` "≈ 23,800" not pinned; JMX `l2CacheSize` refreshes only every ~10 s; no client traffic stated as a rule. **Amended** A4 (`DisabledRegionSplitPolicy`, `D` from `hbase hfile -h`, readiness from JMX `regionCount`, stop condition). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution (`run1/unit/unit-run-precheck.log`, `run1/cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 135 MB file, sparse caches ≤ 256 MB; cluster 1.6 GB HFile + WAL ≈ 3.5 GB and a sparse cache ≤ 2 GB on 687 GB free `/mydata`; three 2 GB JVMs on 125 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BucketCache.java:2556-2563` (the check), `:1044-1049` (`acceptableSize`), `:555-632` (`cacheBlockWithWait*`, wait only with `cacheOnly` and waittime > 0), `:1441-1555` (`doDrain`, `freeSpace` at `:1551`), `:1139-1310` (`freeSpace`), `:2148-2190` (`writeToCache`); `BucketAllocator.java:323-341, 456-469`; `HFilePreadReader.java:47-155`; `HFileReaderImpl.java:1413-1460`; `CombinedBlockCache.java:71-79, 470-477`; `BlockCacheUtil.java:276-293`; `FileIOEngine.java:58-107, 209-220`; `MetricsRegionServerWrapperImpl.java:355-369`. All as cited. |

**Retained copies and noise counted before the freeze (A3, A5).** Unit: one contiguous write per allocated slot (33 + 66,368 B
block buffer without checksum + 13 B metadata = 66,414 B → 17 pages = 69,632 B), no persistence file and no cache-time prefix,
freed slots keep their pages, + 64 KiB for ext4 extent-tree blocks (one extent per slot); last block 16,638 B → 5 pages.
Cluster: the same per slot (TestTable cached length 65,536–73,728 B → 17 pages), `B0` ≤ 20 items of hbase:meta/namespace blocks,
lag ≤ 384 items (3 writers × (64 queued + 64 in a batch)), + 1 MiB extent-tree allowance; index and bloom blocks go to L1 (heap).
The JMX `l2CacheSize` HWM, final `usedSize`, eviction counts and failed insertions recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build; `hbase-daemon.sh` start/stop with pid waits; non-default ports | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails |
| R2 (A2) | Ordered probe with a discarded warm-up; cache-file physical bytes; validity fields; bounded waits; bands judged by `analyze.py` | Applied 2026-12-08 | Real resource (group A); method lessons |
| R3 (A3) | Unit bands in items and bytes with allowances; C-inmem HWM corrected from source and made recorded-only; verdict words | Applied 2026-12-08 | Last-batch lesson: count every copy, state every allowance; the filed C-inmem HWM was wrong by source |
| R4 (A4) | `DisabledRegionSplitPolicy`, `hbase.wal.provider=filesystem`; full restart per arm; C2's IN_MEMORY set at the end of C1; exact `D`; no client traffic; 1-s sampler; stop condition; O1 not run | Applied 2026-12-08 | One HFile; cold cache per arm; no other consumers (A4 of section A) |
| R5 (A5) | Cluster bands (lag 384 from source, B0 20, + 1 MiB); JMX HWM recorded only; late-stop and never-stop rows; verdict words | Applied 2026-12-08 | The filed lag "< 10" had no source basis; the race outcome had no row |
| R6 | B2f's C-inmem HWM "≈ T"; B3f's "L expected < 10"; B2a/B3a build commands | Left for stage 3 (recorded in A1–A5 and section D) | Wording of the stage-3 design; the run uses A1–A5 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o40 throughout (`jingsong-hbase-s4 o40 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire and every daemon |
| Ant (`ant -version`) | n/a (HBase: Maven 3.6.3, online, `-Dhadoop.profile=3.0`) |
| Local source copy | `/mydata/jingsong-s4-hbase/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize-run1/src`, from the repository's `systems/hbase/source/` (rel/2.6.7) with `copy-source.sh` (`run1/copy-source.log`); the distribution copy is of the node's build `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3.4.3, built 2026-12-07). |
| Case-file commit / harness commit | case file at `289776589` (repository HEAD `83b1e202d`); harness uncommitted (md5 in `run1/FREEZE.txt`) |
| Storage for node data | `/mydata` on `pc99`, ext4 (`/dev/mapper/emulab-node4--bs`, 753 GB, 687 GB free); sparse check `truncate -s 1G` → `du` 0 (`run1/cluster/cluster-run-precheck.log`) |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize-run1/` — kept after trimming: harness, conf, gzip'd daemon and surefire logs, readings; source copy, distribution copy, HBase data/WAL/ZK, cache files and test data deleted; **3.1 MB**, nothing running (no java process, no listener on 2181/2191/16000–16030/16101–16131) |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | Run 1, unit, attempt 1 (09:49:46–09:50:19 MST) | B2e as amended A2 (point 3, the probe's file walk) | 6 errors, no `O40U RESULT` line: the walk called `BlockCacheUtil.getBlockForCaching` on the block `readBlock` returned, which is already the cached form (`bytesPerChecksum` 0) → `ArithmeticException: / by zero` in `ChecksumUtil.numChunks`, after each arm's prefetch and before its reading was printed (`run1/unit-attempt1/org.apache.hadoop.hbase.io.hfile.TestPrefetchCapacityBound.txt`) | Take the serialized length from that block (`getSerializedLength()`); amendment **A6** (dated, after A2). Predictions, bands and verdict words unchanged; no reading had been printed or looked at | Unit tier restarted from its beginning, 2026-12-08 11:51 EST | uncommitted (A6 in `case-amended.md`; sha256 `c7e9c3d3…` in `run1/FREEZE.txt`) |

## 4. Run 1

**Scope:** both tiers as amended. Unit: warm-up (discarded), U1, U2, U3, C-fit, C-inmem in one surefire JVM. Cluster: load,
then R1, R2, R3, C1, C2 (O1 not run, A4). **Command logs:** `hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous/run1/unit/unit-run-run.log`,
`run1/cluster/cluster-run-all.log`; band checks `run1/unit/analyze-unit.txt`, `run1/cluster/analyze-cluster.txt`.

### 4.1 Readings

**Unit tier** (surefire 6 run, 0 failures, 0 errors, 0 skipped, 32.0 s: `run1/unit/org.apache.hadoop.hbase.io.hfile.TestPrefetchCapacityBound.txt`;
every `O40U` line in `run1/unit/lines-TestPrefetchCapacityBound.txt`; all 48 frozen checks met, `run1/unit/analyze-unit.txt`).
I = 73,728 B; P = 69,632 B per slot.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Validity, every arm | T and A as B2c (66,945,024 / 63,597,772; 66,945,024 / 33,472,512; 33,325,056 / 31,658,802; 268,369,920 / 254,951,424); 2,032 data blocks, 0 other; b = 66,421, cached length 66,414; `failedInserts` 0, `allocFail` 0; time-0 physical 0 B (sparse) | `run1/unit/lines-TestPrefetchCapacityBound.txt` |
| U1 64 MB / 0.95 (n_stop 862) | **inserted 863**; HWM 63,627,264 (863.0 items, < T); WARN 1; `fullyCached` 0; physical **60,104,704** (863 slots + 12 KiB); recorded: final 761 items, 102 evicted, 1 `freeSpace` run | same; `run1/unit/warn-interrupting.txt` |
| U2 64 MB / 0.50 (n_stop 454) | **inserted 455**; HWM 33,546,240 (455.0); WARN 1; `fullyCached` 0; physical **31,690,752**; recorded: final 403 items, 52 evicted, 1 run | same |
| U3 32 MB / 0.95 (n_stop 429) | **inserted 430**; HWM 31,703,040 (430.0); WARN 1; `fullyCached` 0; physical **29,949,952**; recorded: final 380 items, 50 evicted, 1 run | same |
| C-fit 256 MB (control) | inserted 2,032 = all data blocks; WARN 0; `fullyCached` 1; evicted 0; physical **141,475,840** (2,031·P + 20,480 + 32 KiB); HWM 149,815,296 | same |
| C-inmem 64 MB, IN_MEMORY (control) | inserted 2,032; WARN 0; evicted 1,224 (≥ 1,124); recorded: HWM 63,627,264 (863 items, = U1), 12 `freeSpace` runs, physical 60,104,704 (= U1) | same |
| Recorded only | `Free started because "Used=…"` 15 lines (3 in U1–U3, each 1–4 ms after that arm's WARN; 12 in C-inmem); prefetch took 1.1–1.7 s per arm | `run1/unit/free-started.txt`, `run1/unit/warn-interrupting.txt` |

**Cluster tier** (all 33 frozen checks met, `run1/cluster/analyze-cluster.txt`). Load: PE sequentialWrite 1,500,000 rows in
30.3 s, one major-compacted HFile of 1,586,334,486 B, `hbase hfile -h`: **D = 23,810** DATA, 9 LEAF_INDEX, 13 BLOOM_CHUNK blocks
(`run1/cluster/load/`). inserted = final `l2CacheCount + l2CacheEvictionCount`.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 512 MB / 0.95 | R1 (k = 6,916) | `Cache totalSize=` / apparent | 536,739,840 (1,820 buckets) / 536,870,912 | `run1/cluster/R1/cache-init-lines.txt`, `R1/stat-final.txt` |
| 512 MB / 0.95 | R1 | WARN / inserted / physical | **1** (16:59:24.256 UTC, 2.0 s after the region opened; block offset 460,074,385 = TestTable data block **6,916**) / **6,919** (6,109 + 810 evicted; B0 = 3) / **481,611,776** | `R1/warn-interrupting.txt`, `R1/reading-final.txt`, `R1/rs-region-open.txt`, `load/hfile-blocks.tsv` |
| 1024 MB / 0.95 | R2 (k = 13,832) | totalSize / WARN / inserted / physical | 1,073,479,680 / **1** (17:01:27.272 UTC; data block **13,942**, 110 past k) / **13,946** (12,211 + 1,735) / **970,563,584** | `R2/…` |
| 1024 MB / 0.50 | R3 (k = 7,280) | totalSize / WARN / inserted / physical | 1,073,479,680 / **1** (17:03:16.191 UTC; data block **7,281**) / **7,284** (6,473 + 811) / **506,961,920** | `R3/…` |
| 2048 MB / 0.95 | C1 (control) | totalSize / WARN / inserted / evicted / physical | 2,147,254,272 / **0** / **23,814** (= D + 4) / **0** / **1,658,363,904** | `C1/…` |
| 512 MB / 0.95, IN_MEMORY | C2 (control) | totalSize / WARN / inserted / evicted | 536,739,840 / **0** / **23,813** / **17,361** (≥ 16,530); recorded: final 6,452 items, physical 493,301,760 | `C2/…`, `C1/describe-after-alter.out` |
| all | all | recorded only | `blockCacheFailedInsertionCount` 0 in every arm; physical flat from the first post-stop sample to the end (1-s `stat`); JMX `l2CacheSize` max 450.4 / 900.3 / 477.2 MB (10-s refresh missed the pre-`freeSpace` peak); no RS ERROR line | `*/samples.tsv`, `*/reading-final.txt`, `run1/cluster/cluster-run-all.log` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 6/0/0/0 and all 25 validity checks met (T, A, 2,032 data blocks, b = 66,421, no dropped insert,
   sparse file at time 0) [observed: `run1/unit/analyze-unit.txt`]. Cluster: one HFile and D = 23,810, inside (14,300, 27,600)
   [observed: `run1/cluster/load/store-files.txt`, `load/hfile-block-counts.txt`]; every `Cache totalSize=` and apparent size as
   B3c [observed: `*/cache-init-lines.txt`, `*/stat-final.txt`]; three regions and no client traffic [observed:
   `cluster-run-all.log`]; no failed insertion [observed: `*/reading-final.txt`]. The limit was reached in every capped arm
   (WARN). Valid.
2. **Readings.** (a) The cluster stop lag was 0 / 110 / 1 items (R1 / R2 / R3: the failing block was data block 6,916, 13,942,
   7,281) [observed: `*/warn-interrupting.txt` offsets against `load/hfile-blocks.tsv`] — inside the 384 of A5; the filed
   "expected < 10" would have missed R2. (b) Each capped arm ran one `freeSpace` round after the stop (unit: one `Used=` line,
   1–4 ms after the WARN; cluster: 810 / 1,735 / 811 evicted ≈ ((1 − minfactor)·items − free items)·1.1: 804 / 1,727 / 805) [observed: `run1/unit/free-started.txt`,
   `*/reading-final.txt`; inferred: `freeSpace` arithmetic, `BucketCache.java:1110-1131`]. (c) R2's physical is 13,938.4 slots
   for 13,946 inserted: after that `freeSpace`, the last in-flight blocks reused freed slots [inferred: allocator LIFO free
   list; inside the A5 band]. (d) The JMX `l2CacheSize` HWM missed the short pre-`freeSpace` peak (recorded only, A5).
3. **Matched row.** Unit: B2g row 1 ("U1–U3 match the table (inserted within n_stop … n_stop+2, WARN once, not fully
   cached)"): 863 / 455 / 430 inserted, WARN 1 each, `fullyCached` 0, HWM and physical in band; controls as B2h (C-fit 2,032
   cached and fully cached; C-inmem 2,032 inserted, 1,224 evicted, no WARN) → A3 **Confirmed — caps**. Cluster: B3g row 1
   ("R1–R3 HWM within [A − 1 item, A + L items], WARN once, ratios as predicted", read through A5's inserted and physical
   bands): 6,919 / 13,946 / 7,284 inserted, physical 481.6 / 970.6 / 507.0 MB, WARN 1 each; C1 23,814 cached, 0 evicted, no
   WARN; C2 23,813 inserted, 17,361 evicted, no WARN → A5 **Confirmed — caps** [observed: `analyze-unit.txt`, `analyze-cluster.txt`].
4. **Excluded rows.** Refuted rows: prefetch reaching the file's block count without the WARN — U1–U3 stopped at 430–863 of
   2,032 and R1–R3 at 6,919–13,946 of 23,810, each with one WARN; U2 ≈ U1 or U3 ≈ U1 (factor or size does not govern) — 455 and
   430 against 863; R3 ≈ R2 or R2 ≈ R1 — 7,284 against 13,946, 13,946 against 6,919. Overshoot / late-stop rows (A3, A5) —
   every inserted count within n_stop + 2 (unit) and k + 404 (cluster), one `freeSpace` round. Not confirmed rows: C-fit / C1
   not fully cached — 2,032 and 23,814 cached; C-inmem / C2 stopping with a WARN — none, all blocks inserted. Invalid row: a
   non-sparse cache file — time-0 physical 0 (unit), `du` 0 for a 1 GiB truncate and physical ≪ apparent (cluster).
5. **Observed vs. inferred.** The verdict rests on observed readings (counts, WARN lines, `stat`). Inferred: (i) that the WARN
   is this check's false branch — it is the only producer of "Interrupting prefetch" (`HFilePreadReader.java:109-115`);
   (ii) that the stop point equals the first block with `usedSize + b ≥ A`: the unit inserted counts are exactly n_stop + 1 and
   the cluster's WARN blocks are k + 0 / 110 / 1, which needs `usedSize` to count about k items at the failing check.
6. **Deviations and gaps.** One runbook defect (A6), fixed before any reading; otherwise none from the frozen runbook. O1 was
   not run (optional). The JMX HWM of `l2CacheSize` is too coarse to show the peak (recorded only by design); the physical file
   bytes and the final counts carry the cluster bands. The race of A5 (a writer's `freeSpace` lowering `usedSize` before the
   check sees it) did not occur in these runs; it was neither provoked nor excluded in general.
7. **Core question.** Prefetch-driven cache usage follows the constraint and is capped by this check: the blocks prefetch
   cached, and the cache file's disk bytes, stopped at the item count `acceptableSize()` allows — 863 / 455 / 430 (unit) and
   6,919 / 13,946 / 7,284 (cluster) — scaling with `hbase.bucketcache.size` (×2 from R1 to R2) and with `acceptfactor` (×0.53
   from R2 to R3) (parts 1, 3); the disallow branch fired once per arm (WARN); with the limit out of reach the same file was
   cached whole, and with the check bypassed prefetch went through the whole file and evicted instead (parts 3, 4).

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 (with A3/A5 bands) — **confirmed** (both tiers Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.hbase.io.hfile.TestPrefetchCapacityBound.txt` (6/0/0/0), the `O40U RESULT` lines (phys0 0, failedInserts 0, dataBlocks 2032), `run1/cluster/load/hfile-block-counts.txt` (DATA 23810), `load/store-files.txt` (TOTAL 1), `*/cache-init-lines.txt`. |
| 2. Readings | yes | WARN offsets 460,074,385 / 928,479,123 / 484,484,596 counted against `load/hfile-blocks.tsv` (6,916 / 13,942 / 7,281 DATA blocks at or before); `R2/samples.tsv` physical flat at 970,563,584 from epoch 1796749287.6. |
| 3. Matched row | yes | `analyze-unit.txt` "48 checks, 48 met", `analyze-cluster.txt` "33 checks, 33 met"; R1 inserted rechecked by hand from `R1/reading-final.txt` (6,109 + 810). |
| 4. Excluded rows | yes | No arm with a WARN count other than predicted (`run1/unit/warn-interrupting.txt` 3 lines, one per u1/u2/u3 path; `C1/`, `C2/warn-interrupting.txt` empty). |
| 5. Observed vs. inferred | yes | Inference (i) re-checked: `grep -rn "Interrupting prefetch"` in `hbase-server/src/main` finds only `HFilePreadReader.java:111`. (ii) holds by the counts in part 2. |
| 6. Deviations and gaps | yes | `FREEZE.txt` md5 before and after A6 = the harness used; `case-amended.FROZEN.md` = frozen sha256; attempt 1 printed no `O40U RESULT` line (`run1/unit-attempt1/`). |
| 7. Core question | yes | The steps follow B1: stop at `acceptableSize`, both knobs move it, WARN present, controls behave. |

### 5.2 Run 2?

**No** — 2026-12-08. Both tiers met every frozen band with direct observations (counts, WARN lines, file `stat`); the two
inferences are checked against source and counts in §5.1; nothing refutes the case or confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested (B1):** with prefetch-on-open as the only thing filling the BucketCache, cached bytes (`usedSize`) stop at the
first item count n with n·I + b ≥ floor(totalSize × acceptfactor), plus at most the writer-queue lag; usage scales with
`hbase.bucketcache.size` and `acceptfactor`, never reaches totalSize, and the file is not marked fully cached; for the `file:`
engine the cache file's allocated disk blocks follow the same count.

| Tier | Verdict (the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1; A3: 48/48 checks) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1; A5: 33/33 checks) | caps | run 1 + self-check | 2026-12-08 |

**Outcome class reason (one line):** estimate positive and both tiers settle `caps`: prefetch stopped with the WARN at the
`acceptableSize` item count (unit 863/455/430, cluster 6,919/13,946/7,284 blocks; 481.6/970.6/507.0 MB on disk), following
size and factor, while the same file was cached whole when the limit did not bind.

**Positive control:** not required (positive estimate); run anyway: C-fit / C1 cached the whole file (2,032 / 23,814 blocks,
0 evictions, no WARN).

**Retry:** none (strong class, no design defect in the verdict; A6 was fixed before any reading).

**Owner call.** The IN_MEMORY controls show that **the check does not set the peak occupancy**: with it bypassed, `freeSpace`
(called from `doDrain` at the same `acceptableSize()`) held usage at the same level — unit C-inmem HWM 863 items and physical
60,104,704 B, identical to U1; cluster C2 final 6,452 items and 493.3 MB on disk vs R1's 6,109 items and 481.6 MB. What the
check caps is how much prefetch writes into the cache (863 vs 2,032 blocks; 6,919 vs 23,813, with 17,361 evictions). Filed as
`caps` because the claim (prefetch stops at the knob-derived bound) held and usage follows the constraint; the owner may decide
whether a check whose resource ceiling is duplicated by `freeSpace` at the same bound should count as a cap of the resource or
only of prefetch I/O and cache churn (the class would not change to a negative: `hbase.bucketcache.size × acceptfactor` caps
the bytes either way).

**Findings beyond the verdict (doc candidates; check JIRA first).**
- A race traced in source (A5) was not observed: the prefetch thread reads `usedSize` only after a successful `offer`, and a
  full writer queue is drained only after that writer's `doDrain`, which ends with `freeSpace` when `usedSize > acceptableSize()`;
  with a slower writer (fsync per batch on a slow disk) the check could see the lowered value and prefetch would continue into a
  `freeSpace` saw-tooth. Here prefetch stopped at the first crossing in all arms (lag 0–110 items).
- The cluster lag (110 items at 1024 MB) is ten times the stage-3 expectation (< 10); the writer queues (3 × 64) are the source.
- The WARN says the block "doesn't fit in the available cache space" when usage reaches `acceptfactor` (95 % by default) of
  the cache, not its capacity; with `acceptfactor` 0.50 prefetch stops at half the cache (R3: 7,284 of 14,560 items).

**Feedback filed:** case file section D (in `case-amended.md` for the coordinator to file), with this results path, the two
verdicts, the class and the amendments A1–A6; no section of the claim amended.
