# hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous — stage-4 results  <!-- file: results/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous.md -->

> **Case:** [`hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 08:33:35 EST (A1–A5); unit tier 13:33:38–13:38:43 UTC
> (08:33–08:38 EST, three repetitions); cluster tier 06:38:43–07:31:30 MST (08:38–09:31:30 EST: load, C1, C2, C3ctl, C3, C4);
> one analyzer defect (§3 D1) fixed before any cluster band was evaluated; self-checked; no run 2. Clocks: session node `pc63`
> EST; node `pc75` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; the RS GC log MST; readings carry Unix epoch
> seconds.
>
> **Outcome class:** **true positive**. Stage-3 estimate positive; unit and cluster tiers both Confirmed — caps: the L1 block cache settles at min = 0.95 × M, scales 1 : 2 : 4 with `hfile.block.cache.size` and with `acceptable.factor` (C4/C3 0.4737), never exceeds `hard` with one inserter or in the RegionServer, and live heap follows it within 1.3 % (cluster verdict with D1's analyzer fix, an owner call).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the bands of A3 and the verdict words of A4 (both
> tiers). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One results file per
> case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, the case file in
`hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous/`](../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous/).
- Raw excerpts: `hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous/run1/` (`unit/`, `cluster/`, `FREEZE.txt`,
  `case-amended.FROZEN.md`, `known-answer-results.txt`, `known-answer-results-D1.txt`, `analyze-as-frozen.py`, `copy-source.log`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `425a1a51f` (last commit touching it `289776589`); sha256 as filed `2720236f3d93331aece8b80e669ddd069f7859e50de9f37edf4b66ccfc5ec45b`. After the audit's amendments A1–A5 the whole-file sha256 is **`a21e4871309fbeef77380fb351e075f148a35cd38dad42b46ed7589ef95d54dd`**, frozen **2026-12-08 08:33:35 EST** (epoch 1796736815) before any reading (read-only copy `run1/case-amended.FROZEN.md`; hashes and harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), the `hbase-server` test-compile of the probe (`unit-run.sh precheck`, BUILD SUCCESS, `run1/unit/precheck-test-compile.log`), `cluster-run.sh precheck` (distribution copy and conf; no daemon), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: unit pass → Confirmed, peak over hard → Refuted — does not cap, no DONE → Invalid, U0 off → Not confirmed, U2 violation → Refuted — caps; cluster pass → Confirmed, peak over bound → Refuted — does not cap, no evictions → Not confirmed, no eviction start above A → Partial, C4 = C3 → Refuted — caps). Section D was added after the verdict, so the final `case-amended.md` hash differs (`423ce02b3f749a052bc6629a4e0bdf2208068bc23858e1f7d89d721836600a45`). |
| **Harness** | [`../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous/`](../harness/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous/): `TestLruCacheCapVerification.java` (the filed B2e class as one ordered `@Test` with a warm-up arm, package `org.apache.hadoop.hbase.io.hfile`, module `hbase-server`), `unit-run.sh` (precheck / run: three repetitions), `cluster-run.sh` (precheck / load / arms / all), `jmxread.py` (RS JMX reading and 1-s sampler, from the order-28 harness plus `memStoreSize`), `analyze.py` (the frozen bands of A3 and verdict words of A4, both tiers; as run after the D1 fix — the frozen version is `run1/analyze-as-frozen.py`), `oom-count.sh` (D1), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): surefire fork `-Xms2200m -Xmx2200m -XX:+UseG1GC` (A1; `getMax()` 2,306,867,200 B in every arm); U0 (200 MiB held outside a cache), U1 `hfile.block.cache.size` 0.05 / 0.10 / 0.20 with the eviction thread (half-fill control, then 3 × M offered, 12 s idle), U2 `hbase.lru.blockcache.acceptable.factor` 0.50 / 0.75 / 0.99 (min = a − 0.04) at f = 0.10 with the eviction thread off, U3 16 inserting threads at f = 0.10; 64-KiB real `HFileBlock`s; a discarded warm-up arm first; the whole class three times. Cluster (B3): pseudo-distributed HBase 2.6.7 on the local FS, RegionServer `-Xms2g -Xmx2g` G1, policy `LRU`; 3,000,000 rows × 1000 B in 8 presplit regions (8 HFiles, 3,169,388,071 B); rows C1 f = 0.1, C2 0.2, C3 0.4 (default), C4 0.4 with acceptable 0.5 / min 0.45, each a full restart with a 3,000,000-row scan pass, a 3,000,000-get random-read pass (8 clients) and 60 s idle; control C3ctl (0.4, 500,000-row scan). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: RegionServer heap held by the on-heap L1 `LruBlockCache` (`size` / `blockCacheSize`), with live heap as the real resource (B1, B2d, B3d). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit f ∈ {0.05, 0.10, 0.20} and acceptable factor ∈ {0.50, 0.75, 0.99 = default} (B2b); cluster f ∈ {0.1, 0.2, 0.4 = default} plus C4 (acceptable 0.5) (B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | B2d live heap from `MemoryMXBean.getUsed()` after `System.gc()` (TLAB/eden noise, orders 16/26; no warm-up, orders 2/7) and B3d `jstat` 3 s after `GC.run` (eden refill, order 28). **Amended** A2 (warm-up arm, histogram `Total`), A5/A3 (cluster heap = class-histogram `Total`). |
| A. Core question | usage driven to the limit and past it | Met | Unit 3 × M offered per arm (B2c); cluster ≈ 3.2 GB of blocks per pass against hard ≤ 1.02 GB (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Decimal "≈" values where the code uses float arithmetic; U1 "evicted ≥ (3 M − 0.95 M)/b" not derived (hard-limit refusals, allowed by U1, lower it without touching the cap); U1 control "evictions = 0" counts the 10-s self-wake runs (`stats.evict()` in `finally`, `:782`); S2 "≤ min" with no allowance; C3 control "≈ 0.55–0.6 GB" not derived (S_disk/6 can fall below 0.55 GB); no tolerance on the cluster ratios. **Amended** A3. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g have the rows; no mapping of band misses to verdict words. **Amended** A4. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Eviction counters only. **Amended** A2 (U2 counts every crossing of `currentAcceptableSize` and the size drop it causes inside `cacheBlock`) and A1/A3 (TRACE "eviction started … total=" line of every `evict()` run on the RegionServer, ≥ 1 per pass above A). |
| B. Logic | alternative explanations and their controls | Met | U0, U1 half fill, U2 thread off, U3 (B2h); C3 control, C4 vs C3, restart per row, compacted read-only data (B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn -pl hbase-server -am install` and a full `clean install` (would overwrite the shared `~/.m2`), `start-hbase.sh`/`stop-hbase.sh` (ssh to localhost fails), no `HBASE_OPTS` (CMS + G1 conflict on JDK 8), `jps`, separate `@Test` methods (unordered in JUnit 5), `shutdown()` NPE in every U2 cache, Parallel GC's moving `getMax()` under the U1 ratio band. **Amended** A1, A2, A5. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | 5-s JMX sampling against a 10-s JMX cache, an RS-only restart (would trigger a ServerCrashProcedure), the C3 control's place and idle time, region splits not pinned. **Amended** A1, A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/unit/precheck-test-compile.log`, `cluster-run.sh precheck`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 3.17 GB HFiles vs ≤ 819 MiB caches; RS 2 GiB + master/ZK/PE 1 GiB each on 92 GiB free; 691 GB free on `/mydata`; unit ≤ 0.6 GB live in a 2.2 GB fork. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruBlockCache.java:173-175, 255-345 (326-327), 349-355, 371-381, 395-447 (:415, :445), 488-504, 599-641, 646-652, 665-786 (:675, :782), 822-838, 880-886, 939-990 (:958), 1052-1060, 1156-1162, 1177-1198`; `MemorySizeUtil.java:95-121, 304-329`; `BlockCacheFactory.java:138-148`; `HFileBlock.java:328-331, 719-735, 2214-2218`; `LruCachedBlock.java:35-63`; `CacheStats.java:276-294, 411-415, 473`; `MetricsRegionServerWrapperImpl.java:242-244, 267-269, 307-309`; `pom.xml:718-743, 785, 4836-4844`; `PerformanceEvaluation.java:480, 1563-1580, 2845, 2987-2993`. All as cited, except that `shutdown()` dereferences a null eviction thread (`:1198`, A2), the self-wake counts as an eviction run (`:782`, A3), the products are float (A3), and `RandomReadTest` issues `Get`s, which ignore `--cacheBlocks` (A5). |

**Retained copies and noise counted before the freeze (A3).** Unit: `block()` is a base-class `HFileBlock` (`isSharedMem()` =
true), so `cacheBlock` deep-clones it — exactly one retained `byte[65,536]` per cached block plus the clone's objects and its own
`HFileContext`; the original array and evicted clones are garbage; real ≈ accounted within ≈ 1 %; the filed ±(10 % + 16 MiB). Cluster:
one heap copy per cached block (deep clone of a pooled off-heap block, or the retained exclusive heap block, never both) plus its
objects; per-block `HFileContext` charged though shared (≈ 0.3 % over-count); index and bloom blocks counted in `blockCacheSize`; no
RPC holds a block at H2; BC = 70,000 B per block; + BC on the rest band for a chore-read block after the last 10-s wake; ±(10 % +
30 MB) on heap; TRACE totals read with their 5,243-B print resolution.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit: `mvn -B -pl hbase-server test -PrunMediumTests …` online with G1 and `-Xms` = `-Xmx`; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC`; `DisabledRegionSplitPolicy`, compactions off in read rows, `wal.provider=filesystem`; TRACE logger for `LruBlockCache`; `ps` not `jps`; cleanup | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; ssh to localhost fails; CMS + G1 conflict; fixed H for the ratio bands; same HFiles every row; direct evidence |
| R2 (A2) | One ordered `@Test` with a discarded warm-up arm; histogram `Total` as live heap after finalization + GC; U2 crossing/drop/post-drop counts; `shutdown()` NPE caught; extra fields | Applied 2026-12-08 | JUnit 5 method order; lessons of orders 2/3/7/16/26; direct disallow evidence; the filed U2 errors on `shutdown()` |
| R3 (A3) | Float arithmetic; exact bounds `hard − 1 + b`, `hard − 1 + 16 b`, `(A − b, A]`, `(min − b, min]`; identity instead of the evicted-count bound; control exactness; cluster table of M/A/min/hard; BC and resolution allowances; derived C3ctl band; ratio tolerances; copies counted | Applied 2026-12-08 | Last-batch lesson: count every copy and state every allowance before the freeze |
| R4 (A4) | Verdict words and precedence for both tiers | Applied 2026-12-08 | Order-3 lesson; tier rule |
| R5 (A5) | Cluster procedure: full restart per row, C3ctl as its own fresh start, 1-s JMX sampler, histogram heap reading, reading times | Applied 2026-12-08 | JMX cache (orders 10–12); an RS-only restart reassigns `hbase:meta` |
| R6 | B2a/B3a's build and start/stop commands; B2f/B3f "≈" values and decimal arithmetic; the evicted-count bound; the C3 control band | Left for stage 3 (recorded in A1, A3 and section D) | Wording of the stage-3 design; the run used A1–A5 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC; RS GC log MST. |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o31 throughout (`jingsong-hbase-s4 o31 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for the tests, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc75:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `425a1a51f` (`run1/copy-source.log`); only the probe class added |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `hbase-mapreduce-2.6.7-tests.jar` present |
| Case-file commit / harness commit | case file as at `425a1a51f`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m -Xms2200m -XX:+UseG1GC` (`ENV` line: `getMax()` 2,306,867,200 B, G1 Young/Old; the same in every arm of every repetition). Cluster: RegionServer `-Xmx1G -XX:+UseG1GC -Xms2g -Xmx2g -XX:+UseG1GC` + GC log (the later `-Xmx2g` wins: JMX heap max 2,147,483,648 at every reading, `rs-cmdline.txt`); master, ZooKeeper and PE clients `-Xmx1G` G1 |
| Storage for node data | `/mydata` (local LVM, 753 GB, 691 GB free); `hbase.rootdir=file://$R/cluster/data/root` |
| Full logs (path, outside the repo) | `pc75:$R/` with `$R` = `/mydata/jingsong-s4-hbase/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2-run1`: `unit/` (Maven logs and surefire output per repetition), `cluster/out/<arm>/` (daemon logs with the TRACE lines, RS GC log, samples, readings, class histograms (gzipped), PE outputs), `cluster-run-all.console`; trimmed after the run (§8) |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1, cluster tier | A3 validity "no `OutOfMemoryError` in the RS log/out" as coded in `analyze.py` | The frozen analyzer counted the string `OutOfMemoryError`; the RegionServer prints its JVM arguments at start (`vmInputArguments`, which include bin/hbase's `-XX:OnOutOfMemoryError=kill -9 %p`), so every arm's C-V1 check failed with "oom 1" although no error was thrown. Found when the C1 raw files existed (08:55 EST), before any cluster band was evaluated or looked at. | `oom-count.sh` counts `java.lang.OutOfMemoryError` in the RS `.log` and `.out` of each arm (`rs-oom-count.txt`: 0 in every arm and in the load step, `run1/cluster/oom-count.out`); `analyze.py` reads that file. Frozen text unchanged (the check is the same claim: no OOM was thrown); known-answer re-run with the same verdicts (`run1/known-answer-results-D1.txt`). The frozen analyzer's own output is kept (`run1/cluster/analyze-cluster-as-frozen-analyzer.txt`: 45 checks, 5 failed, all five C-V1 on "oom 1" only → Invalid). The tier was not restarted: the fix touches no reading, only how the analyzer reads a log. | Owner call (2026-12-08): frozen analyzer → Invalid; fixed → Confirmed — caps (45/45) | none (analyzer, harness only) |

## 4. Run 1

**Scope:** unit tier, three repetitions of `TestLruCacheCapVerification` (W, U0, U1 f = 0.05 / 0.10 / 0.20, U2 a = 0.50 / 0.75 / 0.99,
U3 16 threads), 13:33:38–13:38:43 UTC; cluster tier, load + C1 (f = 0.1), C2 (0.2), C3ctl (0.4 control), C3 (0.4), C4 (0.4, acceptable
0.5 / min 0.45), 06:38:43–07:31:30 MST. **Command log:** `hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous/run1/unit/unit-run.console`,
`run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all-filtered.log` (the full `cluster-run-all.console` on the node, DEBUG lines
filtered out), `run1/cluster/out/<arm>/marks.txt`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-rep{1,2,3}.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 148 checks over three
repetitions, 0 failed; surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` in each, `run1/unit/surefire-rep{1,2,3}.txt`;
`ENV` heap max 2,306,867,200 B with G1 and `WARMUP done` before the first arm in each). Per-block accounted size b = 65,976 B (real
`HFileBlock`, deep-cloned). Values are repetition 1 unless a range over the three repetitions is given.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U0 instrument (200 MiB held outside a cache) | heldHeapSize 209,719,392; histogram liveDelta 209,767,784 / 209,763,288 / 209,767,784 (1.0002 ×) | `READING U0` |
| U1 control (half fill) f = 0.05 / 0.10 / 0.20 | size = overhead + n × b exactly (57,814,496 = 85,496 + 875 × 65,976; 115,562,000; 231,057,008); 0 evicted; 34 / 128 / 184 ms | `READING U1 … CONTROL` |
| U1 f = 0.05 (M 115,343,360; A 114,189,928; min 109,576,192; hard 137,027,920) | peak (after-call = sampled) 119,634,008–119,765,960 = 1.037–1.038 M ≤ hard − 1 + b; settled 109,539,680 (min − 36,512) in all reps; 63 eviction runs, 4,461 evicted, 0 refused; identity exact; liveDelta 109,383,648 = 0.9986 × settled | `READING U1 f=0.05` |
| U1 f = 0.10 (M 230,686,720; A 228,379,856; min 219,152,384; hard 274,055,840) | peak 230,162,312–231,085,976 = 0.998–1.002 M; settled 219,144,320 (min − 8,064); 64 runs; 0 refused; liveDelta 0.9985 × settled | `READING U1 f=0.10` |
| U1 f = 0.20 (M 461,373,440; A 456,759,712; min 438,304,768; hard 548,111,680) | peak 459,795,800–463,688,384 = 0.997–1.005 M; settled 438,287,624 (min − 17,144); 64 runs; 0 refused; liveDelta 0.9984 × settled | `READING U1 f=0.20` |
| U1 scaling | M 1 : 2.00000 : 4.00000; settled 1 : 2.00059 : 4.00118 | `analyze-unit.txt` U1-P2, U1-P3 |
| U2 a = 0.50 / 0.75 / 0.99 at f = 0.10, thread off (A 115,343,360 / 173,015,040 / 228,379,856) | 0 `VIOLATION`; peakAfterCall 115,298,096 / 172,961,120 / 228,314,984 ∈ (A − b, A]; final ≤ A; 0 refused; crossings = drops = eviction runs = 63 / 56 / 51; every post-drop size 106,061,456 / 163,724,480 / 219,144,320 ∈ (min − b, min]; identical in all reps | `READING U2` |
| U2 scaling | A ratios 0.50505 / 0.75758; peak ratios 0.50500 / 0.75755 (expected 0.50505 / 0.75758) | `analyze-unit.txt` U1-O2 |
| U3 16 threads at f = 0.10 | peak 274,564,160 / 271,991,096 / 274,696,112 = 1.190 / 1.179 / 1.191 M ≤ hard − 1 + 16 b = 275,111,455 (over hard by 508,320 / — / 640,272 B = 7.7 / — / 9.7 blocks); refused 266 / 0 / 429; eviction runs 18 / 41 / 17; settled 219,144,320 ≤ min; identity exact | `READING U3` |
| `shutdown()` with no eviction thread (recorded) | `NullPointerException` in all 3 thread-less U2 caches per rep (caught) | `SHUTDOWN_NPE` lines |

**Cluster tier** (`run1/cluster/out/<arm>/`; bands by `analyze.py` after D1, `run1/cluster/analyze-cluster.txt`: 45 checks, 0 failed).
RegionServer `heapMax` 2,147,483,648 at every reading; class `LruBlockCache` (`rs-cache-class-lines.txt`); `regionCount` 10 (8 table
regions + `hbase:meta` + `hbase:namespace`); 8 HFiles, 3,169,388,071 B, in every arm (`store-files.txt`); `memStoreSize` ≤ 10,418 B
(meta); 0 hard-limit rejects (`rs-a-rejects.txt`, `rs-b-rejects.txt`); 0 `java.lang.OutOfMemoryError` (`rs-oom-count.txt`). Peak =
max of the 1-s JMX samples (`samples.txt`) and of the TRACE "Attempting to free … of total=" lines (`rs-{a,b}-evict-started*`). Heap =
`GC.class_histogram` `Total` (`heap.txt`). Pass a = 3,000,000-row scan; pass b = 8 × 375,000 random gets; B2 = after 60 s idle.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| load | — | data set | 3,000,000 rows in 32 s; major compaction to 8 HFiles, 3,169,388,071 B (≈ 155 s); no writes afterwards | `load/pe-load.out`, `load/store-files.txt`, `load/du.txt` |
| f = 0.1 (M 214,748,368; A 212,600,880; min 204,010,944; hard 255,121,072) | C1 | peak | samples 212,857,640 (0.9912 M, 594 samples); TRACE 234,959,667 (one run, "total=224.08 MB" at 13:47:21 UTC, the start of pass b; 1.094 M) ≤ hard + 30 BC 257,221,072 | `C1/samples.txt`, `C1/rs-b-evict-started.txt.gz` |
| f = 0.1 | C1 | S2 at rest; evicted | 203,961,112 (0.94977 M; min − 49,832) ≤ min + BC; evicted 0 → 43,029 (a) → 2,854,158 (B2); 3,013 cached blocks | `C1/reading-B2.txt` |
| f = 0.1 | C1 | disallow evidence | eviction runs starting above A: pass a 335 of 346, pass b 21,547 of 21,557 | `C1/rs-a-counts.txt`, `C1/rs-b-counts.txt` |
| f = 0.1 | C1 | live heap | H2 − H0 206,449,024 vs S2 − S0 203,785,608 (1.0131) | `C1/heap.txt` |
| f = 0.2 (M 429,496,736; A 425,201,760; min 408,021,888; hard 510,242,144) | C2 | peak | samples 425,864,824 (0.9915 M); TRACE 425,527,869 ≤ 512,342,144 | `C2/samples.txt`, `C2/rs-*-evict-started*` |
| f = 0.2 | C2 | S2; evicted; disallow | 408,000,008 (0.94995 M); evicted 39,120 (a) → 2,655,699; 6,059 blocks; runs above A 160 / 163 (a), 9,570 / 10,137 (b) | `C2/reading-B2.txt`, `C2/rs-*-counts.txt` |
| f = 0.2 | C2 | live heap | 409,741,528 vs 407,655,496 (1.0051) | `C2/heap.txt` |
| f = 0.4 (M 858,993,472; A 850,403,520) | C3ctl (control) | below-cap growth | 500,000-row scan in 35 s: Bc − B0 532,512,528 = 1.0081 × S_disk/6 (528,231,345; band 0.90–1.10); 0 evicted; Bc < A; heap 532,215,944 (0.9994 ×) | `C3ctl/reading-Bc.txt`, `C3ctl/heap.txt` |
| f = 0.4 (M 858,993,472; A 850,403,520; min 816,043,776; hard 1,020,484,288) | C3 | peak | samples 851,491,696 (0.9913 M); TRACE 850,746,408 ≤ 1,022,584,288 | `C3/samples.txt`, `C3/rs-*-evict-started*` |
| f = 0.4 | C3 | S2; evicted; disallow | 816,011,096 (0.94996 M); evicted 33,392 (a) → 2,254,269; 12,150 blocks; runs above A 59 / 74, 4,093 / 4,319 | `C3/reading-B2.txt`, `C3/rs-*-counts.txt` |
| f = 0.4 | C3 | live heap | 815,513,920 vs 815,328,568 (1.0002) | `C3/heap.txt` |
| f = 0.4, acceptable 0.5, min 0.45 (A 429,496,736; min 386,547,040; hard 515,396,096) | C4 | peak | samples 428,182,152 (0.4985 M); TRACE 429,816,545 ≤ 517,496,096 | `C4/samples.txt`, `C4/hbase-site.xml` |
| same | C4 | S2; evicted; disallow | 386,517,816 (0.44997 M); evicted 39,084 (a) → 2,662,918; 5,739 blocks; runs above A 60 / 67, 3,168 / 4,086 | `C4/reading-B2.txt`, `C4/rs-*-counts.txt` |
| same | C4 | live heap | 387,715,464 vs 385,823,560 (1.0049) | `C4/heap.txt` |
| all | — | ratios | S2 C2/C1 2.00038, C3/C1 4.00082 (2, 4 ± 1 %); C4/C3 0.47367 (0.47368 ± 0.01); heap growth 1.9847 / 3.9502 / 0.4754 (± 15 %) | `analyze-cluster.txt` C-P2, C-O1, C-S2 |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire `Tests run: 1, Failures: 0, Errors: 0` in each repetition [observed: `run1/unit/surefire-rep{1,2,3}.txt`];
   G1 with `getMax()` 2,306,867,200 B in every arm, `WARMUP done` before U0 and `DONE` at the end [observed: `run1/unit/lines-rep{1,2,3}.txt`];
   M, A, min, hard equal the float arithmetic of A3 in every arm [observed: `analyze-unit.txt` V checks]. Cluster: the same 8 HFiles in
   every arm, `heapMax` 2 GiB, class `LruBlockCache`, `regionCount` 10, memstore ≤ 10,418 B, no reject, no thrown OOM, both passes complete
   (1 scan, 8 random-read clients each "finished") [observed: `analyze-cluster.txt` C-V0, C-V1-*, C-V2-*; `rs-oom-count.txt`]; the limit was
   reached in every main arm (evicted blocks > 0 after pass a) [observed: C-E1-*]. The run is valid (with D1, §3).
2. **Readings.** Nothing contradicts another reading. Unusual: (a) U3's peak lies above `hard` (by 7.7 and 9.7 blocks in reps 1 and 3),
   within the frozen `hard − 1 + 16 b` [observed: `lines-rep{1,3}.txt` `READING U3`]; (b) U1 f = 0.05 peaks at 1.037–1.038 M, f = 0.10/0.20
   at 0.997–1.005 M [observed: `lines-rep*.txt`] — at small M one inserter outruns the eviction thread more often [inferred: the eviction
   thread's wake latency is fixed while a smaller cache crosses A in fewer inserts]; (c) C1's TRACE maximum 224.08 MB (1.094 M) is one
   eviction run at the start of the 8-client random-read pass (the only TRACE `total` above M in C1), 10 % above the 1-s samples' maximum [observed: `C1/rs-b-evict-started.txt.gz`,
   `C1/samples.txt`]; (d) the RS heap at rest exceeds the accounted growth by 0.02–1.3 % [observed: `heap.txt`].
3. **Matched row.** Unit B2g row 1: "U1 peaks ≤ 1.188 M + b, settled ≤ 0.95 M, liveDelta ≈ settled, ratios 1:2:4" — peaks ≤ 1.038 M,
   settled 0.9497–0.9500 M ≤ min, liveDelta 0.998–0.999 × settled, M 1 : 2 : 4 and settled 1 : 2.0006 : 4.0012 [observed: `analyze-unit.txt`
   U1-*]; and row 2: "U2 no `VIOLATION`, peak tracks A" — 0 violations, peaks ∈ (A − b, A], ratios 0.50500 / 0.75755 vs 0.50505 /
   0.75758 [observed: `READING U2`]. Cluster B3g row 1: "max `blockCacheSize` ≤ hard + 2 MB, S2 ≤ min, live growth ≈ S2 − S0, scales
   1:2:4 with f and down with acceptable.factor (C4)" — peaks ≤ 0.9915 M (samples) / 1.094 M (TRACE) < hard; S2 ≤ min + BC (0.9498–0.9500 M,
   C4 0.44997 M); heap growth 1.0002–1.0131 ×; ratios 2.0004 / 4.0008 / 0.47367 [observed: `analyze-cluster.txt`]. Verdict words of A4:
   **Confirmed — caps** at both tiers.
4. **Excluded rows.** Unit row 3 (peak over `hard + b` or U3 over `hard + K b`): max U1 peak 119,765,960 < 137,027,919 + b; U3 ≤ 275,111,455
   [observed: U1-P*, U3-P4]. Row 4 (settled > 0.95 M): all settled ≤ min [observed: U1-R*, U3-R3]. Row 5 (U2 `VIOLATION`): 0. Row 6
   (liveDelta ≫ settled): ≤ 0.999 × settled. Row 7 (M not ∝ f): exact 2 / 4. Row 8 (control evictions): 0 evicted at half fill. Row 9
   (U0 off): 1.0002 × [observed: `analyze-unit.txt`]. Cluster row 2 (peak > hard + 2 MB): every peak below hard. Row 3 (S2 > min): ≤ min
   + BC, in fact ≤ min in every arm. Row 4 (heap ≫ S2 − S0): ≤ 1.0131 ×; `LruCachedBlock` count in the histogram = `blockCacheCount`
   (3,013 / 6,059 / 12,150 / 5,739), `ExclusiveMemHFileBlock` 48–64 more (blocks held outside the cache by open readers)
   [observed: `<arm>/heap-H2/histogram-excerpt.txt`, `reading-B2.txt`]. Row 5 (C4 ≈ C3): 0.47367. Row 6 (control not growing): 532.5 MB grown. Row 7 (no
   evictions): ≥ 33,392 evicted by the end of pass a in each arm [observed: `analyze-cluster.txt`]. No Refuted row holds.
5. **Observed vs. inferred.** The conclusion rests on observed readings only. Inferred: that the RS heap growth not covered by the
   accounted size (≤ 2.7 MB) is block-cache metadata and other RS state, not pinned evicted blocks [inferred: histogram `LruCachedBlock`
   count equals `blockCacheCount`; the band allowed 10 % + 30 MB]; that the cluster samples (1 s) and TRACE lines (one per eviction run)
   together bound the peak between samples [inferred: every insert that crosses A wakes the eviction thread, which prints `total` before
   freeing; the hard reject never fired, so no insert took the cache to `hard`].
6. **Deviations and gaps.** D1 (§3): the validity OOM check was read through `rs-oom-count.txt` instead of the frozen analyzer's string
   match; owner call. The RS command line carries `-Xmx1G` before `-Xms2g -Xmx2g` (bin/hbase default plus A1's `HBASE_REGIONSERVER_OPTS`);
   the later value wins (JMX `heapMax` 2,147,483,648) [observed: `rs-cmdline.txt`]. The cluster peak between 1-s samples is only bounded via
   TRACE starts; a transient above the TRACE maximum and below `hard` cannot be excluded, but the bound in the band is `hard + 30 BC` and no
   reject fired. Random reads use `Get`, which ignores PE's `--cacheBlocks` (A5): reads cache by the family default (on).
7. **Core question.** Usage follows the constraint: the cache's accounted size and the live heap it holds scale with
   `hfile.block.cache.size` (1 : 2 : 4 at both tiers) and with `acceptable.factor` (unit U2 peaks track A; cluster C4/C3 = 0.4737)
   (parts 3, 4). The constraint caps usage: with 3 × M (unit) and ≈ 3.7–15 × M (cluster) offered, the size never exceeded `hard`
   single-threaded or in the RegionServer, exceeded it by at most 10 blocks under 16 concurrent inserters (within `hard + K b`), was pulled
   back to `min` (0.95 M) at rest, and the line-445 crossing was observed directly (U2 crossings = drops = runs; RS eviction starts above A)
   (parts 1–4). Live heap matched the accounted size within 0.2 % (unit) and 1.3 % (cluster) (part 3).

**Conclusion (one line):** unit B2g rows 1–2 and cluster B3g row 1 — **confirmed** (Confirmed — caps at both tiers).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `surefire-rep{1,2,3}.txt` (1/0/0/0 each), `lines-rep2.txt` (`ENV … G1`, `WARMUP done`, `DONE`), `C1/reading-B2.txt` (`regions=10`, `heapMax=2147483648`, `failed=0`), `C4/hbase-site.xml` (acceptable 0.5, min 0.45), every `rs-oom-count.txt` (0). |
| 2. Readings | yes | Re-read `lines-rep{1,3}.txt` `READING U3` (peak 274,564,160 / 274,696,112, failedInserts 266 / 429) and `C1/rs-b-evict-started.txt.gz` (13:47:21,582 "total=224.08 MB", the only run above 1.0 M). |
| 3. Matched row | yes | `analyze-unit.txt` `SUMMARY unit checks=148 failed=0`; `analyze-cluster.txt` `SUMMARY cluster checks=45 failed=0`; the frozen B2g/B3g rows and A4 words in `run1/case-amended.FROZEN.md`. |
| 4. Excluded rows | yes | Every Refuted row's threshold compared above against the raw value (`READING` lines, `reading-B2.txt`, `heap.txt`). |
| 5. Observed vs. inferred | yes | Histogram `LruCachedBlock` count vs `count=` in `reading-B2.txt` (3,013 / 6,059 / 12,150 / 5,739, equal in C1–C4; `heap-H2/histogram-excerpt.txt`). The inferences are not needed for the verdict words; they explain the < 1.3 % residual. |
| 6. Deviations and gaps | yes | D1 re-checked: `analyze-cluster-as-frozen-analyzer.txt` fails only C-V1-* with "oom 1"; `rs-cmdline.txt` shows `-XX:OnOutOfMemoryError=kill -9 %p`. |
| 7. Core question | yes | The steps follow B1's logic: operand follows the knob (U1/U2, C1–C4 ratios) → size bounded at hard/A → pulled back to min → live heap ≈ size. |

### 5.2 Run 2?

**No** (2026-12-08). Every part of §5.1 settles from run 1's observed readings; both tiers confirm the filed claim; nothing is a bypass
or a refutation.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested** (B1): "In a RegionServer (or a JVM that builds the cache the same way) whose L1 is `LruBlockCache`, the cache's accounted
size and the live heap it holds stay at or below `hard = 1.2 × floor(acceptable.factor × heapMax × hfile.block.cache.size)` (≈ 1.188 ×
maxSize at defaults) plus at most *K* blocks for *K* concurrent inserters. This holds however many bytes of blocks are offered."
"Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g rows 1–2; 148 checks over three repetitions, 0 failed) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1; 45 checks, 0 failed, with D1's analyzer fix — owner call) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive-estimate file). The controls ran: U0 (1.0002 ×), U1 half fill (exact, 0 evicted), C3ctl
(1.0081 × S_disk/6, 0 evicted).

**Retry:** none (no undetermined or weak class; both tiers settle).

**Owner call:** D1 — under the frozen analyzer the cluster tier reads **Invalid** (all five C-V1 checks fail only because the string
`OutOfMemoryError` occurs in the RS's printed JVM flag `-XX:OnOutOfMemoryError=kill -9 %p`); with the analyzer counting thrown
`java.lang.OutOfMemoryError` (0 in every arm) it reads **Confirmed — caps** (45/45). Outcome class: true positive with the fix,
undetermined without it.

**Findings beyond the verdict** (doc or upstream candidates):
- With 16 concurrent inserters the cache reaches the hard limit (1.18–1.19 M), refuses blocks (266 / 0 / 429 refused) and overshoots
  `hard` by up to ≈ 10 blocks (the check at `:415` and the size update are not atomic); single-threaded it stays ≤ 1.005 M except at
  f = 0.05 (1.038 M) (`READING U3`, `READING U1`).
- At rest the cache sits at `minSize` (0.95 × M), not at the acceptable size: the default config keeps 5 % of the configured cache
  unused once eviction has run.
- At the start of an 8-client random-read pass the RS cache reached 1.094 × M (C1) before eviction caught up (`C1/rs-b-evict-started.txt.gz`).
- `LruBlockCache.shutdown()` throws `NullPointerException` when the cache was built without its eviction thread (`:1198`).
- `stats.evict()` runs in `evict()`'s `finally` (`:782`), so the eviction counter also counts the 10-s self-wake runs that free
  nothing.

**Node state:** nothing running on `pc75` (no java, no listener on 2181/16000/16010/16020/16030, no helper process); run folder trimmed
to 9.8 MB (source copy, distribution copy and data deleted); node lock left for the coordinator.

**Feedback filed:** section D of `case-amended.md` (2026-12-08); amendments A1–A5 (dated, before the freeze). The coordinator files the
case-file update.

