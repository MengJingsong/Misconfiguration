# hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous — stage-4 results  <!-- file: results/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.md -->

> **Case:** [`hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 04:52:53 EST; unit tier 04:53:00–04:54:15 EST; cluster tier
> 04:54:23–05:04:56 EST; self-checked; no run 2. Clocks: session node `pc63` EST; node `pc75` MST = EST − 2 h; HBase, surefire
> and Maven log lines UTC = EST + 5 h; script lines carry Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps. `loadFromResource` loaded a
> dictionary iff D ≤ M (D4 rejected at 4194303 with `limit=4194303`, loaded at 4194304) and a rejected load allocated the arrays set
> by M, not by the file (8,425,704 B for 4 MiB at M−1 vs 8,428,080 B for 16 MiB at the same M); in a standalone HMaster a 48 MiB
> dictionary left exactly one live `byte[50331648]` (+48.4–48.5 MiB of `[B`) at M = D and 64 MiB, and none at M = D−1 and the
> 10 MiB default, where the region refused to open with `is too large, limit=<M>`.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3/A4 and A7/A8. "§9b–§9e" means B2a–B2e or
> B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** This is HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous/`](../harness/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous/).
- Raw excerpts: `hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous/run1/` (`unit/`, `cluster/`, `cluster/out/<run>/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `92ee0b04e`; repository HEAD `0b7ee56ac` at the freeze. sha256 as filed: `759e7742b38e82c8b97dae56a249c424e0b5524e01cfcd75c8bc1e9546e1ad62`. After the audit's amendments A1–A8 the whole-file sha256 is **`8553247915571964ffd14a953e9c7ea804348a77c1cb471e5a515c4119166584`**, frozen **2026-12-08 04:52:53 EST** (09:52:53 UTC, epoch 1796723573) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Before the freeze only these ran: the unit precheck (resources created, `test-compile`, BUILD SUCCESS; `run1/unit/unit-run-precheck.log`), the instrument check on a known-answer JVM with no HBase (`run1/instrument-check.log`), `analyze.py` on fake known-answer inputs (`run1/analyze-selftest.txt`), and the cluster precheck (distribution copy, conf, dictionary; no daemon; `run1/cluster/cluster-run-precheck.log`). No amendment after the freeze; section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous/`](../harness/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous/). Unit tier: `TestDictionaryCacheMaxSize.java` (the case's B2c class as amended A2–A3), `unit-run.sh`. Cluster tier: `cluster-run.sh` (precheck / run), `seed.rb`, `count.rb`, `HprofScan.py` (live `byte[]` lengths from a heap dump). Instrument checks: `instrument-check.sh` + `KnownAnswer.java`, `analyze-selftest.sh`. Both tiers: `analyze.py` (the frozen bands of A4 and A8), `amend.py` (writes A1–A8 into the case copy). md5 sums at the freeze: `run1/FREEZE.txt` (node copy identical). The harness was uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): `DictionaryCache.loadFromResource` with a 4 MiB (D4) and a 16 MiB (D16) valid dictionary at M ∈ {4194303, 4194304, 8388608, 10485760 (default)} for D4 and {4194304, 10485760, 33554432} for D16; `getDictionary` retention at M = 32 MiB (C) and the default (E); frozen-limit (B) and closure (D) controls. Cluster (B3): HBase 2.6.7 standalone, `ZstdCodec`, a 48 MiB (50,331,648 B) dictionary on the classpath named by a ZSTD column family; one seed at M = 64 MiB, then restarts from the same seeded data at M ∈ {50331647 (= D−1, baseline), 50331648 (= D), unset (10485760), 67108864}. |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the heap `byte[]` that `DictionaryCache` keeps for one ZStandard dictionary (`DictionaryCache.java:110-127`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: five values incl. the default 10485760; B3b: D−1, D, unset (default), 64 MiB. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Unit: allocated bytes (`ThreadMXBean`) and retained heap; cluster: `[B` histogram. The filed retained-heap reading (`MemoryMXBean` some time after the GC) and the optional MAT step were not exact. **Amended** (A3: read from the forced GC's collection usage; A7: live heap dump parsed for `byte[]` of exactly D bytes). |
| A. Core question | usage driven to the limit and past it | Met | D = M and D = M+1 at both tiers (B2b, B3b); D16 is 4× and 1.6× the limit. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ 8 MiB", "≈ 12 MiB" without stated resolution; `[B` band without stated noise source. **Amended** (A3: exact array bytes from source, +1 MiB allowance; A7: MSLAB/block-cache allowance, band [B+42, B+60] MiB). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and did not say which rows are secondary (B, D, loaded-row allocation, RSS). **Amended** (A4, A8). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: the exact `is too large, limit=<M>` message (unit exception; cluster log) plus no `byte[D]`. |
| B. Logic | alternative explanations and their controls | Met | D4/D16 pair at the same M; M = D / D−1 pair; separate JVMs; closure control D; one dictionary path in the cluster. Added: the same seeded data for every cluster run (A6). |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed runbook ran `mvn install` (would overwrite the shared `~/.m2`) and a full cluster build, used `/mydata/dictcap` paths and `jps`, and had no rule for a region left `FAILED_OPEN` by a rejection run before the next start. **Amended** (A1, A5, A6). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | No warm-up before the first baselines (orders 7/14 lesson), stop without a pid wait. **Amended** (A2, A6). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution (with `hbase-compression-zstd` and `zstd-jni-1.5.7-2`) on `pc75`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Largest unit allocation 50 MB in a 2.2 GB fork; cluster 48 MiB dictionary, ≈ 150 MB transient in a 1 GiB heap; ≈ 1.5 MB of data; ≈ 25 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `DictionaryCache.java:46-47,62-96,99-128,130-154`; `ZstdCodec.java:63-64,69,88-100,166-191,202-213`; `ZstdCompressor.java:45-56,132-151`; `ZstdDecompressor.java:44-53,147-159`; `ZstdByteBuffDecompressor.java:43-47,99-110`; `ZstdHFileDecompressionContext.java:66-71`; `Compression.java:77-79,313-337,563-568,618-633`; `HFileInfo.java:345-359,413-419`; `StoreEngine.java:298-333`; `TransitRegionStateProcedure.java:303-330`; `AssignmentManager.java:148`; `bin/hbase:197`; `pom.xml:728,739,1696`. All as cited. Not in the file: `ZstdDictCompress`/`ZstdDictDecompress(byte[])` copy natively and keep no heap reference (`javap -p`, zstd-jni 1.5.7-2). |

**Retained copies and noise counted before the freeze (A3, A7).** Unit: one `loadFromResource` call allocates the 8 KiB read
buffer, the `ByteArrayOutputStream`'s `byte[32]`, one growth array per doubling from 8 KiB up to the first capacity ≥ the bytes
written, and, if it loads, the `toByteArray` copy (exact bytes per row in A3; allowance +1 MiB for small objects). Only the
`toByteArray` result is retained (by the cache). Cluster: the cache value is the only heap `byte[D]`; codec, compressors and
decompressors reference it or nothing, and the zstd-jni dictionary objects copy it into native memory; the load's growth arrays
are garbage. Noise in the `[B` reading: the opened region's block cache (≈ 1.5 MB) and MSLAB chunks in 2 MiB steps; allowance
−6/+12 MiB around +48 MiB. Warm-up arms in every unit test; baselines after finalization + GC.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths; `copy-source.sh` copy; no `mvn install` and no cluster build (use `~/.m2` and the node's distribution); SmallTests; surefire counts; `HBASE_HEAPSIZE=1g` in the copied conf; per-run log dir | Applied 2026-12-08, uncommitted (frozen sha256 above) | Filed builds would overwrite the shared `~/.m2`; the shipped heap default on these nodes is 30 GiB |
| R2 (A2, A3) | Warm-up arms that never create `CACHE`; exact allocation output; retained heap from the GC's collection usage; asserts at the end of test A | Applied 2026-12-08 | Orders 3/7/14/16 lessons (first-baseline noise, read live heap from the GC, exact allocation) |
| R3 (A3, A4) | Exact array bytes per row from source with a 1 MiB allowance; verdict words; claim vs secondary rows | Applied 2026-12-08 | Last-batch lesson (count every copy; state the allowance); order-3 lesson (band only what the claim needs) |
| R4 (A6) | Restore the seeded data before every measured run; init-line wait; pid wait and TERM/KILL at stop | Applied 2026-12-08 | A rejection run leaves the region `FAILED_OPEN`; the next start might not reopen it, which would read as a rejection at M ≥ D |
| R5 (A7, A8) | Live heap dump parsed for `byte[]` of exactly D bytes (known-answer checked); `[B` band [B+42, B+60] MiB; RSS recorded only | Applied 2026-12-08 | Exact observable for B1's "one `byte[]` of exactly D bytes"; stated noise allowance |
| R6 | B1 says "heap usage stays at the no-dictionary baseline" when D > M, but a rejected load still allocates up to ≈ 2·cap(M) transiently (A3 step 7 says so); state the claim as retained heap | Left for stage 3 | Wording only; the verdict tests retained heap and bounds the transient part separately |
| R7 | The closure defect (A3 step 7) is a finding in its own right (every key of `CACHE` loads the first path); say so in A5/section D rather than only as a control | Left for stage 3 | Not needed for the verdict |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase/surefire/Maven logs UTC = EST + 5 h. |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o21 throughout (`jingsong-hbase-s4 o21 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for tests, daemon, `jcmd`; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc75:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `0b7ee56ac`; only the test class and the `dictcap/` resources added (`git status`: two untracked paths, `run1/unit/unit-run-precheck.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$B/cluster/hbase`; `HBase 2.6.7`; `lib/` holds `hbase-compression-zstd-2.6.7.jar` and `zstd-jni-1.5.7-2.jar` (`run1/cluster/cluster-run-precheck.log`) |
| Case-file commit / harness commit | case file `92ee0b04e`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`) |
| JVMs | Unit: surefire fork per method, `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,051,014,656 B, `allocEnabled=true` (`DICTCAP-ENV` lines, `run1/unit/unit-*.txt`). Cluster: standalone HMaster `-Xmx1g -XX:+UseConcMarkSweepGC` (`MaxHeapSize=1073741824`, `VM.flags`), initialised in 15–19 s for every start (`run1/cluster/cluster-run-run.log`) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 691 GB free); cluster `hbase.rootdir=file://$B/cluster/data/root`, restored from `seed-data` before every measured run |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1/` (`unit/`: surefire output and reports per method; `cluster/out/<run>/`: master logs, GC logs, histograms, `hprof.txt`, count output), trimmed after the run to 3.8 MB (§8). Everything in it except the surefire XML reports is also in `run1/`. |

`$B` = `/mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize-run1`.

## 3. Runbook defects

None. Every step of B2a–B2e and B3a–B3e as amended (A1, A2, A5, A6) ran as written on the first attempt.

## 4. Run 1

**Scope:** both tiers as amended. Unit: test A (seven rows, D4/D16 at the five M values), B, C, E, D, each method in its own fork.
Cluster: seed at M = 64 MiB, then M = 50331647, 50331648, unset, 67108864, each from the same seeded data. **Command logs:**
`run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-run.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-<method>.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`; surefire `Tests run: 1, Failures: 0,
Errors: 0, Skipped: 0` for every method, `run1/unit/counts-*.txt`). "Predicted" = the exact array bytes of A3.

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Warm-up (discarded) | D4 at 8192 rejected, 254,768 B then 53,328 B (class loading absorbed by the first call); D4 at 8388608 loaded, 12,618,984 B | `unit-testA_boundary.txt` (`DICTCAP-W`) |
| A: D4 (4,194,304 B), M = 4194303 | `REJECTED`, `… is too large, limit=4194303`; alloc 8,425,704 B (predicted 8,388,832; band [8,388,832, 9,437,408)) | `unit-testA_boundary.txt` |
| A: D4, M = 4194304 / 8388608 / 10485760 | `LOADED len=4194304` each; alloc 12,618,928 B each (predicted 12,583,152; secondary band met) | same |
| A: D16 (16,777,216 B), M = 4194304 | `REJECTED`, `limit=4194304`; alloc 8,428,080 B (band [8,388,832, 9,437,408)); D16 − D4 at the same M: 2,376 B (< 1 MiB) | same, `analyze-unit.txt` |
| A: D16, M = 10485760 (default) | `REJECTED`, `limit=10485760`; alloc 33,592,120 B (band [33,554,688, 34,603,264)) | same |
| A: D16, M = 33554432 | `LOADED len=16777216`; alloc 50,368,248 B (predicted 50,331,920; secondary band met) | same |
| Non-array overhead per call | alloc − predicted = 35,776–39,248 B in every measured row (allowance 1 MiB) | `analyze-unit.txt` |
| C: `getDictionary(conf(32 MiB), D16)` ×2 | `len=16777216 same=true contains=true`; retained 16,859,320 B (band [15,728,640, 18,874,368]); `mxRetainedB` 16,859,320 | `unit-testC_withinLimitRetained.txt` |
| E: `getDictionary(conf(default), D16)` | `… is too large, limit=10485760`, `contains=false`; retained 85,056 B (band \|Δ\| < 2,097,152); `mxRetainedB` 85,056 | `unit-testE_defaultRejects.txt` |
| B (secondary): first conf 4194304, second conf 33554432 | both messages `limit=4194304`; `contains=false` | `unit-testB_firstConfFreezesLimit.txt` |
| D (secondary): `getDictionary(R4)` then `getDictionary(R16)` | `first=4194304 second=4194304`; log `Loaded dictionary from resource://dictcap/dictcap-16m.dict (size 4194304)` | `unit-testD_closureControl.txt`, `log-testD_closureControl.txt` |

**Cluster tier** (per run: `run1/cluster/out/<run>/summary.txt`, `hprof.txt`, `hist.txt`, `count.txt`, `rss.txt`, `logs/hbase-…master….log`;
bands by `analyze.py`, `run1/cluster/analyze-cluster.txt`). B = 10,136,152 B (`[B` of the M = D−1 run). D = 50,331,648 B.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 64 MiB | seed | flush load; HFile; count | `Loaded dictionary from resource://dictcap-48m.dict (size 50331648)` once (`RS_FLUSH_OPERATIONS`, 09:55:19 UTC); 1 HFile; `10000 row(s)`; `Loaded codec …ZstdCodec` | `cluster-run-run.log` (`SEEDCHECK`), `out/seed/logs/…master….log`, `out/seed/hfile-ls.txt` |
| 50331647 (D−1) | baseline | log | 0 `Loaded … 50331648`; 12 matches `is too large, limit=50331647` (3 load attempts, `Loading resource` ×3); `CorruptHFileException: Problem reading HFile Trailer`; `Retry=1..3 of max=3`; `FAILED_OPEN` | `out/M50331647/logs/…master….log`, `summary.txt` |
| 50331647 | baseline | count | `RetriesExhaustedException … NotServingRegionException` after 8 attempts (rc 1, 24 s) | `out/M50331647/count.txt` |
| 50331647 | baseline | heap | live `byte[50331648]`: 0; live `byte[]` ≥ 4 MiB: none; `[B` 10,136,152 B (total heap 44,775,776 B); VmRSS 661,008 kB | `out/M50331647/hprof.txt`, `hist.txt`, `rss.txt` |
| 50331648 (D) | boundary | log; count | exactly 1 `Loaded … (size 50331648)` (`StoreFileOpener`, 09:58:12 UTC); 0 `too large`; `10000 row(s)` | `out/M50331648/logs/…`, `count.txt` |
| 50331648 | boundary | heap | live `byte[50331648]`: **1** (the only `byte[]` ≥ 4 MiB); `[B` 60,984,560 B → **B + 50,848,408 B (48.49 MiB)** (band [42, 60] MiB); VmRSS 723,716 kB; measured 09:59:58 UTC (1 min 46 s after the load) | `out/M50331648/hprof.txt`, `hist.txt`, `rss.txt`, `cluster-run-run.log` |
| unset (10485760) | default | log; count; heap | 0 loaded; 12 matches `limit=10485760`; count fails (rc 1, 23 s); `byte[50331648]`: 0, none ≥ 4 MiB; `[B` 12,671,600 B → B + 2,535,448 B (2.42 MiB; band \|Δ\| ≤ 8 MiB); VmRSS 602,944 kB | `out/Munset/…` |
| 67108864 | above D | log; count; heap | exactly 1 `Loaded … (size 50331648)` (10:02:54 UTC); 0 `too large`; `10000 row(s)`; `byte[50331648]`: **1**; `[B` 60,864,360 B → **B + 50,728,208 B (48.38 MiB)**; VmRSS 723,620 kB | `out/M67108864/…` |
| recorded | all | `[B` beyond the dictionary in accepted runs | Δ − 50,331,664 = 516,744 / 396,544 B (block cache and the opened region); live `byte[]` element bytes 60,160,280 / 60,173,369 vs 9,853,794 / 9,841,271 in the rejected runs | `hist.txt`, `hprof.txt` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: each method ran in its own surefire fork with the stated heap and GC [observed: `run1/unit/unit-*.txt` `DICTCAP-ENV`],
   after its warm-up arm [observed: `DICTCAP-W` lines; tests C/E warm-up in source, `harness/TestDictionaryCacheMaxSize.java`], with
   0 failures [observed: `run1/unit/counts-*.txt`]; the limit was reached and passed (M = D−1 / D, and D16 at 0.25·D, 0.625·D, 2·D)
   [observed: `unit-testA_boundary.txt`]. Cluster: `ZstdCodec` in effect [observed: `Loaded codec org.apache.hadoop.hbase.io.compress.zstd.ZstdCodec`
   in every master log]; the seed wrote an HFile with the 48 MiB dictionary [observed: `SEEDCHECK`, `out/seed/logs/…`]; every run
   started from the same seeded data with 1 GiB CMS heap [observed: `cluster-run-run.log`]; every accepted run was measured within
   2 min of the load (< 10-minute expiry) [observed: load and `--- measure` times]. Valid.
2. **Readings.** No gaps or outliers. The first warm-up call allocated 254,768 B, the repeat 53,328 B [observed: `DICTCAP-W`]: the
   warm-up arm absorbed the class-loading noise as intended. The two rejection runs' `[B` differ by 2.42 MiB and the two accepted
   runs by 0.11 MiB [observed: `hist.txt`].
3. **Matched row.** Unit B2g rows 1 and 5 — "Accept iff D ≤ M at every (file, M) in A — Claim holds at the check" and "C retains
   ≈ 16 MiB and E retains ≈ 0 — Retention follows the limit: claim confirmed" [observed: `analyze-unit.txt`, every CLAIM `PASS`],
   with the D4/D16 control showing the rejected load is set by M (2,376 B apart) and the disallow branch shown directly by the
   exact `is too large, limit=<M>` message in every rejected row [observed: `unit-testA_boundary.txt`, `unit-testE_defaultRejects.txt`].
   Cluster B3g row 1 — "`[B` +≈48 MiB only when M ≥ D; region opens only when M ≥ D — Heap use follows the limit: claim
   confirmed" [observed: `analyze-cluster.txt`, every CLAIM `PASS`], with the stronger A7 reading: exactly one live
   `byte[50331648]` at M = D and 64 MiB, none at D−1 and the default [observed: `out/*/hprof.txt`], and the disallow evidence
   `is too large, limit=50331647` / `limit=10485760` in the master log [observed: `out/M50331647/logs/…`, `out/Munset/logs/…`].
4. **Excluded rows.** Unit: "D4 accepted at 4194303 or rejected at 4194304" (Refuted) — rejected / loaded as predicted; "A load
   returns len > M" (Refuted) — no load above M; "Rejected-load allocation grows with file size" (Refuted) — 2,376 B apart; "E
   retains ≈ 16 MiB" (Refuted) — 85,056 B, `contains=false`; "C shows no retention" (Not confirmed) — 16,859,320 B; "B second
   message shows `limit=33554432`" — `limit=4194304`. Cluster: "A `byte[50331648]` live or `Loaded … 50331648` with M < D"
   (Refuted) — 0 and 0 in both rejection runs; "Rejection at M = D" (Refuted) — 0 `too large`, region open; "No heap difference
   although loaded" (Not confirmed) — +48.49 MiB and one array; "Seed flush fails" (setup error) — seed passed.
5. **Observed vs. inferred.** The verdict rests on observed values. Inferred: (a) the live `byte[50331648]` is the
   `DictionaryCache` value [inferred: its length is the dictionary's, it appears only in runs whose log shows the load, and A7's
   source count finds no other holder of a D-length array; the dump was not walked for referrers]; (b) the unit allocation above
   the predicted arrays (≈ 36–39 KB) is small objects, not a partial extra copy [inferred: it is the same within 3.5 KB in
   loaded and rejected rows at 4 and 16 MiB, so it does not scale with D or M].
6. **Deviations and gaps.** The filed runbook was amended before the freeze (A1–A8; no change to values, order or claims). Not
   tested: the Hadoop-filesystem branch `loadFromHadoopFs` (same check at `DictionaryCache.java:144`, not run), more than one
   dictionary path in a daemon (the closure defect makes that a different experiment), HDFS as root FS, native memory of the
   zstd-jni dictionary objects (RSS recorded only: +61 MiB in accepted runs).
7. **Core question.** Usage follows the constraint: the dictionary bytes are buffered and kept only when the dictionary fits the
   limit — at the exact boundary in the unit tier (parts 1, 3) and at D−1 / D / default / 64 MiB in the daemon, where the retained
   heap moves by one 48 MiB array exactly when M ≥ D (parts 1, 3) — and a rejected load's transient buffering is set by M, not by
   the file (part 3). `hbase.io.compress.dictionary.max.size` caps the heap a ZStandard dictionary occupies, per dictionary and per
   JVM (the first conf's value), with a transient of ≈ 2·cap(M) for a rejected load and ≈ 3·D for an accepted one (part 4).

**Conclusion (one line):** B2g rows 1 and 5 and B3g row 1 — confirmed (caps), both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/unit-*.txt` (`DICTCAP-ENV … -Xmx2200m -Xms1000m … PS Scavenge;PS MarkSweep`), `counts-*.txt` (1/0/0/0 ×5), `run1/cluster/cluster-run-run.log` (`START … initialised=1` ×5, `-Xmx1g -XX:+UseConcMarkSweepGC`, `MaxHeapSize=1073741824`, `SEEDCHECK hfiles=1 loaded_D=1 count=10000 row(s)`, `STOPPED java=0 ports=0` ×5), load times in `out/M50331648/logs/…` (09:58:12) vs `--- measure` (09:59:58). |
| 2. Readings | yes | `DICTCAP-W` 254,768 / 53,328 B; `hist.txt` `[B` 10,136,152 / 60,984,560 / 12,671,600 / 60,864,360. |
| 3. Matched row | yes | Every CLAIM line `PASS` in `analyze-unit.txt` and `analyze-cluster.txt`, re-checked by hand against the raw lines: `limit=4194303` on the D4 row, `len=4194304` at 4194304; `EXACT_COUNT=1` and `BIG=50331648:1` in `out/M50331648/hprof.txt` and `out/M67108864/hprof.txt`, `EXACT_COUNT=0` and `BIG=none` in the two rejection runs. |
| 4. Excluded rows | yes | `grep -c 'Loaded dictionary'` = 0 in `out/M50331647/logs/…` and `out/Munset/logs/…`; `grep -c 'too large'` = 0 in both accepted runs; `count.txt` of the rejection runs ends in `NotServingRegionException`, of the accepted runs `=> 10000`. |
| 5. Observed vs. inferred | yes | (a) no `byte[]` ≥ 4 MiB other than the D-length one in any dump; (b) overhead 35,776–39,248 B in all seven measured rows. |
| 6. Deviations and gaps | yes | No runbook defect; amendments only before the freeze (`run1/FREEZE.txt` 04:52:53 EST precedes `unit-run.sh run start` 02:53 MST = 04:53 EST). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob at five unit and four cluster values, disallow branch shown by the exact message, control D4/D16 and D−1/D pairs; this is B1's claim. |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 is settled from run 1's raw files; the conclusion rests on exact observed messages, array
counts and byte sizes, and it neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` in both tiers (unit and
cluster Confirmed).

**Claim tested (B1):** "With `hbase.io.compress.dictionary.max.size = M`, a ZStandard dictionary of D bytes is loaded and kept on
the heap (one `byte[]` of exactly D bytes, held by `DictionaryCache`) only if D ≤ M. If D > M, the load is rejected with "too
large, limit=M", no D-byte array is retained, and heap usage stays at the no-dictionary baseline. The claim is wrong if a D-byte
dictionary is retained while D > M, or rejected while D ≤ M." "Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g rows 1 and 5 | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — B3g row 1 | caps | run 1 + self-check | 2026-12-08 |

**Owner calls:** none. Every claim row was met inside the filed bands as well as the amended ones (A7 widened the cluster
`[B` lower edge from +46 to +42 MiB before the freeze; the readings were +48.49 and +48.38 MiB).

**Findings beyond the verdict (upstream / doc candidates; check JIRA first).**
- **`DictionaryCache` loader ignores its key.** The `CacheLoader` uses the `path` and `conf` captured from the first
  `getDictionary` call, not its argument (`DictionaryCache.java:75-80`). Observed: after loading `dictcap-4m.dict`, a call for
  `dictcap-16m.dict` returned 4,194,304 bytes and logged `Loaded dictionary from resource://dictcap/dictcap-16m.dict (size 4194304)`
  (`run1/unit/log-testD_closureControl.txt`). A RegionServer whose column families name two different dictionaries would use the
  first one for both [inferred from source and test D, not run in a daemon]; since the content then depends on which CF loads
  first, files written under one order may not decompress under another.
- **The limit is frozen by the first conf** (test B: a later conf with 32 MiB still reports `limit=4194304`), so a CF- or
  table-level override of the key is ignored once any dictionary was loaded, and `update_config` has no effect.
- **An oversized dictionary surfaces as a corrupt file.** At region open the rejection is reported as
  `CorruptHFileException: Problem reading HFile Trailer from file …` caused by `is too large, limit=<M>`; after 3 attempts the region
  is `FAILED_OPEN` and the table's data is unreadable although the HFile is intact (`out/M50331647/logs/…`). The key has no
  `hbase-default.xml` entry, so the 10 MiB default is undocumented (doc candidate).
- **Transient and native cost around the cap.** A rejected load still allocates ≈ 2·cap(M) (33,592,120 B for the 10 MiB default
  and a 16 MiB file) and an accepted load ≈ 3·D (50,368,248 B for D = 16 MiB); the cap is per dictionary (up to 100 cache
  entries). Accepted daemon runs had VmRSS +61 MiB over the baseline for a 48 MiB dictionary (heap array plus native
  `ZstdDictDecompress`; recorded only).

**Feedback filed:** the case file's section D "Stage-4 feedback" written in `case-amended.md` (the coordinator files it into the case
file); amendments A1–A8 in that copy. Node: no process left (java 0, HBase ports 0, no helper process), run folder trimmed to 3.8 MB
(source copy, distribution copy, data and seed-data dirs, and the 48 MiB dictionary deleted; logs, conf, harness, unit outputs and
cluster readings kept). Retry list: not entered (strong class, no design defect).
