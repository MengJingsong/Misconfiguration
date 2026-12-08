# hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous — stage-4 results  <!-- file: results/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous.md -->

> **Case:** [`hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 07:11:48 EST; unit tier 07:11:51–07:12:22 EST; cluster load
> 07:12–07:15 EST; runs R1, R2, R3, PC 07:15:41–07:29:41 EST; self-checked; no run 2. Clocks: session node `pc63` EST; node
> `pc75` MST = EST − 2 h; HBase and surefire log lines UTC = EST + 5 h; script lines carry Unix epoch seconds.
>
> **Outcome class:** **true positive** — the estimate was `positive` and both tiers are Confirmed — caps: in the unit tier
> the default `LruBlockCache` kept exactly the blocks with `heapSize() ≤ K` at every K (1 MiB: 1.03 MiB of live heap; 64 MiB:
> 165.04 MiB for the same 16 blocks), with a line-401 WARN naming h and K; in a pseudo-distributed RegionServer (policy `LRU`)
> a scan of 49 data blocks kept 1 block / 3.13 MiB / +3.16 MiB live `byte[]` at K = 4 MiB and 49 blocks / 195.45 MiB /
> +195.4 MiB at 4.5 MiB and at the 16 MiB default, with 49 failed inserts per scan.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 and A6. "§9b–§9e" means B2a–B2e or
> B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`. Harness:
[`../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous/`](../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous/).
Raw excerpts: `hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous/run1/` (`unit/`, `instcheck/`, `selftest/`,
`cluster/`, `cluster/instcheck/`, `cluster/out/{load,R1,R2,R3,PC}/`). Protocol:
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
This case has two sibling files on the same key (orders 24 and 26, both on `LruAdaptiveBlockCache`); per the protocol they
were not compared, only their environment lessons and harness patterns were reused. This file is the only one on the
default `LRU` policy (`LruBlockCache.java:396`).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file committed in `92ee0b04e`; repository HEAD `425a1a51f` at the freeze. sha256 as filed `4fe166075ef1a8aba582218b63772a56fcf4a65df245c9e0c4332c9e55cc7ed5`. After the audit's amendments A1–A6 the whole-file sha256 is **`542352a5a800d529fc5dc7e87982b9b1bbc1e843ba12dc71c11fcadabd6455fd`**, frozen **2026-12-08 07:11:48 EST** (12:11:48 UTC, epoch 1796731908) before any reading (read-only copy `run1/case-amended.FROZEN.md`; `run1/FREEZE.txt`). Before the freeze only these ran: the unit precheck (test class copied, `hbase-server` `test-compile`, BUILD SUCCESS; `run1/unit/unit-run-precheck.log`), the cluster precheck (distribution copy and conf; `run1/cluster/cluster-run-precheck.log`), the cluster instrument check on a throw-away table `ic` with knob 2,097,152 (`run1/cluster/cluster-run-instcheck.log`, `run1/cluster/instcheck/`), the heap-instrument known-answer check (`run1/instcheck/instcheck-hist.txt`: a retained 50 MiB array read +52,428,816 B exactly, 672 B after release) and `analyze-selftest.py` (`run1/selftest/analyze-selftest.txt`, 6/6 PASS). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs. |
| **Harness** | `TestLruMaxBlockSizeCap.java` (the B2 class as amended A1–A3), `unit-run.sh` (precheck / run), `cluster-run.sh` (precheck / instcheck / load / run R1\|R2\|R3\|PC / stopall), `analyze.py` (the frozen bands of A3 and A6), `analyze-selftest.py` (known-answer check), `InstCheckHist.java` (heap-instrument check), `amend.py` (writes A1–A6). md5 at the freeze in `run1/FREEZE.txt` (session and node copies identical); no harness change after the freeze. Uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): `LruBlockCache(256 MiB, 64 KiB, evictionThread=false, conf)` with 2 real `HFileBlock`s each of P ∈ {512 KiB, 2 MiB, 4 MiB ∓ 4096, 8, 15, 17, 32 MiB} at K = unset (16 MiB), 1 MiB, 4 MiB, 64 MiB after a discarded warm-up arm; part 1b (A2) 50 blocks of 1 MiB + 4096 at K = 1 MiB and unset; part 2 one 12 MiB block in an 8 MiB cache at K = unset and 4 MiB. Cluster (B3): HBase 2.6.7 pseudo-distributed (HQuorumPeer, HMaster, HRegionServer, each `-Xmx1g`, RS `-Xms1g -Xmx1g` G1), policy `LRU`, cache 409.60 MB; table `t_mbs` (BLOCKSIZE 4 MiB, 2000 × 100 KiB cells, one HFile of 49 data blocks); runs R1 (4,194,304), R2 (4,718,592), R3 (key absent → 16 MiB), PC (key absent, `hfile.block.cache.size=0.1`), each after a full restart. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer heap held per L1 entry; `buf.heapSize()` against `maxBlockSize` at `LruBlockCache.java:396`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: unset, 1, 4, 64 MiB; B3b: 4 MiB, 4.5 MiB, unset (+ PC). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | B2 names the gap and leaves heap to B3; B3 used `jmap -histo:live \| head -12` (cuts the `Total` line) and `jstat` OU. **Amended** A3 (unit live heap from `GC.class_histogram` with a warm-up arm) and A6 (whole histogram, discarded pre-baseline W0). |
| A. Core question | usage driven to the limit and past it | Met | Unit payloads bracket every K (4 MiB ∓ 4096 around 4 MiB); cluster full blocks (≈ 4.2 MB) just above 4 MiB and below 4.5 MiB. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ 13 MiB", "≈ N / ≈ 2N", "≈ D ± 15 %", PC "≈ 100–120 MiB" (an arithmetic slip: after eviction the cache sits at ≈ 93–101 MiB); part 2's "sizeAfter ≈ 12 MiB" cannot be read (inline eviction runs before `cacheBlock` returns). **Amended** A3 (exact relations: accepted = {h ≤ K}, size − overhead = Σe, failed = #(h > K)), A6 (bands from the load listing with stated allowances). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | No verdict words, no row for "direction holds but a band missed", no unit "counter capped but heap grows" row. **Amended** A3 step 5, A6 step 3. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Unit: ≤ 14 failures per fresh cache, so line 400's WARN (every 50th failure) never fires and `failedInserts` is shared with the hard-limit path. **Amended** A2 (part 1b: one WARN naming h and K). Cluster: failed inserts and WARN lines. |
| B. Logic | alternative explanations and their controls | Met | 64 MiB arm and R2/R3 admit the same blocks; capacity far above the data (no eviction, no hard limit); PC shows the instruments see a binding cap; fresh cache / restart per arm/run. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` from the case copy (shared `~/.m2`), full cluster build, `start-hbase.sh` (ssh to localhost fails), `jps`, CMS + G1 conflict (bin/hbase:158-170), `shutdown()` NPE with the eviction thread off (`LruBlockCache.java:1198`). **Amended** A1, A3, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | 10 s JMX wait < 10 s cache + 5 s wrapper; the pre-S0 `get` reads one full block before the baseline; no split guard. **Amended** A5. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc75`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit 165 MiB cached in a 2.05 GB fork; cluster 195.4 MiB in a 409.6 MB cache (405.5 MB acceptable), 1 GiB RS heap, 0.4 GB disk; ≈ 20 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruBlockCache.java:147-148` (key, default), `:265-276` (conf constructor), `:296-300` (target), `:364-372` (`asReferencedHeapBlock`), `:395-405` (check and WARN; the WARN is at `:401`, the file says L400-404), `:412-427` (hard limit), `:646-651` (inline eviction when the thread is off), `:822-833` (bucket free → `evictBlock(cb, true)`), `:1100-1102` (`getSize`), `:1177-1199` (`shutdown` NPE); `HFileBlock.java:719-735`; `CacheStats.java:294-296`; `bin/hbase:158-170`. All as cited. |

**Retained copies and noise counted before the freeze (A3, A6).** Unit: an admitted test block is deep-cloned onto the heap
(`isSharedMem()` true) and the offered block becomes garbage, so one array of P + 33 B plus a few hundred bytes of objects per
entry (≈ e); nothing for a rejected block; the map table (≈ 32 KiB) on the first put; allowance −2/+6 MiB; a discarded warm-up
arm. Cluster: with only the L1 cache the reader allocates the block on heap and the cache keeps that one array per admitted
block; a rejected block's array goes with the RPC; the pread-to-stream switch can re-read one block per scan (+2 failures per
scan allowed); one `hbase:meta` data block (+1); live `[B` allowances (R1 < 30 MiB; R2/R3 ± 15 % of D; PC ± 16 MiB of the
accounted size); a discarded pre-baseline histogram W0.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A4) | Node paths, `copy-source.sh` copy, no `mvn install`, no cluster build; online Maven; surefire counts; `hbase-daemon.sh` start/stop with JVM-pid waits; `HBASE_OPTS=-XX:+UseG1GC`; ports 22181/26000–26030 | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; ssh to localhost fails; JDK 8 refuses CMS + G1 |
| R2 (A2) | Part 1b: 50 over-K blocks at K = 1 MiB so line 400's WARN fires once | Applied 2026-12-08 | Direct disallow evidence naming both operands |
| R3 (A3) | Unit live heap (class histogram), warm-up arm, exact relations, analyzer instead of in-test asserts, part 2 exact, verdict words, Partial row; catch the `shutdown()` NPE | Applied 2026-12-08 | Lessons of orders 3, 7, 16, 26; filed "≈" bands; part 2's unreadable transient |
| R4 (A5) | `DisabledRegionSplitPolicy`; one-HFile + `NONE` wait; block listing; no pre-S0 `get`; 35 s waits | Applied 2026-12-08 | Orders 5–6, 10–12; the `get` moves one block before S0 |
| R5 (A6) | Whole histogram + W0; exact bands from the listing; PC bands corrected; secondary list; verdict words; Partial row | Applied 2026-12-08 | Orders 3, 5–6, 7; B3f PC arithmetic |
| R6 | B1 should say "retained" heap: a refused block is still read onto the heap for every access (unit: 174 MB allocated in the 1 MiB arm for 1 MiB retained) | Left for stage 3 | Wording; the bands test retained heap |
| R7 | The WARN is at `LruBlockCache.java:401` (the `if` at 400), the file says "L400-404" — fine; A3 step 5's "one insert can push `size` above the hard limit" is only transient with the eviction thread off (inline eviction removes the block before `cacheBlock` returns) | Left for stage 3 | Scope note; part 2 bands use the counters |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase/surefire logs UTC = EST + 5 h. |
| Node (CloudLab name and type) | `pc75` (shell host name `node3`, CloudLab experiment `jason92-326665`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o29 throughout (`jingsong-hbase-s4 o29 …`, checked by every script run; not touched). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`) for the test, the daemons, `jcmd` and `jstat`; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc75:$B/src` from `systems/hbase/source/` (`rel/2.6.7`) at `425a1a51f`; only the test class added (`git status`: one untracked path, `run1/unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$B/cluster/hbase`; `HBase 2.6.7`, 272 `lib/` entries (`run1/cluster/cluster-run-precheck.log`) |
| Case-file commit / harness commit | case file `92ee0b04e`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: one surefire fork, `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,051,014,656 B, `allocEnabled=true` (`run1/unit/unit-O29.txt` `O29-ENV`). Cluster: every daemon `-Xmx1g` and G1 (`HBASE_OPTS=-XX:+UseG1GC`); RegionServer `InitialHeapSize=MaxHeapSize=1073741824`, `UseG1GC` (`run1/cluster/out/*/vmflags.txt`); `Allocating BlockCache size=409.60 MB, blockSize=64 KB` (PC: 0.1 → 107,374,184 B) (`run1/cluster/out/*/blockcache-log.txt`); master initialised in 10 s per start, regions open 3 s later |
| Storage for node data | `/mydata` (local, 753 GB, 691 GB free at the precheck); `hbase.rootdir=file://$B/cluster/data/hbase`, WAL provider `filesystem` under it; data loaded once and kept across the four restarts |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3-run1/` (`unit/`: surefire reports, Maven logs; `cluster/out/{instcheck,load,R1,R2,R3,PC}/`: daemon logs, GC logs, full class histograms W0/S0/S1/S2, thread dumps, `/conf` and `/jmx` raw output, scan outputs; `cluster/cluster-run-*.log`; `harness/`), trimmed after the run to 12 MB (§8). |

`$B` = `/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3-run1`.

## 3. Runbook defects

None during run 1. Every step of B2a–B2e and B3a–B3e as amended (A1–A6) ran as written on the first attempt; no harness file
changed after the freeze (md5 in `run1/FREEZE.txt`). The load's one-HFile wait took 120 s because the compacted files are
archived by the discharger chore (2 min), which the amended wait (A5, up to 900 s) covers (`run1/cluster/cluster-run-load.log`).

## 4. Run 1

**Scope:** both tiers as amended. Unit: one test method (warm-up arm, four part-1 arms, part 1b, part 2). Cluster: load once,
then R1, R2, R3, PC. **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-load.log`,
`run1/cluster/cluster-run-run-{R1,R2,R3,PC}.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-O29.txt`, `unit-warn.txt`, `unit-counts.txt` `Tests run: 1, Failures: 0, Errors: 0, Skipped:
0`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 50 PASS, 0 FAIL). h = P + 288 for every block; e = h + 192 for every block.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Warm-up arm (discarded) | 6 of 6 cached, dLive 14,579,352 B (Σe 13,626,176) | `unit-O29.txt` |
| K = 1 MiB | accepted = {512 KiB ×2} (h 524,576); failed **14**; blockCount 2; largest entry 524,576; size − overhead 1,049,536 = Σe; **dLive 1,083,184 B (1.03 MiB)**, band [−1.00, 7.00] MiB; evicted 0 | `unit-O29.txt` (`O29-INS,1MiB…`, `O29-ARM 1MiB`) |
| K = 4 MiB | accepted = {512 KiB, 2 MiB, 4 MiB − 4096 (h 4,190,496)} ×2; 4 MiB + 4096 (h 4,198,688) refused; failed **10**; largest 4,190,496; size − overhead 13,626,176 = Σe; **dLive 13,659,744 B (13.03 MiB)**, band [10.99, 18.99] | same |
| K unset (16 MiB) | accepted all up to 15 MiB (h 15,728,928); 17 and 32 MiB refused; failed **4**; size − overhead 70,260,352 = Σe (67.01 MiB); **dLive 70,294,976 B (67.04 MiB)**, band [65.01, 73.01] | same |
| K = 64 MiB (control) | all 16 accepted; failed 0; largest 33,554,720; size − overhead 173,022,720 (165.01 MiB); **dLive 173,055,824 B (165.04 MiB)**, band [163.01, 171.01] | same |
| Every insert, every arm | `accepted == (h ≤ K)`; size delta = e (accepted) or 0 (refused) | `analyze-unit.txt` |
| Heap follows the knob | dLive(64 MiB) − dLive(1 MiB) = 164.01 MiB (≥ 150) | `analyze-unit.txt` |
| Part 1b, K = 1 MiB | 50 blocks h 1,052,960: 0 cached, failed 50, blockCount 0, dSize 0; control K unset: 50 cached, 0 failed | `unit-O29.txt` (`O29-P1B`) |
| Disallow evidence | exactly one WARN in the test: `hfile.LruBlockCache(401): Trying to cache too large a block wp1b-1MiB @ 49 is 1052960 which is larger than 1048576` | `unit-warn.txt` |
| Part 2 (8 MiB cache, 12 MiB block h 12,583,200; hard limit 9,965,666) | K unset: failed 0, evicted 1, 1 eviction run, absent afterwards, size 7,176 → 7,176; K = 4 MiB: failed 1, evicted 0, 0 runs, size unchanged | `unit-O29.txt` (`O29-P2`) |
| Secondary | allocated during the arm: 174.4 MB (1 MiB), 186.9 MB (4 MiB), 243.6 MB (unset), 346.3 MB (64 MiB): a refused block is still allocated, an admitted one is allocated twice (offer + clone); `shutdown()` NPE (`evictionThread=null`) in all 9 caches | `unit-O29.txt`, `analyze-unit.txt` |

**Cluster tier** (per run `run1/cluster/out/<run>/S{0,1,2}.json`, `{W0,S0,S1,S2}-hist-excerpt.txt` (top 28 classes, `[B`,
`Total`), `warn-lines.txt`, `conf-effective.txt`, `scan-threads-summary.txt`; bands by `analyze.py`,
`run1/cluster/analyze-cluster.txt`: 51 PASS, 0 FAIL). Load: one HFile 204,919,661 B; 49 data blocks, one-level index
(`dataIndexCount=49`, `entryCount=2000`); 48 full blocks with U = 4,199,589–4,199,671 B and a tail of 3,277,792 B; D = Σ(U + 33)
= 204,863,241 B (195.37 MiB); lo/hi(4 MiB) = 48/48, hi(4.5 MiB) = 0 (`out/load/blocks.txt`, `hfile-meta.txt`, `files.txt`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all | R1, R2, R3, PC | policy | 1 `main.LruBlockCache.EvictionThread`, 1 `LruBlockCacheStatsExecutor`, 0 AdaptiveLRU/BucketCache threads; `/conf`: `LRU`, 0.4 (PC 0.1), knob `4194304` / `4718592` / `(absent)` / `(absent)` from `hbase-site.xml`; ioengine absent | `cluster-run-run-*.log`, `out/*/conf-effective.txt` |
| all | all | validity | both scans 2000 rows; S0 failed 0; cap 429,496,736 B (PC 107,374,184); no evictions in R1–R3 | `S*.json`, `scan-threads-summary.txt` |
| 4 MiB | R1 | S1 − S0 | Δdata **1**; Δsize **3,279,176** (the tail entry); Δfailed **49** (48 full + 1 re-read); Δ live `[B` **+3,310,144 (3.16 MiB)** | `R1/S0.json`, `S1.json`, hist excerpts |
| 4 MiB | R1 | S2 − S0 | Δsize 3,279,176; Δfailed **98**; Δ live `[B` +3,303,872; **1 WARN** (⌊98/50⌋): `… 0945ff03906f44cb9b5b83f76d142305 @ 0 is 4201008 which is larger than 4194304` | `R1/S2.json`, `warn-lines.txt` |
| 4.5 MiB | R2 | S1 / S2 − S0 | Δdata **49**; Δsize **204,940,248 (195.45 MiB)** at S1 and S2; Δfailed 0 / 0; Δ live `[B` **+205,246,464 / +204,910,032 (195.74 / 195.42 MiB)**; 0 WARN | `R2/S*.json`, hist excerpts |
| 16 MiB (absent) | R3 | S1 / S2 − S0 | Δdata **49**; Δsize **204,940,248** at S1 and S2; Δfailed 0 / 0; Δ live `[B` **+204,947,384 / +204,932,592 (195.45 / 195.44 MiB)**; 0 WARN | `R3/S*.json`, hist excerpts |
| — | R2 vs R1 | heap follows knob | Δ live `[B`(S2) R2 − R1 = **192.27 MiB** (≥ 150) | `analyze-cluster.txt` |
| absent, cache 0.1 | PC | S1 / S2 | `blockCacheSize` 99,996,912 B (95.36 MiB) at both ≤ hard limit 121.7 MiB; Δsize 99,908,536 (95.28 MiB) ≥ 76.8 MiB; Δdata 24 (< 49); evictions 25 at S1, **73** at S2; Δ live `[B`(S2) 95.42 MiB vs Δsize 95.28 MiB; failed 0 | `PC/S*.json`, hist excerpts |
| secondary | R1 / R2 / R3 / PC | misses S1−S0, S2−S1; hits S2−S1 | 50, 49; 4 / 49, 0; 53 / 49, 0; 56 / 49, 48; 5 | `analyze-cluster.txt` |
| secondary | all | W0 → S0 live `[B` | 18.6–19.0 MB → 3.0 MB in every run (the discarded pre-baseline absorbed ≈ 15.6 MB of startup objects) | `out/*/W0-hist-excerpt.txt`, `S0-hist-excerpt.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: one fork with the stated heap and GC [observed: `run1/unit/unit-O29.txt` `O29-ENV`], 1 test 0
   failures [observed: `unit-counts.txt`], warm-up arm first, 16 inserts per arm, h − P = 288 everywhere, no eviction in
   part 1 (max 165 MiB < 253.4 MiB acceptable) [observed: `analyze-unit.txt` VALID lines]. Cluster: `LRU` policy with the
   intended knob and cache size in each run [observed: `conf-effective.txt`, `cluster-run-run-*.log`]; one HFile of 49 data
   blocks with the predicted layout [observed: `out/load/blocks.txt`, `hfile-meta.txt`]; full restart before every run
   (S0 `blockCacheDataBlockCount` 4–5: system tables only, failed 0) [observed: `S0.json`]; both scans read all 2000 rows; no
   eviction in R1–R3 [observed: `S2.json`]. Valid. The freeze (epoch 1796731908) precedes the unit start (1796731911)
   [observed: `run1/FREEZE.txt`, `unit-run-run.log`].
2. **Readings.** No gaps or outliers. R1 offered 49 blocks per scan for 48 over-K blocks: one block is read twice per scan
   [observed: `R1/S1.json`, `S2.json`; inferred: the pread-to-stream switch re-reads the current block, allowed by A6's +2].
   The RegionServer's heapSize of a full block is U + 1,419 B (WARN: 4,201,008 for U = 4,199,589), not U + 33 + a few hundred:
   A5's note "no checksum bytes" is wrong in detail (`heapSize()` counts `bufWithoutChecksum.capacity()`, and the read
   buffer's capacity still holds the 1,028 checksum bytes and the next block's 33-byte header) [observed: `warn-lines.txt`,
   `blocks.txt`; inferred: from `HFileBlock.java:719-727`]; the bands allowed U + 33 + 2048, so no band depended on it.
3. **Matched row.** Unit B2g row 1 as amended A3 "accepted set exactly {h ≤ K} for every K, size deltas 0 for rejected
   blocks, largest entry ≤ K, retained heap follows — Confirmed" [observed: `analyze-unit.txt`, every CLAIM/VALID PASS]: the
   boundary sits exactly at h ≤ K (4 MiB − 4096 admitted, 4 MiB + 4096 refused at K = 4 MiB), the key is read from the
   `Configuration` (1 / 4 / 64 MiB change the admitted set; unset behaves as 16 MiB), refused blocks add 0 accounted bytes
   and no live heap, admitted ones add exactly Σe and Σe + 33 KB of live heap, the disallow branch logged its WARN naming h and
   K, and a 12 MiB block that the default admits is refused at 4 MiB. Cluster B3g row 1 as amended A6 "R1 cache and live heap
   stay near baseline with failed insertions ≈ N per scan, while R2/R3 grow by ≈ D; PC plateaus with evictions —
   Confirmed" [observed: `analyze-cluster.txt`, every CLAIM/VALID PASS].
4. **Excluded rows.** Unit: Refuted rows (a block with h > K retrievable or growing `size`; default ≠ 16 MiB; conf key
   ignored; part 2 admitted at 4 MiB; rejecting arm retains heap) — no insert with h > K was retrievable or changed `size`,
   unset admitted 12 (= #{h ≤ 16 MiB}), 1 MiB and 64 MiB differ (2 vs 16), part 2 at 4 MiB failed 1 / evicted 0, dLive(1 MiB)
   = 1.03 MiB [observed: `unit-O29.txt`]. Invalid (control admits nothing) — 64 MiB admitted 16 [observed]. Counters-wrong /
   Partial — failed = #(h > K) in every arm, no band missed [observed: `analyze-unit.txt`]. Cluster: row 2 (Refuted: R1
   grows by ≈ D) — R1 Δsize 3.13 MiB, Δdata 1, Δ live `[B` 3.15 MiB [observed: `R1/S2.json`, hist excerpts]; row 3 (R2 like
   R1) — R2 Δdata 49, 195.45 MiB [observed]; row 4 (R3 does not grow) — 195.45 MiB [observed]; row 5 (PC does not plateau)
   — 95.36 MiB ≤ 121.7 MiB with 73 evictions [observed: `PC/S2.json`]; row 6 (metric flat, heap grows) — R1 live `[B`
   +3.15 MiB [observed]; row 7 (BucketCache) — ioengine absent, no BucketCache thread [observed]; row 8 (Partial) — no band
   missed [observed: `analyze-cluster.txt`].
5. **Observed vs. inferred.** The conclusion depends on two inferred statements: (a) R1's failed inserts come from line
   396, not the hard-limit path (L412-427) — inferred from the cache size (3.6 MB used of 409.6 MB) and confirmed by the WARN
   line, which only line 396's branch logs [observed: `R1/S2.json`, `warn-lines.txt`]; (b) the `[B` deltas are the cached
   blocks' arrays — inferred from their size (R2/R3 195.4 MiB vs 195.45 MiB accounted for 49 blocks; R1 3.15 MiB vs the
   3.13 MiB tail entry; PC 95.42 vs 95.28 MiB) and from R1's near-zero delta with the same scans [observed: hist excerpts,
   `S*.json`].
6. **Deviations and gaps.** None from the amended runbook. Not measured: the transient heap of refused blocks during a read
   (the claim is about retained heap; the unit tier records 174 MB allocated for 1 MiB retained in the 1 MiB arm). Part 2's
   transient overshoot above the hard limit is not observable with the eviction thread off (A3 step 4); only its counters
   are banded. Only the on-heap `LRU` policy without a BucketCache is tested, as the file specifies (A3 step 5 of the file:
   with a `CombinedBlockCache` data blocks bypass this check).
7. **Core question.** Usage followed the constraint at both tiers: the cache kept exactly the blocks whose `heapSize()` is ≤
   `hbase.lru.max.block.size`, so retained heap moved from 1.03 → 13.03 → 67.04 → 165.04 MiB as K went 1 → 4 → 16 → 64 MiB in
   the unit test, and from +3.15 MiB (K = 4 MiB) to +195.4 MiB (K = 4.5 MiB or default) in the RegionServer for the same
   scan (parts 3, 4), while the disallow branch fired with its failed-insert count and WARN each time (parts 1, 3, 5). The key
   therefore caps the heap any one block can hold in the default on-heap LRU block cache.

**Conclusion (one line):** unit B2g row 1 and cluster B3g row 1 (as amended A3, A6) — confirmed (caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/unit-O29.txt` (`O29-ENV maxHeap=2051014656 gc=PS Scavenge;PS MarkSweep;`, warm-up line first), `unit-counts.txt`, `cluster/out/R1/conf-effective.txt` (knob 4194304, LRU, 0.4, ioengine absent), `PC/conf-effective.txt` (0.1), `R1/vmflags.txt` (`MaxHeapSize=1073741824`, `UseG1GC`), `R1/blockcache-log.txt` (`409.60 MB`), `out/load/hfile-meta.txt` (`dataIndexCount=49 entryCount=2000 numDataIndexLevels=1`), `out/load/files.txt` (one file), every `S0.json` (failed 0) and `S2.json` (evictions 0 in R1–R3). `FREEZE.txt` epoch 1796731908 < `unit-run-run.log` start 1796731911. |
| 2. Readings | yes | `R1/S1.json` failed 49, misses 58 − 8 = 50; `S2.json` failed 98, misses 107; `R1/warn-lines.txt` one line at offset 0 with 4201008 (the 50th failure is the first block of scan 2); `out/load/blocks.txt` first line U = 4,199,589 → h − U = 1,419. |
| 3. Matched row | yes | `unit-O29.txt` re-read arm by arm (e.g. `O29-INS,4MiB,4194304,4190208,4190496,true,…` and `…,4198400,4198688,false,…`, size unchanged on the refused line); `O29-ARM` dLive values; `unit-warn.txt`; `analyze-unit.txt` and `analyze-cluster.txt` end with the row-1 VERDICT lines; spot-checked `R2/S0.json` → `S1.json` (323,848 → 205,264,096 B; data 4 → 53) and `R2/S0-hist-excerpt.txt` / `S2` (`[B` 3,009,048 → 207,919,080). |
| 4. Excluded rows | yes | Each row checked against the same files; the analyzer applied exactly the frozen bands (selftest `run1/selftest/analyze-selftest.txt`: it reads Refuted for a 1 MiB arm that admits a 2 MiB block and for an R1 that caches the table, Partial for a missed heap band, Not confirmed for a PC without evictions). |
| 5. Observed vs. inferred | yes | (a) `R1/S2.json` `blockCacheSize` 3,603,264 B, far below 0.99 × 429,496,736; the WARN text exists only in the line-396 branch (`LruBlockCache.java:395-405`); (b) `[B` vs accounted bytes as in §4.2 part 5, re-computed from `R2/S2.json`, `R3/S2.json`, `PC/S2.json` and the hist excerpts. |
| 6. Deviations and gaps | yes | No post-freeze change (`FREEZE.txt` md5s; harness copies unchanged). Gaps stated; none enters a band. The A5 heapSize note (part 2) is explanatory text, not a band, and is reported as stage-3/stage-4 feedback. |
| 7. Core question | yes | The audited logic (B1: blocks with h > K never held; cache and live heap follow the knob; positive controls admit) is followed: admission set and retained heap change with the knob only, at the exact boundary, with direct disallow evidence, in both tiers. |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 holds from run 1's raw files; the two inferred statements are backed by the WARN text
and by size agreement to within 0.3 MiB; both tiers agree and match the filed estimate (no refutation, no bypass).

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps) — both tiers Confirmed — caps.

**Claim tested (B1):** with the on-heap LRU block cache (`hfile.block.cache.policy=LRU`, no BucketCache), a block whose
`heapSize()` exceeds `hbase.lru.max.block.size` is never held by the cache; the cache's resident heap does not grow by such
blocks while blocks at or below the value are cached normally; lowering the value below the workload's block heap size cuts
the retained cache heap for that workload to about zero, and raising it restores it.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1 as amended A3; 50/50 bands) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1 as amended A6; 51/51 bands) | caps | run 1 + self-check | 2026-12-08 |

**Positive control** (needed only for a negative-estimate file): present anyway — the unit 64 MiB arm and part-1b control
admit the same blocks, R2/R3 cache the full table, and PC shows the instruments register a binding total cap (95.36 MiB with
73 evictions).

**Retry:** none. Not undetermined, not weak, and no verdict hinged on a design defect (redesign-playbook §1).

**Findings beyond the verdict (for stage 3 / docs):**
- `HFileBlock.heapSize()` of a block read by the RegionServer counts the read buffer's capacity, which still includes the
  block's checksum bytes and the next block's header: a full 4 MiB block of U = 4,199,589 B weighs h = 4,201,008 (U + 1,419),
  not U + 33 + object overhead. A knob set just above a block's payload can therefore still refuse it.
- A refused block is still read onto the heap on every access (unit: 174 MB allocated in the 1 MiB arm for 1 MiB retained;
  cluster R1: 49 misses per scan, the whole table re-read on scan 2): the key bounds retained heap, not read allocation.
- With the eviction thread off (`evictionThread=false`, a test constructor) `LruBlockCache.shutdown()` throws an NPE
  (`LruBlockCache.java:1198`), as the AdaptiveLRU sibling does (`:1343`).

**Feedback filed:** section D of `case-amended.md` (dated 2026-12-08); amendments A1–A6 before the freeze. The coordinator files
the case file and this results file (no commit by this session). Run folder trimmed to 12 MB on `pc75`; nothing running.
