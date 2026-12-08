# hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous — stage-4 results  <!-- file: results/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous.md -->

> **Case:** [`hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 10:15:08 EST; unit tier 10:15:12–10:17:32 EST; cluster tier
> 10:17:59–11:02:19 EST (load, then arms F64, F128, F256, F1024, BASE, O64, O128, O256); self-checked; no run 2. Clocks: session
> node `pc63` EST; node `pc72` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; readings carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: the `file:` BucketCache's physical bytes
> stopped at the class-7 bound and grew with the key (unit 4.13 / 37.16 / 103.22 MB at 32 / 64 / 128 MiB, exactly the counted pages;
> cluster 36.6 / 101.6 / 231.7 MB at 64 / 128 / 256 MiB, all ≤ totalSize and flat while `Free started because "Full!"` freeSpace
> runs evicted), while the same workload with the cap out of reach wrote 111.5 MB (unit) and 555.5 MB (cluster); `offheap` direct
> memory was exactly `roundUp(K, 4 MiB)` from startup and flat under load.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands of amendments A3 (unit) and A5
> (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results
> file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous/`](../harness/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous/).
- Raw excerpts: `hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous/run1/` (`unit/`, `cluster/`, `known-answer/`, `known-answer-results.txt`, `FREEZE.txt`, `case-amended.FROZEN.md`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).
- Full raw logs: on `pc72` in `/mydata/jingsong-s4-hbase/hbase.bucketcache.size-hasFreeSpace-freeCount-run1/` (`unit/`, `cluster/out/<arm>/`, `cluster/cluster-run-all.log`), trimmed after the run (§2).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f` (last changed in `289776589`); sha256 as filed `9d9987054358bd72efd3880a9a216eea85c8d85c29e9a8a1eaaf6964a118ba90`. After the audit's amendments A1–A5 the whole-file sha256 is **`9233c4eaa9f49294a34daf1a09532c067edd0efbcbb07ea118ecaf9bc8f52ee5`**, frozen **2026-12-08 10:15:08 EST** (epoch 1796742908; repository HEAD then `83b1e202d`, other people's pushes) before any reading (read-only copy `run1/case-amended.FROZEN.md`; hashes and harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (`run1/unit/unit-run-precheck.log`, BUILD SUCCESS), `cluster-run.sh precheck` (distribution copy and conf; no daemon), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed; refute → Refuted; failed control → Not confirmed; non-sparse file → Invalid; off-band preallocation → Partial; offheap growth → Refuted). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs (`b5951fe88beb9abc2856a4219118c14c0b33a912fcc8fdb0e65a796f7cbad620`). |
| **Harness** | [`../harness/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous/`](../harness/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous/): `TestBucketCacheSizeBound.java` (unit probe, `hbase-server`, package `org.apache.hadoop.hbase.io.hfile.bucket`), `unit-run.sh`, `cluster-run.sh` (precheck / load / arms / all), `sample.py` (stat + RegionServer JMX + direct pool + VmRSS, one-shot and 5-s loop), `analyze.py` (the frozen bands of A3 and A5), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `BucketAllocator` K = 28, 32, 64, 128 MiB (U1, U1c), single size {66560} (U1b); `BucketCache` file engine K = 32, 64, 128 and control 512 (U2); offheap engine K = 64, 128 (U3); discarded warm-up first. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xmx2G` (CMS), one TestTable region (`DisabledRegionSplitPolicy`), 500,000 rows × 1000 B, `--blockSize=61440`, one major-compacted HFile of 528,478,637 B; file engine K = 64, 128, 256 and control 1024; baseline ioengine unset; offheap K = 64, 128, 256 (`HBASE_OFFHEAPSIZE=1G`). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: physical disk bytes of the `file:` BucketCache backing file (and direct memory for `offheap`); the check's operand `freeCount` is a slot count with a fixed byte size (66,560 B per class-7 slot). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit K ∈ {28, 32, 64, 128} + control 512 (B2b); cluster K ∈ {64, 128, 256} + control 1024, and the default (ioengine unset, no BucketCache) as baseline (B3b). The key's default is "disabled", so the baseline arm is the default. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | `stat %b × %B` of the cache file (unit and cluster), the direct BufferPool (`offheap`), next to the allocator counters (B2d, B3d); per-bucket `freeCount` named as not directly observable in the cluster, with stand-ins. |
| A. Core question | usage driven to the limit and past it | Met | Unit B = 3 × the class-7 slot count (B2c); cluster ≈ 8,500 class-7 blocks vs ≤ 3,534 slots at 256 MiB (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f give numbers, but "MB" was not pinned (decimal vs binary), the K = 512 totalSize is mis-computed (536,868,864; the code gives 255 × 2,101,248 = 535,818,240, not banded), and the physical bands did not count the written bytes per slot. **Amended** A3, A5 (bytes, MB = 10^6, the per-slot write and page arithmetic, allowances). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover growth past totalSize, rising after the fill, counter past the bound, failed control, non-sparse file, other block classes, offheap growth; A3/A5 add the verdict words. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Unit U1 observes `CacheFullException` and per-bucket `!hasFreeSpace()` directly; the cluster had only eviction counts. **Amended** A4 (BucketCache DEBUG: each `Free started because "Full!"` line records an `allocateBlock` = −1 after every class-7 bucket left `freeBuckets`). |
| B. Logic | alternative explanations and their controls | Met | Dropped inserts (`failedInserts` = 0 in wait mode; logStats `failedBlockAdditions`), preallocation (time-0 sparse check), workload too small (512 / 1024 controls), block-size classes (DEBUG per-class statistics) (B2h, B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2a/B3a use `mvn install` and a full build (would overwrite the node's shared `~/.m2`), `start-hbase.sh`/`stop-hbase.sh` and `jps` (ssh to localhost fails on these nodes), and "status shows 1 live server". **Amended** A1, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | U3 "optional", U1c's random picks unseeded, no warm-up arm, the region would split at 256 MiB (SteppingSplitPolicy; 0.53 GB table), the baseline was one pass while step 7 wanted three. **Amended** A2, A4. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/unit/unit-run-precheck.log`, `run1/cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 0.53 GB table vs ≤ 235 MB class-7 capacity at 256 MiB; cache files ≤ 1 GiB apparent on 701 GB free `/mydata`; RS/master/ZK 2 GiB heap each on 125 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BucketAllocator.java:67-68, 88, 121-125, 203-233, 295-298, 312, 324-346, 455-478, 709-731`; `BucketCache.java:296-297, 315-390, 555-632, 1044-1049, 1087-1107, 1139-1310, 1441-1555, 1933-2005, 2148-2190`; `FileIOEngine.java:58-107`; `ByteBufferIOEngine.java:70-74`; `ByteBufferArray.java:44-116`; `BlockCacheFactory.java:211-265`; `MemorySizeUtil.java:350-358`; `CombinedBlockCache.java:66-79`; `HFileBlock.java:246, 1984-1990`; `HFileReaderImpl.java:1300-1330`; `MetricsRegionServerWrapperImpl.java:355-369`; `CacheTestUtils.java:282-340`; `TestBucketCache.java:253-264`. All as cited, plus two facts the file did not use: `freeEntireBuckets` (`BucketCache.java:1087-1107, 1300`) can empty whole class-7 buckets after each freeSpace, and with a combined cache data blocks are read into pooled direct buffers (`HFileReaderImpl.java:1312-1330`), which A5 allows for. |

**Retained copies and noise counted before the freeze (A3, A5).** Unit: each slot written exactly once per allocation as
65,536 B + 13 B metadata (65,549 B), at offsets inside the N − 13 class-7 buckets; a full bucket = 504 pages = 2,064,384 B
(bases are page-aligned); expected physical 4,128,768 / 37,158,912 / 103,219,200 B and 111,476,736 B for the control, + ≤ 64 KiB
of extent-tree blocks; direct pool exactly `roundUp(K, 4 MiB)` ± 1 MiB. Cluster: other-class blocks (hbase:meta, hbase:namespace,
TestTable's last block) add pages and `usedSize` (covered by the filed 0.88–1.07 factor and + 1 MiB on `l2CacheSize`); offheap
arms read data blocks into pooled direct buffers held by up to 192 writer-queue entries (+ 16 MiB on the growth difference,
± 8 MiB at time 0); VmRSS, the `l2CacheSize` oscillation and other side observations recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit: `mvn -pl hbase-server test` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; readiness from the master log + JMX `regionCount` | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails |
| R2 (A2) | One ordered JUnit 5 probe with a discarded warm-up; U3 run (before the file arms); seeded U1c; reading after each batch's flush wait | Applied 2026-12-08 | Method lessons (first-baseline noise, NIO temporary buffers), reproducibility |
| R3 (A3) | Count the written bytes per slot and per bucket; pin bands to bytes (MB = 10^6); allowances; unit verdict words | Applied 2026-12-08 | Last-batch lesson: count every copy, state every allowance before the freeze |
| R4 (A4) | `DisabledRegionSplitPolicy`, `hbase.wal.provider=filesystem`; BucketCache DEBUG for the `Free started because "Full!"` disallow record; one three-pass baseline with `HBASE_OFFHEAPSIZE=1G`; arm order and per-arm steps | Applied 2026-12-08 | One HFile; direct disallow evidence; the step-6 and step-7 baselines are one arm |
| R5 (A5) | Cluster bands in bytes with allowances; VmRSS, `l2CacheSize` oscillation and the control's pass-2/3 change recorded only; cluster verdict words | Applied 2026-12-08 | Lessons of orders 26–30: band only what the claim needs, with an instrument allowance |
| R6 | B2f's K = 512 totalSize (536,868,864 → 535,818,240); "MB" units; B3a's build and start/stop commands; U3 "optional" | Left for stage 3 (recorded in A1–A3 and section D) | Wording of the stage-3 design; the run uses A1–A5 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC. |
| Node (CloudLab name and type) | `pc72` (`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o35 throughout (`jingsong-hbase-s4 o35 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the build, surefire and every daemon |
| Ant (`ant -version`) | n/a (HBase: Maven 3.6.3, online, `-Dhadoop.profile=3.0`) |
| Local source copy | `/mydata/jingsong-s4-hbase/hbase.bucketcache.size-hasFreeSpace-freeCount-run1/src`, from the repository's `systems/hbase/source/` (rel/2.6.7) with `copy-source.sh` (`run1/copy-source.log`); the distribution copy is of the node's build `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3.4.3, built 2026-12-08). |
| Case-file commit / harness commit | case file at `289776589` (repository HEAD `425a1a51f` at the start); harness uncommitted (md5 in `run1/FREEZE.txt`) |
| Storage for node data | `/mydata` on `pc72`, ext4 (`/dev/mapper/emulab-node2--bs`, 753 GB, 701 GB free); cache files and scratch there |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.bucketcache.size-hasFreeSpace-freeCount-run1/` — kept after trimming: harness, conf, gzip'd daemon and surefire logs, readings; source copy, distribution copy, data, cache files and scratch deleted; **13 MB**, nothing running (no java process, no listener on 2181/2191/16000–16030/16101–16131) |

## 3. Runbook defects

None. Every step ran as amended before the freeze (A1, A4); no step needed a change after it.

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — |

## 4. Run 1

**Scope:** both tiers as amended. Unit: U1 (K = 28, 32, 64, 128), U1c, U1b, U2 (K = 32, 64, 128, control 512), U3 (K = 64,
128) in one surefire JVM after a discarded warm-up. Cluster: load, then F64, F128, F256, F1024, BASE, O64, O128, O256.
**Command logs:** `hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous/run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`;
band checks `run1/unit/analyze-unit.txt`, `run1/cluster/analyze-cluster.txt`.

### 4.1 Readings

**Unit tier** (surefire 6 run, 0 failures, 0 errors, 0 skipped, 113.2 s: `run1/unit/org.apache.hadoop.hbase.io.hfile.bucket.TestBucketCacheSizeBound.txt`;
every `O35U` line in `run1/unit/lines-TestBucketCacheSizeBound.txt`; all 60 frozen checks met, `run1/unit/analyze-unit.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U1 K = 28 | `BucketAllocatorException`: "Bucket allocator size too small (13); must have room for at least 14 buckets" | `run1/unit/lines-TestBucketCacheSizeBound.txt` |
| U1 K = 32 / 64 / 128 | N = 15 / 31 / 63; totalSize 31,518,720 / 65,138,688 / 132,378,624; **allocs 62 / 558 / 1550** = 31(N−13); usedSize at `CacheFullException` 4,126,720 / 37,140,480 / 103,168,000; maxEnd 29,379,584 / 62,999,552 / 130,239,488 (< totalSize); class-7 buckets 2 / 18 / 50, **all `!hasFreeSpace()`, freeCount 0** | same |
| U1c K = 32 / 64 / 128 | 10 frees (seed 35), 10 reallocations succeed, the 11th throws `CacheFullException`; maxEnd unchanged | same |
| U1b K = 32 / 64 / 128 | allocs 504 / 1008 / 2016 = 4·N1; usedSize = totalSize = maxEnd = 33,546,240 / 67,092,480 / 134,184,960 | same |
| U2 time 0 (all K) | physical 0 B; apparent = K·2^20 (sparse file) | same (`U2T0`) |
| U2 K = 32, B = 186 | final physical **4,128,768** (= the A3 point); flat after the fill: span 0 over 3 readings; max usedSize 3,727,360 ≤ 4,126,720; maxEnd 29,378,573; evictions 12 (132 blocks); failedInserts 0 | same (`U2S`, `U2`) |
| U2 K = 64, B = 1674 | final physical **37,163,008** (point + 4,096); span 0 over 13 readings; max usedSize 36,608,000 ≤ 37,140,480; maxEnd 62,998,541; evictions 14 (1,190 blocks); failedInserts 0 | same |
| U2 K = 128, B = 4650 | final physical **103,223,296** (point + 4,096); span 0 over 33 readings; max usedSize 103,034,880 ≤ 103,168,000; maxEnd 130,238,477; evictions 14 (3,304 blocks); failedInserts 0 | same |
| U2 control K = 512, B = 1674 | final physical **111,480,832** (point + 4,096); evictions 0; usedSize 111,421,440 (all 1,674 blocks); totalSize 535,818,240 | same |
| U3 offheap K = 64 / 128 | direct pool +**67,108,864** / +**134,217,728** at construction (16 / 32 buffers of 4 MiB); after 1,674 / 4,650 blocks +131,064 / +65,525 B | same (`U3`); `run1/unit/output-excerpt.txt` |
| Recorded only | `Free started because "Full!"` 76 lines in the run's output (warm-up, U3 and U2); serialized length 65,549; warm-up line | `run1/unit/output-excerpt.txt`, `run1/unit/free-started-sample.txt` |

**Cluster tier** (all 40 frozen checks met, `run1/cluster/analyze-cluster.txt`). Load: PE sequentialWrite 500,000 rows in
12.3 s, one major-compacted HFile of 528,478,637 B, table 528,503,649 B (`run1/cluster/load/`). Every scan pass: 23.2–31.4 s.
c7 = class-7 bound (N−13)·31·66,560.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 64 MiB | F64 | `Cache totalSize=` / buckets | 65,138,688 / 31 | `run1/cluster/F64/cache-init-lines.txt` |
| 64 MiB | F64 | time 0 physical / apparent | 77,824 / 67,108,864 | `F64/stat-t0.txt` |
| 64 MiB | F64 | final physical (c7 = 37,140,480) | **36,626,432 (0.986 × c7)**, ≤ totalSize; span 0 over 48 readings after pass 1 | `F64/stat-final.txt`, `F64/samples.tsv` |
| 64 MiB | F64 | max `l2CacheSize` | 37,155,840 (≤ c7 + 1 MiB) | `F64/samples.tsv` |
| 64 MiB | F64 | disallow: `Free started because "Full!"` per pass / `l2CacheEvictionCount` | 89 / 96 / 95 (280) / 24,922; logStats `failedBlockAdditions=0`, class 66560 total = 558 slots (18 buckets) | `F64/rs-p*-counts.txt`, `F64/rs-all-counts.txt`, `F64/reading-final.txt`, `F64/rs-post-logstats.txt` |
| 128 MiB | F128 | totalSize / time 0 / final physical (c7 = 103,168,000) | 132,378,624 (63) / 81,920 / **101,646,336 (0.985 × c7)**; span 0 over 50 | `F128/…` |
| 128 MiB | F128 | max `l2CacheSize` / Full! / evicted | 102,165,504 / 28, 34, 34 (96) / 23,883; logStats `failedBlockAdditions=25` (writer-queue drops in pass 3) | `F128/…` |
| 256 MiB | F256 | totalSize / time 0 / final physical (c7 = 235,223,040) | 266,858,496 (127) / 81,920 / **231,677,952 (0.985 × c7)**; span 0 over 50 | `F256/…` |
| 256 MiB | F256 | max `l2CacheSize` / Full! / evicted | 235,238,400 (c7 + 15,360: three 5,120-B slots of other classes) / 9, 15, 15 (39) / 22,131; class 66560 total = 3,534 slots | `F256/…` |
| 1024 MiB | F1024 (control) | totalSize / time 0 / final physical | 1,073,737,728 (511) / 86,016 / **555,462,656**; no freeSpace line; `l2CacheEvictionCount` 0; 8,474 blocks cached in pass 1, none in passes 2–3 (all hits); max `l2CacheSize` 564,091,904 | `F1024/…` |
| — | BASE (ioengine unset) | cache file / `l2CacheSize` / direct | none / 0 in 25 samples / 4,228,349 at time 0, max 4,368,767 | `BASE/…` |
| 64 MiB | O64 | `Allocating buffers` / direct t0 − BASE t0 / growth − BASE growth | total=64 MB, 16 × 4 MB / **67,175,222** / +732,845 | `O64/rs-log-key-lines.txt`, `O64/reading-t0.txt`, `O64/samples.tsv` |
| 128 MiB | O128 | same | 32 × 4 MB / **134,267,978** / +1,116,804 | `O128/…` |
| 256 MiB | O256 | same | 64 × 4 MB / **268,501,507** / +1,308,506 | `O256/…` |
| 64/128/256 | O arms | recorded only: VmRSS t0 − BASE t0; Full! / evicted | 62,971,904 / 146,636,800 / 276,267,008 B (0.94 / 1.09 / 1.03 × K); 280 / 96 / 39 and 24,935 / 23,883 / 22,131 | `O*/reading-t0.txt`, `O*/rs-all-counts.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire 6/0/0/0 [observed: `run1/unit/org.apache.hadoop.hbase.io.hfile.bucket.TestBucketCacheSizeBound.txt`]; every
   U2 file was sparse at time 0 (physical 0) [observed: `run1/unit/lines-TestBucketCacheSizeBound.txt`, `U2T0`]; the limit was reached
   in every capped arm (U1 `CacheFullException`; U2 evictions 12–14, failedInserts 0) [observed: same]. Cluster: every
   `Cache totalSize=` line matches N·2,101,248 [observed: `run1/cluster/*/cache-init-lines.txt`]; every file arm was sparse at time 0
   (≤ 86,016 B, apparent = K·2^20) [observed: `*/stat-t0.txt`]; one HFile, no writes during the arms [observed:
   `run1/cluster/load/store-files.txt`; `storeFileSize` constant per arm in `*/reading-*.txt`]; three PE passes finished in every arm
   [observed: `*/pe-p*.out.finished.txt`]; the limit was reached in F64/F128/F256 (`Free started because "Full!"` 280 / 96 / 39)
   [observed: `*/rs-all-counts.txt`]. Valid.
2. **Readings.** (a) The cluster plateaus are 0.985–0.986 × c7, not the 0.998–1.0005 point A5 wrote (recorded, not banded):
   data blocks are ≈ 62,291 B (fragmentation 2,126,198 B over 498 blocks, `F64/rs-post-logstats.txt`), so the gap between two
   slots is ≈ 4,269 B > one 4,096-B page and some gaps hold a page that is never written [inferred: page arithmetic]. The frozen
   band [0.88, 1.07] holds. (b) F256's max `l2CacheSize` is 15,360 B above c7 — three 5,120-B slots of hbase:meta/namespace
   blocks, inside the + 1 MiB allowance A5 set for exactly this [observed: `F256/samples.tsv`; per-class stats `F256/rs-post-logstats.txt`].
   (c) F128 pass 3 dropped 25 blocks at a full writer queue (`failedBlockAdditions=25`) [observed: `F128/rs-p3-counts.txt`,
   `F128/rs-post-logstats.txt`]; recorded only, the plateau was already reached in pass 1. (d) Unit physical readings equal the
   A3 point exactly (K = 32) or plus one 4,096-B extent block (others) [observed: `lines-TestBucketCacheSizeBound.txt`].
3. **Matched row.** Unit: B2g rows 1, 3, 4 ("U1 allocation counts equal 31·(N−13); maxEnd ≤ totalSize; all class-7 buckets have
   `freeCount()==0` at the exception"; "U1b count = 4·N1 and usedSize = totalSize"; "U2 physical bytes flat after the class fills,
   ≤ totalSize, while evictions rise"), row 6 ("control (512) physical ≫ the 64 MiB plateau and ≈ B × 66 KiB": 111.5 MB vs
   37.2 MB) and row 9 (U3 direct grows by K at construction and stays flat) → A3 **Confirmed — caps**. Cluster: B3g row 1
   ("Physical bytes plateau ≤ totalSize(K), at about the class-7 bound, and grow with K; control reaches ≈ table size":
   36.6 / 101.6 / 231.7 MB ≤ 65.1 / 132.4 / 266.9 MB, control 555.5 MB vs a 528.5 MB table) and row 7 (offheap delta
   ≈ roundUp(K) and flat) → A5 **Confirmed — caps** [observed: `run1/unit/analyze-unit.txt`, `run1/cluster/analyze-cluster.txt`].
4. **Excluded rows.** Refuted rows: U1 count > 31(N−13) or maxEnd > totalSize — counts equal, maxEnd < totalSize; U2 physical
   growing past the fill or > totalSize — span 0, max ≤ totalSize; cluster physical > totalSize or rising in passes 2–3 — span 0
   over 48–50 readings while 30–191 more freeSpace runs happened in passes 2–3 (F256 30, F128 68, F64 191); `l2CacheSize` > c7 (+ allowance) — max ≤ c7 +
   15,360 B; offheap delta growing beyond roundUp(K) — growth difference ≤ 1.31 MB. Not confirmed rows: U2 control below the
   plateau — 111.5 MB; F1024 ≤ the 256 plateau — 555.5 MB; limit never reached — Full! and evictions > 0 in every capped arm.
   Invalid rows: non-sparse file — time-0 physical 0 (unit) and ≤ 86,016 B (cluster). Recorded row "blocks in other classes" —
   only three 5,120-B slots (hbase:meta/namespace blocks) and one 41,984-B slot outside class 66560 [observed: `*/rs-post-logstats.txt`; inferred: the 41,984-B slot is TestTable's short last block].
5. **Observed vs. inferred.** The verdict rests on observed readings. Inferred: (i) that each `Free started because "Full!"`
   line and each unit eviction run means `BucketAllocator.allocateBlock` returned −1 after every class-7 bucket left
   `freeBuckets` through `hasFreeSpace()` == false — the only path to that message with usedSize < acceptableSize
   (`BucketCache.java:1491-1497, 1550-1553`; `BucketAllocator.java:203-224, 467`); the unit U1 lines observe the same state
   directly (all class-7 buckets `!hasFreeSpace()` at `CacheFullException`). (ii) The page-gap explanation of 0.985 × c7 (2a).
6. **Deviations and gaps.** None from the frozen runbook. The A5 recorded point estimate of the cluster plateau was 1.3 % high
   (2a). Per-bucket `freeCount` is not observable in the cluster; the DEBUG per-class statistics (class 66560: total 558 /
   1550 / 3534 slots = N−13 buckets, `free` > 0 after each freeSpace) stand in. The 5-s sampler can miss a short `l2CacheSize`
   peak; the band is an upper bound, so this can only favour it — the structural bound (class 66560 total slots = (N−13)·31 in
   every logStats line) is the stronger evidence. The filed VmRSS clause (≥ 0.95 K at time 0) was made recorded-only by A5
   before any reading; it would have read 0.94 at O64.
7. **Core question.** Usage follows the constraint and is capped by it: the cache file's physical bytes rose to a plateau that
   scales with `hbase.bucketcache.size` (36.6 → 101.6 → 231.7 MB for 64 → 128 → 256 MiB, unit 4.1 → 37.2 → 103.2 MB for 32 → 64
   → 128 MiB) and stayed exactly flat while the same scans kept evicting (parts 1, 3); with the cap out of reach the same workload
   wrote 555.5 MB (control, part 3). The disallow branch fired: every class-7 bucket was `!hasFreeSpace()` at the exception (unit)
   and 39–280 `Full!` freeSpace runs per arm (cluster) (parts 1, 5). For `offheap`, direct memory is exactly `roundUp(K, 4 MiB)` from
   startup and flat under load — set by preallocation (part 3).

**Conclusion (one line):** unit B2g rows 1/3/4/6/9 and cluster B3g rows 1/7 — **confirmed** (both tiers Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/org.apache.hadoop.hbase.io.hfile.bucket.TestBucketCacheSizeBound.txt` (6/0/0/0), the `U2T0` lines (physical=0), `run1/cluster/*/cache-init-lines.txt` (totalSize per K), `*/stat-t0.txt` (152–168 blocks of 512 B), `load/store-files.txt` (TOTAL 1). |
| 2. Readings | yes | `F64/rs-post-logstats.txt`: used=498, fragmentation 2,126,198 → 4,269.5 B per block; `F256/samples.tsv` max l2CacheSize 235,238,400; `F128/rs-p3-counts.txt` queueFull=25. |
| 3. Matched row | yes | `analyze-unit.txt` "60 checks met", `analyze-cluster.txt` "40 checks met"; plateau values checked by hand against `stat-final.txt` (71,536 / 198,528 / 452,496 blocks × 512). |
| 4. Excluded rows | yes | Spans recomputed from `samples.tsv` physical column after `p1-end` (all equal); control `F1024/rs-p*-counts.txt` freeStarted 0, caching 8474 / 0 / 0. |
| 5. Observed vs. inferred | yes | Inference (i) re-checked in source: `doDrain` calls `freeSpace("Full!")` only in the `CacheFullException` catch; `acceptableSize` = 0.95 × totalSize exceeds c7 + other classes at every K, and no `"Used=` line appears (`*/rs-all-counts.txt` freeStartedUsed=0). |
| 6. Deviations and gaps | yes | No post-freeze change (`FREEZE.txt` md5 = harness used; `case-amended.FROZEN.md` = frozen sha256). |
| 7. Core question | yes | The steps follow B1's logic: bound by totalSize (A2), plateau at the class-7 bound growing with K, control moves, disallow evidence. |

### 5.2 Run 2?

**No** — 2026-12-08. Both tiers met every frozen band with direct observations; the conclusion's only inferences are checked
against source in §5.1; nothing refutes the case or confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested (B1):** with `hbase.bucketcache.ioengine=file:` and default bucket sizes, the cache file's physical bytes never
exceed `totalSize(K) = floor(K·2^20 / 2,101,248) × 2,101,248` B however much data is read through the cache; with uniform
~62 KiB blocks they plateau at about `(N − 13) × 31 × 66,560` B and rise with K; with `offheap`, direct memory grows by
`roundUp(K, 4 MiB)` at startup and stays flat under load.

| Tier | Verdict (the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows 1, 3, 4, 6, 9; A3: 60/60 checks) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g rows 1, 7; A5: 40/40 checks) | caps | run 1 + self-check | 2026-12-08 |

**Outcome class reason (one line):** estimate positive and both tiers settle `caps`: the file cache stopped at the class-7
bound (36.6 / 101.6 / 231.7 MB at 64 / 128 / 256 MiB, ≤ totalSize, flat while 39–280 `Full!` freeSpace runs evicted) and the
same scans filled 555.5 MB with the cap out of reach.

**Positive control:** not required (positive estimate); run anyway: unit K = 512 wrote 111.5 MB with 0 evictions, cluster
F1024 wrote 555.5 MB with 0 evictions.

**Retry:** none (strong class, no design defect in the verdict).

**Findings beyond the verdict (doc candidates; check JIRA first).**
- With one block size the BucketCache can use only `(N − 13)/N` of `hbase.bucketcache.size`: every other size class keeps its
  one bucket and the largest class keeps its last (`BucketAllocator.java:228-233, 336-340`). Measured: 36.6 MB of 64 MiB
  (55 %), 101.6 MB of 128 MiB (76 %), 231.7 MB of 256 MiB (86 %); at 64 MiB eviction already runs at about 55 % of the
  configured size. `hbase-default.xml` does not say this (sizes near the 28.05 MiB minimum are mostly unusable for a uniform workload).
- Stage-3 arithmetic: B2f's K = 512 totalSize 536,868,864 should be 535,818,240 (255 buckets); not banded, no effect.
- The file engine never returns evicted space (no hole punching): the physical plateau is the high-water mark of the
  class's buckets; expected, recorded.

**Feedback filed:** case file section D (in `case-amended.md` for the coordinator to file), with this results path, the two
verdicts, the class and the amendments A1–A5; no section of the claim amended.

