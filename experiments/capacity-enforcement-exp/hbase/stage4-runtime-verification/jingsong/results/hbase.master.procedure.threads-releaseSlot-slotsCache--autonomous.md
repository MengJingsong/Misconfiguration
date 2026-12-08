# hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous — stage-4 results  <!-- file: results/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous.md -->

> **Case:** [`hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 05:20:42 EST (10:20:42 UTC, node 03:20:42 MST); unit run 1
> 05:20:47–05:22:50 EST; cluster run 1 05:23:14–05:32:44 EST (node clock 03:20–03:32 MST; Java and HBase logs in UTC,
> 10:20–10:32); self-checked; no run 2
>
> **Outcome class:** **true negative** — estimate `negative`; unit **Confirmed — does not cap** (the slot cache ends at
> exactly max(`numSlots`, M) slots and holds M × 1,048,832 B for every `numSlots` ∈ {4, 16, 64}: 128 slots and
> 134,250,496 B at M = 128 for all three, while `numSlots` does bound the sync batch); cluster **Confirmed — does not cap**
> (in 2.6.7 daemons the pool is off the write path: 0 `ByteSlot` in 18 histograms under 600 DDL procedures at knob 4 and
> 64; the forced migration loads the class and leaves nothing)
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table: B2f and B2g
> (unit), B3f and B3g (cluster), as amended by A4/A5 and A9/A10; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/`](../harness/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/);
raw excerpts are in [`hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed at repository HEAD `425a1a51f` (file last changed in `92ee0b04e`), sha256 `ea93074d16b4e5e6a704d60affe5fc095574d1ef73fa5e40f8eaa21c1da78268`. After the audit's amendments A1–A10 (dated 2026-12-08, frozen 05:20:42 EST = 10:20:42 UTC, before any harness run or reading), whole-file sha256 **`8cb8b8c41f693a019278c1f69f9cd458534c1ac15a16ac112087708e9d94d516`** (read-only copy: [`run1/case-amended.FROZEN.md`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/case-amended.FROZEN.md); freeze record with harness md5s: [`run1/FREEZE.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/FREEZE.txt)). This hash goes in `_INDEX.md`. |
| **Harness** | [`../harness/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/`](../harness/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/): `TestSlotsCacheBound.java` (unit test, md5 `887570d0…`), `unit-run.sh`, `check-unit.py`, `cluster-run.sh`, `check-cluster.py`, `bsize.py` (source-derived entry and buffer sizes), `amend.py` (inserted A1–A10), `TestSlotsCacheBound.filed.java` (the filed test, used only for the compile check), `known-answer/` (synthetic inputs for the checkers). All written before the freeze (md5s in FREEZE.txt). Instrument checks before the freeze: `test-compile` of the harness class on the node (BUILD SUCCESS); the filed class fails to compile ([`run1/filed-test-compile-check.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/filed-test-compile-check.txt)); both checkers run on synthetic good/bad inputs: 0 misses on the good input, exactly the 7 (unit) and 4 (cluster) planted misses on the bad one, and an echoed command line containing `SLOTREADING … retained=` was ignored ([`run1/known-answer/`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/known-answer/)). Uncommitted at run time (the coordinator files them). |
| **Tiers and values** | Unit (B2 + A1–A6): `numSlots` N ∈ {4, 16 (the 2.6.7 default on 40 cores), 64} × writers M ∈ {1, 4, 16, 64, 128}, payload S = 1 MiB, R = 3 rounds, in a **gated** arm (all M writers held at the store's lock, A2) and the **natural** arm as filed; reset control 60 / 80 MiB (N = 4, M = 1); a discarded warm-up arm first. Cluster (B3 + A7–A10): standalone HBase 2.6.7 (one HMaster JVM, 1 GiB heap, CMS), run A `hbase.master.procedure.threads=4` without `MasterProcWALs`, run B `=64` with `<rootdir>/MasterProcWALs` created (forced migration); workload 200 × (create, disable, drop) plus `pe randomWrite 4` × 10,000 rows. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: HMaster (or any host JVM) heap held by `ByteSlot` buffers in `slotsCache`; the count `numSlots` has a derivable byte size (≤ 64 MiB per slot). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | B2b: N ∈ {4, 16, 64}, 16 = `max(cpus/4, 16)` on these 40-core nodes; B3b: 4 and 64 in the daemon. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | B2d: buffer bytes by reflection and heap after full GC (with the store alive, stopped and gone). A3 adds the retained-copy accounting. |
| A. Core question | usage driven to the limit and past it | Partly → Met (unit) / Not met by design (cluster) | Unit: M up to 32 × N, but whether all M writers hold a slot at once depended on scheduling (B2c's premise); **amended** (A2) with a gated arm that makes the peak exactly M. Cluster: the path is unreachable in a 2.6.7 daemon, which is the tier's claim (B3 intro); the forced migration is its positive control (A10). |
| A. Core question | positive control (negative estimate) | Met | B2h: the sync batch (`numSlots` binds `syncMaxSlot`, `:730`) and the 64 MiB reset threshold; B3h: forced migration. |
| B. Logic | each step says what it establishes | Met | B2h/B3h name what each control rules out. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | B2f bands depended on scheduling (`≥ 0.9·M`, "retained ≥ M·S" without a guaranteed peak), the batch bound was unobservable (only the last 10 batches are kept), and `reset80 retained = 0` misses the delete slot's 128 B buffer; **amended** (A3, A4) with exact source-fixed predictions for the gated arm, b(1 MiB) = 1,048,832 B derived from the source, and stated allowances. B3f amended (A9) to exact counts. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g rows had no verdict names; **amended** (A5, A10) per README "Verdict wording", with Partial and Invalid rows. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | For the negative claim: the "ceiling follows the knob" reading is the Refuted row (cache ≤ N); the binding evidence is the batch bound (`maxSyncBatch = min(M, N)`) and `reset80`'s dropped buffer. |
| B. Logic | alternative explanations and their controls | Met | M = 1 baseline, same M across three N, batch and reset controls, heap read three times, fresh store and directory per run; natural arm against gated arm. |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f/B2g, B3f/B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed test does not compile (A1(2)); fixed in the harness. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Heap protocol (finalization, warm-up), sync-stats size, class-loading grep pattern (excludes `WALProcedureStore$LeaseRecovery`), histogram timing (A3, A8). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met | B2a/B3a used `mvn install` and a build from the case copy, which the stage-4 rules forbid; **amended** (A1, A7): test from a `copy-source.sh` copy, distribution copied from the node's build. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: ≤ 384 MiB WAL per run under `/mydata`, transient heap < 1 GiB in a 3 GiB fork; cluster: < 200 MB on `/mydata`. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `WALProcedureStore.java:182` (unbounded `LinkedTransferQueue`), `:279-285` (pre-fill), `:694-702` (acquire/release), `:720-760` (`pushData`, `slotIndex >= syncMaxSlot`), `:830-848` (batch = `slotIndex`, metrics), `:157-159, :301-302` (only 10 sync metrics kept); `ByteSlot.java:43-58, :103-119`; `RegionProcedureStore.java:97-103, :167-250, :252-256`; `HMaster.java:1809-1835`; `ProcedureExecutor` "Starting {} core workers" — all as cited. |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Test from a per-case copy (no `mvn install`); replace the non-compiling test | A1, 2026-12-08 (uncommitted; coordinator files) | runbook defects |
| 2 | Gated arm: hold the store's lock until all M writers hold a filled slot; keep the natural arm | A2 | B2c's premise was scheduling-dependent; B2g row 4's own remedy |
| 3 | Retained-copy accounting (delete slots 128 B, b(S) from the source, `slots[]` no extra bytes), sync-stats count, fixed-size proc ids, heap protocol with warm-up and stated allowance | A3 | lessons of the last Hadoop batch and of orders 3, 7, 14, 16 |
| 4 | Exact predictions where the source fixes them; scheduling-dependent bands to INFO; `reset80` retained ≤ 4 KiB | A4 | band only what the claim needs (order 3) |
| 5 | Verdict names per conclusions row | A5, A10 | README "Verdict wording" |
| 6 | Procedure as run (one test method, fixed order, checkers) | A6, A8 | specificity |
| 7 | Copy the built distribution; run-folder paths; env exported; JDK 8 tools | A7 | runbook defect |
| 8 | Exact cluster predictions incl. knob wiring lines and "Migrated 0 existing procedures" | A9 | specificity |
| 9 | Stage 3: say in B3 whether a reachability-only tier is meant to settle (Confirmed) or is `n/a` | left for stage 3 (owner call, §8) | README "limit never reached" rule |

**Agreement criteria** — not filled (no run 2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08 | not done |
| Node (CloudLab name and type) | `pc75` (`node3` of experiment `jason92-326665`, 40 cores, 125 GiB RAM); node lock held by the coordinator (`jingsong-hbase-s4 o23 …`), checked at the start of every script | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`); surefire fork `-enableassertions -Xmx3g -Xms1000m`, PS Scavenge / PS MarkSweep (ENV line of [`run1/unit/slot-readings.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/unit/slot-readings.txt)); HMaster `-Xmx1G -XX:+UseConcMarkSweepGC -verbose:class` ([`run1/cluster/cluster-run.log`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/cluster-run.log)) | |
| Ant (`ant -version`) — here Maven | Maven 3.6.3, online, `-Dhadoop.profile=3.0` | |
| Local source copy | `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.master.procedure.threads-releaseSlot-slotsCache-run1/src` from `systems/hbase/source/` (rel/2.6.7) at repository HEAD `425a1a51f` ([`run1/copy-source.log`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/copy-source.log)); distribution copied from the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (HBase 2.6.7, Hadoop 3.4.3 jars) | |
| Case-file commit / harness commit | case file `92ee0b04e` (as filed), amended copy frozen at sha256 `8cb8b8c4…`; harness uncommitted at run time (md5s in FREEZE.txt) | |
| Storage for node data | `/mydata` (local, 753 GB) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/hbase.master.procedure.threads-releaseSlot-slotsCache-run1/` (`unit-run.log`, `unit/`, `cluster/{A,B}/logs`, `cluster/{A,B}/hist/` full histograms, `cluster/cluster-run.log`); trimmed to 15 MB after the run | |

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | audit (before run 1) | B2a, B2e steps 1, 3 | `mvn -pl hbase-procedure -am install` from the case copy would overwrite the shared `~/.m2` | test from a `copy-source.sh` copy with `mvn -B -pl hbase-procedure test …` (A1) | 2026-12-08, AI | uncommitted (A1) |
| 2 | audit (before run 1) | B2a test source | the filed test does not compile (`store = null` after a lambda captured `store`) | harness class with the store confined to a helper method (A1(2)) | 2026-12-08, AI | uncommitted (A1) |
| 3 | audit (before run 1) | B3a | build of a distribution from the case copy (`clean install`) | copy the node's built distribution (A7) | 2026-12-08, AI | uncommitted (A7) |

None during run 1.

## 4. Run 1

**Scope:** unit tier, both arms and the reset control, all 30 grid cells; cluster tier, runs A and B. **Command logs:**
[`run1/unit/unit-run-excerpt.log`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/unit/unit-run-excerpt.log),
[`run1/cluster/cluster-run.log`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/cluster-run.log).

### 4.1 Readings

**Unit tier** (surefire: Tests run 1, Failures 0, Errors 0, 111.6 s — [`run1/unit/surefire-summary.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/unit/surefire-summary.txt); all frozen items: **174 PASS, 0 MISS** — [`run1/unit/unit-check.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/unit/unit-check.txt); raw: [`run1/unit/slot-readings.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/unit/slot-readings.txt))

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| G1/N1 after start, all 30 cells | `cacheSize = N`, `retained = 0` | slot-readings.txt (`phase=afterStart`) |
| G2 gate, 15 gated cells | `gateQueuedMin = M` in every cell (all M writers queued at the lock holding a filled slot, every round); `cacheAtGate` = max(0, N − M) in every round (e.g. N = 64, M = 16: 48,48,48; M ≥ N: 0,0,0) | slot-readings.txt, unit-check.txt |
| G3 cache size, gated | `cacheSize = max(N, M)` in all 15 cells, unchanged after `stop()`: N = 4 → 4, 4, 16, 64, 128; N = 16 → 16, 16, 16, 64, 128; N = 64 → 64, 64, 64, 64, 128 (M = 1…128) | slot-readings.txt |
| G4 retained bytes, gated | every big buffer is exactly **1,048,832 B** (= the source-derived b(1 MiB)); M > N: `retained = M × 1,048,832` exactly (e.g. 134,250,496 B at M = 128); M ≤ N: k × 1,048,832 + small 128 B buffers, k = 2 (N=4,M=1), 3 (N=16/64, M=1), 8 (N=16,M=4), 12 (N=64,M=4), 32 (N=64,M=16) | unit-check.txt (INFO `bufLens`) |
| G5 flat in N at M = 128 | `cacheSize` 128, 128, 128 and `retained` 134,250,496 B for N = 4, 16 and 64 (spread 0) | unit-check.txt |
| G6 heap, gated | `heapDelta − retained` = +2.56 MB (N=4, M=4) and +3.7 to +4.05 MB in the other 14 cells (e.g. M = 128: 137,995,896 / 138,300,952 / 138,299,136 B against 134,250,496 B); `heapWith − heapStopped` ≤ 41 KB in every cell except N=16, M=4 (−277,176 B); all within 10 % + 8 MiB | unit-check.txt |
| G7 batch control, gated | `maxSyncBatch = min(M, N)` in all 15 cells (4 at N = 4, 16 at N = 16, 64 at N = 64 for M ≥ N); no batch above N; Σ synced = 2·M·3 | unit-check.txt |
| N2–N4 natural arm | `cacheSize = max(N, M)` in all 15 cells too (so N3 `> N` for M ≥ 2N holds); every batch ≤ N; Σ synced = 2·M·3; retained and heap identical to the gated arm within 4 KB (INFO; the filed `≥ max(N, 0.9·M)` band holds in every cell) | unit-check.txt |
| R1 `reset60` | `cacheSize` 4, `retained` 62,914,944 B (one 62,914,816 B buffer = b(60 MiB) + one 128 B delete slot), `nullSlots` 2, `heapDelta` 66,951,752 B | unit-check.txt |
| R2 `reset80` | `cacheSize` 4, `retained` 128 B (the 83,886,336 B buffer was dropped by `reset()`), `nullSlots` 3, `heapDelta` 4,039,024 B | unit-check.txt |
| warm-up (discarded) | gated: `heapDelta` 23,968,152 B against `retained` 16,781,312 B (+7.2 MB first-run excess, as in orders 2/7); natural: +1.8 MB | unit-check.txt (INFO) |

**Cluster tier** — all frozen items **11 PASS, 0 MISS** ([`run1/cluster/cluster-check.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/cluster-check.txt)):

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| threads = 4 | A (no migration) | knob wiring | "Starting the Region Procedure Store, number threads=4"; "Starting 4 core workers … max (burst) worker count=40" | [`run1/cluster/A/master-lines.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/master-lines.txt) |
| 4 | A | class loading | 0 `[Loaded … ByteSlot`, 0 `[Loaded … WALProcedureStore` (1 `RegionProcedureStore`) | [`A/loaded.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/loaded.txt), [`A/loaded-counts.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/loaded-counts.txt) |
| 4 | A | migration lines | none | A/master-lines.txt |
| 4 | A | histograms (startup, 7 during the workload, final) | `ByteSlot` 0, `WALProcedureStore` 0, `RegionProcedureStore` 1 in all 9; no `procedure2.store.wal` class with instances; heap `Total` 48.8 → 108.1 MB | [`A/hist-summary.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/hist-summary.txt), [`A/hist-and-classload-excerpt.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/hist-and-classload-excerpt.txt) |
| 4 | A | workload | DDL shell exit 0 after 230 s, 200 "Created table t…"; PE exit 0 (4 × 10,000 rows in ~1 s) | [`A/ddl-exit.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/ddl-exit.txt), [`A/pe-exit.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/pe-exit.txt), [`A/errors-and-workload-tail.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/A/errors-and-workload-tail.txt) |
| threads = 64 | B (migration forced) | knob wiring | "number threads=64"; "Starting 64 core workers … worker count=640" | [`B/master-lines.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/B/master-lines.txt) |
| 64 | B | migration lines | "The old WALProcedureStore wal directory file:…/root/MasterProcWALs exists, migrating..." (10:28:11.087 UTC), "Migrated 0 existing procedures", "WALProcedureStore max pid is 0", "Migration of WALProcedureStore finished" (10:28:11.128) | B/master-lines.txt |
| 64 | B | class loading | exactly 1 `[Loaded … WALProcedureStore` and 1 `[Loaded … util.ByteSlot` | [`B/loaded.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/B/loaded.txt) |
| 64 | B | `MasterProcWALs` | present before start, absent after initialization | [`B/procwals.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/B/procwals.txt) |
| 64 | B | histograms (startup, 7 during the workload, final) | `ByteSlot` 0, `WALProcedureStore` 0, `RegionProcedureStore` 1 in all 9; INFO: `WALProcedureStore$3` and `$4` (the static `WALS_PATH_FILTER` and `FILE_STATUS_ID_COMPARATOR`, 16 B each) stay live once the class is loaded | [`B/hist-summary.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/B/hist-summary.txt), [`B/hist-and-classload-excerpt.txt`](hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous/run1/cluster/B/hist-and-classload-excerpt.txt) |
| 64 | B | workload | DDL exit 0 after 231 s, 200 created; PE exit 0 | B/ddl-exit.txt, B/pe-exit.txt |

### 4.2 Conclusion and logic

1. **Validity.** Unit: the test ran (1 test, 0 failures/errors) and every cell completed with 0 writer errors and Σ syncedEntries
   = 2·M·R, so every insert and delete was synced [observed: `unit-check.txt` G0/N0]. The limit was passed: in every gated
   cell with M > N all M writers held a filled slot at once (`gateQueuedMin = M`, cache empty at the gate) [observed:
   `slot-readings.txt`]. Fixed settings: hsync off, stream-capability check off, stats count 10^6, as coded in the harness
   [observed: `harness/TestSlotsCacheBound.java` `newStore`]; surefire JVM `-Xmx3g -Xms1000m`, Parallel GC [observed: ENV
   line]. Cluster: both masters initialised (20 s, 15 s), both workloads completed, the knob value reached the store and the
   executor in each run [observed: `cluster-run.log`, `{A,B}/master-lines.txt`, `ddl-exit.txt`]. Valid.
2. **Readings.** Nothing unusual against the frozen bands. Two notes: (a) `heapDelta` sits 2.6–4.05 MB above `retained` in
   every measured cell (3.7–4.05 MB in 31 of 32), and `reset80` (128 B retained) reads 4,039,024 B; this is the harness's own instrument: with
   `sync.stats.count = 1,000,000` each store's `CircularFifoQueue` allocates an `Object[1,000,000]` (4,000,016 B with
   compressed oops), which A3(1e) did not list; it is inside the frozen 8 MiB allowance and does not depend on N or M
   [inferred: near-constant offset across the 32 measured cells including the 128 B reset80 cell (4,039,024 B), and the array size from the
   configured capacity]. (b) The natural arm reproduced the gated arm exactly (peak = M in every cell) [observed:
   `unit-check.txt` INFO]. Cluster: `stop-hbase.sh` overwrote each master's `.out` with the stop client's output, so the
   full `-verbose:class` listing is gone; the counts were extracted before the stop [observed: `loaded.txt`,
   `loaded-counts.txt` written before "stop-hbase.sh" in `cluster-run.sh`; `.out` on the node now starts 10:32:31].
3. **Matched row.** Unit, B2g row 1 / A5 "Confirmed — does not cap": "`cacheSize` ≈ max(`numSlots`, M) and `retained` grows
   ~linearly in M beyond `numSlots`; `maxSyncBatch ≤ numSlots`" — `cacheSize = max(N, M)` exactly and `retained = M ×
   1,048,832 B` for M > N, flat across N at M = 128; `maxSyncBatch = min(M, N)`; reset pair as predicted; G0–G7, N0–N4,
   R1–R2 all PASS [observed: `unit-check.txt`]. Cluster, B3g row 1 / A10 "Confirmed — does not cap": "Run 1: `ByteSlot`
   never loaded; Run 2: loaded at migration and then 0 instances, flat in the knob" — run A 0 loads, run B 1 load and 0
   instances in all 9 histograms, both knobs [observed: `cluster-check.txt`, `{A,B}/loaded-counts.txt`, `hist-summary.txt`].
4. **Excluded rows.** Unit row 2 (Refuted, cache ≤ N or retained ≤ N·2S for M > N): cache 128 at N = 4 and retained 128 ×
   1,048,832 B ≫ 4 × b_max [observed]. Row 3 (Refuted, scales with N at M = 128): spread 0 B [observed]. Row 4 (Not
   confirmed, concurrency not reached): `gateQueuedMin = M` everywhere [observed]. Row 5 (heap ≪ retained): `heapDelta ≥
   retained` in every cell [observed]. Row 6 (`reset80` keeps 80 MiB): `retained` 128 B, `maxBuf` 128 [observed]. Row 7
   (`maxSyncBatch > N`): `batchesOverN = 0` everywhere [observed]. Partial / Invalid: no frozen band missed, no error.
   Cluster row 2 (Refuted, instances grow during DDL): 0 in all 14 workload histograms [observed]. Row 3 (Not confirmed,
   no migration lines): all three present [observed]. Row 4 (Invalid, `RegionProcedureStore` absent): 1 in all 18
   [observed]. Partial (`ByteSlot` loaded in run A): 0 loads [observed].
5. **Observed vs. inferred.** The conclusion rests on observed counts and byte sums; inferred are only (a) the 4 MB
   offset's cause (part 2; it affects no band), (b) that the gate, which holds the store's lock from outside, models
   concurrent writers faithfully — supported by the natural arm giving identical readings [observed], and (c) that the
   cluster histograms would have seen any slot pool live at sample time (each `GC.class_histogram` is a full-GC live
   count; the migration pool's lifetime is 41 ms between the two log lines, so it is not sampled — the class-load line
   is its proxy, as B3d states).
6. **Deviations and gaps.** The workload took 230 s per run, not the filed "about 10 minutes" (DDL ~1.15 s per triplet,
   PE ~1 s); no prediction depends on the duration and 7 workload histograms per run were taken. `jstat` was sampled with
   each histogram (every 30 s) instead of every 5 s (context only). The full `.out` class-loading listings were
   overwritten at stop (counts kept, part 2). The unit tier's harness instrument added a 4 MB array per store (part 2).
7. **Core question.** Usage does not follow `hbase.master.procedure.threads`: with `numSlots` = 4, 16 or 64 the slot cache
   ends at max(`numSlots`, M) slots and keeps M buffers of the entry size (134 MB at M = 128 for every `numSlots`), and
   that heap is still held after `stop()` (parts 3, 4); `numSlots` binds only the sync batch, and the only size check on
   the release path is the per-slot 64 MiB reset (part 3). In a 2.6.7 daemon the pool is not on any write path, so the
   knob governs no slot memory there at 4 or 64 (part 3). The constraint does not cap the resource.

**Conclusion (one line):** unit B2g row 1 — confirmed (does not cap); cluster B3g row 1 — confirmed (does not cap).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `surefire-summary.txt` (1 run, 0 failures/errors), `unit-check.txt` G0/N0 lines (errors=0, sumSynced = 2MR in all 30 grid cells and 2 in both reset cells), `slot-readings.txt` ENV line, `cluster-run.log` (init 20 s / 15 s, DDL_EXIT 0, PE_EXIT 0, "after: java: 0; ports: 0"). |
| 2. Readings | yes | Re-read the reset80 line in `slot-readings.txt` (retained=128, heapDelta=4039024) and the per-cell `heapDelta − retained` (2.56 MB at N=4, M=4; 3.7–4.05 MB elsewhere); the 4 MB instrument array is the only unexplained-by-A3 term and is inside the allowance. `.out` overwrite checked on the node (file now 29,661 B starting 10:32:31, 0 `Loaded` lines); `loaded.txt` was written before the stop (order in `cluster-run.sh`). |
| 3. Matched row | yes | Re-read `unit-check.txt`: SUMMARY PASS=174 MISS=0; G5 line spread 0; reset lines. `cluster-check.txt`: PASS=11 MISS=0; `B/master-lines.txt` has the three migration lines and "number threads=64". |
| 4. Excluded rows | yes | Each excluded row checked against the same files (G3 cache 128 at N = 4; batchesOverN = 0; maxBuf 128 in reset80; 0/0/1 in all 18 histogram summaries). |
| 5. Observed vs. inferred | yes | The verdicts need only observed readings; the three inferred statements are explanations (instrument offset, gate fidelity — backed by the identical natural arm, pool lifetime) and change no band. |
| 6. Deviations and gaps | yes | Shorter workload and lost `.out` listings limit nothing a prediction depends on. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Knob varied over three values incl. the default, usage driven past it (M up to 32 N), real heap measured, both positive controls bind (batch = min(M, N); reset drops 80 MiB), so "flat in the knob" cannot be "workload too small". |

### 5.2 Run 2?

**No** — 2026-12-08. Every part holds from run 1's raw files; the verdicts rest on exact observed counts, the natural arm
already repeats the unit readings without the gate, and neither tier refutes the case or confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap; both tiers settle and agree).

**Claim tested:** (B1) for a `WALProcedureStore` started with `numSlots` slots, the number of `ByteSlot`s kept in
`slotsCache`, and the heap they hold, is **not** capped by `numSlots`: after M > `numSlots` concurrent writers the cache
holds about M slots, each keeping its serialized-procedure buffer (≤ 64 MiB), the same for every `numSlots` < M; the only
binding bound on this path is per slot (a buffer over 64 MiB is dropped). Cluster (B3): in 2.6.7 daemons the pool is not on
a write path, so the knob governs no daemon memory there. "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — does not cap** (B2g row 1 / A5): `cacheSize = max(N, M)` and `retained = M × 1,048,832 B` for M > N at N = 4, 16, 64 (128 slots, 134,250,496 B at M = 128 for all three); batch = min(M, N); reset 60 kept / 80 dropped; 174/174 frozen items | does not cap | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — does not cap** (B3g row 1 / A10): run A (knob 4) never loads `ByteSlot`; run B (knob 64, forced migration) loads it once, migrates 0 procedures, deletes `MasterProcWALs`, and has 0 `ByteSlot`/`WALProcedureStore` instances in all 9 histograms; 11/11 frozen items | does not cap | run 1 + self-check | 2026-12-08 |

**Positive control:** unit — the same runs show `numSlots` binding where it is meant to: every sync batch ≤ N and the
largest = min(M, N) (4, 16, 64), and the per-slot size check binds (`reset80`: the 83,886,336 B buffer dropped, 128 B
left; `reset60`: 62,914,816 B kept). Cluster — the forced migration starts the WAL store in the daemon: the class-load
instrument sees it (1 `[Loaded … ByteSlot`), and the knob reaches the store (`number threads=64`).

**Owner calls.**
1. *Cluster tier as a reachability check.* The cluster tier cannot drive the pool (the path is unreachable in a 2.6.7
   daemon, which is its claim); A10 maps its row 1 to Confirmed and reads the README rule "limit never reached → never
   Confirmed" as not applying. Readings: Confirmed (filed) → **true negative**; reading the tier as `n/a` gives the same
   class (cluster-n/a precedent, Hadoop `MAX_KEY_SIZE-write-limit`); a strict reading (Not confirmed, limit never reached)
   would give **weak true negative**.
2. *Gated arm.* The unit verdict uses the audit-added gate (A2, the test thread holding the store's private lock). The
   as-filed natural arm gave the same cache sizes, the same retained bytes and the same batch maxima in all 15 cells, so
   the verdict does not depend on the gate.

**Feedback filed:** the case file's section D (in `case-amended.md`) records the verdicts, the class and A1–A10; the
coordinator files it with the amended file (sha256 of the frozen version `8cb8b8c4…`).
