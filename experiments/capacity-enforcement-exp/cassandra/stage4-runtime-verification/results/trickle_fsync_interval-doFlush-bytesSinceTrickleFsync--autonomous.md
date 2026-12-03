# trickle_fsync_interval-doFlush-bytesSinceTrickleFsync--autonomous — stage-4 results

> **Case:** `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/trickle_fsync_interval-doFlush-bytesSinceTrickleFsync--autonomous.md` (extension set, `writeup-set-ext.csv` order 212; typed `config`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-12-02, Jingsong (AI session), node `pc72` (x86_64). Fresh rerun: the 2026-11-29 attempt on `pc91` was stopped by a usage limit before any verdict; nothing from it was read or used. Not filed in the repository: this file, the harness and the amended case file are outside the repo (`~/writeup-ext/out/o212/`).
>
> **Outcome class:** **true negative** — estimate `negative`; unit tier **Confirmed — does not cap**, cluster tier **Confirmed — does not cap**. Sub-claim H (hints cache drop follows the value, per file) **confirmed** on both tiers, as the estimate itself stated; the int overflow for values ≥ 2 GiB (fsync on every flush) confirmed on both tiers.
>
> **Owner ruling (2026-12-03):** the hints-file cache drop (sub-claim H) counts as `caps only on some paths` → effect `caps` with a bypass, estimate `negative` → **false negative**. Per-tier verdicts unchanged. As filed 2026-12-02: true negative (line above).
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit), B3f/B3g (cluster); runbook = B2a–B2e / B3a–B3e; feedback = section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed: repository commit `fbf13e8c0` (repo HEAD `1d9e5bd59` at the run; file unchanged since), sha256 `6b9df1e7c3f410b3b8052b51c43cd76f04da0c9326dd64e7782a447f81be0fb7` (= `harness/case-as-filed.md`). Amended copy `case-amended.md` with S4-A1–A8 made at the audit before any run: sha256 `8c5dabba63b6ddbdd679fd57607c482316c0159d68014475cd27fc2bb6528d36`. Frozen predictions and labels (B2f–B2g, B3f–B3g with their amendment notes) in `harness/freeze-pred.txt`: **sha256 `abd379ae43d8b6fc446420ec6b67d15c2c9523bb02f9575a2db844cff9bd276f`**, recorded 2026-12-02 16:40:13 EST before any run. Runbook defect S4-A9 (JDK 11 module flags, found by the pre-run instrument check, §3) → case sha256 **`eaa8c643873884bf1fa5f4199974705e4a03a451c27617abdac7079de65eb7f8`** (the version run 1 used, both tiers; predictions unchanged, `freeze-pred.txt` hash unchanged). Section D added after the verdict → final sha256 `068fa004e2d38f2fbe9a4c90b56b70ac17d644e729f2104225190ad2a1dedcfc`. All in `harness/freeze.sha256`. |
| **Harness** | `~/writeup-ext/out/o212/harness/`: `TrickleProbe.java` (B2a verbatim), `unit.sh` (B2e), `cluster.sh` (B3e; its `start()` has the defect of §4.3 item 2), `cluster-H.sh` (phase H rerun with the fix), `analyze.sh` (summaries), `check.sh` (pre-run known-answer check), `case-as-filed.md`, `freeze-pred.txt`, `freeze.sha256`. Run data on the node: `/mydata/jingsong-cass-s4/o212-r2/` (bulk data deleted after the run; 6.7 MB of logs, observations and harness kept). |
| **Tiers** | Unit (B2): probe JVM, `SequentialWriter` 1 GiB at off/1M/10M/100M/2G/4G; `HintsWriter` 120 MiB at 1M/1M-off/10M/100M/256M. Cluster (B3): one node, 4 GiB load, `upgradesstables -a` at off/1M/10M/100M/2G (+ 1M in a 4G memory-capped scope = positive control); hints phase with two nodes on loopback, n2 down, 600k writes at 1M/256M/1M-off. |
| **Node** | `pc72` = `node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, **x86_64**, 40 cores, 125 GiB, Ubuntu 22.04.2 / `5.15.0-203-generic`, JDK 11.0.33, Ant 1.10.12, ext4 `/mydata` (706 GB free), 8 GiB swap (processes run with `MemorySwapMax=0`), `vm.dirty_ratio` 20, `dirty_background_ratio` 10, `dirty_expire_centisecs` 3000. Source: `cp -a /mydata/s4/cassandra-base` → `/mydata/jingsong-cass-s4/o212-r2/src` (pre-built with `ant build-test`; 7 key files md5-equal to the repo's `systems/cassandra/source`). Lock `/mydata/s4/NODE-LOCK` held as `jingsong-c212-stage4` from 2026-12-02 14:38 MST. |

### Step-0 audit (groups read against the autonomous file's own sections)

| Group | Rating | Note |
|---|---|---|
| A. Core question | **Met** | Quantities named: page cache (`fincore` RES, `Cached`), disk (`fileBytes`, `du`), heap/RSS; dirty bytes is the only quantity the check bounds (A2, B1). Knob varied over off + 3 values incl. the default 10 MiB + overflow values (B2b, B3b). Real resource measured, not just the counter. Each interval is crossed 10–4000 times. Negative claim → positive controls on both tiers: `dd iflag=nocache` (unit; a direct DONTNEED rather than a cap on the workload — weaker) and a `MemoryMax=4G` cgroup on the same rewrite (cluster; a cap known to bind). |
| B. Logic | **Partly** | B1 → B2b–e/B3b–e → B2f/B3f → B2g/B3g map cleanly; predictions numeric; rows for refuted, confirmed, check-never-reached, overflow, positive-control-failed. Missing: a catch-all for mixed readings, and B3f's "rise in Cached" had no measurement window → S4-A5, A8 (applied). |
| C. Specific | **Partly** | Exact values, commands, sizes. Gaps: run dir/classpath (B2a), positive-control ordering (B2e 6 vs 4.5), `jstat` unusable under `-XX:+PerfDisableSharedMem` (B3d) → S4-A1–A4, A6 (applied). |
| D. Runnable | **Partly** | Workload fits (4 GiB load, 1 GiB probe; 706 GB disk, 123 GiB available). Citations spot-checked against the pinned source: `Config.java:456-458`, `SequentialWriter.java:60,196-205,220-232`, `IOOptions.java:34-37`, `SyncUtil.java:89-96`, `HintsWriter.java:118-134,269-303`, `build.xml:1390` — all as cited. `build/lib/jars` classpath and JDK 11 module flags missing (S4-A1, S4-A9). |

**Recommendations and what was done** (all dated 2026-12-02 in `case-amended.md`):
- S4-A1 (B2a): run dir `/mydata/jingsong-cass-s4/o212-r2`, source from `cassandra-base`, classpath `build/lib/jars/*`; probe JVMs in `systemd-run --user --scope -p MemorySwapMax=0`; scope `memory.stat` file/file_dirty/file_writeback sampled as an added secondary reading. **Applied.**
- S4-A2 (B2e): positive control on the sw-1M file before its deletion. **Applied.**
- S4-A3 (B2h): strace check as a separate unmeasured sw-1M run. **Applied.**
- S4-A4 (B3a): no `ant stress-build` (built already); `ulimit -n 100000`. **Applied.**
- S4-A5 (B2g, B3g): catch-all row "any other combination → Not confirmed". **Applied** (adds an outcome, no reading involved).
- S4-A6 (B3d): heap via `jcmd GC.heap_info` every 2 s; nodes in `MemorySwapMax=0` scopes with `memory.current`/`memory.stat` sampled. **Applied.**
- S4-A7 (B3h): positive-control scope also `MemorySwapMax=0`. **Applied.**
- S4-A8 (B3f): "rise in Cached" = peak during `upgradesstables` − 60 s baseline median, vs the new sstable's total size. **Applied.**
- S4-A9 (B2e step 3, runbook defect, §3): JDK 11 `--add-exports/--add-opens` flags. **Applied** before run 1.
- Not applied, for stage 3: phase H's n2 should start with `auto_bootstrap: false` (done as a deviation, §4.2) — the 4 GiB RF1 `keyspace1` would otherwise stream to n2 on join.

**Bottom line: Ready after amendments.**

## 2. Environment

Node and source as in §1. Run data `/mydata/jingsong-cass-s4/o212-r2/` (`src/`, `probe/`, `n1/`, `n2/`, `obs/`, `logs/`). Full logs on the node: `logs/unit-run1.log`, `logs/cluster-run1.log`, `logs/instrument-check{,2}.log`. Excerpts here: `run1/`.

## 3. Runbook defects

| # | Step | Problem | Fix |
|---|---|---|---|
| 1 | B2e step 3 (`JOPT`) | Pre-run instrument check (`run1/instrument-check2.log` is the fixed rerun; the failing first check is `logs/instrument-check.log` on the node): the sw probe died in `FileUtils.<clinit>` with `IllegalAccessException` on `jdk.internal.ref.Cleaner.clean` (JDK 11 modules). | Add all `--add-exports`/`--add-opens` lines of `conf/jvm11-server.options` to `JOPT` (S4-A9). No prediction touched; found before run 1, so no tier restart was needed. Known-answer check after the fix (16 MiB, I = 1 MiB): `trickleSyncs=15`, operand at sync 1048576, file 16 MiB fully resident; hints at 100 MiB: `lastSyncPosition=0`, RES = position. |

## 4. Run 1

### 4.1 Unit tier (B2), 2026-12-02 14:41–14:47 MST, `run1/unit/`

**Validity.** `CASSANDRA_SKIP_SYNC` unset, no `ant testsome`; `CONF` lines show the intended `trickle`/`intervalKiB` in every run, including `intBytes=-2147483648` (2G) and `0` (4G). `free -m` before each run: ≥ 124 GiB available. strace check (`run1/unit/strace-sw-1M.txt`): **1025 `fdatasync`** + 1 `fsync` in an unmeasured sw-1M run (1023 trickle + 1 trickle inside `finish()` + 1 finish sync) — syncs are real.

**Readings, sw** (`run1/unit/sw-<R>.txt`; S = 1073741824):

| Run | trickleSyncs (pred.) | maxOperandAtSync (pred.) | maxOperandAfterWrite (pred.) | fileBytes | fincore RES | (Dirty+Writeback) peak − baseline | scope `file_dirty` peak | scope `file` peak |
|---|---|---|---|---|---|---|---|---|
| sw-off | 0 (0) | 0 (0) | 0 (0) | S | S (100 %) | 983.7 MiB | 986.5 MiB | 1027.1 MiB |
| sw-1M | 1023 (1024 ± 1) | 1048576 (1048576) | 983040 (983040) | S | S | 4.0 MiB | 3.7 MiB | 1017.0 MiB |
| sw-10M | 102 (102) | 10485760 (10485760) | 10420224 (10420224) | S | S | 13.1 MiB | 13.0 MiB | 1013.0 MiB |
| sw-100M | 10 (10) | 104857600 (104857600) | 104792064 (104792064) | S | S | 101.5 MiB | 103.0 MiB | 1027.0 MiB |
| sw-2G | 16383 (16384, every flush) | 65536 (65536) | 0 (0) | S | S | 3.4 MiB | 3.1 MiB | 1016.7 MiB |
| sw-4G | 16383 (16384, every flush) | 65536 (65536) | 0 (0) | S | S | 3.8 MiB | 3.1 MiB | 1026.7 MiB |

Dirty columns computed from `run1/unit/meminfo-sw-<R>.txt` (0.2 s samples; baseline = the 10 s before the probe, median; peak over the probe's lifetime). The 16383 vs 16384 (and 1023 vs 1024): the writer flushes a full buffer lazily, on the next write, so the last 64 KiB buffer is flushed inside `finish()`; `syncsInclFinish` = 16385 = 16383 + the trickle sync in `finish()`'s `doFlush(0)` + the finish sync. Every flush synced in sw-2G/4G (operand never above 65536, 0 after every write).

**Positive control** (`run1/unit/sw-1M.txt`): `PC before dd: 1073741824` → `PC after dd: 0` (RES of the sw-1M file after `dd iflag=nocache count=0`). The instrument sees a binding cache drop.

**Readings, hints** (`run1/unit/h-<R>.txt`; RES after each of 15 sessions, position = 8k MiB + 42 B):

| Run | lastSyncPosition | RES after each session close |
|---|---|---|
| h-1M | = position every session | 4096 B every session |
| h-1M-off (`trickle_fsync: false`) | = position every session | 4096 B every session (identical to h-1M) |
| h-10M | fsync at even k | 8 MiB at odd k, 4096 B at even k; always < 10 MiB |
| h-100M | 0 until k = 13 (104 MiB), then 109051946 | RES = whole file (8.0 … 96.0 MiB) for k ≤ 12; k = 13: 4096 B; k = 14: 8388608; **k = 15: 8392704 (predicted ≈ 16 MiB)** |
| h-256M | 0 throughout | RES = whole file at every k (125833216 B at k = 15) |

Hints file disk size 125829162 B in every run (`ls -l` in each file).

**Unit conclusion.** Validity holds (syncs real, config applied, positive control moves). Matched B2g rows: **"fileBytes equal across sw runs and RES ≈ fileBytes in every sw run, while trickleSyncs/operand follow I as predicted" → claim S confirmed at unit level**; **"sw-2G / sw-4G sync on every flush" → overflow confirmed** (defect: very large values sync more, not less); **"hints RES follows I as predicted" → sub-claim H confirmed**, with one predicted value missed (h-100M k = 15: 8 MiB, not ≈ 16 MiB; §4.3 item 7); positive control passes. Excluded: "RES or fileBytes falls as I falls" (RES = fileBytes = S in all six runs); "check never reached" (operand and counts follow I exactly); "sw-2G behaves like a 2 GiB interval" (16383 syncs); "hints RES ≈ position in every run" (h-1M RES 4096 B vs h-256M RES = position). Secondary Dirty ordering 1M (4.0) ≤ 10M (13.1) ≤ 100M (101.5) ≤ off (983.7 MiB) holds; the sw-1M rise of 4.0 MiB is above the "≤ ~2 MiB plus noise" figure but at the noise floor that sw-2G/4G show while syncing every 64 KiB (3.4 / 3.8 MiB). **Unit tier: Confirmed — does not cap.**

### 4.2 Cluster tier (B3), 2026-12-02 14:47–15:31 MST, `run1/cluster/`

**Validity.** Each run's startup log line (`run1/cluster/S-<R>-conf.txt`, `H-<R>-conf.txt`, from `Config.java:1371` "Node configuration") shows the intended `trickle_fsync` / `trickle_fsync_interval`. Every node ran in its own `systemd-run --user --scope -p MemorySwapMax=0` (cgroup printed in `cluster-run1.log.gz`). strace attached with `sudo` (Yama `ptrace_scope` 1) to all n1 threads during each rewrite only. The load and positive-control conditions are below. Dataset: the load's stress run aborted after write timeouts (§4.3 item 1) with one sstable of **2523167700 B (2406 MiB), uncompressed** (`CRC.db` component, no `CompressionInfo.db`; `tablestats` compression ratio −1.0), so U = 2406 MiB, not ≈ 4.1 GiB.

**Readings, phase S** (summaries `run1/cluster/analysis.txt` from `harness/analyze.sh`; raw `S-<R>.txt` 0.5 s samples, `S-<R>-heap.txt`, `strace-S-<R>.txt`, `S-<R>-{before,after,window}.txt`; exact heap peaks `gc-heap-peaks.txt` from the node's GC logs):

| Run | rewrite (s) | du after (B) | new Data.db RES / size | `Cached` rise | (Dirty+WB) peak − base | scope `file_dirty` peak | `fdatasync` (+`fsync`) | RSS peak | scope `memory.current` peak | heap peak: jcmd 2 s / GC log exact |
|---|---|---|---|---|---|---|---|---|---|---|
| off | 113.0 | 2523179988 | 100 % | 319.0 MiB | **1704.5 MiB** | 1706.6 MiB | 6 (+26) | 2843 MiB | 5159 MiB | 1220 / (log rotated) |
| 1M | 80.8 | 2523179988 | 100 % | 321.8 MiB | **2.6 MiB** | 1.8 MiB | **2408** (+23) | 2880 MiB | 5205 MiB | 1091 / (log rotated) |
| 10M | 90.4 | 2523179988 | 100 % | 310.0 MiB | **18.7 MiB** | 19.6 MiB | **245** (+24) | 2850 MiB | 5164 MiB | 1250 / 1282 |
| 100M | 79.4 | 2523179988 | 100 % | 321.7 MiB | **113.9 MiB** | 116.2 MiB | **29** (+22) | 2852 MiB | 5169 MiB | 1042 / 1281 |
| 2G (overflow) | 134.1 | 2523179988 | 100 % | 319.1 MiB | 0.9 MiB | 1.8 MiB | **38457** (+28) | 2833 MiB | 5156 MiB | 1154 / 1281 |
| **PC** (1M, `MemoryMax=4G`) | 77.3 | 2523179988 | **57 %** (1411911680 / 2477910776) | 99.3 MiB | 2.1 MiB | 1.8 MiB | 2408 (+23) | 2841 MiB | **4096 MiB** (= the cap; `memory.events max 6732`, `oom_kill 0`) | 1266 / 1281 |

Against B3f: **disk** equal to the byte in all runs (± 1 % ✓). **Data.db RES** 100 % of size in every uncapped run (≥ 90 % ✓). **Cached rise** flat across runs (310–322 MiB, ± 2 %), so the 1 MiB run is not lower than off ✓; but it is not "≈ the new sstable size" (2406 MiB) in any run, including off — §4.3 item 4 (the rewrite drops the input sstable's cache as it goes, `SSTableRewriter.java:162`; the new scope's `file` counter, which only holds pages the rewrite brought in, peaks at 2410–2420 MiB ≈ the new sstable in every run). **RSS** within 1.7 % ✓; **heap**: the exact pre-GC peaks are identical (1281–1282 MiB) in the four runs whose GC logs survive; the 2 s jcmd samples spread 1042–1266 MiB without following the knob, which is sampling phase (100M: jcmd 1042 vs exact 1281) — §4.3 item 5. **Dirty**: off 1704.5 ≥ 10 × 1M (655 ×) ✓; 1M ≤ 4 MiB ✓, 10M ≤ 32 MiB ✓, 100M ≤ 320 MiB ✓; ordered 1M ≤ 10M ≤ 100M ≤ off ✓. **fdatasync**: U/I + < 50 → 1M ≈ 2406 + few (2408 ✓), 10M ≈ 241 + few (245 ✓), 100M ≈ 24 + few (29 ✓), off < 50 (6 ✓), 2G ≈ U/64 KiB = 38500 (38457 ✓).

**Positive control S** (B3h): the same rewrite with n1 in a `MemoryMax=4G` scope: `memory.current` pinned at 4096 MiB, the new Data.db 57 % resident, Cached rise 99 MiB vs ≈ 320 MiB uncapped. The same instruments see a binding cap move page-cache usage.

**Readings, phase H** (rerun with the fixed start check, §4.3 item 2; `run1/cluster/H-<R>-hints.txt` 1 s per-file `fincore`, `H-<R>-final.txt` 30 s after the stress run, `H-<R>-stress.log`): 600000 writes, 0 errors in each run, n2 down (DN) throughout.

| Run | hints files | total hints bytes | final total RES | final max RES per file | peak total RES during the run | peak single-file RES |
|---|---|---|---|---|---|---|
| 1M (`trickle_fsync: true`) | 6 | 712575612 | 61440 B | 16384 B | 32.0 MiB | 32.0 MiB |
| 256M | 6 | 712645756 | 712663040 B (= size) | 134221824 B (each closed file fully resident) | 679.6 MiB | 128.0 MiB |
| 1M-off (`trickle_fsync: false`) | 6 | 712855092 | 36864 B | 8192 B | 32.0 MiB | 32.0 MiB |

Against B3f phase H: 1024KiB true and false: every file ≤ 1 MiB after flush (max 16 KiB) and total ≤ files × 1 MiB + the session in progress (peak 32 MiB ≤ 32 MiB) ✓; 262144KiB: every closed file fully resident (≈ 128 MiB) and total RES = total hints bytes (680 MiB; "about 630" predicted) ✓; hints disk bytes equal across runs (712.6–712.9 MB, ± 0.04 %) ✓. No "Failed trySkipCache" in the log.

**Cluster conclusion.** Matched B3g rows: **"du, Data.db RES, Cached rise, heap and RSS are flat across S runs, while Dirty peak and fdatasync count follow I" → claim S confirmed: the knob paces writeback and caps neither memory nor disk**; **"H: RES follows I as predicted" → sub-claim H confirmed**; positive control moves. Excluded: "Cached rise or Data.db RES lower at small I than off, or du differs" (all flat, du identical); "Dirty peak and fdatasync count the same across all S runs" (they span 0.9–1704 MiB and 6–38457); "positive control does not change RES/memory.current" (57 %, pinned at 4 GiB); "H: 1024KiB false behaves like 262144KiB" (it behaves like 1024KiB true); "H: RES ≈ size in both runs". The S4-A5 catch-all is not matched: the two readings outside their stated figure (Cached-rise absolute level, jcmd heap spread) have a named cause that was checked (§4.3 items 4, 5, §5). **Cluster tier: Confirmed — does not cap.**

### 4.3 Deviations and gaps

1. **Dataset smaller than designed.** The load (`cassandra-stress write n=4000000 … threads=64`) aborted with `WriteTimeoutException` after its 10 tries (`run1/cluster/load-stress.log`); the table holds 2.35 GiB (≈ 2.3 M partitions), uncompressed. B3c's U ≈ 4.1 GiB became 2406 MiB. No prediction depends on the absolute size except the positive control's "cap < output", which still held (4 GiB cap vs ≈ 2.6 GiB baseline + 2.4 GiB output; the cap was hit 6732 times). The 1 MiB run still crossed its interval ≈ 2400 times.
2. **Harness defect (not a case runbook defect):** `start()` matched `running` inside `not running` from `nodetool statusbinary`, so it returned ≈ 25 s before the CQL port opened. Phase S used only JMX and started each rewrite 60 s after `start()` returned, after "Startup complete"; the only effect is that each 60 s baseline window includes the last ≈ 25 s of startup, the same in every run (baseline medians: Dirty 0.4–0.8 MiB). Phase S was therefore not rerun. Phase H's first attempt failed at once (stress "Cannot connect", 0 hints; set aside on the node in `obs/H-attempt1/`); phase H was rerun from its first knob value with the fix (`harness/cluster-H.sh`: `grep -qx running`), reusing n1/n2 conf and the `hk` keyspace created in the first attempt (n2 stopped, DN).
3. n2 started with `auto_bootstrap: false` (otherwise it would stream the RF 1 `keyspace1` on join). n2 holds no data the hints phase reads.
4. **Cached rise ≠ new sstable size** (B3f, as amended by S4-A8). In every run (off included) the peak `Cached` rise is 310–322 MiB, not ≈ 2406 MiB. Cause: during a rewrite `SSTableRewriter.java:162` calls `trySkipFileCacheBefore` on the input at each early-open step (`sstable_preemptive_open_interval` 50 MiB), dropping the input's cache behind the read position, and the input was fully resident before each rewrite (`S-<R>-before.txt`: Data.db RES = size). Checked by: the source line; the before-RES; the new scope's `file` counter peaking at the new sstable's size in every run. The quantity the claim needs (whether page cache follows the knob) is flat by all three page-cache readings.
5. **Heap from 2 s `jcmd` samples is noisy** (1042–1266 MiB, not ordered with I). The exact pre-GC peaks from the GC logs are 1281–1282 MiB in the 10M, 100M, 2G and PC runs; the off and 1M GC logs had rotated away (Cassandra keeps 10 files and every restart rotates). For off and 1M the heap reading is the jcmd sample only.
6. **Probe counts are one less than B2f** (1023 vs 1024, 16383 vs 16384): the writer flushes a full buffer on the next write, so the last buffer's flush and its trickle sync happen inside `finish()` (`syncsInclFinish` 1025 / 16385). Not a deviation from "every flush syncs".
7. **h-100M k = 15** read 8 MiB, not ≈ 16 MiB. *Inferred, not instrumented:* Linux `POSIX_FADV_DONTNEED` starts asynchronous writeback of the dirty range before invalidating, so the k = 14 pages, still dirty at k = 14's drop, were clean and dropped at k = 15's. The k = 14 reading (8 MiB) and the h-10M alternation are consistent with this. It makes RES after a session close ≤ one session rather than ≤ `position − lastSyncPosition` — a tighter bound than A3 step 4 states, in the claim's direction.
8. strace ran under `sudo` (Yama `ptrace_scope` 1); the case's fallback (skip strace) was not needed.

## 5. Self-check of run 1 — AI

| Part | Holds? | Note |
|---|---|---|
| 1. Inferred statements first | holds | Item 7 (fadvise starting writeback) is the only inferred mechanism; the verdict does not depend on it (H is confirmed by k ≤ 12 = whole file, k = 13 ≈ 0, all k ≥ 13 < interval, h-1M vs h-256M, and the flag having no effect). Item 4's cause re-checked in `SSTableRewriter.java:162` and `SSTableReader.java:1388-1392`. |
| 2. Raw files say what the tables say | holds | Re-opened `strace-S-{off,1M,2G}.txt` (6 / 2408 / 38457 fdatasync), all `S-*-conf.txt` and `H-*-conf.txt` lines, `S-off.txt` max Dirty+WB 1746144 kB (vs `S-1M.txt` 3548 kB), `S-PC-after.txt` (`memory.max` 4294967296, `max 6732`, `oom_kill 0`, Data.db RES 1411911680), `H-{1M,256M}-final.txt` per-file RES, `run1/unit/sw-*.txt` and `h-*.txt` lines. All match. |
| 3. Logic leads to the matched rows | holds | Usage readings (disk, Data.db RES, Cached rise, scope `file`, RSS, exact heap) flat across off/1M/10M/100M/2G on both tiers while the check's own effect (sync count, dirty bytes) follows I by 3 orders of magnitude; the check is exercised (counts = U/I); the positive controls move the same instruments. That is the "Confirmed" row of B2g and B3g, and the core question is answered: the constraint does not cap memory or disk; usage does not follow it. |
| 4. Readings outside stated figures | holds (explained) | Cached-rise level, jcmd heap spread, sw-1M Dirty 4.0 vs "≤ ~2 MiB", h-100M k = 15, count off-by-one — each has a named, checked cause (§4.3), none follows the knob. |
| 5. Validity | holds | No skip_sync; config lines checked per run; swap 0 per process; machine quiet (baselines Dirty < 1 MiB; no other Cassandra/probe processes); phase H rerun after the harness defect. |

## 6. Run 2 — fresh AI session (optional)

Not run. The conclusion rests on observed readings with large margins (dirty and sync counts follow I by orders of magnitude; usage identical to the byte); the one inferred statement does not carry the verdict.

## 8. Verdict — AI

- **Claim tested** (B1): with `trickle_fsync: true`, changing `trickle_fsync_interval` (1 MiB → 100 MiB, plus off and overflow values) does not change heap, RSS, total page cache or disk for the same sstable-write workload; only unsynced (dirty) bytes per writer and the fdatasync count follow the knob. Sub-claim H: for hints files the same value is a per-file cache-drop threshold.
- **Unit tier:** **Confirmed — does not cap** (B2g row 1; overflow row confirmed; H confirmed).
- **Cluster tier:** **Confirmed — does not cap** (B3g row 1; H row 1 confirmed; positive control moved).
- **Effect on the constraint:** `does not cap`.
- **Outcome class:** **true negative** — the stage-3 estimate `negative` matches the stage-4 effect `does not cap` on both tiers.
- **Defect confirmed (feedback):** values ≥ 2097152 KiB overflow `getTrickleFsyncIntervalInKiB() * 1024` (`IOOptions.java:36`) to `Integer.MIN_VALUE` / 0, and the writer fsyncs every 64 KiB buffer (unit 16383 syncs; cluster 38457 fdatasync for a 2.4 GiB rewrite) — the opposite of the operator's intent, and the rewrite took 134 s vs 81 s at 1 MiB (both with strace attached).
- **Owner call:** sub-claim H shows the value does bound one memory quantity — the clean, reclaimable page cache of each hints file (RES < interval after each flush; fully resident at 256 MiB). The estimate filed this as a named exception, so the class above is TN; if the owner counts a per-file cache drop as "caps only on some paths", the class would become FN-with-bypass instead.
