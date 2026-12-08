# hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous — stage-4 results  <!-- file: results/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md -->

> **Case:** [`hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 04:49:55 EST; unit tier 04:49:58–04:50:11 EST; cluster tier
> 04:50:23–05:04:04 EST (load, C0–C4, no escalation); self-checked; no run 2. Clocks: session node `pc63` EST; node `pc99` MST =
> EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; readings carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: the pool's direct memory was
> exactly used × 66,560 B and the count stopped at the configured value at every binding cap (unit 0/1/10/37/100/620/1860 with
> demand N + 50; cluster 64 and 512 under two concurrent full scans, with the pool-full line logged and the excess on the heap), while
> the same workload grew the pool to 1171–1400 buffers under non-binding caps (C3 default 1860, C4 8192).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3/A4 and A7. "§9b–§9e" means B2a–B2e or
> B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous/`](../harness/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous/).
- Raw excerpts: `hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous/run1/` (`unit/`, `cluster/`, `known-answer/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `0b7ee56ac`; sha256 as filed `0abd9f4b522ad8b7fce99f9cf508fe3a8aeff6c75ea42ba2c98bd27e2f749e6a`. After the audit's amendments A1–A7 the whole-file sha256 is **`08bebd2c9875129fed78a6bf212bdfd7c0abba4107bda3e493e8b0b525ec2b72`**, frozen **2026-12-08 04:49:55 EST** before any reading (read-only copy `run1/case-amended.FROZEN.md`, hashes and harness md5 in `run1/FREEZE.txt`). Before the freeze only three things ran: the `hbase-common` test-compile of the probe (`run1/unit/precheck-test-compile.log`, BUILD SUCCESS), `cluster-run.sh precheck` (distribution copy and conf, no daemon; `run1/cluster/cluster-run-precheck.log`), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer/known-answer-results.txt`: pass → Confirmed, overshoot → Refuted, no binding → Not confirmed, for both tiers). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous/`](../harness/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous/): `TestMaxBufferCountCap.java` (unit probe, `hbase-common`), `unit-run.sh`, `cluster-run.sh` (precheck / load / run / all), `analyze.py` (the frozen bands of A4 and A7), `amend.py` (writes A1–A7 into the case copy), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `ByteBuffAllocator.create(conf, true)` with the key at 0, 1, 10, 100, 37 (alias), the derived default 620 (handler count 10) and the shipped default 1860; demand N + 50 single buffers + 5 × 665,600 B; recycle phase; 16-thread concurrency at caps 10 and 100; positive-direction control cap 1000 / demand 200. Cluster (B3): pseudo-distributed HBase 2.6.7 on the local FS, one RegionServer, 1,000,000 rows of 1000 B in 8 regions, two concurrent `pe scan 32` with `--caching=2000 --cacheBlocks=false`, runs C0 (pool disabled), C1 = 64, C2 = 512, C3 = default (1860), C4 = 8192 (non-binding control); C5 (alias) not run (A6). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the number of direct `ByteBuffer`s the RegionServer pool creates, × `buffer.size` (66,560 B) = off-heap bytes. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit 0/1/10/100/37/620/1860 (default); cluster 64/512/1860 (default)/8192 plus pool disabled (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | JDK `direct` BufferPoolMXBean (`MemoryUsed`, `Count`) in both tiers and the direct/heap kind of every held buffer (unit). Gap named in B3d: Netty no-cleaner memory; A3 adds the JDK temporary-buffer cache and records Netty memory by NMT. |
| A. Core question | usage driven to the limit and past it | Met | Unit demand N + 50 and N + 100 by construction; cluster per-RPC demand ≈ 32–64 buffers × up to 30 handlers (B3c, A3), C4 as the measure of demand; escalation pre-declared (A6.3). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f gave "10 heap buffers (or 1…)" for phase 2, "expected = N" for the U3 concurrency (demand ≤ 48 < 100), and no verdict words; B3f's C3 "= min(D, 1860)" ties one run to another run's D, and "≥ 50 % heap" for C1 is not needed by the claim. **Amended** (A3, A4, A7): exact source-derived bands, the claim-needed ones banded, the rest recorded. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | Rows existed but without verdict words or stated weight; row 3 ("rerun alone" / "repeat C0") had no decision rule. **Amended** (A4, A7). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: heap buffers returned by `allocateOneBuffer` once used = N (only path: `getBuffer()` null, `:284-292`); cluster: the RegionServer log line of the true branch (`:387-391`) with the cap value. |
| B. Logic | alternative explanations and their controls | Partly → Met | C0, C4, U0, recycle phase as filed. Not covered: JDK temporary direct buffers cached per thread (the filed `maxCachedBufferSize=262144` keeps 66,560-B copies) would inflate C1/C2 only. **Amended** (A3, A5: `=0`). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A2–A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed runbook used `mvn install` (overwrites shared `~/.m2`), a full build, `start-hbase.sh` (needs ssh to localhost), `jps`, `$RUN` paths. **Amended** (A1, A5, A6). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Compaction-finished and "all regions open" conditions not machine-checkable; no warm-up arm; no rule for a non-binding C2. **Amended** (A2, A6). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | ≈ 1.1 GB data on 687 GB free; RS 2 GiB heap + ≤ 1 GiB direct; 87 GiB free RAM; unit pool ≤ 123.8 MB under a 2 GB direct limit. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ByteBuffAllocator.java:71,96,121,162-197,208-214,284-350,355-368,376-412`; `RSRpcServices.java:1325`; `MetricsRegionServerWrapperImpl.java:1217-1239`; `MetricsRegionServerSource.java:627-638`; `HFileReaderImpl.java:1311-1330`; `HFileBlock.java:1700`; `ServerCall.java:161-170,307-315,352-357`; `NettyRpcServer.java:290-312`; `HeapByteBufAllocator.java`; `NettyEventLoopGroupConfig.java:44-74`; `bin/hbase:184-190,642,700-702,870`; `PerformanceEvaluation.java:2110-2140,2842-2880`. All as cited. Not in the file: the scanner's blocks are released when the cell block is built (shipped callback at the end of `setResponse`), not when the response ships — recorded in A3, demand estimate unchanged. |

**Retained copies and noise counted before the freeze (A3).** Unit: phase 1 holds N pooled direct + 50 heap buffers; phase 2 is
one heap buffer of 665,600 B per call (not 10); phase 3 recycles N and adds 50 heap; the concurrency demand is ≤ 16 × 3 = 48
buffers, so CU3 (cap 100) is a non-binding control; allowance ±1 MiB on every direct delta (surefire/JDK temporaries). Cluster:
per RPC the data blocks (until the cell block is built) and the ≈ 32-buffer cell block (until the Netty write completes); the JDK
temporary-buffer cache set to 0 so heap-fallback copies cannot stay in the JDK `direct` pool; Netty's own direct memory is outside
`BufferPoolMXBean` (NMT, recorded); allowance 16 MiB on the final reading; the pool is monotone, so the final reading bounds
every earlier sample.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths; `copy-source.sh` copy; no `mvn install`/build (unit: `mvn -pl hbase-common test` online; cluster: copy of the built distribution); JDK 8; `hbase-daemon.sh` start/stop with pid waits | Applied 2026-12-08, uncommitted (frozen sha256 above) | Filed build overwrites the shared `~/.m2`; ssh to localhost fails on the nodes |
| R2 (A2) | One looping `@Test` with a discarded warm-up arm; GC + finalization before every `D0`; bands applied by `analyze.py` | Applied 2026-12-08 | Orders 7/14 lesson; one place for the bands |
| R3 (A3, A4) | Source count of every copy; exact unit bands; CU3 non-binding; verdict words | Applied 2026-12-08 | Last-batch lesson (count every copy, state the allowance) |
| R4 (A3, A5) | `-Djdk.nio.maxCachedBufferSize=0` instead of 262144; NMT and GC log on the RS as recorded instruments | Applied 2026-12-08 | 66,560-B heap-fallback copies are below 262,144 and cacheable per thread: a retained direct copy in C1/C2 only |
| R5 (A6, A7) | Machine-checkable compaction/region waits; pre-declared escalation (4 scans) if C2 does not bind or C4 ≤ 512; C3/heap-share/B recorded only; memory band on the final reading | Applied 2026-12-08 | Order-3 lesson (band only what the claim needs); a cross-run C3 prediction can miss on run-to-run demand |
| R6 | State in A3 that the scanner releases its blocks when the cell block is built, not when the response ships | Left for stage 3 (recorded in A3) | Does not change the prediction |
| R7 | C5 (alias in the daemon) | Left out (A6.4) | Optional; U6 covers the alias |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; readings carry Unix epoch seconds. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o20 throughout (`jingsong-hbase-s4 o20 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for tests, daemons and PE clients; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` |
| Local source copy | `copy-source.sh pc99:$R/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `0b7ee56ac` (`run1/copy-source.log`); only the probe class added (`git status`: one untracked file, `run1/unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$R/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries, `hbase-mapreduce-2.6.7-tests.jar` present (`run1/cluster/cluster-run-precheck.log`) |
| Case-file commit / harness commit | case file as at `0b7ee56ac`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m -Xms1000m`, Parallel GC, max heap 2,051,014,656 B = max direct memory, `sun.nio.PageAlignDirectMemory` unset (`ENV` line, `run1/unit/lines-TestMaxBufferCountCap.txt`). Cluster: RegionServer `-Xmx2g -XX:MaxDirectMemorySize=1g -XX:+UseConcMarkSweepGC -Djdk.nio.maxCachedBufferSize=0 -XX:NativeMemoryTracking=summary` plus a GC log; Netty server allocator `HeapByteBufAllocator`; ZooKeeper, master and PE clients `-Xmx2g -XX:MaxDirectMemorySize=1g`, CMS (`run1/cluster/cluster-run-all.log`) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); `hbase.rootdir=file://$R/cluster/data/hbase` |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount-run1/` (`unit/`: surefire output and reports; `cluster/out/<run>/`: daemon logs, GC log, samples, readings, NMT, jstat, PE outputs), trimmed after the run to 3.8 MB (§8) |

`$R` = `/mydata/jingsong-s4-hbase/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount-run1`.

## 3. Runbook defects

None that stopped a run. Two notes, neither changes a reading or a band:

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | run 1, cluster, load (A6.1) | store-file listing after the compaction | `cluster-run.sh` listed files under `*/info/*`, but PE's family is `info0`, so the logged list was empty (`run1/cluster/cluster-run-all.log`, "store files:"). The compaction itself finished: `du` fell from 2015 MB to 1008 MB and each of the 8 regions holds one 132,000,187–132,000,221-B store file (listed after the runs, `run1/cluster/out/load/store-files-after-load.txt`); the RegionServer log has 16 "Completed compaction" lines. | none needed (logging only) | 2026-12-08 | none |
| — | run 1, cluster, sampler | B3d sampling | The allocator attributes come from the metrics bean, cached ≤ 10 s, while `java.nio` `MemoryUsed` is live, so a few samples during the 8-s scans show the old `used` next to the new `MemoryUsed` (e.g. C1 at 1796723794: used=1, MemoryUsed 7,438,341; `run1/cluster/out/C1/samples.txt`). Expected by A6.5; the bands use the final reading 30 s later, where both agree. | none | 2026-12-08 | none |

## 4. Run 1

**Scope:** both tiers as amended. Unit: U0–U6, CU2, CU3, PC (after the discarded warm-up arm). Cluster: load, then C0, C1, C2,
C3, C4 with two concurrent `pe scan 32`; no escalation was needed (C4 used 1171 > 512, C2 used 512); C5 not run (A6.4).
**Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`. Unit tier 04:49:58–04:50:11 EST (surefire 09:50:08–09:50:10 UTC); cluster 04:50:23–05:04:04 EST (node 02:50:23–03:04:04 MST). Freeze 04:49:55 EST (epoch 1796723395) is before every reading.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestMaxBufferCountCap.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 105 claim
checks, 0 failed; surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/org.apache.hadoop.hbase.io.TestMaxBufferCountCap.txt`;
`WARMUP done` printed before the first measured case)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Total (= `maxBufCount`) per case | U0 0, U1 1, U2 10, U3 100, U4 620 (handler 10 × 31 × 2), U5 1860 (shipped default), U6 37 (alias; `aliasGet=37 keyGet=37`) — all as expected | `lines-…txt` (`phase=created`, `U6 phase=conf`) |
| Phase 1 (K = N + 50 single buffers held) | every case: used = N, held direct = N, held heap = 50, heapBytes = 3,328,000, poolBytes = N × 66,560, dD = N × 66,560 **exactly** (U5: 1860 / 123,801,600 B; U4: 620 / 41,267,200 B; U0: 0 / 0 B), dCount = N | `ROW U* phase=1` |
| Phase 2 (5 × `allocate(665,600)`, all held) | every case: 0 direct buffers, each result one heap buffer of 665,600 B (`shapes=0:0d1h:665600/…`), heap +3,328,000; used and dD unchanged | `ROW U* phase=2` |
| Phase 3 (release all, K buffers again) | every case: used = N, held direct = N (recycled), poolBytes +N × 66,560, heap +3,328,000, dD = N × 66,560 unchanged | `ROW U* phase=3` |
| After `clean()` | dD = 0, dCount = 0 in every case | `ROW * phase=clean` |
| CU2 (cap 10, 16 threads × 2000 × `allocate(3 × 66,560)`) | used 10, max used seen by any thread 10, dD 665,600 B, heapBytes 3,090,114,560 (fallback), 0 errors | `ROW CU2 phase=conc` |
| CU3 (cap 100, same load; non-binding, A3) | used **48** (= 16 × 3, the source maximum of A3), dD 3,194,880 B, heapBytes 0 | `ROW CU3 phase=conc` |
| PC (cap 1000, demand 200) | used 200, 200 direct, heapBytes 0, dD 13,312,000 B = 200 × 66,560 | `ROW PC phase=1` |
| Pool-full INFO line (recorded) | one line per single-threaded allocator with the cap value (2, 0, 1, 10, 100, 620, 1860, 37) and **14 lines** from 14 CU2 threads at the same millisecond | `run1/unit/poolfull-log-lines.txt` |

**Cluster tier** (readings: `run1/cluster/out/<run>/{idle-reading,samples,final-reading}.txt`; bands by `analyze.py`,
`run1/cluster/analyze-cluster.txt`: 27 claim checks, 0 failed. B = C0's final `MemoryUsed` = 3,178,501 B. Each run: two PE
scans, 64 clients × 31,250 rows, all 64 `Finished TestClient` lines, no exception, 8 s; `run1/cluster/out/<run>/pe-summary.txt`)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| pool disabled | C0 (baseline) | Total / Used / MemoryUsed / heap bytes | 0 / 0 / 3,178,501 B (Count 68) / 2,201,605,166 B (all heap); no pool-full line | `out/C0/final-reading.txt`, `out/C0/poolfull-log-lines.txt` |
| 64 | C1 | Total / Used (max over 8 samples = final) | 64 / **64** | `out/C1/samples.txt`, `final-reading.txt` |
| 64 | C1 | MemoryUsed − B | 4,259,840 B = 64 × 66,560 exactly (within run: +63 buffers, Count +63, MemoryUsed +4,193,280 = 63 × 66,560) | `out/C1/{idle,final}-reading.txt` |
| 64 | C1 | disallow evidence | 9 × `Pool already reached its max capacity : 64 …` (RPC handler threads); heap allocation 3,654,473,728 B vs pool 782,812,160 B (heap share 0.82) | `out/C1/poolfull-log-lines.txt`, `final-reading.txt` |
| 512 | C2 | Total / Used | 512 / **512** | `out/C2/samples.txt`, `final-reading.txt` |
| 512 | C2 | MemoryUsed − B | 34,078,720 B = 512 × 66,560 exactly (within run: +511, Count +511) | same |
| 512 | C2 | disallow evidence | 13 × `… max capacity : 512 …`; heap 617,926,173 B vs pool 3,822,474,240 B (share 0.14) | `out/C2/poolfull-log-lines.txt` |
| default (1860) | C3 | Total / Used | 1860 / 1400 (not binding: demand in this run 1400) | `out/C3/final-reading.txt` |
| default (1860) | C3 | MemoryUsed − B | 93,184,000 B = 1400 × 66,560 exactly; no pool-full line; heap 994,036 B (sub-minimum allocations only) | same, `out/C3/poolfull-log-lines.txt` |
| 8192 | C4 (positive control) | Total / Used = D | 8192 / **1171** (> 512 and > 64) | `out/C4/final-reading.txt` |
| 8192 | C4 | MemoryUsed − B | 77,941,760 B = 1171 × 66,560 exactly; no pool-full line; heap 1,033,129 B | same |
| all | C0–C4 | Used ≤ Total at every sample | yes (8 samples per run; used monotone) | `out/*/samples.txt`, `analyze-cluster.txt` |
| recorded | C0–C4 | NMT `Internal` committed (KB) | 186,676 / 190,803 / 220,005 / 277,685 / 262,754; minus used × 66,560: 186,676 / 186,643 / 186,725 / 186,685 / 186,639 (constant) | `out/*/nmt-final.txt`, `run1/cluster/nmt-internal-summary.txt` |
| recorded | C0–C4 | RS young GCs during the run (CMS ParNew lines) | 22 / 16 / 12 / 11 / 11; `VmRSS` final 1,211,236 / 1,169,456 / 1,137,476 / 1,053,036 / 1,084,100 kB | `out/*/gc-rs.log`, `out/*/rss-final.txt` |
| recorded | C3 vs filed "min(D, 1860)" | cross-run | C3 used 1400, C4's D 1171: demand differs by run (A7 made this recorded only) | `analyze-cluster.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: one surefire fork, `-Xmx2200m -Xms1000m`, Parallel GC, max direct memory 2,051,014,656 B, no page
   alignment [observed: `run1/unit/lines-…txt` `ENV`], warm-up arm before the first case [observed: `WARMUP done`], surefire 1/0/0/0
   [observed: `run1/unit/…TestMaxBufferCountCap.txt`]; demand exceeded every cap by 50 (+50 in phase 2) [observed: `ROW U* phase=1`
   `K=N+50`]. Cluster: the RegionServer ran with `-Xmx2g -XX:MaxDirectMemorySize=1g`, CMS, `-Djdk.nio.maxCachedBufferSize=0`, NMT
   [observed: `run1/cluster/cluster-run-all.log`, "rs pid … cmdline"], `HeapByteBufAllocator` for Netty [observed: `out/C1/hbase-…-regionserver-….log`
   "Using org.apache.hadoop.hbase.ipc.HeapByteBufAllocator"], each setting reached the allocator (Total = 0/64/512/1860/8192)
   [observed: `final-reading.txt`], 10 regions open before every run, 1,000,000 rows read twice per run [observed: `pe-summary.txt`],
   demand C4 = 1171 > 512 > 64 [observed: `out/C4/final-reading.txt`]. Valid.
2. **Readings.** No gaps. Every direct-memory delta equals used × 66,560 B to the byte, in both tiers [observed: `analyze-unit.txt`,
   `analyze-cluster.txt` `diff=0`], so neither allowance (1 MiB, 16 MiB) was used. Two unusual readings, both recorded only: the
   pool-full line, coded "log once", appears 14 times in CU2 and 9/13 times in C1/C2 [observed: `poolfull-log-lines.txt`]; C3's
   demand (1400) differs from C4's (1171) [observed: `final-reading.txt`]. Sample staleness of the metrics bean: §3.
3. **Matched row.** Unit B2g row 1, "used = N and ΔD = N×66560 in every case while heapAllocationBytes = (demand−N)×66560 — Claim
   confirmed at unit level", with row 7 "U0 shows ΔD ≈ 0 and all heap" [observed: `analyze-unit.txt`, all 105 claim checks PASS;
   U0 dD 0, heap 50 × 66,560]. Disallow evidence: the 50 heap buffers `allocateOneBuffer` returned once used = N [observed: `heldHeap=50`].
   Cluster B3g row 1, "C1/C2: Used = cap, direct − B ≈ cap×66560, heap allocation bytes grow, log line present; C4: Used = D > 512
   — Claim confirmed" [observed: `analyze-cluster.txt`, 27 claim checks PASS; C1 64 / 4,259,840 B / 9 lines; C2 512 / 34,078,720 B /
   13 lines; C4 1171].
4. **Excluded rows.** Unit row 2 (used > N; Refuted): max used = N in every phase, CU2 max seen 10 [observed: `ROW CU2`]. Row 3
   (ΔD > N×66560 + 1 MiB): largest deviation 0 B. Row 4 (used grows in phase 3): phase-3 used = N. Row 5 (total ≠ expected): all
   as expected. Row 6 (heap 0 with demand > N): heapBytes 3,328,000 per phase. Cluster row 2 (Used > Total; Refuted): none in 40
   samples + 5 finals. Row 3 (direct − B > cap×66560 + 16 MiB; Refuted): C1/C2 deviation 0 B. Row 4: Totals as configured.
   Rows 5–6 (D ≤ 512 / ≤ 64): D = 1171. Row 7 (C1/C2 Used < cap): 64 and 512 [observed: `analyze-cluster.txt`].
5. **Observed vs. inferred.** The verdict rests on observed values. Inferred: (a) the JDK `direct` pool sees every pool buffer
   [inferred: `getBuffer` allocates only with `ByteBuffer.allocateDirect` (`:398`), and the within-run Count delta equals the used
   delta in every run]; (b) Netty's own off-heap memory does not follow the key [inferred: NMT `Internal` minus the pool's bytes is
   186.6–186.7 MB in all five runs, `nmt-internal-summary.txt`; NMT Internal also contains other `Unsafe` users].
6. **Deviations and gaps.** A1–A7 (runbook, bands, `maxCachedBufferSize=0` instead of 262144, NMT added). C5 not run. One RegionServer,
   local FS, no HDFS and no BucketCache: other off-heap users (A4 of the case) are outside the claim. The cap is on buffers the pool
   *creates*; with a non-binding cap (C3, C4) the pool grows to the demand and never shrinks (monotone, `samples.txt`).
7. **Core question.** Usage follows the constraint: the pool's direct memory is exactly used × 66,560 B, the count stops at the
   configured value at every binding value (unit 0/1/10/37/100/620/1860, cluster 64 and 512; parts 1, 3), with the excess served
   from the heap (unit heapBytes, cluster heap share 0.82/0.14) and the true branch logged (part 3); the same workload grows the
   pool to 1171–1400 buffers when the cap does not bind (C3, C4; part 4). `hbase.server.allocator.max.buffer.count` caps the
   RegionServer pool's off-heap memory at `count × buffer.size`; it does not cap the heap fallback (C1 moved 3.65 GB of
   allocation to the heap).

**Conclusion (one line):** B2g row 1 and B3g row 1 — confirmed (caps), both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/lines-…txt` (`ENV`, `WARMUP done` before `ROW U0`), the surefire summary (1/0/0/0), `cluster-run-all.log` (RS cmdline `-Xmx2g -XX:MaxDirectMemorySize=1g … -Djdk.nio.maxCachedBufferSize=0 … NativeMemoryTracking=summary`; "ready … regions=10" before each run; "no escalation needed"), `out/C1/hbase-…-regionserver-….log` (HeapByteBufAllocator line). Freeze epoch 1796723395 < first unit reading (surefire start 1796723398) < cluster start 1796723423. |
| 2. Readings | yes | Re-read `out/C1/samples.txt` (stale `used=1` beside `memUsed=7438341` at 1796723794, then 64), `out/C2/poolfull-log-lines.txt` (handler threads 28 and 9 at 09:58:50,421), `run1/unit/poolfull-log-lines.txt` (14 lines at 09:50:09,766). |
| 3. Matched row | yes | Re-read `ROW U2/U4/U6 phase=1-3` and `U0 phase=3` lines and every final reading (C0 3,178,501; C1 7,438,341 used 64; C2 37,257,221 used 512; C4 81,120,261 used 1171): 7,438,341 − 3,178,501 = 4,259,840 = 64 × 66,560; 37,257,221 − 3,178,501 = 34,078,720 = 512 × 66,560; 81,120,261 − 3,178,501 = 77,941,760 = 1171 × 66,560. |
| 4. Excluded rows | yes | Every claim check in `analyze-unit.txt` and `analyze-cluster.txt` is PASS; the analyzer was checked on known-answer inputs before the freeze (`run1/known-answer/known-answer-results.txt`). |
| 5. Observed vs. inferred | yes | (a) within-run dCount = dUsed in C1–C4 (63/511/1399/1170); (b) `nmt-internal-summary.txt` recomputed from `out/*/nmt-final.txt`. |
| 6. Deviations and gaps | yes | Amendments are dated in `run1/case-amended.FROZEN.md`; the two §3 notes are logging/caching only. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob at seven unit values and two binding cluster values plus the default, with direct disallow evidence (heap fallback, the log line) and a non-binding control from the same workload (C4, PC, CU3). |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 is settled from run 1's raw files; every band matched exactly; the result neither refutes
the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` in both tiers (unit and
cluster Confirmed).

**Claim tested (B1):** "In an allocator created with `hbase.server.allocator.pool.enabled=true`: the number of direct buffers the
RegionServer's `ByteBuffAllocator` creates (`usedBufCount`) never exceeds `hbase.server.allocator.max.buffer.count`; the pool's direct
memory equals `usedBufCount × buffer.size`, so it never exceeds `max.buffer.count × buffer.size`; once the cap is reached, further
demand is served from the Java heap (`heapAllocationBytes` grows) instead of growing off-heap usage. The claim is wrong if the count
or the pool's direct bytes exceed the cap under demand that is larger than the cap." "Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1 (+ row 7 control) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — B3g row 1 | caps | run 1 + self-check | 2026-12-08 |

**Owner calls.** None needed for the verdict. One note: the as-filed B3f predicted C3 = min(D, 1860) with D from C4; read literally
it would miss (C3 1400, C4 1171, demand differs by run). A7 made it recorded-only before the freeze (order-3 lesson); under the
filed text it would have been a band miss with no bearing on the cap.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first).**
- The "log once" flag `maxPoolSizeInfoLevelLogged` (`ByteBuffAllocator.java:135,387-391`) is a plain field with no synchronization,
  so concurrent handlers that hit the cap at the same moment each log the line (14 lines from 14 threads in the unit concurrency
  phase; 9 and 13 lines from RPC handlers in C1/C2). Cosmetic.
- The cap bounds only the pool's off-heap memory; the overflow goes to the heap without bound (C1: 3.65 GB of heap allocation for
  2 × 1 GB of scans, 82 % of all allocator bytes) — as the case says. Netty's own off-heap memory (≈ 187 MB NMT `Internal` here,
  constant across runs) is outside this key.
- The reference guide's default (1890) differs from the code's 1860 (case A1); confirmed at runtime: U5 and C3 Total = 1860.
- The pool never shrinks: after one burst it keeps `min(peak demand, cap) × 65 KB` of direct memory for the life of the
  RegionServer (C3: 93 MB after 8 s of scans).

**Feedback filed:** the case file's section D "Stage-4 feedback" written in `case-amended.md` (the coordinator files it into the case
file); amendments A1–A7 in that copy. Node: no process left (java 0, HBase ports 0, no helper process), run folder trimmed to 3.8 MB
(source copy, distribution copy, data and pid dirs deleted; logs, conf, harness, readings kept).
