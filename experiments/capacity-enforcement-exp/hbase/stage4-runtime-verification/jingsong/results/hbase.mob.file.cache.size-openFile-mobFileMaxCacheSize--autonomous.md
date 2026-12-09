# hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous — stage-4 results  <!-- file: results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md -->

> **Case:** [`hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md) (queue order 58)
>
> **Status:** verdict filed (run 1 + self-check, 2026-12-08; cluster tier restarted once after a pre-reading-type design defect, A14; no run 2)
>
> **Outcome class:** true positive — estimate positive, effect caps: both tiers Confirmed — caps (unit: open MOB readers peak at exactly S + 1 = 11 / 51 and settle at the modelled 8 / 44 with 200 files read, live heap 1.3 / 7.0 MB vs 31.8 MB at the default 1000 (159 KB per cached reader), every eviction logged; cluster: one RegionServer, 2000 MOB files, final cached readers = live `CachedMobFile` = open MOB fds = 0 / 12 / 185 / 1001 / 2003 at S = 0 / 20 / 200 / 1000 / 5000, heap above the S = 0 arm 1.7 / 27.7 / 150.1 / 300.3 MB (150 KB per reader), 181 / 18 / 2 / 0 eviction calls as modelled; concurrent readers settle ≤ S + T with no leaked reader)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f and B2g (unit), B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e; the case file's feedback
> section is its section D. Protocol: [`README.md`](../../../../stage4-runtime-verification/README.md).
>
> **Node and versions:** `pc75`, Ubuntu 22.04.2 (`5.15.0-203-generic`), OpenJDK 1.8.0_514, Maven 3.6.3; repository
> HEAD `1084d7886` (session start) / `8275cbdc9` (at the freeze; case file unchanged since `bfec79492`); as-filed sha256
> `78bec2ee289996ef05e35fbbe4931ce5aa0d64a59a6ef010ec7cfbfd3e591a68`; frozen sha256
> `06f1e1f704215f93b2830ec90586cda2e442b01ed552efcdb69a049fd58564a4` (A1–A13: unit tier and cluster attempt a) and
> `0bdd06538a9a498afa1ae857a7d0c1c7ee04b2f74c57984fd33a0b23e60e7f9b` (+ A14: cluster attempt b, the filed cluster run);
> full raw logs `pc75:/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-run1/`.
> Raw excerpts: [`hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous/run1/`](hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous/run1/).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: commit `bfec79492` (unchanged at the session-start HEAD `1084d7886` and at the freeze HEAD `8275cbdc9`), sha256 `78bec2ee289996ef05e35fbbe4931ce5aa0d64a59a6ef010ec7cfbfd3e591a68`. After the audit's amendments A1–A13 (all 2026-12-08, before any reading of run 1): **frozen sha256 `06f1e1f704215f93b2830ec90586cda2e442b01ed552efcdb69a049fd58564a4`** (`run1/case-amended.FROZEN.md`, read-only copy), frozen at 2026-12-08 22:56:56 EST (20:56:56 MST on the node), before run 1 started (`run1/FREEZE.txt`). |
| **Harness** | [`../harness/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous/`](../harness/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous/): `TestMobFileCacheBound.java` (unit probe, `serialBound` and `concurrentOvershoot`), `unit-run.sh`, `MobCacheLoad.java` (cluster client: create / load / loadw / check / warm / read / readpar), `cluster-run.sh`, `sampler.py` (1 s RS `/jmx` + `/proc/<pid>/fd` sampler), `cachesim.py` (serial model of the cache, source of every exact count band), `analyze_unit.py`, `analyze_cluster.py`, `known_answer.py` + `known-answer.tar.gz`, `amend.py` (inserts A1–A13), `chain.sh` (runs run 1 in order on the node), `measure-lib.version`. Not committed by this session (the coordinator files them); hashes at the freeze in `run1/pre-freeze/harness-sha256.txt`. |
| **Tiers and values** | Unit (B2): `hbase.mob.file.cache.size` S = 0, 10, 50, 1000 (default) on one region with F = 200 MOB files of 1000 one-block cells, 200 serial Gets on distinct files; concurrent S = 10, 32 threads × 6 rounds, 3 repeats. Cluster (B3): one RegionServer (pseudo-distributed, local FS), table `mobt` with 2000 MOB files (20 regions × 100 flushes), S = 0, 20, 200, 1000 (default), 5000 with 2000 serial Gets each after a 3-file warm-up, and a concurrent arm S = 20 with 32 client threads (30 RS handlers). |
| **Audit bottom line** | **Ready after amendments** (A1–A13) — 2026-12-08. |
| **Re-freeze (cluster tier)** | After cluster attempt a, amendment A14 (B3g flatness-rule scope; §3 D1): **frozen sha256 `0bdd06538a9a498afa1ae857a7d0c1c7ee04b2f74c57984fd33a0b23e60e7f9b`** at 2026-12-08 23:17:19 EST (`run1/case-amended.FROZEN-A14.md`, `run1/FREEZE.txt`), with `analyze_cluster_v2.py` (inserted by `amend_a14.py`; hashes `run1/pre-freeze/harness-sha256-A14.txt`; known-answer 26/26 for v1 and v2). Bands A10 unchanged. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: a count of cached MOB readers, each holding an fd and its HFile load-on-open data (root index ≈ 1000 entries) on the heap; bytes = count × per-reader footprint. B2d/B3d measure the bytes (heap delta) as well as the count. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Unit 0 / 10 / 50 / 1000 (default); cluster 0 / 20 / 200 / 1000 (default) / 5000. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A4, A9) | Filed: `MemoryMXBean` after `System.gc()` (TLAB-granular, orders 16/26) and `jcmd GC.heap_info`; replaced by measure-lib `live-heap` (histogram Total + exact live `CachedMobFile` / `HFilePreadReader` counts) and `/proc/<pid>/fd`. |
| A. Core question | usage driven to the limit and past it | Met | Unit F = 200 against S ≤ 50 (32 and 6 evictions); cluster F = 2000 against S ≤ 1000. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; controls S = 0 (disabled) and S = 1000 / 5000 (uncapped). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met (A5, A10) | Counts exact as filed; heap only as "≈ k × count"; A5/A10 freeze relation bands with a source floor for k and stated allowances; cluster counts updated for the warm-up (cachesim). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met (A6, A11) | Filed rows cover exceed, leak, flat, not-MOB; missing/NA readings, positive control not moving and the Partial mapping added. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met (A4, A9) | Ceiling = S + 1 per S; disallow evidence: the evicted counter and, added, one `MobFileCache Statistics` INFO line per `evict()` call (`MobFileCache.java:142`, `:320-330`), counted in the read window. |
| B. Logic | alternative explanations and their controls | Met | Disabled cache (S = 0), uncapped (S = 1000 / 5000), block cache constant across arms (MOB blocks not cached; S = 0 heap reference, A10), compactions and chores out of the window, eviction thread at 86400 s, warm-up arm. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1 + B2f/B3f tables. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met (A2, A7, A8) | As filed: `mvn install` from the copy (forbidden here), `-DargLine` (replaces `hbase-surefire.argLine`), `start-hbase.sh` (needs ssh to localhost), shell table creation, `HBASE_REGIONSERVER_OPTS=-XX:+UseG1GC` without `HBASE_OPTS` (conflicts with the CMS default), node `ulimit -n` 1024 (the RS needs > 4000 fds). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A3, A8, A9) | 2 s / 5 s sampling against a 5 s refresh + 10 s JMX cache, baseline timing, warm-up and waits made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Listed as work for step 1; written here; `pc75` has JDK 8, Maven 3.6.3, the built distribution and `~/.m2` 2.6.7. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 220 MB of MOB files per fork, ~1 min per arm; cluster 2.3 GB MOB + 2.1 GB WAL on `/mydata` (692 GB free), load 141 s; RS heap 3 GiB vs ≤ 2003 readers × ~150 KB. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `MobFileCache.java:104-106, 136-170, 204-235, 320-330`; `CachedMobFile.java:44-50, 88-103`; `MobFile.java:114-127`; `HMobStore.java:403-431`; `HRegionServer.java:694-700`; `MetricsRegionServerWrapperImpl.java:1053-1060`; `MobUtils.java:576` (MOB writer uses the family block size); `FSDataInputStreamWrapper.java:108-155`; `HFileBlockIndex.java:420-433` — as cited (checked in `~/hbase-2.6.7`, rel/2.6.7). One filed statement does not hold for the unit tier: see R14. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| R1 | Correct B1's concurrent clause: settled size ≤ S + T, transient ≤ S + 2T − 1 | A1 (2026-12-08) | a thread whose `evict()` loses `tryLock` puts anyway (`MobFileCache.java:139-141`); the filed "≤ S + T" for the sampled max is not what the code guarantees |
| R2 | Run from a `copy-source.sh` copy with `mvn -pl hbase-server test`, no `install`, no `-DargLine`; raise `ulimit -n` | A2 | shared `~/.m2`; order 43; ~800 streams at F = 200 |
| R3 | Batch SKIP_WAL load; separate warm-up region and cache before every baseline; 3 concurrent repeats | A3 | speed; order 7 (first-baseline drift) |
| R4 | measure-lib `live-heap` (Total + class counts) instead of `MemoryMXBean`; fds split data / `.crc`; Statistics lines as disallow record | A4 | orders 16/26 (TLAB); direct evidence of the disallow branch |
| R5 | Unit bands exact (cachesim) with heap floor and allowances | A5 | "≈" is not a frozen band (order 16) |
| R6 | Unit mapping incl. NA / control | A6 | every outcome has a row |
| R7 | Node distribution, `hbase-daemon.sh`, `HBASE_OPTS=-XX:+UseG1GC`, 3 GiB RS heap, `ulimit -n 65536` | A7 | runnable on these nodes (environment.md §4; order 26) |
| R8 | Client-created tables with `DisabledRegionSplitPolicy`; warm-up table read before every baseline; full restart per arm | A8 | orders 5–6, 7 |
| R9 | 1 s JMX + `/proc/<pid>/fd` sampler; baseline/end after quiet periods; live-heap; Statistics lines in a log-line window | A9 | JMX 5 s refresh + 10 s cache (orders 10–12) |
| R10 | Cluster bands from cachesim with the warm-up; heap against the S = 0 arm; concurrent bounds with T = 30 handlers | A10 | warm-up shifts the filed counts; block cache constant offset |
| R11 | Cluster mapping | A11 | every outcome has a row |
| R12 | Trim the run folder instead of deleting it | A12 | keep logs as evidence |
| R13 | Analysis scripts frozen with the design | A13 | pipeline review item 3 |
| R14 | (stage 3) B2f's "c = 1, no `.crc` stream because `HFileSystem` turns off FS checksum verification" holds in the RegionServer but not in the unit tier: a region built with `createRegionAndWAL` uses a plain `LocalFileSystem`, which `FSDataInputStreamWrapper` wraps in `new HFileSystem(fs)` without disabling verification, so each reader also holds a `.crc` stream (2 fds per reader; instcheck: `crcFds` = `mobFds`) | left for stage 3 | the frozen band counts data-file fds only (A4) |
| R15 | (stage 3) B3d's M4 (`GC.run; sleep 5; GC.heap_info`) and B2d's O4 read heap including TLAB/eden and floating garbage; per-reader k is better read from a histogram | applied as A4/A9 | orders 16/26 |

### 1.2 Analysis scripts at freeze

The bands are applied only by these scripts. They were written before any reading of run 1, tested on hand-made
known-answer inputs (built by `known_answer.py` from the real instcheck outputs, packed as `harness/known-answer.tar.gz`)
and end to end on the real pre-freeze instcheck runs (`run1/pre-freeze/`): unit with F = 40 (S = 0 / 10 / 1000 serial,
S = 10 concurrent, 1 round) and cluster on the full run-1 data set with n = 60 reads (S = 0 / 10 / 5000 serial, S = 10
concurrent). Counts, bytes and Statistics lines were read by hand against `summary-*.txt`, `log-extract.txt`,
`sample.tsv`, `livheap-*.json` and `rslog-window.txt` of those runs.

| File | sha256 (first 16) | Known-answer inputs (expected → actual) |
|---|---|---|
| `cachesim.py` | `bf22a04489f22852` | reproduces the filed B2f/B3f tables (S = 10 / 50 / 1000 with F = 200: 11/8/192, 51/44/156, 200/200/0; F = 2000: 20 / 182 / 998 / 2000) and `TestMobFileCache` (S = 2: 3 opens → 3); predicted every instcheck count exactly (unit S = 10, F = 40: 11 / 10 / 30 / 5 calls; cluster S = 10, n = 60, W = 3: 9 / 54 / 9 calls) |
| `analyze_unit.py` | `d8d0dbb8deb6bddb` | unit-pass → Confirmed ✔; refute-count, refute-leak, refute-heapflat, refute-conc-leak → Refuted ✔; partial-heap0, partial-stats, partial-conc → Partial ✔; marker-echo (an indented echoed `O58-RESULT` with bogus values and a non-log4j marker/Statistics line) → Confirmed ✔ (ignored); missing-arm, heap-NA (`{"error": …}` live-heap file), surefire-fail, control-flat (dLive(1000) below the floor), bad-values → Not confirmed ✔. **End to end:** real unit instcheck → Confirmed - caps, 54 PASS (`run1/pre-freeze/unit-instcheck-analysis.txt`). |
| `analyze_cluster.py` (v1, frozen) | `b11fc673aeeb098c` | cluster-pass → Confirmed ✔; refute-count, refute-leak, refute-heapflat → Refuted ✔; partial-stats, partial-par → Partial ✔; na-end-sample (all-NA JMX at the end) → Not confirmed ✔; na-one-run-sample (one NA sample in the window) → Confirmed ✔; control-flat, missing-arm, client-bad → Not confirmed ✔; marker-echo (an `echo O58C-READ-END` line, a non-`mob.MobFileCache` line with the words) → Confirmed ✔. **End to end:** real cluster instcheck → Confirmed - caps, 49 PASS (`run1/pre-freeze/cluster-instcheck/analysis.txt`). |
| `known_answer.py` | `37141662a6890912` | `run1/pre-freeze/known-answer-results.txt`: 25 inputs, 0 mismatches at the freeze (26 with the flat case added for A14, 0 mismatches for v1 and v2). |
| `sampler.py` | `0156bfccdffbe647` | instrument; its NA output exercised by na-end-sample / na-one-run-sample |
| `analyze_cluster_v2.py` (A14, after attempt a) | see `run1/pre-freeze/harness-sha256-A14.txt` | identical to v1 except the flatness rule's scope (A14); 26/26 known-answer inputs; end to end on attempt a's real data (`run1/cluster-attempt-a/analysis-v2.txt`). |

Two defects were found by these checks and fixed **before the freeze and before any reading of run 1**: (1) the
end-to-end cluster instcheck showed that the RegionServer's log layout has no line number (`mob.MobFileCache:
MobFileCache Statistics`, while the unit test layout prints `mob.MobFileCache(327):`), so the first `analyze_cluster.py`
counted 0 Statistics lines where 9 were logged; the pattern now accepts both. (2) The known-answer set showed that
`analyze_unit.py` treated a missing arm as "not expected" when F < 200; the expected arms are now explicit (`--serial`).
Before the freeze `unit-run.sh` also gained `ulimit -n 65536` (A2) and `chain.sh` a `stopall` before the unit tier.
Full hashes at the freeze: `run1/pre-freeze/harness-sha256.txt`; measure-lib `jvm.py` sha256 `7905186297cf0424…`
(`harness/measure-lib.version`).

**Agreement criteria** — not filled (no run 2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08, 22:27–23:35 EST (20:27–21:35 MST on the node); runs 22:57–23:30 EST | not done |
| Node (CloudLab name and type) | `pc75` (`node3` of `jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held by the coordinator (`jingsong-hbase-s4 o58 …`) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK 1.8.0_514 (`/usr/lib/jvm/java-8-openjdk-amd64`) for the build, tests, daemons and client | |
| Ant (`ant -version`) | n/a — Maven 3.6.3, online, `-Dhadoop.profile=3.0` | |
| Local source copy | `copy-source.sh pc75:<RUN>/src` from `systems/hbase/source/` (rel/2.6.7) at repository HEAD `1084d7886`; unit tests run from it with `mvn -pl hbase-server test` (no install); cluster on a copy of the node's built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` | |
| Case-file commit / harness commit | `bfec79492` / not committed (harness in this folder; hashes in `run1/pre-freeze/`) | |
| Storage for node data | `/mydata` (local, 692 GB free) — `<RUN>/data/hbase` (rootdir, WAL), `<RUN>/tmp` (ZK) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-run1/` (`unit-run1/`, `unit-instcheck*/`, `cluster/run1/` = attempt b, `cluster/run1-attempt-a/`, `cluster/instcheck/`, `cluster/cluster-run.log`, `logs/` with daemon and RS GC logs) | |

Unit JVM: surefire fork with the pom's `hbase-surefire.argLine` (`-Xmx2200m`, read as `maxMemory` 2,051,014,656 B),
Parallel GC (`PS Scavenge`), printed by the probe (`O58-CONF`). Cluster: RegionServer `-Xms3g -Xmx3g -XX:+UseG1GC`
(confirmed per arm with `jcmd VM.flags`, `run1/cluster/*/rs-vmflags.txt`), `Max open files 65536`; master and ZooKeeper
`-Xmx1G`; HBase-managed ZooKeeper on 2181, master 16000/16010, RS 16020/16030.

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | run 1, cluster attempt a | B3g as amended by A11 (analysis `analyze_cluster.py` v1) | The frozen flatness rule "D'(S) ≥ ½ D'(5000) ⇒ Refuted (flat)" was applied at S = 1000, where the design's own prediction (A10 K9) is 998/2000 = 0.499 × D'(5000): the rule's threshold lies inside the predicted band, so it fires on a reading that matches the prediction. Attempt a: every count, leak, ceiling and heap band held, K9 at S = 1000 read 150,252,920 B against 149,813,409 ± 23,369,949 B, and the rule fired by 0.09 % (150,252,920 ≥ 150,113,636), giving the frozen literal verdict "Refuted - does not cap" (`run1/cluster-attempt-a/analysis-v1-frozen.txt`). The mistake does not depend on the readings (0.499 vs 0.5 follows from the frozen tables). | A14 (dated, in the case file next to A11): the flatness rule applies only where the predicted fraction is ≤ ¼ (S = 20, 200); S = 1000 stays covered by K9; `analyze_cluster_v2.py` (that one condition), known-answer 26/26 incl. a flat case. The A10 bands are unchanged. The cluster tier restarted from its first arm on the same data (attempt b, `run1/cluster/`). Attempt a's files and both analyses are kept; v2 on attempt a reads Confirmed - caps (`run1/cluster-attempt-a/analysis-v2.txt`). | AI, 2026-12-08 (README "only a mistake that does not depend on the readings may be amended, and then the tier restarts"); listed as an owner call | not committed (coordinator files `case-amended.md`) |

No other step failed. Pre-freeze fixes (before any reading of run 1) are listed in §1.2.

## 4. Run 1

**Scope:** unit tier, all arms of B2 (A2–A6); cluster tier, all arms of B3 (A7–A11), run twice (attempt a under A11,
attempt b under A14). **Command log:** `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log` (setup, load, both attempts), node logs as in the header. All times in the scripts' logs are node time (MST); the RS and
test log4j lines are UTC; the freeze record has both (`run1/FREEZE.txt`): freeze 20:56:56 MST, unit run 1 20:57–21:02
MST, cluster attempt a 21:02–21:15 MST, A14 re-freeze 21:17:19 MST, cluster attempt b 21:17–21:30 MST.

### 4.1 Readings

**Unit tier** (`run1/unit/`; analysis `run1/unit/analysis.txt`, 85 bands PASS, 0 FAIL, 0 NA)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Validity, all 7 forks: surefire Tests run 1, Failures 0, Errors 0; `confSize` = S; 200 MOB files loaded; every Get returned the 1100-byte value; JVM `-Xmx2200m` (2,051,014,656 B), Parallel GC | holds | `run1/unit/*/org.apache.hadoop.hbase.mob.TestMobFileCacheBound.txt`, `run1/unit/*/summary-*.txt` (`O58-CONF`, `O58-LOAD`, `O58-RESULT`), `run1/unit/mvn-summary.txt` |
| S = 0 (disabled): max / final size 0 / 0, evicted 0, miss 0, `MobFileCache disabled` logged, ΔCachedMobFile 0, MOB data fds 0 / 0 (end / max), Statistics lines 0, dLive +51,240 B | as predicted | `run1/unit/serial-S0/summary-serial-S0.txt`, `log-extract.txt` |
| S = 10: max size **11** (S + 1), final **8**, evicted **192**, miss 200, Statistics lines in the window **32**, ΔCachedMobFile = ΔHFilePreadReader = **8**, MOB data fds end / max **8 / 11** (`.crc` 8, recorded), dLive **+1,342,144 B** (pred 1,272,110 ± 2,224,363) | as predicted | `run1/unit/serial-S10/summary-serial-S10.txt`, `trajectory-serial-S10.tsv` (size after every Get: 1…11, then 6–11 saw-tooth), `log-extract.txt` |
| S = 50: max **51**, final **44**, evicted **156**, miss 200, Statistics lines **6**, ΔCachedMobFile = ΔHFilePreadReader = **44**, fds **44 / 51**, dLive **+7,041,352 B** (pred 6,996,607 ± 2,796,813) | as predicted | `run1/unit/serial-S50/summary-serial-S50.txt`, `trajectory-serial-S50.tsv` (fds = size after every Get) |
| S = 1000 (default; positive control, > F): max **200**, final **200**, evicted 0, Statistics lines 0, ΔCachedMobFile = ΔHFilePreadReader = **200**, fds **200 / 200**, dLive **+31,802,760 B** ≥ floor 8,192,000 B (159 KB per cached reader) | as predicted | `run1/unit/serial-S1000/summary-serial-S1000.txt`, `livheap-serial-S1000-*.json` |
| Concurrent S = 10, T = 32, 6 rounds (192 Gets, 0 bad, 0 errors, miss 192), repeats a / b / c: sampled max size **31 / 25 / 31** (≤ 73), final **24 / 15 / 20** (≤ 42), ΔCachedMobFile = ΔHFilePreadReader = MOB data fds at end = final in each; recorded: evicted 168 / 177 / 172, dLive +3.90 / +2.46 / +3.26 MB | as predicted | `run1/unit/conc-S10-{a,b,c}/summary-concurrent-S10.txt`, `log-extract.txt` |

**Cluster tier, attempt b — the filed cluster run** (frozen sha256 `0bdd0653…`; `run1/cluster/`; analysis
`run1/cluster/analysis-v2.txt`: Confirmed - caps, 78 PASS, 0 FAIL, 0 NA; the frozen v1 script on the same files:
Confirmed - caps, 79 PASS, `analysis-v1.txt`). Validity for every arm: 2000 MOB files in `mobt` and 3 in `mobw` (load
log), 3 warm-up Gets and 2000 Gets with 1100-byte values, 0 bad (`client-warm.txt`, `client.txt`); miss count base 3,
end 2003 for S > 0; S = 0 logged `MobFileCache disabled` at RS start (`rs-mobcache-startline.txt`) with miss 0; RS
`-Xmx3g`, G1, open files 65536 (`rs-vmflags.txt`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| S = 0 | reference (disabled) | final count / evicted / Statistics lines / live CachedMobFile end (base) / MOB data fds end (base) / sampled max count, fds | 0 / 0 / 0 / 0 (0) / 0 (0) / 0, 1 | `run1/cluster/S0/{end-sample.tsv,sample.tsv,livheap-*.json,rslog-window.txt}` |
| S = 0 | reference | dLive (block cache etc., recorded) | +9,026,792 B | `run1/cluster/S0/livheap-*.json` |
| S = 20 | A | final 12 (pred 12), evicted 1991 (1991), Statistics lines 181 (181), live CachedMobFile 12 (base 3), ΔHFilePreadReader 9, MOB data fds 12 (base 3), sampled max count 16 ≤ 21, fds 21 ≤ 21 | as predicted | `run1/cluster/S20/*` |
| S = 20 | A | D'(20) = dLive − dLive(0) | 1,692,976 B (pred 1,351,473 ± 8,523,755) | `run1/cluster/S20/livheap-*.json` |
| S = 200 | B | final 185 (185), evicted 1818 (1818), lines 18 (18), CachedMobFile 185 (3), ΔPread 182, fds 185 (3), sampled max 185 / 185 ≤ 201 | as predicted | `run1/cluster/S200/*` |
| S = 200 | B | D'(200) | 27,684,176 B (pred 27,329,793 ± 11,121,587) | `run1/cluster/S200/livheap-*.json` |
| S = 1000 (default) | C | final 1001 (1001), evicted 1002 (1002), lines 2 (2), CachedMobFile 1001 (3), ΔPread 998, fds 1001 (3), sampled max 1001 / 1001 ≤ 1001 | as predicted | `run1/cluster/S1000/*` |
| S = 1000 | C | D'(1000) | 150,090,824 B (pred 149,863,369 ± 23,374,945) | `run1/cluster/S1000/livheap-*.json` |
| S = 5000 | control (uncapped, > F) | final 2003 (2003), evicted 0, lines 0, CachedMobFile 2003 (3), ΔPread 2000, fds 2003 (3) | as predicted | `run1/cluster/S5000/*` |
| S = 5000 | control | D'(5000) | 300,327,392 B ≥ 81,920,000 (150 KB per cached reader) | `run1/cluster/S5000/livheap-*.json` |
| S = 20, 32 client threads | concurrent | settled final count / sampled max count / sampled max MOB data fds / live CachedMobFile end / fds end | 12 ≤ 50 / 20 ≤ 79 / 17 ≤ 109 / 12 / 12; recorded: evicted 1991, Statistics lines 146, dLive +11,413,256 B; 2000 Gets in 1.4 s, 0 bad, 0 errors | `run1/cluster/par-S20/*` |

**Cluster tier, attempt a** (frozen sha256 `06f1e1f7…`; `run1/cluster-attempt-a/`; analyses `analysis-v1-frozen.txt` and
`analysis-v2.txt`). Same arms, data and scripts as attempt b. Every count, fd, ceiling, leak and heap band held (78 PASS);
the one FAIL is the frozen v1 flatness rule at S = 1000, whose threshold (½ × D'(5000) = 150,113,636 B) lies inside the
band the same design predicts for S = 1000 (K9: 149,813,409 ± 23,369,949 B; reading 150,252,920 B). This is the A14
defect; the cluster tier was restarted (attempt b) with the A10 bands unchanged.

| S | final count (pred) | evicted (pred) | Statistics lines (pred) | live CachedMobFile end / base | dHFilePreadReader | MOB data fds end / base | sampled max count / fds | dLive (B) | D'(S) (B) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 0 (0) | 0 (0) | 0 (0) | 0 / 0 | 0 | 0 / 0 | 0 / 0 | 9,112,088 | — (reference) |
| 20 | 12 (12) | 1991 (1991) | 181 (181) | 12 / 3 | 9 | 12 / 3 | 21 / 19 | 10,886,032 | 1,773,944 |
| 200 | 185 (185) | 1818 (1818) | 18 (18) | 185 / 3 | 182 | 185 / 3 | 185 / 185 | 36,587,272 | 27,475,184 |
| 1000 | 1001 (1001) | 1002 (1002) | 2 (2) | 1001 / 3 | 998 | 1001 / 3 | 1001 / 1001 | 159,365,008 | 150,252,920 |
| 5000 | 2003 (2003) | 0 (0) | 0 (0) | 2003 / 3 | 2000 | 2003 / 3 | 2003 / 2003 | 309,339,360 | 300,227,272 (≥ 81,920,000) |
| par-S20 | 13 (≤ 50) | 1990 (rec.) | 143 (rec.) | 13 = final | — | 13 = final | 14 / 18 (≤ 79 / 109) | 11,603,032 (rec.) | — |

Frozen v1 verdict: **Refuted - does not cap** (R-heapflat S = 1000 FAIL, 78 PASS). v2 on the same files: **Confirmed -
caps** (78 PASS, 0 FAIL).

### 4.2 Conclusion and logic

#### Unit tier (B2, frozen sha256 `06f1e1f7…`)

1. **Validity.** Every fork ran its one test (surefire 1 / 0 / 0), with `confSize` = S, 200 MOB files, 200 (serial) or
   192 (concurrent) Gets that all returned the 1100-byte value, and a miss count equal to the number of Gets for S > 0, so
   every read went through `HMobStore.resolve` → `MobFileCache.openFile` on a distinct file [observed:
   `run1/unit/*/summary-*.txt`, `run1/unit/mvn-summary.txt`]. S = 0 logged `MobFileCache disabled` and counted no miss
   [observed: `run1/unit/serial-S0/log-extract.txt`]. The limit was passed: 32 and 6 evictions at S = 10 and 50
   [observed: `log-extract.txt`, Statistics lines between the markers]. Hold-fixed settings: evict period 86400 s and
   ratio 0.5 (`MobFileCache enabled with cacheSize=…, evictPeriods=86400sec, evictRemainRatio=0.5` DEBUG line) [observed:
   `run1/unit/serial-S10/log-extract.txt`]; no RegionServer, so no compaction or chore. Valid.
2. **Readings.** Nothing unusual. The heap per cached reader is 159 KB (31,802,760 B / 200 at S = 1000), four times the
   source floor of 40 KiB [observed: `run1/unit/serial-S1000/summary-serial-S1000.txt`]. Each reader also holds a `.crc`
   stream in this tier (`crcFdsEnd` = `mobFdsEnd` in every arm; recorded only, R14) [observed: same files].
3. **Matched row.** B2g "Max cacheSize, fds and `CachedMobFile` count match the table (S + 1 peak, final values) — claim
   confirmed at the operand: the count cap binds as traced", together with "S = 1000 grows to 200 entries / 200 fds /
   heapDelta ≫ S = 10 run — positive control". Readings: max 11 / 51 / 200, final 8 / 44 / 200, evicted 192 / 156 / 0,
   Statistics lines 32 / 6 / 0, ΔCachedMobFile = ΔHFilePreadReader = data fds = final in every arm, dLive 1.34 / 7.04 /
   31.80 MB against predictions 1.27 / 7.00 / — [observed: `run1/unit/analysis.txt`, 85 PASS]. The size trajectory after
   every Get is the predicted saw-tooth (S = 10: 1…11, then 6…11 repeated) and the data-fd count equals the size after every
   Get [observed: `trajectory-serial-S10.tsv`, `trajectory-serial-S50.tsv`]. Concurrent: sampled max 31 / 25 / 31 ≤ 73,
   final 24 / 15 / 20 ≤ 42, no reader left open beyond the map [observed: `run1/unit/conc-S10-*/summary-concurrent-S10.txt`].
4. **Excluded rows.** *Serial max > S + 1, or fds / `CachedMobFile` growing toward 200* (Refuted): max = S + 1 exactly and
   end counts 8 / 44 [observed: `analysis.txt` R-count]. *cacheSize capped but fds or `CachedMobFile` ≈ 200* (Refuted, leak):
   U5/U6 equal the final size, P3/P4 likewise under concurrency. *heapDelta does not shrink with S* (Refuted, flat):
   dLive(10) = 4.2 % and dLive(50) = 22 % of dLive(1000), within U8. *Concurrent max > S + 2T − 1* (Partial): max 31.
   *Values not returned / cacheSize 0 for S > 0* (Not confirmed): every value returned, miss 200. *Positive control did not
   move* (Not confirmed): dLive(1000) = 31.8 MB ≥ 8.19 MB.
5. **Observed vs. inferred.** Inferred: that the Statistics lines count `evict()` calls that trimmed (each line is printed by
   `printStatistics()` at the top of `evict()`, which `openFile` calls only when `map.size() > S`; source
   `MobFileCache.java:139-147, 219-220`) — consistent with the evicted totals (192 = 32 × 6, 156 = 6 × 26). Inferred: the
   heap delta is the readers' load-on-open data (the live `HFilePreadReader` delta equals the final size, and dLive is
   proportional to it with zero intercept: dLive(0) = +51 KB).
6. **Deviations and gaps.** None from the frozen runbook. The unit region runs without a RegionServer (no block cache, no
   chores), so it isolates the cache; the RegionServer path is the cluster tier's job.
7. **Core question.** Usage followed the constraint: the number of open MOB readers peaked at exactly S + 1 and settled
   at the predicted counts, and the live heap they hold (159 KB each here) scaled with that count — 1.3 / 7.0 / 31.8 MB
   at S = 10 / 50 / 1000 with 200 files read (parts 1–4). The evictions that keep it there were observed directly (parts 3,
   5). The key caps reader count and, through it, reader heap and fds; concurrent readers can push the count above S + 1
   (to 31 here) but not past the traced S + 2T − 1, and nothing leaks.

**Conclusion (one line):** B2g "max cacheSize, fds and `CachedMobFile` count match the table" with the S = 1000 positive
control moving — **confirmed** (Confirmed — caps).

#### Cluster tier (B3, attempt b, frozen sha256 `0bdd0653…`)

1. **Validity.** Every arm restarted the cluster on the same data (2000 MOB files in `mobt`, 3 in `mobw`, 2000 reference
   store files) and issued the 3 warm-up Gets and 2000 Gets; all returned the 1100-byte value, 0 bad, 0 errors
   [observed: `run1/cluster/*/client-warm.txt`, `client.txt`]. Miss count went from 3 to 2003 for every S > 0, so every
   Get resolved a distinct MOB file through `MobFileCache.openFile` in the RegionServer; S = 0 logged `MobFileCache
   disabled` and counted no miss [observed: `run1/cluster/*/end-sample.tsv`, `rs-mobcache-startline.txt`]. The limit was
   passed: 181 / 18 / 2 eviction calls at S = 20 / 200 / 1000 [observed: `run1/cluster/S*/rslog-window.txt`]. Hold-fixed:
   RS `-Xmx3g` G1, open files 65536, evict period 86400 s, ratio 0.5, table compactions off, the same Gets for every S
   [observed: `rs-vmflags.txt`, `rs-mobcache-startline.txt`, `run1/cluster/cluster-run.log`]. Valid.
2. **Readings.** Nothing unusual. The JMX-sampled max count lags the true peak (16 at S = 20, whose true peak is 21 by
   the model; the fd sampler saw 21), as the gauge refreshes every 5 s [observed: `run1/cluster/S20/sample.tsv`]; the
   ceiling bands use the larger of the two. The heap per cached reader is 150 KB (300,327,392 B / 2000) [observed:
   `run1/cluster/S5000/livheap-*.json`]. Attempt a's serial counts equal attempt b's exactly and its heap deltas agree within 1 %
   (D'(20): 1.77 vs 1.69 MB, well inside the ±8.5 MB band); par-S20 settled at 13 vs 12 [observed: `run1/cluster-attempt-a/`, `run1/cluster/`].
3. **Matched row.** B3g "Counts (M1–M3) follow the table and Δheap scales with the final count — claim confirmed: the key
   bounds open MOB readers and their heap in the real RS", with "S = 5000 run: counts reach 2000 and Δheap is largest —
   positive control moved". Readings: final count = live `CachedMobFile` = MOB data fds at end = 12 / 185 / 1001 / 2003
   at S = 20 / 200 / 1000 / 5000 (each the `cachesim.py` value), evicted 1991 / 1818 / 1002 / 0, Statistics lines
   181 / 18 / 2 / 0 (each as modelled), D'(S) 1.69 / 27.7 / 150.1 / 300.3 MB, each inside its K9 band
   [observed: `run1/cluster/analysis-v2.txt`, 78 PASS].
4. **Excluded rows.** *fds / `CachedMobFile` ≈ 2000 at S = 20 or 200* (Refuted, leak): 12 and 185, equal to the cache
   count. *Count capped but fds ≫ S + 1* (Refuted): fds = count in every arm. *Δheap flat across S* (Refuted): D'(20) =
   0.56 % and D'(200) = 9.2 % of D'(5000), far below ½ (A14 rule; D'(1000) = 50.0 % is K9's predicted 49.9 %). *Concurrent
   max > 50* (Partial): par-S20 settled at 12, sampled max 20. *Miss ≪ 2000 or wrong values* (Not confirmed): miss 2000,
   every value 1100 bytes. *Positive control did not move*: D'(5000) = 300.3 MB ≥ 81.9 MB, count 2003.
5. **Observed vs. inferred.** Inferred: that D'(S) (dLive minus the S = 0 arm's dLive) isolates the cached readers' heap —
   the S = 0 arm runs the same Gets with the cache disabled, so block cache, RPC buffers and memstore are common to both;
   supported by D'(S) / final count being constant (150 KB per reader at S = 200, 1000 and 5000; 141 KB at
   S = 20, where 12 readers sit inside ±8.5 MB of noise). Inferred: the Statistics line count
   equals the `evict()` calls (as in the unit tier).
6. **Deviations and gaps.** One: attempt a (under A11) hit the A14 defect, and the cluster tier was restarted under A14
   with every band unchanged (§3 D1). Attempt a is kept; under the frozen v1 script it reads Refuted (that one rule),
   under v2 Confirmed; attempt b reads Confirmed under both. Only one concurrent repeat in this tier (par-S20), as designed.
7. **Core question.** Usage followed the constraint in the real RegionServer: with 2000 MOB files read once each, the
   open MOB readers, their fds and live `CachedMobFile` objects settled at exactly the modelled count for each S, and the
   heap they hold followed that count at ~150 KB per reader, from 1.7 MB at S = 20 to 150 MB at the default 1000 and 300
   MB uncapped (parts 1, 3, 4). The key caps reader count, fds and reader heap; concurrent reads leave no extra reader
   open (part 4).

**Conclusion (one line):** B3g "Counts follow the table and Δheap scales with the final count" with the S = 5000 positive
control moving — **confirmed** (Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Unit: surefire 1 / 0 / 0 in all 7 forks, `O58-LOAD` 200 files, `O58-RESULT` bad 0 (`run1/unit/*/summary-*.txt`, `mvn-summary.txt`). Cluster b: client 2000 / 0 bad in every arm, miss 3 → 2003, `MobFileCache disabled` at S = 0, `Max open files 65536` in all 6 arms (`run1/cluster/*`). |
| 2. Readings | yes | Re-read `trajectory-serial-S10.tsv` (saw-tooth 1…11, 6…11), `run1/cluster/S20/sample.tsv` (JMX max 16, fd max 21), heap JSONs for S = 1000 / 5000 in both tiers. |
| 3. Matched row | yes | `run1/unit/analysis.txt` "UNIT VERDICT: Confirmed - caps (85 PASS, 0 FAIL, 0 NA)"; `run1/cluster/analysis-v2.txt` "Confirmed - caps (78 PASS, 0 FAIL)"; `analysis-v1.txt` on attempt b also Confirmed (79 PASS). Counts re-checked by hand against `harness/cachesim.py` output. |
| 4. Excluded rows | yes | Every Refuted row in B2g / B3g addressed above with its reading; the only rule that ever fired (attempt a, v1 flatness at S = 1000) is the A14 defect, recorded in §3 and §4.1. |
| 5. Observed vs. inferred | yes | Statistics line = one `evict()` call: re-read `MobFileCache.java:136-147, 216-220` (rel/2.6.7, `~/hbase-2.6.7`; `printStatistics()` runs once per `evict()` that wins the lock, and serial `openFile` calls `evict()` only when `map.size() > S`); consistent with evicted totals in both tiers (e.g. 1991 = 181 trims at S = 20 as `cachesim.py` gives). D'(S) per reader constant for S ≥ 200 (`analysis-v2.txt`). |
| 6. Deviations and gaps | yes | One deviation (A14 restart of the cluster tier, after a reading) — an owner call (§8). The verdict does not hinge on it: attempt b passes the frozen v1 script too. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Logic as in B2g / B3g: count follows S → fds and `CachedMobFile` follow the count (no leak) → heap follows the count → positive control moves. |

### 5.2 Run 2?

**No** (2026-12-08). Both tiers rest on observed counts that equal the model exactly, with a positive control in each;
the result confirms the case (no refutation or bypass). The one inferred link (heap per reader) is backed by two tiers
with independent JVMs and GCs agreeing (150–159 KB per reader).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-4 owner call (open):** accept the A14 restart of the cluster tier. A14 changed the frozen flatness rule after
attempt a's reading, because the rule's threshold (½ × D'(5000)) sat inside the design's own predicted band for S = 1000
(0.499 × D'(5000)); the A10 bands were unchanged, and attempt b passes both the frozen v1 and the v2 script. Under a
strict reading (no amendment after a reading), attempt a's frozen verdict stands: cluster Refuted, outcome class
*undetermined*/weak (tiers disagree), and a retry with v2 frozen before the run would be needed — attempt b is that run in
substance.

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested:** B1 as amended by A1 — "serial use never exceeds `size + 1` open readers and the retained heap is
proportional to the cached count, `min(F, …)` as modelled by `cachesim.py`; with T concurrent readers the settled count
is ≤ `size + T`, the transient count ≤ `size + 2T − 1`, and every evicted reader is closed (live `CachedMobFile` = cache
size, open MOB fds = cache size) once the reads end. In no case does the count grow with F."

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g "max cacheSize, fds and `CachedMobFile` count match the table" + S = 1000 positive control | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — B3g "Counts follow the table and Δheap scales with the final count" + S = 5000 positive control (attempt b, A14) | caps | run 1 + self-check | 2026-12-08 |

**Feedback filed:** the case file's section D updated (2026-12-08) with this results path, the verdicts and the outcome
class; amendments A1–A14 in the case file next to the text they change (copied in by the coordinator; not committed by
this session).

## Strict / lenient (owner rule 2026-12-09, not ruled individually)

- **Strict** (literal result of the frozen design): weak true positive
- **Lenient** (with the correction the owner call proposes): true positive
- **Design changed after readings:** yes — listed separately for the owner and in the paper

Call: amendment A14 after cluster attempt a. The frozen A11 flatness rule (D'(S) >= 1/2 D'(5000)) fired at S = 1000 by 0.09 %, while the design's own prediction K9 there is 0.499 x D'(5000) (the rule contradicted the design). A14 limits the rule to S = 20, 200 (analyze_cluster_v2.py, known-answer 26/26); A10 bands unchanged; the whole cluster tier re-ran (attempt b), which reads Confirmed under both the frozen script (v1) and v2. Strict: attempt a's cluster tier is Refuted under the frozen script and the tiers disagree (unit Confirmed — caps) → weak true positive. Lenient: attempt b → true positive.
