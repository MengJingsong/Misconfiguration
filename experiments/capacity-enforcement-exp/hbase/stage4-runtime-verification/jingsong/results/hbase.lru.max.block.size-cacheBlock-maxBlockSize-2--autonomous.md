# hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous — stage-4 results  <!-- file: results/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md -->

> **Case:** [`hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 06:28:03 EST; unit tier attempt a 06:28:30–06:28:44 EST, restarted
> after runbook defect D1 (attempt b) 06:31–06:32 EST; cluster load 06:33–06:36 EST; runs R16, R4+, R4, R1 06:37–06:53 EST;
> self-checked; no run 2. Clocks: session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase and surefire log lines UTC =
> EST + 5 h; script lines carry Unix epoch seconds.
>
> **Outcome class:** **undetermined** — the unit tier is **Partial** (one frozen heap band missed in an admitting arm; every
> cap check exact), and under the tier rule of 2026-12-07 a Partial unit tier does not settle the effect, although the cluster
> tier is **Confirmed — caps** (R1/R4 kept 0/1 of 76 T4M blocks, R16/R4+ kept all 76 = 316.1 MB). Owner call 1 below would make
> it a true positive.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions
> table: B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3 and A7. "§9b–§9e" means B2a–B2e or
> B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`. Harness:
[`../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous/`](../harness/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous/).
Raw excerpts: `hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous/run1/` (`unit/`, `unit-attemptA/`, `diag/`,
`cluster/`, `cluster/out/{load,instcheck,R16,R4p,R4,R1}/`, `selftest/`). Protocol:
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
This case has a sibling file on the same check (order 24, `hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous`,
true positive); per the protocol it was not compared, only its environment lessons were used.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file committed in `92ee0b04e`; repository HEAD `425a1a51f` at the freeze. sha256 as filed `d4bbdcb28f8078476bfccb18423eb648269f0ee13a66fe9bdb86d1cd517a7f16`. After the audit's amendments A1–A7 the whole-file sha256 is **`d15d446d85e95acbf918b646b63c43107d65ae4760ec921b2d5200c2dbca672c`**, frozen **2026-12-08 06:28:03 EST** (11:28:03 UTC, epoch 1796729283) before any reading (read-only copy `run1/case-amended.FROZEN.md`; `run1/FREEZE.txt`). Before the freeze only these ran: the unit precheck (`hbase-server` test-compile, BUILD SUCCESS; `run1/unit/unit-run-precheck.log` of attempt b repeats it), the cluster precheck and an instrument check on a throw-away table `IC` with knob 2,097,152 (not a run value; `run1/cluster/cluster-run-instcheck.log`, `run1/cluster/out/instcheck/`), and `analyze-selftest.py` on known-answer inputs (`run1/selftest/analyze-selftest.txt`). No amendment of the case file after the freeze; section D was added after the verdict, so the final file's hash differs. Harness fixes after the freeze: D1 and D2 (§3). |
| **Harness** | `TestLruAdaptiveMaxBlockSizeCap.java` (B2e class as amended A2; D1 fix), `unit-run.sh` (precheck / run), `cluster-run.sh` (precheck / instcheck / load / run R16\|R4p\|R4\|R1 / stopall), `analyze.py` (frozen bands of A3 and A7; D2 fix), `analyze-selftest.py` (known-answer check), `amend.py` (writes A1–A7), `TestLruAdaptiveMaxBlockSizeCapDiag.java` (diagnostic only, after the readings; decides nothing). md5 at the freeze and after D1/D2 in `run1/FREEZE.txt` (session and node copies identical). Uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): part 1 synthetic items at M = 1 MiB and `Long.MAX_VALUE`; part 2 one HFile (16,384 cells of 1,000 B, BLOCKSIZE 4 MiB → 4 full blocks H = 4,196,416 + tail H = 145,032) scanned twice per arm at M = unset (16 MiB), 4,259,840, 4,194,304, 1,048,576, after a reference arm (`Long.MAX_VALUE`) and a discarded warm-up arm. Cluster (B3): HBase 2.6.7 pseudo-distributed (HQuorumPeer, HMaster, HRegionServer `-Xms2g -Xmx2g` G1), `AdaptiveLRU`, cache 819.2 MB; PE tables T4M (BLOCKSIZE 4 MiB, 76 data blocks: 75 full of 4,194,748–4,195,152 B payload + tail 1,387,064 B) and T64K (64 KiB, 4,762 blocks), 300,000 × 1,000 B each; runs R16 (key absent), R4+ (4,259,840), R4 (4,194,304), R1 (1,048,576), each after a full restart. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: RegionServer heap held per L1 entry; `buf.heapSize()` against `maxBlockSize` at `LruAdaptiveBlockCache.java:505`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b part 2 and B3b: default, 4,259,840, 4,194,304, 1 MiB; part 1 boundary items M−8/M/M+8/2M. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit heap read-out was "optional"; cluster used `head -12` of the histogram. **Amended** A2 (heap required, finalization + 3 GC, warm-up arm) and A6 (whole histogram, `[B` and `Total`). |
| A. Core question | usage driven to the limit and past it | Met | Full blocks just above 4,194,304 and 4× above 1 MiB; the 4,259,840 value just above them. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ 16.9 MB", "≈ D", "≤ 1 MB" with no exact relation; R4's "≤ 1 MB" would be wrong if the tail exceeds 1 MB (it is 1.39 MB). **Amended** A3, A5, A7 (exact counts from the knob/H or payload relation, stated allowances). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | No verdict words, no Partial row, no "counter capped but heap grows" row in B2g; B3f "< +32 MB" and the "wrong claim" "≈ 8 MB" disagreed. **Amended** A3 (rows 7, 8), A7 (row 7; 8 MiB confirm / 32 MB refute). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Failed-insert counter per rejected read; line-509 WARN in part 1 (failures 50…200) and in R4/R1 (⌊F/50⌋). |
| B. Logic | alternative explanations and their controls | Met | `Long.MAX_VALUE`/default and R16/R4+ positive controls; T64K control; 256 MiB / 819 MB capacity, evictions 0; policy thread check. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | `mvn install` (shared `~/.m2`), full cluster build, `start-hbase.sh` (ssh to localhost fails), `cache.shutdown()` NPE, CMS/G1 flag conflict. **Amended** A1, A2, A4. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | 15 s JMX wait < 10 s cache + 5 s wrapper period; block listing flags. **Amended** A5, A6. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8, Maven 3.6.3, `~/.m2` 2.6.7, node distribution with PE test jars. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≈ 17 MB cached in a 2.05 GB fork; cluster 632 MB in an 819 MB cache (811 MB acceptable), 2 GiB RS heap, ≈ 0.7 GB disk; ≈ 20 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `LruAdaptiveBlockCache.java:196-197,330-348,380,467-477,491-553` (only `map.put` at `:541`), `:1343` (shutdown NPE); `HFileBlock.java:719-727`; `HFileReaderImpl.java:1312-1330,1418-1458`; `BlockCacheUtil.java:276-293`; `HFileWriterImpl.java:362-376`; `NoneEncoder.java:54-57`; `bin/hbase:158-170`; `PerformanceEvaluation.java:143-147,2110-2151` and its `--blockSize`/`--splitPolicy` handlers. All as cited. One citation is wrong and left for stage 3 (R7). |

**Retained copies and noise counted before the freeze (A2, A7).** Unit: one heap array per admitted block (read on heap, wrapped
by `getBlockForCaching`, only retained by `asReferencedHeapBlock`); rejected blocks dropped by the scanner; the map table appears
in every arm (the tail is always admitted); ±4 MB allowance. Cluster: the same one-array rule in the RegionServer; a block may be
read twice per scan at the pread-to-stream switch (`+2` failures allowed); live `[B` confirm bound S_a + 8 MiB (startup garbage,
meta blocks, one still-referenced block), refute bound S_a + 32 MB; warm-up by the idle 20 s and the policy check before M0.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A4) | Node paths, `copy-source.sh`, no `mvn install`, no cluster build; online Maven; `hbase-daemon.sh` start/stop with pid waits; `HBASE_OPTS=-XX:+UseG1GC` | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; ssh to localhost fails; JDK 8 refuses CMS + G1 |
| R2 (A2) | Test logs only, ordered methods, warm-up arm, required heap read-out, scoped scans, `close(false)`, catch the `shutdown()` NPE | Applied 2026-12-08 | Lessons of orders 3, 7, 14, 15; `:1343` NPE |
| R3 (A3) | Exact part-2 relation (cached = #{H ≤ M}, data size = Σ entries), heap band with allowance, verdict words, rows 7–8 | Applied 2026-12-08 | Order-16 lesson (band only what the claim needs, state the allowance) |
| R4 (A5) | Exact cell size (1,052–1,053 B), tail 1.03–1.26 MB (on either side of 1 MiB), one HFile + `NONE` wait, header listing | Applied 2026-12-08 | The file's 1,052 B arithmetic put the tail at 0.95 MB |
| R5 (A6) | 35 s JMX wait, 60 s noise sample, finalization + whole histogram, policy checks incl. `/conf` | Applied 2026-12-08 | Orders 3, 5–6, 10–12 |
| R6 (A7) | Payload rule for admitted/rejected blocks, exact count bands, reconciled heap bounds, Partial row | Applied 2026-12-08 | B3f and the "wrong claim" text disagreed |
| R7 | A1 says a client `ClientSideRegionScanner` builds an `LruAdaptiveBlockCache`; it forces `IndexOnlyLRU` (`ClientSideRegionScanner.java:71`) | Left for stage 3 | Scope note only, not tested |
| R8 | B1 should say "retained" heap: a refused block is still allocated per read (34 MB allocated per rejecting pass, `allocB`) | Left for stage 3 | Wording; the bands test retained heap |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase/surefire logs UTC = EST + 5 h. |
| Node (CloudLab name and type) | `pc75` (`pc75.cloudlab.umass.edu`; shell host name `node3`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o26 throughout (`jingsong-hbase-s4 o26 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`) for the test (Maven reports it), the daemons (`hbase-env.sh`), `jcmd` and `jstack`; the node's default `java` on `PATH` is 11.0.33 and was not used |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc75:$B/src` from `systems/hbase/source/` (`rel/2.6.7`) at `425a1a51f`; only the test class added (`git status`: one untracked path); the diagnostic class was added and removed after the readings |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07; `hadoop-common-3.4.3.jar`) at `$B/cluster/hbase-2.6.7`; `HBase 2.6.7`, 272 `lib/` entries incl. `hbase-mapreduce-2.6.7-tests.jar` |
| Case-file commit / harness commit | case file `92ee0b04e`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: one surefire fork, `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,051,014,656 B, `allocEnabled=true` (`MAXBLK ENV`, `run1/unit/unit-MAXBLK.txt`). Cluster: RegionServer `InitialHeapSize=MaxHeapSize=2147483648`, `UseG1GC` (`cluster-run-run-*.log` `VMFLAGS`); `Allocating BlockCache size=819.20 MB, blockSize=64 KB`; master initialised in 10–14 s per start |
| Storage for node data | `/mydata` (local ext4, 753 GB, 691 GB free at the precheck); `hbase.rootdir=file://$B/cluster/root`, WAL `file://$B/cluster/wal`; data loaded once and kept across the four restarts |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2-run1/` (`unit/`, `unit-attemptA/`: surefire reports and logs; `diag/`; `cluster/out/{instcheck,load,R16,R4p,R4,R1}/`: daemon logs, full histograms, heap info, jstack, `/conf` and `/jmx` raw; `cluster/cluster-run-*.log`; `cluster/conf-used/`), trimmed after the run to 17 MB (§8). |

`$B` = `/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2-run1`.

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| D1 | 1, unit (attempt a, 06:28 EST) | B2d/B2e: the `P2BLOCK` entry size | The test logged `CachedBlock.getSize()` as the entry size E_i; it is the block's own heapSize (4,196,416), not the accounted entry (`align(key) + align(H) + PER_BLOCK_OVERHEAD` = H + 192), so `analyze.py` compared `getCurrentDataSize()` with Σ H and failed all four arms by 5 × 192 / 192 B (`run1/unit-attemptA/analyze-unit.txt`). A3's frozen text (E_i = entry sizes, part 1's formula) is unchanged. | The test logs `entrySize(k, H)` (the formula part 1 already used) and `getSize()` separately; the unit tier restarted from precheck (attempt b, 06:31 EST). Attempt b's counters equal attempt a's (only the HFile path, the `P2BLOCK`/reference entry-size fields, allocation bytes and the unbanded reference-arm heap, 10,391,488 vs 10,383,376 B, differ). | AI, 2026-12-08 (protocol: a defect that leaves §9a unchanged → fix and restart the tier); listed as owner call 2 | none (harness only; case text unchanged) |
| D2 | 1, cluster (after the load, before any run reading) | `analyze.py` validity check | It required the T64K header count (4,762) to equal `dataIndexCount`, which is the **root** index entry count (2 for T64K's two-level index), so a valid load would read Invalid. Not in A7's text. | Compare only for a one-level index (T4M: 76 = 76); selftest re-run PASS (`run1/selftest/analyze-selftest-D2.txt`) | AI, 2026-12-08, before any run reading | none |

## 4. Run 1

**Scope:** both tiers as amended. Unit: three ordered methods (part 1; reference; warm-up + four knob arms), run twice (attempt a,
then attempt b after D1, identical readings). Cluster: load once, then R16, R4+, R4, R1. **Command logs:**
`run1/unit/unit-run-run.log` (attempt b), `run1/unit-attemptA/unit-run-run.log`, `run1/cluster/cluster-run-load.log`,
`run1/cluster/cluster-run-run-{R16,R4p,R4,R1}.log`.

### 4.1 Readings

**Unit tier** (attempt b: `run1/unit/unit-MAXBLK.txt`, `unit-warn.txt`, `unit-counts.txt` `Tests run: 3, Failures: 0, Errors: 0,
Skipped: 0`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`: 49 PASS, 1 FAIL). Reference H = 4,196,416 × 4 and 145,032
(E = H + 192).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Part 1, M = 1 MiB | `M−8` and `M` cached, `M+8` and `2M` not; failed 2 → 202; blockCount 2; size − overhead 2,097,528 = the two entries exactly; Δ over the 200 rejected = 0; 0 of 200 cached; evictions 0, data-block percent 100 | `unit-MAXBLK.txt` (P1 M1MiB) |
| Part 1, disallow evidence | 4 WARN lines `Trying to cache too large a block syn-extra-{47,97,147,197} @ 0 is 1048584 which is larger than 1048576` (failures 50/100/150/200) | `unit-warn.txt` |
| Part 1, control `Long.MAX_VALUE` | all 204 cached, failed 0, size − overhead 214,998,848 = 5,243,648 + 209,755,200 exactly | `unit-MAXBLK.txt` (P1 control) |
| Part 2 reference | 5 data blocks, H 4,196,416 ×4 and 145,032; 16,384 cells per pass | `unit-MAXBLK.txt` (P2BLOCK) |
| default (16 MiB) | 5 cached, data size 16,931,656 = Σ E, failed 0/0; **Δheap 30,596,088 B (band [12,930,696, 20,930,696]) — FAIL** | `unit-MAXBLK.txt`, `analyze-unit.txt` |
| 4,259,840 | 5 cached, data size 16,931,656, failed 0/0; Δheap 16,967,832 B (in band) | same |
| 4,194,304 | 1 cached (tail, max cached H 145,032), data size 145,224 = E_tail, failed 4/8; Δheap 179,112 B (band [−3,854,968, 4,145,032]) | same |
| 1,048,576 | 1 cached (tail), data size 145,224, failed 4/8; Δheap −1,767,960 B (in band) | same |
| warm-up (discarded) | 5 cached, Δheap 16,964,512 B | same |
| Secondary | allocated per pass: 34.45 MB (pass 1, all arms); pass 2 1.7 KB admitting vs 34.03 MB rejecting (4 refused blocks re-read); misses 5/5 admitting pass 2 hits 5; rejecting pass 2 misses +4; `SHUTDOWN … NPE (evictionThread=null, LruAdaptiveBlockCache.java:1343)` in every arm | `unit-MAXBLK.txt` |
| Attempt a (before D1) | every count, size, failure and Δheap identical to attempt b, incl. default Δheap 30,596,088 B | `run1/unit-attemptA/unit-MAXBLK.txt`, `analyze-unit.txt` |
| Diagnostic (after the readings, decides nothing) | same class with `jcmd GC.class_histogram` (live objects) before/after each arm: live `Total` Δ 16,964,560 B (default), 16,964,888 (4,259,840), 16,964,504 (warm-up), 179,112 (4,194,304), 178,656 (1 MiB); live `Total` before each arm 8.90 MB while MemoryMXBean read 13.27–13.72 MB | `run1/diag/…Diag-output.txt` |

**Cluster tier** (per run `run1/cluster/out/<run>/M{0,1,2,3,last}.json`, `M*-hist.txt` (excerpts: top 25 classes, `[B`, `Total`), `warn-lines.txt`,
`conf-effective.txt`; bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`: 58 PASS, 0 FAIL). Load: T4M one HFile 316,105,222 B, D = 316,130,305,
76 data blocks (46 × 4,195,152, 28 × 4,194,920, 1 × 4,194,748, tail 1,387,064 B payload); T64K one HFile, D64 = 316,555,768,
4,762 blocks, two-level index (`out/load/hfile-meta.txt`, `blocks-T4M.txt`, `blocks-T64K.txt.gz`, `du.txt`, `describe.txt`).

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| all | R16, R4+, R4, R1 | policy | `LruAdaptiveBlockCacheStatsExecutor` 1, one `LruAdaptiveBlockCache.EvictionThread`, no `LruBlockCache.EvictionThread`; `/conf`: `AdaptiveLRU`, 0.4, knob `(absent)` / `4259840` / `4194304` / `1048576` from `hbase-site.xml`; 819.20 MB cache | `cluster-run-run-*.log`, `out/*/conf-effective.txt` |
| all | all | evictions; scans | 0 at every sample; every PE scan `Finished … for 300000 rows` | `M*.json`, `cluster-run-run-*.log` |
| 16 MiB (absent) | R16 | T4M scan 1 (M1 − M0) | Δdata **76**; Δsize **316,138,088** (D 316,130,305); Δfailed 0; Δ live `[B` **+299,935,336** (M0 baseline 19.4 MB); 0 WARN | `R16/M0.json`, `M1.json`, `M*-hist.txt` |
| 16 MiB | R16 | scan 2; T64K | scan 2: Δdata 0, Δsize 0, hits +87; T64K: Δdata 4,762, Δsize 319,142,488, Δfailed 0 | `R16/M2.json`, `M3.json` |
| 4,259,840 | R4+ | T4M scan 1 | Δdata **76**; Δsize **316,138,088**; Δfailed 0; Δ live `[B` **+316,229,760**; scan 2 hits +86, Δ0 | `R4p/M*.json`, `M*-hist.txt` |
| 4,194,304 | R4 | T4M scan 1 | Δdata **1** (tail); Δsize **1,387,984** (the tail block alone); Δfailed **76** (75 full blocks + 1 re-read); Δ live `[B` **−14,614,056** (baseline 19.4 MB) | `R4/M*.json`, `M*-hist.txt` |
| 4,194,304 | R4 | scan 2; WARN | Δdata 0, Δsize 0, Δfailed 76; M2 − M0 `[B` −14,897,640; 3 WARN lines (⌊152/50⌋), e.g. `… @ 201417588 is 4196336 which is larger than 4194304` | `R4/M2.json`, `warn-lines.txt` |
| 1,048,576 | R1 | T4M scan 1 | Δdata **0**; Δsize **0**; Δfailed **77** (76 + 1 re-read); Δ live `[B` **+275,120** | `R1/M*.json`, `M*-hist.txt` |
| 1,048,576 | R1 | scan 2; T64K; WARN | scan 2 Δfailed 77, Δsize 0, `[B` M2 − M0 +320,168; T64K: Δdata 4,762, Δsize 319,142,488, Δfailed 0; 3 WARN lines (⌊154/50⌋), `… is 4196336 which is larger than 1048576` | `R1/M2.json`, `M3.json`, `warn-lines.txt` |
| secondary | all | 60 s noise (Mlast − last) | Δsize 0; `[B` −4,880 / −506,504 / −19,912 / −6,584 B | `analyze-cluster.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: one fork with the stated heap and GC [observed: `run1/unit/unit-MAXBLK.txt` `ENV`], 3 tests 0
   failures [observed: `unit-counts.txt`], reference 5 blocks with 4 H in (4,194,304, 4,259,840) and the tail < 1 MiB, 16,384
   cells per pass, evictions 0 and data-block percent 100 in every arm [observed: `analyze-unit.txt` VALID lines]. Cluster:
   AdaptiveLRU with the intended knob in every run [observed: `cluster-run-run-*.log` POLICY, `conf-effective.txt`], one HFile per
   table and no ambiguous block for any knob [observed: `out/load/files.txt`, `analyze-cluster.txt`], 0 evictions, every scan read
   300,000 rows, each run from a full restart (M0 data blocks 4–5, system tables only) [observed: `M*.json`]. Valid.
2. **Readings.** (a) Unit default arm Δheap 30,596,088 B, 13,631,264 B (≈ 13 MiB) above the identical workload in the 4,259,840
   and warm-up arms, reproduced to the byte in attempts a and b [observed: both `unit-MAXBLK.txt`]; the post-hoc diagnostic shows
   no extra live object (live Δ 16,964,560 B) and a MemoryMXBean reading 4.4–4.8 MB above the live total before every arm
   [observed: `run1/diag/`]; [inferred: MemoryMXBean used heap after `System.gc()` includes the fresh TLAB the reading thread
   takes after the last GC (eden is counted per TLAB), so the instrument, not the cache, added 13 MiB; A3's allowance text said
   TLAB granularity did not apply, which was wrong]. (b) Cluster M0 baselines are bimodal: `[B` 19.4 MB in R16/R4, 3.1 MB in
   R4+/R1; the 16 MB is freed by the next GC [observed: `M0-hist.txt`, `M1-hist.txt`], so R4's Δ`[B` is −14.6 MB and R16's +299.9
   MB (0.949 D); both inside the frozen bands. (c) Each rejecting scan offered one block twice (76 = 75 + 1, 77 = 76 + 1), as A7
   allowed [observed: `R4/M1.json`, `R1/M1.json`].
3. **Matched row.** Unit: B2g **row 8** (A3) "B1's direction holds (no block over M cached, failures per rejected read) but another
   frozen band above is missed → Partial": no item or block over M cached in any arm, failed inserts 2 → 202 and 4/8 exactly,
   data size exact, rejecting-arm heap in band [observed: `analyze-unit.txt`], and the default arm's heap band missed [observed:
   same, the only FAIL]. Cluster: B3g **row 1 with row 5** (A7) "Confirmed — caps": R1/R4 cached 0/1 T4M blocks (no block with
   P ≥ M), failures N_r(+1) per scan, size ≤ the admitted tail, live `[B` ≤ S_a + 8 MiB; R16/R4+ cached all 76 (316.1 MB, `[B`
   +300–316 MB); T64K cached in R1 [observed: `analyze-cluster.txt`, every CLAIM/VALID PASS].
4. **Excluded rows.** Unit row 1 + 4 (Confirmed) — excluded only by the default-arm heap band [observed]. Row 2 (boundary `>=`) —
   `M` cached [observed: P1]. Row 3 (Refuted: block over the limit admitted) — 0 of 202 `M+8`/`2M` items, no block with H > M
   cached [observed]. Row 5 (full blocks cached at 4,194,304) — 1 block (the tail) [observed]. Row 6 (Invalid) — reference and
   default arms cache all blocks [observed]. Row 7 (Refuted — memory) — rejecting arms Δheap 0.18 / −1.77 MB, below admitted +
   8 MB [observed]. Cluster row 2 (Refuted) — R4/R1 Δdata 1/0 = N_a, `[B` −14.6 / +0.3 MB [observed]. Row 3 — no full block at R4
   [observed]. Row 4 (positive control failed) — R16/R4+ cache 76 [observed]. Row 5 failing — T64K 4,762 in R1 [observed]. Row 6
   (evictions) — 0 [observed]. Row 7 (Partial) — no band missed [observed].
5. **Observed vs. inferred.** The conclusion depends on: (a) the unit default-arm miss is an instrument artefact (TLAB in
   MemoryMXBean), inferred from the byte-identical repeat, the identical-workload arms, and the post-hoc live histogram; it does
   **not** change the unit verdict (the frozen band was missed), only owner call 1; (b) the R4/R1 failures come from line 505, not
   the hard-limit path — inferred from the cache size (2.0 MB of 819 MB) and confirmed by the WARN lines, logged only in line
   505's branch [observed: `R4/M2.json`, `warn-lines.txt`]; (c) the R16/R4+ `[B` delta is the cached blocks — inferred from its size
   against Δ`blockCacheSize` and from R1's +0.3 MB on the same scan [observed].
6. **Deviations and gaps.** The unit tier was restarted once for D1 (identical readings). D2 was fixed before any cluster reading.
   The diagnostic class ran after the readings and is not part of any band. Ports were the defaults; `HBASE_OPTS=-XX:+UseG1GC`
   (A4). The transient heap of refused blocks is not measured beyond the allocation counter.
7. **Core question.** Usage followed the constraint at both tiers: blocks whose heapSize was over the knob were never retained
   (unit 0 of 4 full blocks and 0 of 202 items; cluster 0 of 76 / 75 of 75 refused at 1 MiB / 4 MiB) and the retained heap moved
   with the knob (unit +16.97 MB vs +0.18 / −1.77 MB; cluster +300–316 MB of `[B` vs −14.6 / +0.3 MB), with the strict boundary
   (an item of exactly M cached, M + 8 refused) and the disallow branch's WARN and failure count each time (parts 3, 4).
   `hbase.lru.max.block.size` caps the heap any one block holds in the AdaptiveLRU L1 cache. The unit tier still files as
   Partial because one frozen heap band was missed by the instrument (parts 2, 5).

**Conclusion (one line):** unit B2g row 8 — **Partial** (caps; one heap band missed); cluster B3g row 1 + row 5 — **confirmed (caps)**.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/unit-MAXBLK.txt` (`ENV maxHeap=2051014656 gc=PS Scavenge;PS MarkSweep;`), `unit-counts.txt` (3/0/0/0), `run1/cluster/cluster-run-run-R1.log` (POLICY 1 / adaptive-eviction 1 / lru-eviction 0, `CONF hbase.lru.max.block.size = 1048576`, `VMFLAGS … MaxHeapSize=2147483648 UseG1GC`), `out/load/files.txt` (one HFile per table), `out/R*/M*.json` (evictions 0). Freeze epoch 1796729283 precedes the unit start 1796729310 (`FREEZE.txt`, `run1/unit-attemptA/unit-run-run.log`). |
| 2. Readings | yes | `unit-MAXBLK.txt` default `dHeapB=30596088` and K4259840 `16967832`; attempt a the same; `run1/diag/…` `HISTO default-after Total … 25866792`, `default-before … 8902232`; `R16/M0-hist.txt` `[B 19369264`, `R1/M0-hist.txt` `[B 3084088`. |
| 3. Matched row | yes | `analyze-unit.txt` ends with `VERDICT unit B2g row 8 … P2 default dHeap …`; `analyze-cluster.txt` ends with `row 1 + row 5`; spot-checked `R1/M0.json` → `M1.json` (failed 0 → 77, data 4 → 4, size 640,856 both) and `R16/M0.json` → `M1.json` (data 5 → 81, size 639,784 → 316,777,872). |
| 4. Excluded rows | yes | Each excluded row checked against the same files; the selftest (`run1/selftest/analyze-selftest-D2.txt`) shows the analyzer returns row 3 / row 2 for inputs where a rejecting arm or run caches a full block. |
| 5. Observed vs. inferred | yes | (a) is used only for owner call 1, not for the verdict; (b) `R4/M2.json` `blockCacheSize` 2,031,264 B ≪ 0.99 × 858,993,459, and the WARN text exists only at `LruAdaptiveBlockCache.java:509-513`; (c) R16 Δsize 316,138,088 vs Δ`[B` 299,935,336 with the startup baseline drop (`R16/M0-hist.txt` `[B` 19,369,264; M1 `[B` 319,304,600 against a cache of 316,777,872 B, so ≈ 2.5 MB non-cache `[B` at M1). |
| 6. Deviations and gaps | yes | D1 restart: `diff` of attempts a/b `MAXBLK` lines (with `allocB` removed) differs only in the HFile path, the `P2BLOCK` lines and the reference arm (entry sizes; heap 10,391,488 vs 10,383,376 B, not banded); D2 logged with time before `R16` started (`FREEZE.txt`, `cluster-run-run-R16.log` start 04:37 MST). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | B1's statements map to CLAIM checks: no block over the knob kept (rejecting arms, R4/R1), blocks at or under it kept (admitting arms, R16/R4+, T64K), retained heap follows the knob (heap bands; the one miss is in an admitting arm and is on the side of more heap, not less). |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 is settled from run 1's files; the unit miss was reproduced to the byte by the D1 restart
and diagnosed; a run 2 with the same frozen instrument would read the same 30.6 MB. The fix (a TLAB-free heap reading) is a
design change for a retry, not a run 2.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 7. Comparison — only if run 2 was done

Not applicable (no run 2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **undetermined** — the unit tier is Partial, which does not settle the effect
(tier rule, 2026-12-07), even though the cluster tier is Confirmed — caps and every cap check passed at both tiers.

**Claim tested:** with `hfile.block.cache.policy=AdaptiveLRU`, the L1 block cache never retains a block whose `heapSize()` is
over `hbase.lru.max.block.size`; when every data block is over the limit, reading the table adds no data blocks or bytes to the
cache and the RegionServer's live heap does not grow by the table's size, while failed insertions grow by the number of block
reads; with the limit above the block size the same reads grow the cache and the heap by about the table's data size (B1).
"Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Partial — caps** (B2g row 8: part 1 exact incl. the `>` boundary; part 2 cached = #{H ≤ M}, data size = Σ entries, failures 4/8; rejecting-arm heap in band; **the default arm's heap read 30.60 MB against [12.93, 20.93] MB** — the identical 4,259,840 arm read 16.97 MB) | caps | run 1 (attempts a and b) + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1 + row 5: R1 0 / R4 1 (tail) of 76 T4M blocks, Δsize 0 / 1,387,984, 77 / 76 failed per scan, 3 WARN, `[B` +0.3 / −14.6 MB; R16 and R4+ 76 blocks, 316,138,088 B, `[B` +299.9 / +316.2 MB; T64K 4,762 blocks in R1) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive-estimate file); the `Long.MAX_VALUE`/default arms, R16/R4+ and T64K moved usage as predicted.

**Feedback filed:** the case file's section D, in `case-amended.md` (filed by the coordinator with A1–A7); no other section amended.

**Retry:** yes (playbook §1: undetermined class; the verdict hinged on an instrument defect). Why: the unit tier is Partial only
because the frozen heap instrument (MemoryMXBean used heap after `System.gc()`) counted the reading thread's fresh TLAB (+13 MiB)
in one admitting arm. Change: read unit heap from a TLAB-free instrument fixed before the run — post-GC pool usage
(`MemoryPoolMXBean.getCollectionUsage()`), a live `GC.class_histogram` `Total`, or `-XX:-UseTLAB` — with the same bands.

**Owner calls.**
1. Rule the unit default-arm heap miss an instrument artefact. Readings: frozen MemoryMXBean Δheap 30,596,088 B (band
   [12,930,696, 20,930,696]) in attempts a and b; the identical-workload arms 16,964,512 (warm-up) and 16,967,832 B (4,259,840);
   post-hoc live histogram Δ 16,964,560 B for the same arm, and MemoryMXBean 4.4–4.8 MB above the live total before every arm.
   If accepted, unit → Confirmed — caps and the class → **true positive** (no retry needed); if not, undetermined with the retry row.
2. Accept the D1 restart of the unit tier (a logging fix after attempt a's reading: `CachedBlock.getSize()` used as the entry
   size). Attempt a and b readings are identical; with the frozen E_i definition both match exactly.

**Findings beyond the verdict** (upstream / doc candidates; check JIRA first):
- `LruAdaptiveBlockCache.shutdown()` dereferences `evictionThread` unconditionally (`:1343`): a cache built with
  `evictionThread=false` (the test constructor) throws `NullPointerException` on shutdown (every arm, `unit-MAXBLK.txt`).
- A refused block is read from disk in full on every access: at 1 MiB each T4M scan missed 77 times and allocated the refused
  4.2 MB blocks again (unit: 34 MB allocated per rejecting pass vs 1.7 KB when cached); the cache logs one WARN per 50 refusals.
- `CachedBlock.getSize()` on an L1 entry returns the block's heapSize, 192 B less than what the cache accounts per entry
  (`getCurrentDataSize()`); a reader of the block-cache UI/iterator sees slightly lower sizes than the metrics.
- On JDK 8, `-XX:+UseG1GC` in `HBASE_REGIONSERVER_OPTS` (as `hbase-env.sh`'s own comments suggest) stops the RegionServer from
  starting unless `HBASE_OPTS` is set, because `bin/hbase:158-170` adds `-XX:+UseConcMarkSweepGC` when it is empty.

**Left on the node:** `pc75:/mydata/jingsong-s4-hbase/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2-run1/` trimmed to 17 MB
(logs, conf, harness, readings, full histograms; source copy, distribution copy, HBase data, WAL, ZooKeeper and tmp dirs removed).
No java process, no helper process and no listener on 2181/16000/16010/16020/16030 after the run (checked 2026-12-08 04:53 MST).
Node lock left to the coordinator.
