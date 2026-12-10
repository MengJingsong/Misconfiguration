# hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous — stage-4 results  <!-- file: results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md -->

> **Case:** [`hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md)
>
> **Status:** verdict filed (run 1 + self-check; unit and cluster Confirmed — does not cap), 2026-12-10
>
> **Outcome class:** true negative — estimate negative; both tiers Confirmed that the trimmed chunks stay live (unit +256 MiB at every T < 256; cluster 745 chunks at memstore 0.4/0.25/0.1) while the putback control follows newMaxCount
>
> **Agent:** autonomous. "§9a" below means B2f and B2g (unit) and B3f and B3g (cluster); "§9b–§9e" means B2a–B2e or
> B3a–B3e; the case file's feedback section is its section D. Queue order 69; stage-4 worker on node `pc75`, 2026-12-10.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repository HEAD `7064dafd2` (case file last changed in `171a84d3d`), sha256 `550cdbe2b17b261fe52f2584a592451f4ce02dcbe4df08ad057fea5b0be289e6`. Frozen after amendments A1–A10 (dated 2026-12-10): sha256 `d50a7f8a836260d4f85c18ab4481b6a849323cfe0db6cce76d9b51e84a0ab2e1` (`case-amended.md`; read-only copy [`run1/case-amended.FROZEN.md`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/run1/case-amended.FROZEN.md)), frozen 2026-12-10 01:03:12 EST (epoch 1796882592) |
| **Harness** | [`../harness/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/`](../harness/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/): `TestChunkPoolShrinkS4.java` (unit probe), `unit-run.sh`, `tuner/s4/FileScriptedTuner.java` + `build-tuner.sh` (the filed scripted tuner), `cluster-run.sh`, `flush.rb`, `chain.sh`, `push.sh`, `analyze_unit.py`, `analyze_cluster.py`, `known-answer/` (inputs + `results.txt`), `measure-lib.version`. Not committed by the worker (the coordinator files them) |
| **Tiers and values** | Unit (B2): one surefire JVM per T ∈ {256, 192, 64, 0} MiB post-tune memstore (newMaxCount 256/192/64/0 from N = 256), two repetitions, idle-pool test + in-use control B. Cluster (B3): pseudo-distributed RS (2 GiB, Parallel GC), run M (pool pre-filled, tuned memstore 0.4 → 0.4 no-op → 0.25 → 0.1 → 0.4), run P (decrease 0.1, then load + flush), reference Pn (load + flush, no tuning), Pf (filed order, recorded only) |
| **Audit bottom line** | **Ready after amendments** — 2026-12-10 (A1–A10; A5 and A10 fix design defects that would have made the cluster tier unrunnable / its control invalid) |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2: RS heap held by MSLAB chunks; operand `reclaimedChunks.size()` vs `newMaxCount`, 1 MiB / 2 MiB per chunk |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly → Met (A8) | `newMaxCount` is derived from the tuned memstore size; unit varies T over 4 values (256 = no-op control). Cluster as filed had one decrease (0.4 → 0.1); A8 adds 0.25. `chunkpool.maxsize` itself is held at its default 1.0 (the check reads the derived count) |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met (A1, A7) | Filed: MemoryMXBean after `System.gc()` (TLAB-inflated) and `jstat`; amended to the TLAB-free live histogram (`jvm.py live-heap`) with exact `OnheapChunk` counts |
| A. Core question | usage driven to the limit and past it | Met | Pool pre-filled to N, decrease to n < N (unit: 256 → 192/64/0; cluster 745 chunks → 88 + 98 allowed) |
| A. Core question | positive control (negative estimate) | Partly → Met (A2, A10) | Unit control B (in-use chunks returned through `putbackChunks` after the decrease) is sound once Mockito is removed (A2). Cluster run P as filed was not a valid control: the tuner thread flushes at the old `maxCount` before the trim (A10, source `HeapMemoryManager.java:408-412`, `MemStoreFlusher.java:835-837`); redesigned (decrease first, then load) with a no-tuning reference Pn |
| B. Logic | each step says what it establishes | Met | B2h, B3h |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f table; B3f with H recomputed in A9 |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g, B3g (confirmed, refuted, flat-with-flat-control, limit never applied, pre-fill missing) |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Queue operand reaches n (`after.poolSize`, "decreased" log line, stats line) while held heap stays; the control shows usage following n through putback |
| B. Logic | alternative explanations and their controls | Partly → Met (A3) | Test-held references (control A `clearChunkIds`), instrument blindness (control B), no-op T = 256 / "0.4 0.3"; A3 adds a warm-up and per-method baselines (an earlier creator stays reachable via its stats executor) |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2g, B3g |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Commands and config listed; filed tuner class |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met (A4, A8, A9) | Sampling waits and stop conditions made exact; bands numeric with real H |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met (A5, A6) | As filed the cluster tuner would be off (block cache min = max = size → `tuneOn=false`, `HeapMemoryManager.java:186-191`); RS would get CMS + Parallel GC flags |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 2 GiB RS; 400 MiB load; < 2 GB disk; ~6 min per arm |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `ChunkCreator.java` L369, L390-L398, L430-L461, L267, L291-L306, L345-L348; `HeapMemoryManager.java` L159-L191, L355-L412; `MemStoreFlusher.java` L709-L724, L835-L837 (rel/2.6.7 at `~/hbase-2.6.7`) |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | TLAB-free live-heap instrument in the unit probe (`jvm.py live-heap` on its own pid); MemoryMXBean recorded only | applied 2026-12-10 | MemoryMXBean after `System.gc()` counts eden/TLAB (HBase o16, o26) |
| A2 | No Mockito; observer by reflection (the file's own fallback) | applied 2026-12-10 | A mock retains its invocation arguments (the pool → creator → chunks) |
| A3 | Discarded warm-up arm; per-method baselines | applied 2026-12-10 | Fresh-JVM baseline noise (o7); an earlier method's creator stays reachable through `ChunkCreator.java:345-348` |
| A4 | Unit procedure, exact bands and row mapping (`analyze_unit.py`) | applied 2026-12-10 | Analysis-script freeze |
| A5 | `hfile.block.cache.size.max.range` 0.35 | applied 2026-12-10 | As filed the tuner is off (`tuneOn=false`) and no shrink can happen |
| A6 | `HBASE_OPTS=-XX:+UseParallelGC`; script `cluster-run.sh` | applied 2026-12-10 | bin/hbase adds CMS when `HBASE_OPTS` is unset |
| A7 | Cluster instrument `jvm.py live-heap` (OnheapChunk count + Total) | applied 2026-12-10 | One TLAB-free reading per sample point |
| A8 | Third knob value 0.25 in run M; exact waits; PE `--writeToWAL=false` | applied 2026-12-10 | Group A (≥ 3 values); WAL-count flushes would move chunks |
| A9 | Bands with real H (Nd 353, Ni 392; nd 220/88, ni 245/98) and row mapping (`analyze_cluster.py`) | applied 2026-12-10 | Analysis-script freeze |
| A10 | Run P redesigned (decrease first, then load + flush) + reference Pn; filed order kept as recorded-only Pf | applied 2026-12-10 (before any run-1 reading) | As filed, P exercises the leak itself (source ordering, found in the pre-freeze instcheck) |
| R1 | Stage 3: when a design depends on the tuner running, check `doInit`'s degenerate-range rule for **both** memstore and block cache | left for stage 3 | A5 |
| R2 | Stage 3: trace what the observer's caller does before the observer runs (`setGlobalMemStoreLimit` blocks and flushes) | left for stage 3 | A10 |

### 1.2 Pre-freeze checks (instruments, analysis scripts)

Pre-freeze runs (not run 1; outputs kept beside the harness, not used as readings): unit `prefreeze/a-T64` (one JVM, T = 64);
cluster `instcheck` (M and P, short), `instcheck2` (M and the filed P, full), `instcheck3` (amended P and Pn, full). They
showed: the `--classes` argument of `jvm.py` is comma-separated (fixed before any kept reading); an earlier test method's
creator stays reachable (A3); the filed run P exercises the leak (A10). `measure-lib` version: `harness/measure-lib.version`
(`jvm.py` sha256 `7905186297cf…ab287`).

**Analysis scripts at freeze**

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `analyze_unit.py` | `834940d790b8be77638171173f37df8396a5f11816e57c0bef48fd2961725c3e` | `known-answer/unit/real` (real pre-freeze arm T=64) → Confirmed / Confirmed; `refuted` (A.after = cleared, mapped = T) → Refuted / Refuted; `na` (heap JSON replaced by a jvm.py error) → Not confirmed / Not confirmed; `partial` (leaked 191) → Partial / Partial; `nc` (B.after = B.before) → Not confirmed / Not confirmed; `marker` (echoed keyword lines) → Confirmed / Confirmed |
| `analyze_cluster.py` | `702c3289a7d80fc670396f03e2b658c83114c913eac6a2f138377ef59e85cae1` | `known-answer/cluster/real-full` (real instcheck2 M + instcheck3 P, Pn) → Confirmed / Confirmed; `partial` (data stats pool size 80) → Partial / Partial; `notmoved` (P1 200 chunks) → Not confirmed / Not confirmed; `marker` (echoed log text) → Confirmed / Confirmed; `refuted --short` (M1 186 chunks, −560 MiB) → Refuted / Refuted; `na --short` (heap-M1 missing) → Not confirmed / Not confirmed; `novalid --short` ("decreased" lines removed) → Not confirmed / Not confirmed |
| `cluster-run.sh`, `unit-run.sh`, `chain.sh`, `build-tuner.sh`, `TestChunkPoolShrinkS4.java`, `FileScriptedTuner.java`, `flush.rb` | listed in `run1/harness-sha256.txt` | run end to end in the pre-freeze checks above; every band was read once from where the system writes it (RS log lines, `/jmx`, `jvm.py` JSON) |

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-10 (node clock MST; session node EST; RS logs UTC). Freeze 01:03:12 EST (epoch 1796882592); first run-1 step 1796882593 | not done |
| Node (CloudLab name and type) | `pc75` (`node3` of `jason92-326665`), 40 cores, 125 GiB RAM; node lock held by the coordinator (`jingsong-hbase-s4 o69 …`) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) | |
| Build tool | Apache Maven 3.6.3 (online, `-Dhadoop.profile=3.0`; no install) | |
| Local source copy | `copy-source.sh pc75:/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1/src` from `systems/hbase/source/` (rel/2.6.7) at repository HEAD `7064dafd2`; distribution copied from `/mydata/jingsong-s4-hbase/hbase-2.6.7` to `/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1/hbase`, plus `lib/s4-tuner.jar` | |
| Case-file commit / harness commit | `171a84d3d` (as filed) / harness not committed (worker writes outside the repo) | |
| Storage for node data | `/mydata` local disk on pc75 | |
| Full logs (path, outside the repo) | `/mydata/jingsong-s4-hbase/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-run1/` (trimmed to 7.1 MB: `unit/main/*`, `cluster/{instcheck,instcheck2,instcheck3,main}/*/logs`, marks, JSON readings) | |

Unit JVM: surefire fork with the module-default `hbase-surefire.argLine` (no `-DargLine`), JDK 8 → Parallel GC.
Cluster: RS `-Xms2g -Xmx2g -XX:+UseParallelGC` (heap max by MXBean 2,058,354,688 B,
[`rs-heap-mxbean.json`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/run1/cluster/M/rs-heap-mxbean.json)), master `-Xmx1g`, ZooKeeper `-Xmx256m`, all
`HBASE_OPTS=-XX:+UseParallelGC`; PE/shell clients `HBASE_HEAPSIZE=1G`. Shipped default heap on these nodes would be 30 GiB
per JVM; the explicit 2 GiB is the filed design.

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | pre-freeze | B3a | Block cache min = max = size turns the tuner off (`HeapMemoryManager.java:186-191`) | A5: max.range 0.35 | 2026-12-10, before the freeze | `case-amended.md` A5 (coordinator files it) |
| 2 | pre-freeze | B3a | `HBASE_OPTS` unset → CMS added beside `-XX:+UseParallelGC` | A6 | 2026-12-10, before the freeze | A6 |
| 3 | pre-freeze | B3c/B3e run P | The filed order makes P exercise the leak (flushes at the old `maxCount` before the trim) | A10: decrease first, reference Pn | 2026-12-10, before the freeze | A10 |
| 4 | pre-freeze | harness | `jvm.py --classes` is comma-separated (first unit pre-freeze arm read rc=2) | fixed in the probe and script | 2026-12-10, before the freeze | — |

None in run 1.

## 4. Run 1

**Scope:** unit T ∈ {256, 192, 64, 0} × reps a, b (8 JVMs); cluster arms M, P, Pn, Pf, one boot each, in that order
(`harness/chain.sh`). **Command logs:** [`unit/<rep>-T<T>/unit-run.log`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/run1/unit/),
[`cluster/<arm>/cluster-run.log`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/run1/cluster/). Analyses: [`unit-analysis.txt`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/run1/unit-analysis.txt),
[`cluster-analysis.txt`](hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous/run1/cluster-analysis.txt) (frozen scripts, unchanged).

### 4.1 Readings

**Unit tier** (identical in reps a and b; deltas to the method's baseline; histogram Total and live `OnheapChunk`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| surefire counts, 8 JVMs | Tests run: 2, Failures: 0, Errors: 0 each | `unit/*/org.apache.hadoop.hbase.regionserver.TestChunkPoolShrinkS4.txt` |
| before (all T): poolSize / maxCount / mapped; chunks; MiB | 256 / 256 / 256; +256; 256.05 | `unit/*/s4-lines.txt` |
| T = 256 (no-op): after.poolSize, mapped, leaked; after chunks, MiB; cleared chunks, MiB; B.after chunks, MiB | 256, 256, 0; +256, 256.05; +256, 256.04–256.05; +256, 256.07–256.08 | `unit/a-T256/`, `unit/b-T256/s4-lines.txt` |
| T = 192: after.poolSize = maxCount, mapped, leaked; **after chunks, MiB**; cleared chunks, MiB; **B.after chunks, MiB** | 192, 256, 64; **+256, 256.05**; +192, 192.03–192.04; **+192, 192.06–192.07** | `unit/*-T192/s4-lines.txt` |
| T = 64 | 64, 256, 192; **+256, 256.05–256.06**; +64, 64.01–64.02; **+64, 64.04–64.05** | `unit/*-T64/s4-lines.txt` |
| T = 0 | 0, 256, 256; **+256, 256.05**; 0, 0.01; **0, 0.03–0.04** | `unit/*-T0/s4-lines.txt` |
| control B: fromPool before, tuned.poolSize, B.after.mapped | 256, 0, = T | same |
| frozen analysis | 8/8 arms `confirmed`, all bands held → **UNIT TIER: Confirmed** | `unit-analysis.txt` |

**Cluster tier** (live histogram after GC; `OnheapChunk` instances / live MiB)

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| pool Nd 353 + Ni 392 pre-filled (memstore 0.4) | M | `Allocating … max count 353, initial count 353` / `… 392, … 392`; `tuneOn=true` | as stated | `cluster/M/pool-lines.txt` |
| 0.4 → "0.4 0.3" (no-op) | M0 (control) | decreased lines; chunks / MiB | 0; 745 / 805.77 | `cluster/M/cluster-run.log`, `heap-M0.json` |
| 0.25 (nd 220, ni 245) | M1a | "decreased from 353 to 220", "392 to 245"; chunks / MiB | 745 / 806.19 | `pool-stats-lines.txt`, `heap-M1a.json` |
| 0.1 (nd 88, ni 98) | M1 | "220 to 88", "245 to 98"; chunks / MiB | 745 / 806.18 | `heap-M1.json` |
| 0.1 | M2 | `data stats … current pool size=88, created chunk count=353`; `index stats … 98 … 392`; chunks / MiB | 745 / 806.26 | `pool-stats-lines.txt`, `heap-M2.json` |
| 0.4 again (recorded) | M3 | "increased from 88 to 353"; chunks / MiB | 745 / 806.38 | `heap-M3.json` |
| 0.1 first, then 400k rows + flush | P | "decreased from 353 to 88" before PE; memStoreSize after flush 6,922 B; P1 / P2 chunks, MiB; `data stats … current pool size=85, created chunk count=88` | 88 / 201.03; 88 / 201.09 | `cluster/P/*` |
| no tuning, same load + flush | Pn (reference) | no decreased line; memStoreSize 6,922 B; chunks / MiB | 207 / 438.79 | `cluster/Pn/*` |
| filed order (load, 0.1, flush), recorded | Pf | Pf0 → Pf1 chunks / MiB; three regions flushed by the tuner thread's reclaim before the "decreased" line | 207 / 462.98 → 156 / 337.04 | `cluster/Pf/*` |
| frozen analysis | | every validity check and band held | **CLUSTER TIER: Confirmed** | `cluster-analysis.txt` |

### 4.2 Conclusion and logic

1. **Validity** — Unit: all 8 JVMs ran both methods (surefire counts) [observed: `unit/*/…TestChunkPoolShrinkS4.txt`];
   the pre-fill allocated 256 chunks (+256.05 MiB) [observed: `unit/*/s4-lines.txt`]; the decrease reached L452
   (`after.poolSize` = `after.maxCount` = T) [observed: same]. Cluster: `tuneOn=true`, both pools pre-filled in M, both
   pools logged "decreased" at 0.25 and 0.1 and none after the no-op, no heap-occupancy alarm; P's decrease preceded
   the load, P and Pn flushed to `memStoreSize` < 1 MiB [observed: `cluster-analysis.txt`, `cluster/*/pool-stats-lines.txt`,
   `jmx-server-*.json`]. Hold-fixed settings (`chunkpool.maxsize` 1.0, memstore 0.4, block cache 0.3, chunk 2 MiB,
   2 GiB RS) [observed: `cluster/*/conf-rs/hbase-site.xml`, `cluster-run.log` flag lines]. Valid.
2. **Readings** — Nothing unusual. The unit readings are identical across reps to 0.01 MiB. Between M0 and M2 live heap
   grew by 0.49 MiB (RS background) [observed: `heap-M*.json`]. P2's pool size 85 vs 88 live chunks: 3 pool chunks in use
   by hbase:meta/namespace memstores (Pbase shows 3) [observed: `heap-Pbase.json`; inferred: meta/namespace MSLAB].
3. **Matched row** — Unit B2g row 1: "`after.poolSize` = T but `after.heapDeltaMB` ≈ 256 for every T < 256,
   `after.leaked` = 256 − T; and `B.after.heapDeltaMB` ≈ T" — T = 192/64/0: poolSize 192/64/0, heap +256.05 MiB, leaked
   64/192/256, B.after 192.06/64.04/0.03 MiB [observed: `unit-analysis.txt`]. Cluster B3g row 1 (as amended A10): "M: pool
   size logged as 85/95 [here 88/98] while live `OnheapChunk` stays ≈ 722 [here 745] and heap after GC flat; P: live
   `OnheapChunk` falls to ≈ nd and heap drops" — M stats 88/98, M0→M2 745→745, +0.49 MiB; P1 88 chunks and 201 MiB vs.
   Pn1 207 chunks and 439 MiB [observed: `cluster-analysis.txt`].
4. **Excluded rows** — *Refuted* (unit: `after.heapDeltaMB` ≈ T, `after.mapped` = T): after.mapped stayed 256 and the
   heap 256 MiB for every T [observed]. *Refuted* (cluster: count ≈ 186, heap −570 MiB): count unchanged at 745 and heap
   +0.4 MiB [observed]. *Not confirmed* (control flat / `cleared` ≈ 256): cleared and B.after fell to T exactly; P1 fell
   to nd [observed]. *Limit never applied*: "decreased" lines and pool sizes = n [observed]. *Pre-fill missing*: 256 /
   745 chunks before [observed].
5. **Observed vs. inferred** — Inferred: that `chunkIdMap` is what retains the trimmed chunks. Support: control A
   (`clearChunkIds`) drops exactly the trimmed chunks (A.cleared = +T) while the test holds no chunk reference
   [observed: `s4-lines.txt`; inferred: no other holder]; in the cluster no heap dump was taken (the histogram does not
   show the path).
6. **Deviations and gaps** — Amendments A1–A10 before the freeze (none after). The filed MemoryMXBean numbers are
   recorded (`mxb.*` lines) but not used. Index chunks are not split from data chunks by the histogram (bands use the
   logged counts). Run 2 not done.
7. **Core question** — When the heap tuner lowers the memstore, the check at L452 trims the pool's queue to the new
   `newMaxCount` (unit `after.poolSize` = T; cluster stats lines 88/98), but the held MSLAB heap does not follow: every
   trimmed chunk stays live (unit +256 MiB for every T; cluster 745 chunks / 806 MiB at 0.4, 0.25 and 0.1) (parts 1, 3).
   The same decrease does cap usage when chunks pass through `putbackChunks` (unit B.after = T; cluster P 88 vs Pn 207
   chunks), so the instruments and JVM show a release (part 4). The constraint therefore **does not cap** the pool's
   heap on the shrink path; it caps only the count the pool keeps for reuse, and the gap is the lifetime of the process
   (`chunkCount` is never lowered, so later growth is blocked too: M3 stays 745 after "increased").

**Conclusion (one line):** Unit B2g row 1 — confirmed; cluster B3g row 1 (as amended A10) — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/a-T0/…TestChunkPoolShrinkS4.txt` (2/0/0), `cluster/M/pool-lines.txt` (`tuneOn=true`, 353/353, 392/392), `cluster/P/cluster-run.log` (decrease at MARK line 190 < pe-start 192), `cluster/P/jmx-server-P1.json` (memStoreSize 6922) |
| 2. Readings | yes | `heap-M0.json` 844,907,584 B, `heap-M2.json` 845,421,152 B (+0.49 MiB); `heap-Pbase.json` 3 chunks |
| 3. Matched row | yes | `unit/b-T64/s4-lines.txt`: after.poolSize=64, after.leaked=192, A.after +256 chunks; B.after 64 chunks; `cluster/M/pool-stats-lines.txt` stats 88 / 98 |
| 4. Excluded rows | yes | No arm or band in `unit-analysis.txt` / `cluster-analysis.txt` reads refuted or NA |
| 5. Observed vs. inferred | yes | The retention path is inferred, but control A pins it to `chunkIdMap` in the unit tier; the verdict does not depend on which object holds the chunks, only that they stay live |
| 6. Deviations and gaps | yes | Freeze epoch 1796882592 < first run-1 step 1796882593 (`run1/FREEZE.txt`, node `chain/chain.log`); no script or band changed after a reading |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling (queue) follows the knob, real heap does not, control shows release through the other path: B1's claim |

### 5.2 Run 2?

**No** — 2026-12-10. Both tiers match their confirmed row on direct, exact observables (instance counts) repeated in two
unit repetitions (plus the pre-freeze arm) and three M boots and two amended-P/Pn boots (pre-freeze and run 1) with the same counts; the conclusion rests on no inferred
statement beyond the holder of the references.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap; both tiers settle and agree).

**Claim tested:** "In HBase 2.6.7 with the on-heap MSLAB chunk pool, when the heap tuner lowers the global memstore size
so that a pool's `maxCount` falls from N to n < N while the pool holds more than n idle chunks, the check at L452 trims
the pool's queue to n. The heap held by MSLAB chunks does **not** fall to about n × chunkSize: the trimmed N − n chunks
stay live." (B1). Confirmed below means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — does not cap (B2g row 1) | does not cap | run 1 + self-check | 2026-12-10 |
| Cluster | Confirmed — does not cap (B3g row 1, as amended A10) | does not cap | run 1 + self-check | 2026-12-10 |

**Positive control:** unit control B — the same decrease with the chunks in use, returned through `putbackChunks`:
live chunks +256 → +T (192.06 / 64.04 / 0.03 MiB); control A — `clearChunkIds` frees exactly the trimmed chunks. Cluster
P (decrease first, then 400k rows + flush): 88 live chunks / 201 MiB vs. the no-tuning reference Pn 207 / 439 MiB.

**Findings beyond the verdict:**
- In the filed order (load, then decrease), the tuner thread's `setGlobalMemStoreLimit` flushes regions synchronously
  before the observers run, so even chunks that were *in use* at the decrease leak: Pf 207 → 156 live chunks, 65 of
  them trimmed from the queue and never freed (`cluster/Pf`). The leak is not limited to an idle pre-filled pool.
- `chunkCount` is never decreased, so after a later increase the pool cannot create chunks until the old count is
  exceeded (M3: "increased from 88 to 353", still 745 chunks).
- Each `MemStoreChunkPool` starts a statistics executor that is never shut down (`ChunkCreator.java:345-348`); it keeps
  every `ChunkCreator` built in a JVM reachable (seen in the unit pre-freeze run).

**Feedback filed:** `case-amended.md` A1–A10 and section D (the coordinator files them in the case file).

