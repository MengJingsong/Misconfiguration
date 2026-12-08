# hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous — stage-4 results  <!-- file: results/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md -->

> **Case:** [`hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 11:18:19 EST; unit tier 11:18:40–11:24:06 EST; cluster tier
> 11:24:24–12:06:29 EST (load, then arms A95, A30, A60, A100, S256, O30, O95, A100r, A60r, A30r, A95r); self-checked; no run 2.
> Clocks: session node `pc63` EST; node `pc72` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; readings carry Unix
> epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: the bytes held in the
> BucketCache peaked just above `acceptfactor × totalSize` and followed the key (unit 82.4–83.9 / 161.5–161.7 / 255.7 MB of a 268.4 MB
> cache at 0.30 / 0.60 / 0.95; cluster 161.1 / 322.1 / 518.9 MB of 536.7 MB, logged at the check), the file engine's disk bytes followed
> the peak (unit +4–6 KiB; cluster 161.8 / 323.4 / 527.4 MB), every arm evicted through `freeSpace("Used=… > acceptable=…")`, and with
> the check off (1.00) the same workload filled the whole cache while half the capacity halved the peak.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, with the frozen bands and verdict words of amendments A3
> (unit) and A5 (cluster). "§9b–§9e" means B2a–B2e or B3a–B3e, and the case file's feedback section is its section D, not §10. One
> results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous/`](../harness/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous/).
- Raw excerpts: `hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous/run1/` (`unit/`, `cluster/`, `known-answer-results.txt`, `FREEZE.txt`, `case-amended.FROZEN.md`, `copy-source.log`, `timeline.txt`, `node-final-state.txt`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).
- Full raw logs: on `pc72` in `/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1/` (`unit/U01…U11/`, `cluster/out/<arm>/`, `cluster/cluster-run-all.log`), trimmed after the run (§2).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed in the repository at HEAD `83b1e202d` (last changed in `289776589`); sha256 as filed `a63355361505e56ab2c088327cb2e02e6fd6b3daf48d941a4be3cac90d10a4de`. After the audit's amendments A1–A5 the whole-file sha256 is **`a31542a3ac4802e9e2c385416ed66d3966f62f3da3f389d6862e860ff7a7d98e`**, frozen **2026-12-08 11:18:19 EST** (epoch 1796746699) before any reading (read-only copy `run1/case-amended.FROZEN.md`; hashes and harness md5 on both machines in `run1/FREEZE.txt`). Before the freeze only these ran: `copy-source.sh` (`run1/copy-source.log`), `unit-run.sh precheck` (copy of the probe into the source copy and `hbase-server` test-compile, BUILD SUCCESS, `run1/unit/unit-run-precheck.log`), `cluster-run.sh precheck` (distribution copy and conf; no daemon), and `analyze.py` on synthetic known-answer inputs (`run1/known-answer-results.txt`: pass → Confirmed; maxUsed 2× acceptable → Refuted; physical ≈ capacity → Refuted; failed control → Not confirmed; non-sparse file / wrong AF line → Invalid; physical below band → Partial; each for both tiers; the synthetic outputs carry an echoed source line with `Used=`/`Full!`/`maxUsedAtCheck=` that must not be parsed). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs (`cc20a69537b45d0684f7d9c34ebfdad08a5008e46d04b85b60db5e962f73f18c`). |
| **Harness** | [`../harness/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous/`](../harness/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous/): `TestAcceptFactorProbe.java` (the filed B2a probe plus A2's fields; `hbase-server`, package `org.apache.hadoop.hbase.io.hfile.bucket`), `unit-run.sh` (precheck / run: one surefire JVM per arm), `cluster-run.sh` (precheck / load / arms / all), `sample.py` (o35's sampler: cache-file stat, RegionServer JMX `l2Cache*`, direct pool, VmRSS), `analyze.py` (the frozen bands and verdict words of A3 and A5), `known-answer/make.py`. Uncommitted at run time (md5 in `run1/FREEZE.txt`); the coordinator files it. |
| **Tiers and values** | Unit (B2): `BucketCache` with one bucket size {66,560}, 1 writer × queue 64, minfactor 0.25, file engine; acceptfactor 0.95 / 0.30 / 0.60 / 1.00 at 256 MiB and the control 0.95 at 128 MiB, then the same five in reverse (U01–U10), plus the offheap scope arm 0.30 at 256 MiB (U11); 3 × slots blocks of 65,549 B per arm. Cluster (B3): pseudo-distributed HBase 2.6.7, RegionServer `-Xmx2G` (CMS), one TestTable region (`DisabledRegionSplitPolicy`), PE 10,000,000 rows × 100 B, one major-compacted HFile of 1,563,765,052 B; BucketCache file engine 512 MiB, bucket size {66,560}, minfactor 0.25, 3 writers × 64; acceptfactor 0.95, 0.30, 0.60, 1.00, control 256 MiB @ 0.95, offheap 0.30 and 0.95 (`HBASE_OFFHEAPSIZE=1G`), then 1.00, 0.60, 0.30, 0.95 again; two PE scan passes per arm. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: bytes held in the BucketCache (allocator `usedSize`, the operand at :1551 and `l2CacheSize`) and the cache file's allocated disk bytes; for `offheap` the file says the direct memory is preallocated (A2/A4), so the operand is the measured quantity there. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | acceptfactor ∈ {0.30, 0.60, 0.95 (default), 1.00} at both tiers, plus a capacity control (B2b, B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | `stat %b × %B` of the cache file next to the exact operand (B2d, B3d); in-batch `used` named as not directly observable, bounded by A3(a). |
| A. Core question | usage driven to the limit and past it | Met | Unit offers 3 × slots (B2c); cluster passes ≈ 1.5 GB ≈ 2.9 × the cache per scan pass (B3c). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f/B3f give numbers, but the overshoot allowance counts 64 entries per batch where `take()` + `drainTo()` gives up to 65 (BucketCache.java:1565-1573), the acceptable sizes are "≈", "M" units are loose, `finalUsed`'s lower bound "~67 M" ignores that eviction counts 65,549 B per block against a goal in 66,560-B slots, and the cluster ratio "file / peak used ∈ [0.97, 1.03]" is set against the logged maximum, which can sit below the true peak with three writers (a writer whose `tryLock` fails does not log). **Amended** A3, A5 (exact bands in bytes, 65 / 195 slots, physical bands with allowances, side observations recorded only). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g cover above-band, flat, counter-capped-but-disk-not, never fires, failed controls, workload problems; A3/A5 add the verdict words. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Unit: the exact `used` at each firing check through the `freeSpace` override (`usedChecks`), evictions; cluster: the DEBUG `Free started because "Used=… > acceptable=…"` lines (B3d). |
| B. Logic | alternative explanations and their controls | Met | AF 1.00 and the half-capacity control (workload fills the cache; instrument follows a known cap), fresh sparse file per run, single size class (`allocFail` = 0), reverse order (B2h, B3h). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 mechanism, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | B2a/B3a use `mvn install` and a full build (would overwrite the node's shared `~/.m2`), `start-hbase.sh`/`stop-hbase.sh` and `jps` (ssh to localhost fails on these nodes), shell `status`, `/mydata/acf-s4`. **Amended** A1, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | The 1.5 GB table would split at 256 MiB (SteppingSplitPolicy); the RS logStats line (every 5 min) would not appear in a ≈ 3-min arm; the offheap arms were "optional"; PE's default scan caching (30) makes each pass ≈ 8 min. **Amended** A2, A4 (`DisabledRegionSplitPolicy`, WARN/DEBUG lines for allocation failures and dropped inserts, arms fixed, `--caching=1000`). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, the node's built distribution with `hbase-mapreduce-2.6.7-tests.jar` (`run1/unit/unit-run-precheck.log`, `run1/cluster/cluster-run-precheck.log`). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 1.5 GB table vs a 512 MiB cache; unit 12,096 blocks vs 4,032 slots; files ≤ 512 MiB apparent on 701 GB free `/mydata`; three 2 GiB JVMs on 125 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `BucketCache.java:130-148, 346-351, 424-432, 545-632, 953-967, 1044-1049, 1109-1131, 1139-1318, 1441-1555, 1565-1573, 1958-2005, 2066-2108, 2148-2160`; `BucketAllocator.java:180-233, 249-259, 312-346, 455-470, 486-492`; `FileIOEngine.java:58-100`; `CombinedBlockCache.java:66-79`; `BlockCacheFactory.java:225-236`; `HFileBlock.java:246`; `CacheTestUtils.java:282-345`; `PerformanceEvaluation.java:758, 2128, 2845-2878`; pom `surefire.Xmx` 2200m. All as cited, except the batch bound (65, not 64), which A3/A5 correct. |

**Retained copies and noise counted before the freeze (A3, A5).** Unit: each block is written once (65,549 B) into one 66,560-B
slot; a fully written bucket is exactly 65 pages (266,240 B) because the slot gaps (1,011 B) are smaller than a page; buckets fill
top-down and freed buckets are refilled before untouched ones, so physical bytes = touched buckets ≈ peak `used`; ± 3 % plus 64 KiB of
extent blocks. One writer: overshoot ≤ 65 slots. Cluster: three writers → 195 slots; hbase:meta/namespace blocks take a slot each and
are in `used`; + 1 MiB on physical; the logged maximum is a subset of the checks, so physical is banded in absolute bytes, and the
1-s `l2CacheSize` samples are an upper-bound check only. Side observations (trough after a free, `finalUsed`, ratios, offheap direct
memory and VmRSS, dropped inserts) recorded only.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1) | Node paths; `copy-source.sh` copy; no `mvn install` / full build (unit: `mvn -pl hbase-server test` online; cluster: copy of the built distribution); `hbase-daemon.sh` start/stop with pid waits; ports 2191/161xx; trim instead of `rm -rf` | Applied 2026-12-08, uncommitted (frozen sha256 above) | The filed build overwrites the shared `~/.m2`; ssh to localhost fails |
| R2 (A2) | Probe additions (time-0 physical, `minUsedAtCheck`, label, scratch dir); arm order fixed; offheap scope arm run; no warm-up arm (no heap reading) | Applied 2026-12-08 | B2g row 3 needs the time-0 check; reproducibility |
| R3 (A3) | Batch = Q + 1 = 65 entries; exact acceptable sizes; bands in bytes with allowances; `finalUsed` and ratios recorded only; unit verdict words | Applied 2026-12-08 | Last-batch lesson: count every copy, state every allowance before the freeze |
| R4 (A4) | `DisabledRegionSplitPolicy`, `hbase.wal.provider=filesystem`; `--caching=1000`; wait for one store file; WARN/DEBUG lines instead of logStats; arm order incl. offheap arms | Applied 2026-12-08 | One HFile; time budget; logStats would not appear |
| R5 (A5) | Cluster bands in bytes with 195 slots; physical banded absolutely (not as a ratio to the logged max); `l2CacheSize` upper bound only; offheap direct/RSS and other side observations recorded only; cluster verdict words | Applied 2026-12-08 | Lessons of orders 10–12, 26–30: band only what the claim needs, with an instrument allowance |
| R6 | B2f/B3f's "one drain batch" overshoot is 65 / 195 slots, not 64 / 192; "M" units; the build and start/stop commands | Left for stage 3 (recorded in A1–A5 and section D) | Wording of the stage-3 design; the run uses A1–A5 |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase, surefire and Maven logs UTC. |
| Node (CloudLab name and type) | `pc72` (`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o39 throughout (`jingsong-hbase-s4 o39 …`, checked by every script run; not touched). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for surefire and every daemon |
| Ant (`ant -version`) | n/a (HBase: Maven 3.6.3, online, `-Dhadoop.profile=3.0`) |
| Local source copy | `/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1/src`, from the repository's `systems/hbase/source/` (rel/2.6.7) with `copy-source.sh` (`run1/copy-source.log`); the distribution copy is of the node's build `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7 against Hadoop 3.4.3, built 2026-12-08). |
| Case-file commit / harness commit | case file at `289776589` (repository HEAD `83b1e202d` at the start and at the freeze); harness uncommitted (md5 in `run1/FREEZE.txt`) |
| Storage for node data | `/mydata` on `pc72`, ext4 (`/dev/mapper/emulab-node2--bs`, 753 GB, 701 GB free); cache files, HBase root dir and scratch there |
| Full logs (path, outside the repo) | `pc72:/mydata/jingsong-s4-hbase/hbase.bucketcache.acceptfactor-doDrain-acceptableSize-run1/` — kept after trimming: harness, conf, `unit/` (per-arm surefire reports, gzip'd output and Maven logs), `cluster/out/<arm>/` (gzip'd daemon logs with the per-block `Caching key=` DEBUG lines removed — their counts are in `rs-*-counts.txt` — samples, readings, PE outputs), the run logs; source copy, distribution copy, HBase data, cache files and scratch deleted; **15 MB**, nothing running (no java process, no own process, no listener on 2181/2191/16000–16030/16101–16131; `run1/node-final-state.txt`) |

## 3. Runbook defects

None. Every step ran as amended before the freeze (A1, A2, A4); no step needed a change after it.

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| — | — | — | — | — | — | — |

## 4. Run 1

**Scope:** both tiers as amended. Unit: U01–U11 (one surefire JVM each, 11:18:22–11:24:06 EST). Cluster: load (PE 10,000,000 rows,
133 s; flush; major compaction to one HFile of 1,563,765,052 B), then A95, A30, A60, A100, S256, O30, O95, A100r, A60r, A30r, A95r
(11:24:24–12:06:29 EST), two scan passes each (52.8–67.4 s per pass). **Command logs:**
`hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous/run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-all.log`;
band checks `run1/unit/analyze-unit.txt`, `run1/cluster/analyze-cluster.txt` (re-run on the excerpts on `pc63`:
`analyze-unit-local.txt`, `analyze-cluster-local.txt`, identical).

### 4.1 Readings

**Unit tier** (11 surefire runs, each 1 run / 0 failures / 0 errors / 0 skipped: `run1/unit/U*/org.apache.hadoop.hbase.io.hfile.bucket.TestAcceptFactorProbe.txt`;
every `PROBE` line in `run1/unit/probe-lines.txt`; all 117 frozen checks met, `run1/unit/analyze-unit.txt`). Single size 66,560 B,
1 writer × 64, minfactor 0.25, 3 × slots blocks of 65,549 B; every file arm sparse at construction (`fileAllocatedT0` = 0),
`failedInserts` = 0, `allocFail` = 0.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U02 / U09 (0.30, 256 MiB; acceptable 80,510,976) | maxUsedAtCheck **82,401,280 / 83,865,600** (1238 / 1260 slots; band 1210–1274); checks fired 53 / 52; evicted 11,073 / 10,909 blocks; maxSampled 81,070,080 / 83,865,600; **file allocated 82,407,424 / 83,869,696** | `run1/unit/U02/…-output.txt`, `U09/…`; `analyze-unit.txt` |
| U03 / U08 (0.60, 256 MiB; acceptable 161,021,952) | maxUsedAtCheck **161,474,560 / 161,674,240** (2426 / 2429; band 2420–2484); checks 7 / 7; evicted 10,059 / 10,075; **file 161,480,704 / 161,681,408** | `U03/`, `U08/` |
| U01 / U10 (0.95, 256 MiB; acceptable 254,951,424) | maxUsedAtCheck **255,656,960 / 255,656,960** (3841; band 3831–3895); checks 3 / 3; evicted 8,625 / 8,627; **file 255,664,128 / 255,664,128** | `U01/`, `U10/` |
| U04 / U07 (1.00, 256 MiB; control) | the check never fired (`usedChecks` 0); `Full!` frees 3 / 3; evicted 9,213 / 9,213; maxSampled = totalSize 268,369,920; **file 268,374,016** (all 1008 buckets) | `U04/`, `U07/` |
| U05 / U06 (0.95, 128 MiB; control; acceptable 127,475,712) | maxUsedAtCheck **127,795,200 / 128,061,440** (1920 / 1924; band 1916–1980); checks 3 / 3; **file 127,799,296 / 128,065,536** — half of U01/U10 | `U05/`, `U06/` |
| U11 (offheap, 0.30, 256 MiB) | maxUsedAtCheck **80,537,600** (1210; band 1210–1274); checks 53; evicted 10,918 | `U11/` |
| Recorded only | `finalUsed` 68.1–231.0 MB at AF < 1 (U02 68,090,880 = 1023 slots); `minUsedAtCheck` = lo in U02/U09/U11; `fullCalls` 0 in every AF < 1 arm; file / maxUsedAtCheck = 1.0000–1.0001 (the file is the peak plus one or two 4-KiB blocks); the DEBUG `Free started because "Used=… > acceptable=…"` lines in each arm's output (U02: 53) | `analyze-unit.txt` (REC lines), `U*/…-output.txt` |

**Cluster tier** (all 93 frozen checks met, `run1/cluster/analyze-cluster.txt`). Every arm: startup lines with the arm's
`acceptableFactor`, `minFactor: 0.25` and `Cache totalSize=536739840, buckets=2016` (S256: 268,369,920, 1008)
(`out/<arm>/cache-init-lines.txt`); file arms sparse at time 0 (81,920–90,112 B, apparent = capacity; `stat-t0.txt`); both passes
finished and cached 23,626–23,631 blocks each (`rs-p*-counts.txt`); no allocation-failure WARN in any arm (`allocFailWarn=0`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 512 MiB, AF 0.30 | A30 / A30r | max logged `Used=` (band 161,075,200–173,987,840) | **161,141,760 / 161,075,200** (109 / 109 `Used=` frees) | `out/A30/rs-all-counts.txt`, `rs-all-used-values.txt`, `rs-free-lines.txt`; `out/A30r/…` |
| | | max sampled `l2CacheSize` (≤ 173,987,840) | 159,278,080 / 160,076,800 (145 / 144 samples) | `samples.tsv` |
| | | final physical (band 156,242,944–180,393,164) | **161,812,480 / 162,013,184** | `stat-final.txt`, `du-final.txt` |
| 512 MiB, AF 0.60 | A60 / A60r | max `Used=` (322,083,840–334,996,480) / max `l2CacheSize` / physical (312,421,324–346,300,620) | **322,083,840 / 322,083,840** (15 / 15 frees) / 314,828,800 / 317,291,520 / **323,420,160 / 323,219,456** | `out/A60/…`, `out/A60r/…` |
| 512 MiB, AF 0.95 | A95 / A95r | max `Used=` (509,916,160–522,828,800) / max `l2CacheSize` / physical (494,618,675–539,630,796) | **518,901,760 / 509,916,160** (6 / 7 frees) / 516,172,800 / 467,517,440 / **527,425,536 / 510,803,968** | `out/A95/…`, `out/A95r/…` |
| 512 MiB, AF 1.00 | A100 / A100r (control) | `Used=` lines / `Full!` frees / final physical (520,637,644–537,919,488) | 0 / 0; **6 / 6**; **536,743,936 / 536,743,936** (every bucket) | `out/A100/…`, `out/A100r/…` |
| 256 MiB, AF 0.95 | S256 (control) | max `Used=` (254,991,360–267,904,000) / max `l2CacheSize` / physical (247,341,619–277,195,366) | **255,191,040** (15 frees) / 215,121,920 / **259,923,968** — half of A95 | `out/S256/…` |
| 512 MiB offheap, AF 0.30 / 0.95 | O30 / O95 | max `Used=` / max `l2CacheSize` | **161,075,200** (110 frees) / 160,143,360; **509,916,160** (7 frees) / 453,606,400 | `out/O30/…`, `out/O95/…` |
| all AF < 1 | all | `l2CacheEvictionCount` at the end | 35,825–45,230 (> 0 in every arm) | `reading-final.txt` |
| Recorded only | O30 / O95 | direct `MemoryUsed` t0 → final; VmRSS t0 → final | 541,168,782 → 542,512,656; 541,169,638 → 545,374,631 (0.5 % apart); 1.37 → 1.53 GB; 1.38 → 1.51 GB (file arms: direct 4.3 → 5.5–30.3 MB, VmRSS 0.83 → 1.00–1.04 GB) | `out/O*/reading-t0.txt`, `reading-final.txt` |
| Recorded only | all | dropped inserts at a full writer queue (`into the cache writers queue`) | A95 7,809; A100 5,983; A100r 2,521; A95r 1,411; S256 1,195; A60 1,067; A60r 460; A30, A30r, O30, O95 0 | `out/<arm>/rs-all-counts.txt` |
| Recorded only | file arms | peak `used` implied by the file's fully written buckets (A3/A5 page arithmetic and fill order) | A30 ≥ 2428 / A30r ≥ 2432 slots (+9 / +13 over floor(acceptable/slot)); A60 / A60r ≥ 4856 (+18); A95 **≥ 7924 (+264)** / A95r ≥ 7672 (+12); S256 ≥ 3904 (+74); A100 = 8064 | `run1/cluster/physical-peak-inference.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: 11 surefire runs 1/0/0/0 [observed: `run1/unit/U*/…TestAcceptFactorProbe.txt`]; each arm's `total` and
   `acceptable` equal the exact values of A3, i.e. the AF in effect is the configured one [observed: `run1/unit/probe-lines.txt`,
   `analyze-unit.txt`]; every file arm sparse at construction, no failed insert or allocation failure; the limit was reached in
   every AF < 1 arm (3–53 firing checks, ≥ 4,308 evicted blocks) and the AF 1.00 controls filled the cache (`Full!` 3) [observed:
   same]. Cluster: every startup line shows the arm's AF, minFactor 0.25 and totalSize [observed: `out/*/cache-init-lines.txt`];
   every file arm sparse at time 0 [observed: `out/*/stat-t0.txt`]; one HFile, loaded once [observed: `out/load/store-files.txt`];
   both PE passes finished in every arm and each cached ≈ 23,630 blocks ≈ 2.9 × the 8,064 slots [observed: `out/*/pe-p*.finished.txt`,
   `rs-p*-counts.txt`]; the limit was reached in every AF < 1 arm (6–110 `Used=` frees) [observed: `out/*/rs-all-counts.txt`]. Valid.
2. **Readings.** (a) A95's max logged `Used=` (518,901,760, 136 slots over acceptable) and its physical (527,425,536) are the highest
   overshoots: its writer queues were saturated (7,809 dropped inserts), so batches were large [observed: `out/A95/rs-all-counts.txt`].
   The file's 1,981 fully written buckets imply that `used` reached ≥ 7,924 slots (527.42 MB, 264 slots over floor(acceptable/slot),
   above the 195-slot allowance) at some moment that no logged check and no sample saw [inferred: page arithmetic and the
   allocator's fill order, `run1/cluster/physical-peak-inference.txt`; the DEBUG `current used=496.45 MB` printed inside a free, already
   above the check's `Used=`, shows the other writers adding while one frees, `out/A95/rs-free-lines.txt`]. A95r, with fewer drops
   (1,411), shows +12 slots. This is the case's bypass (b) (a writer whose `tryLock` fails skips the free). Not banded (A5 bands the
   logged maximum, the samples and the physical bytes, all met); recorded and raised as an owner call (§8). (b) The sampled
   `l2CacheSize` maxima sit below the logged maxima in every arm (1-s samples of a periodically refreshed metric), as A5 expected.
   (c) Unit physical bytes are the peak `used` + 4,096 or 6,144 B, as A3's page arithmetic predicts [observed: `analyze-unit.txt`].
3. **Matched row.** Unit: B2g row 1 ("maxUsedAtCheck within [acceptable, acceptable + one batch] for each AF < 1, scaling about
   0.30 : 0.60 : 0.95, and fileAllocatedBytes following it": 82.4–83.9 / 161.5–161.7 / 255.7 MB of a 268.4 MB cache, files equal),
   with both B2h controls met (AF 1.00 fills 268.37 MB through `Full!`; 128 MiB halves the peak to 127.8–128.1 MB) and the reverse
   order repeating every band → A3 **Confirmed — caps** [observed: `run1/unit/analyze-unit.txt`, 117/117]. Cluster: B3g row 1 ("Peak
   `used` and file allocated bytes sit in each AF row's band and scale about 0.30 : 0.60 : 0.95 : 1.00": logged peaks 161.1 / 322.1 /
   518.9 MB, files 161.8–162.0 / 323.2–323.4 / 510.8–527.4 / 536.7 MB), with the controls (A100/A100r fill every bucket; S256 halves the
   peak to 255.2 MB / 259.9 MB on disk), the offheap arms in the same bands, and the reverse order → A5 **Confirmed — caps**
   [observed: `run1/cluster/analyze-cluster.txt`, 93/93].
4. **Excluded rows.** Refuted rows: unit maxUsedAtCheck above acceptable + 65 slots — highest 1260 vs 1274 (U09), and ≥ 2× at 0.30
   — 1.04×; cluster peak at 0.30 ≥ ~200 MB or ≈ the 0.95 peak — 161.1 MB vs 518.9 MB; disk not following (file ≈ capacity at 0.30) —
   82.4–83.9 MB unit, 161.8–162.0 MB cluster vs 268.4 / 536.7 MB capacity; check never fires at AF < 1 — 3–110 firing checks per arm.
   Not confirmed rows: AF 1.00 not reaching capacity — `Full!` 3 (unit) and 6 (cluster), every bucket on disk; capacity control not
   halving — 127.8–128.1 vs 255.7 MB (unit), 255.2 vs 518.9 MB (cluster); `l2CacheEvictionCount` = 0 — 35,825–45,230. Invalid rows:
   failed inserts / allocation failures in the unit (0); allocation failures in the cluster (no WARN line); startup line with another
   AF (none). Offheap row: direct memory ≈ capacity in both offheap arms (541.2 MB at time 0, ≤ 0.8 % growth) — expected scope,
   not a refutation (recorded only).
5. **Observed vs. inferred.** The verdict rests on observed readings: the exact operand at each firing check (unit probe; cluster
   DEBUG lines), the file's st_blocks, the controls. Inferred: (i) that the unit maxUsedAtCheck is the unit's peak `used` (one writer;
   `used` only rises inside a batch, A3), corroborated by file bytes = maxUsedAtCheck + 1–2 blocks of 4 KiB; (ii) the A95 transient
   peak of ≥ 7,924 slots (part 2a), which is not part of the verdict but of the owner call.
6. **Deviations and gaps.** None from the frozen runbook. The case's B3f point "after every eviction `l2CacheSize` drops to ≈ 134 M"
   was made recorded-only by A5 and not extracted (the free lines show `freed=` 358–405 MB at 0.95, i.e. down to ≈ 0.18–0.25 × total,
   `out/A95/rs-free-lines.txt`). The transient cluster peak between checks is not observable directly (B3d says so); part 2a bounds it
   from the file.
7. **Core question.** Usage follows the constraint and is capped by it: at both tiers the bytes held in the BucketCache peaked just above
   `acceptfactor × totalSize` — 0.30 / 0.60 / 0.95 of the cache (unit 82–84 / 161–162 / 256 MB of 268 MB; cluster 161 / 322 / 519 MB of
   537 MB) — and the file engine's disk bytes followed the peak (parts 1, 3); with the check off (AF 1.00) the same workload filled the
   whole cache, and halving the capacity halved the peak (part 3). The disallow branch fired every time: 3–53 unit and 6–110 cluster
   `freeSpace("Used=… > acceptable=…")` runs per arm, each evicting (parts 1, 3). The cap is soft: one batch per writer above the
   acceptable size, and with saturated writer queues somewhat more (part 2a). For `offheap` it caps the cached bytes inside a region
   whose direct memory is preallocated in full (part 4).

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1, with every control — **confirmed** (both tiers Confirmed — caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/U*/…TestAcceptFactorProbe.txt` (11 × "Tests run: 1, Failures: 0, Errors: 0, Skipped: 0"), `probe-lines.txt` (acceptable 80,510,976 / 161,021,952 / 254,951,424 / 127,475,712 / 268,369,920 as A3), `run1/cluster/out/*/cache-init-lines.txt` (acceptableFactor 0.95/0.3/0.6/1.0, minFactor 0.25, totalSize), `stat-t0.txt` (160–176 blocks of 512 B), `load/store-files.txt` (TOTAL 1). |
| 2. Readings | yes | `out/A95/rs-free-lines.txt` (Used=516,172,800 and 518,901,760 with `current used=495.88 / 496.45 MB` printed in the same lines, freed 358–405 MB), `out/A95/stat-final.txt` (1,030,128 blocks × 512 = 527,425,536), `physical-peak-inference.txt` (128,766 pages = 1,981 × 65 + 1). The inference was re-checked against `BucketAllocator.java:203-219, 249-259`: `allocateBlock` takes `freeBuckets.lastKey()`, freed buckets are re-appended, untouched buckets sit at the front of the map in index order, so an untouched bucket is used only when no touched bucket has a free slot. |
| 3. Matched row | yes | `analyze-unit.txt` "117 checks met", `analyze-cluster.txt` "93 checks met" (and the same from the excerpts on `pc63`); peaks and files checked by hand against `probe-lines.txt` and `out/*/stat-final.txt`. |
| 4. Excluded rows | yes | Controls re-read: `U04`/`U07` usedChecks 0, fullCalls 3, file 268,374,016; `out/A100*/rs-all-counts.txt` freeStartedUsed 0, freeStartedFull 6; `out/S256/rs-all-counts.txt` maxUsedLogged 255,191,040. |
| 5. Observed vs. inferred | yes | Inference (i): `doDrain` checks once after the batch (`BucketCache.java:1550-1553`), and with one writer nothing else allocates; file bytes = peak + 4,096/6,144 B in all 10 file arms. Inference (ii) is not used by the verdict. |
| 6. Deviations and gaps | yes | No post-freeze change (`FREEZE.txt` md5 = the harness that ran; `case-amended.FROZEN.md` = the frozen sha256). |
| 7. Core question | yes | The steps follow B1's logic: the peak follows AF (0.30 : 0.60 : 0.95), stays below totalSize, the disk follows it, the controls move, and the disallow branch fired with its exact operand. |

### 5.2 Run 2?

**No** — 2026-12-08. Both tiers met every frozen band with direct observations of the operand at the check; the only inference
in the verdict (the unit peak = the value at the check) is corroborated by the file bytes; nothing refutes the case or confirms a
bypass row. The A95 overshoot beyond the 195-slot allowance is an owner call on wording, not a doubt a second run of the same design
would settle.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested (B1):** with every other setting fixed, the peak bytes held in the BucketCache (allocator `usedSize`, the `used` operand
at BucketCache.java:1551, and `l2CacheSize`) rise from `floor(totalSize × acceptfactor)` to at most one drain batch above it, and stay
below `totalSize` whenever acceptfactor < 1; with a file-backed IOEngine the allocated disk bytes of the cache file follow the same
peak.

| Tier | Verdict (the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1 with the B2h controls; A3: 117/117 checks) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1 with the B3h controls; A5: 93/93 checks) | caps | run 1 + self-check | 2026-12-08 |

**Outcome class reason (one line):** estimate positive and both tiers settle `caps`: the cached bytes peaked at 0.30 / 0.60 / 0.95 of
the cache (unit 82–84 / 161–162 / 256 MB of 268 MB; cluster 161 / 322 / 519 MB of 537 MB, file bytes following), while AF 1.00 filled
it and half the capacity halved the peak.

**Positive control:** not required (positive estimate); run anyway: AF 1.00 filled the whole cache at both tiers (unit 268.37 MB,
cluster 536.74 MB on disk, `Full!` frees only), and half the capacity halved the peak (unit 127.8–128.1 MB, cluster 255.2 MB).

**Retry:** none (strong class; the verdict did not hinge on a design defect — the 195-slot allowance was not met by the inferred A95
transient peak, but that quantity was not banded and the doubt is about wording, not a reading a new design would settle).

**Owner call.** B1 says the peak is "at most one drain batch above" the acceptable size. Every frozen observable met it (largest
logged `Used=` 518,901,760 ≤ 522,828,800; samples ≤ 516,172,800), but A95's cache file (527,425,536 B = 1,981 full buckets) implies
`used` reached ≥ 7,924 slots = 527,421,440 B, 264 slots (17.5 MB, 3.4 %) above the acceptable size, beyond 3 writers × 65 entries
(195 slots, 13.0 MB), while one writer was freeing and the other two kept writing (A95r: +12 slots). Reading 1: the cap is soft, as
the case's bypass (b) says, and B1 holds (Confirmed, as filed here). Reading 2: B1's "one drain batch" clause is exceeded by an
inferred transient (cluster tier at most Partial on that clause; the cap itself intact at ≤ 0.983 × totalSize).

**Findings beyond the verdict (doc candidates; check JIRA first).**
- The overshoot above `hbase.bucketcache.acceptfactor` is not bounded by one batch per writer when the writer queues are saturated:
  `freeSpace` is single-flight (`tryLock`, BucketCache.java:1144-1146), so while one writer runs a large free (0.95 → 0.25 ≈ 6,400
  blocks) the others keep writing and their checks return; inferred peak 3.4 % over the acceptable size at 0.95 (§4.2 2a). Expected
  from the case's bypass (b); recorded.
- The key is missing from `hbase-default.xml` (as the case says); its effect is exactly `floor(totalSize × acceptfactor)` in float
  precision, and with the shipped minfactor 0.85 and acceptfactor 0.95 each free evicts ≈ 10 % of the cache.
- Stage-3 arithmetic: a writer batch is up to Q + 1 = 65 entries (`take()` + `drainTo()`), not 64 (B2f/B3f overshoot 4.33 / 12.98 MB,
  not 4.26 / 12.78 MB); no effect on the verdict.
- With `queue.addition.waittime` = 0 (default) the RegionServer dropped up to 7,809 block inserts per arm at a full writer queue
  (A95), mostly at high AF; recorded.

**Feedback filed:** case file section D (in `case-amended.md` for the coordinator to file), with this results path, the two
verdicts, the class and the amendments A1–A5; no section of the claim amended.
