#!/usr/bin/env python3
"""Order 57: insert the audit amendments A1-A9 (2026-12-08, before any reading of run 1) into case-amended.md,
each right before the heading that follows the text it changes. Usage: amend.py <case-amended.md>"""
import sys

AM = {}
AM['**B2b. Knobs.**'] = """> **A1 (2026-12-08, stage-4 audit, before run 1) — B2a build and run.** Do not run `mvn install` (the as-filed
> `-pl hbase-server -am install` would install the case build into the shared `~/.m2`). The test class is added to the
> per-case copy made by `copy-source.sh` (`/mydata/jingsong-s4-hbase/<stem>-run1/src`) and run with Maven online:
> `mvn -B -pl hbase-server test -Dtest=TestMasterRegionFlushSizeCap -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Dsurefire.firstPartForkCount=1 -Dsurefire.secondPartForkCount=1` (harness
> `unit-run.sh`). The surefire JVM keeps the module default `${hbase-surefire.argLine}` (`-Xmx2200m`, no GC flag: Parallel
> GC on JDK 8); no `-DargLine`. The class is tagged `MasterTests` + `MediumTests` (6-min timeout per test method from
> `HBaseJupiterExtension`), so each arm is its own test method (A2). Surefire counts (Tests run / Failures / Errors) are
> read, not Maven's exit code.

"""
AM['**B2f. Predictions**'] = """> **A2 (2026-12-08, stage-4 audit, before run 1) — B2b/B2e arms and repetitions.** All arms run in ONE surefire
> JVM, as five test methods in name order: `a1_F1M_T1`, `a2_F4M_T1`, `a3_F16M_T1`, `a4_F128M_T1`, `a5_F1M_T8`. Each
> method runs one discarded warm-up rep (4 MiB of values, same F and T; lesson of order 7) and then 3 measured reps
> of 64 MiB of values (N = 65536 cells; T = 8: 8 × 8192 plus the two cells of A3). Every rep builds a fresh
> `MasterRegion` (`tearDown()` + `setUp()`; `configure(MasterRegionParams)` reads the arm's F), so `F` reaches the
> region through the same params path as `MasterRegionFactory.java:120-124`. This replaces the per-configuration
> `mvn` runs with `-Dcap.flushSize`/`-Dcap.threads` (same values, same path). The fixed knobs of B2b are unchanged.
> `cap.totalBytes`, `cap.warmBytes` and `cap.reps` exist only for the pre-freeze instcheck (6 MiB, 1 MiB, 1 rep).

> **A3 (2026-12-08, stage-4 audit, before run 1; from the pre-freeze instcheck, no reading of run 1) — B2c/B2d
> operand accounting and instruments.**
> - The heap accounted per cell is not one constant: the first cell of every memstore segment adds a fixed overhead.
>   The probe measures per rep `h1` (h after the first put into the empty memstore) and `h2` (after the second) and
>   sets `c = h2 − h1` (heap of one cell) and `s = h1 − c` (once per segment). Instcheck: `c = 1152 B`, `s = 512 B`
>   (`h1 = 1664`). With every row key of the same length every cell has the same `c`, so `h` = (cells in memstore,
>   snapshot included) × c + s, and **W = N × c + s = 75,497,984 B ≈ 72.0 MiB** for N = 65536 (inside the as-filed
>   72–80 MiB; below F = 128 MiB, so that arm is the cap-above-workload control).
> - Per-flush heap (observable 3) = entries of each `f1` HFile (`HStoreFile.getReader().getEntries()`, files in
>   max-seq-id order; compaction is off, so one HFile per flush) × c + s. This is exact and in-process; the as-filed
>   `Flushing`/`Finished flush` log lines are kept as a recorded-only cross-check (`flush-lines.txt`; the `Flushing`
>   line prints 2-decimal MB).
> - `max(h)`, the flush count (`f1` HFiles), `blocked` and the final `h` (`hend`) as filed. The writer reads `h` after
>   every `update` returns (for T = 1 this sees every local maximum, since `h` rises only at a write); the 1 ms sampler
>   and its CSV as filed. Quiescence before the final readings: no flush requested (`flushRequest`, read by reflection)
>   and `h` unchanged for 300 ms (at most 60 s).
> - **Real heap (added, audit group A).** A live class histogram is taken in-process at the rep's baseline (fresh
>   region, before any write) and at quiescence: `DiagnosticCommand` `gcRun`, `gcRunFinalization`, `gcClassHistogram`,
>   i.e. the same `jcmd` commands that `measure-lib` `live-heap` runs (TLAB-free; the library attaches from outside
>   the JVM and cannot take a reading at the test's own quiescent point, so the in-process form is used). Read:
>   instances of exactly `org.apache.hadoop.hbase.KeyValue` (`kvDelta`, end − baseline) and the `Total` (recorded only).
>   With MSLAB off (base class) every memstore cell is the `Put`'s own `KeyValue` object
>   (`Segment.maybeCloneWithAllocator`, `Segment.java:157-160`), so `kvDelta` = cells still held = `(hend − s)/c`
>   (0 when `hend` = 0). Instcheck: equal in all 10 reps. Resolution: exact counts; allowance ±128 for `KeyValue`s
>   held outside the memstore (WAL ring-buffer slots, 16 in the base class).

"""
AM['**B2g. Readings.**'] = """> **A4 (2026-12-08, stage-4 audit, before run 1) — B2f frozen bands** (the B2f table's "expected" values, the
> per-flush "mostly within [F, 2F)" and `blocked` become **recorded only**). Per rep, with `CEIL = 4F + T·c + 1024`
> (T writers can each pass `checkResources` at `h ≤ 4F`, `HRegion.java:5110`, and then add one cell; 1024 B covers `s`
> at a new segment's first cell). Script: `analyze_unit.py` (frozen with this file).
> - **U1** (W > F): `F ≤ max(h) ≤ CEIL`.
> - **U2** (W > F): `files ≥ 1` and `files ≥ ⌊(W − hend)/CEIL⌋`; for T = 1 also `files ≤ ⌊(W − hend)/F⌋ + 1`.
> - **U3** (W > F): every per-flush heap ≤ CEIL; for T = 1 at most one per-flush heap < F (A5); T = 8: sub-F
>   flushes recorded only.
> - **U4** (W > F, real heap): `hend < F` and `|kvDelta − (hend − s)/c| ≤ 128`.
> - **U5** (W ≤ F, the F = 128 MiB control): `files = 0`, `|max(h) − W| ≤ 1024`, `|hend − W| ≤ 1024`,
>   `|kvDelta − N| ≤ 128` (memstore and real heap grow to W, no drop).
> - **V** (every rep, validity): cell conservation `Σ entries + (hend − s)/c = N` exactly, one entry count per file.
> - **U7** (relation): mean `max(h)` over the reps rises strictly with F: F1M-T1 < F4M-T1 < F16M-T1 < F128M-T1.
> - Recorded only: `max(h)/F`, `blocked`, per-flush heap spread, the T = 8 sub-F flushes, `Total` heap delta, `writeMs`.

"""
AM['**B2h. Controls.**'] = """> **A5 (2026-12-08, stage-4 audit, before run 1) — B2g rows, reading → verdict** (applied by `analyze_unit.py`).
> Confirmed — caps: every band of A4 holds in all 15 reps (row 1). Refuted: a U1/U3 value above CEIL (row 2); U2
> lower bound missed with no U1 violation (row 3, the check does not trigger flushes); U7 fails (row 5, usage does not
> follow F); **(added)** `kvDelta > (hend − s)/c + 128` (the counter is capped but the real heap holds more cells).
> Not confirmed: more than one sub-F flush in a T = 1 rep (row 4: a trigger other than size, or the race below), a
> U5 failure (row 6: the control flushed), V failing, `kvDelta` below the counter by more than 128, U1 lower bound
> missed, a missing, malformed or NA rep. **Race, traced (not "another trigger"):** `onUpdate` reads `h ≥ F`
> (`MasterRegionFlusherAndCompactor.java:254-256`) while a flush is still counted, then takes `flushLock` in
> `requestFlush` (`:260-271`) after `flushLoop` has cleared `flushRequest` (`:230-238`); one extra flush then starts
> below F. With one writer the window is a few instructions, hence the allowance of one per T = 1 rep.

"""
AM['**B3b. Knobs**'] = """> **A6 (2026-12-08, stage-4 audit, before run 1) — B3a environment.** No build in the case: the node's built
> distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` (environment.md §3) is copied to `$R/hbase` (`$R` = the run
> folder `/mydata/jingsong-s4-hbase/<stem>-run1`), never modified. One conf dir and one set of data dirs per arm under
> `$R/cluster/<phase>/<arm>/` (`root`, `wal`, `tmp`, `zk`, `logs`, `pids`), which also replaces the wipe step of B3e.
> `start-hbase.sh`/`stop-hbase.sh` would ssh to localhost, which fails on these nodes: each daemon is started with
> `hbase-daemon.sh --config <conf> start zookeeper|master|regionserver` and stopped with
> `hbase --config <conf> master stop --shutDownCluster` and `hbase-daemon.sh stop zookeeper`, waiting for each JVM pid
> to exit (measure-lib `wait-exit`). The B3a `hbase-env.sh` values are exported by the script (`hbase-env.sh` stays as
> shipped): `HBASE_HEAPSIZE=1g`, `HBASE_MANAGES_ZK=true`, `HBASE_LOG_DIR`/`HBASE_PID_DIR` per arm,
> `HBASE_MASTER_OPTS="-Xms1g -Xmx1g -XX:NativeMemoryTracking=summary"` plus a GC log, and **`HBASE_OPTS=-XX:+UseG1GC`**
> (with `HBASE_OPTS` unset `bin/hbase` adds CMS on JDK 8, which conflicts with the as-filed G1 flag). Ports as filed
> (21891, 16100, 16110, 16120, 16130). Harness: `cluster-run.sh`, `chain.sh`, `create.rb`, `alter.rb`, `flushstore.rb`,
> `sampler.py`.

"""
AM['**B3d. Observables and instruments.**'] = """> **A7 (2026-12-08, stage-4 audit, before run 1; per-alter size from the pre-freeze instcheck) — B3b/B3c/B3e
> workload and procedure.**
> - Arms: F ∈ {8, 32, 128} MiB, two reps each (as filed), one boot each from empty dirs, in the order F8-r1, F32-r1,
>   F128-r1, F8-r2, F32-r2, F128-r2. Fixed knobs as filed, plus **`hbase.procedure.cleaner.evict.ttl` and
>   `hbase.procedure.cleaner.acked.evict.ttl` = 3600000** (`ProcedureExecutor.java:87-90`): completed
>   `ModifyTableProcedure`s, which hold both 256 KiB descriptors, then stay in memory for the whole arm, so their heap
>   grows monotonically in the window and is bounded by `R` (A8).
> - The B3c script is split: `create.rb` (`create 'capt'`, `create 'warm'`, and 2 discarded warm-up alters of `'warm'`
>   with 1 KiB metadata, lesson of order 7), then the baseline, then `alter.rb` (the 50 alters of `'capt'` with the
>   256 KiB value, as filed). `disable`/`drop` are left out (after the measured window; they change nothing measured).
> - Size: the pre-freeze instcheck (F = 8 MiB, 6 alters) wrote 38.8 MiB in total, ≈ 6.5 MiB per alter (as filed:
>   3–5 MiB), so W ≈ 300–350 MiB for 50 alters. The F = 128 MiB arm is therefore a control **above** its F (B3f row
>   3: one or two flushes at ≥ 128 MiB), not "W < F".
> - **Forced flush (added):** after the workload: wait 10 s, live heap E1, `Admin.flushMasterStore()` (`flushstore.rb`;
>   `HMaster.flushMasterStore` → `MasterRegion.flush(true)`, `HMaster.java:4350-4360`), wait 3 s, live heap E2. The
>   heap of that flush, `h_forced`, is the memstore at the end, so **W = Σ workload flush heaps + h_forced** exactly (as
>   filed: "the final memstore, which is flushed at stop"). Then listings, stop (A6), leftovers check, log extract.

"""
AM['**B3e. Procedure.**'] = """> **A8 (2026-12-08, stage-4 audit, before run 1) — B3d instruments.**
> - (1) Operand per flush: the exact byte value of `Finished flush of dataSize ~…/<b>, heapSize ~…/<bytes>` for the
>   master region's encoded name (`HRegion.java:3099-3104`). Workload flushes = those before the master's
>   `Force flush master local region.` line; the first after it = `h_forced`; later (close) recorded only. The
>   `Flushing … heapSize=` line (2-decimal MB, resolution ≈ 10 KB) is recorded only. `m` = max(workload flush heaps,
>   `h_forced`) = the operand's peak at flush start.
> - (3) Master heap: measure-lib (`jvm.py version` recorded in `harness/measure-lib.version`) **`live-heap`** (jcmd
>   `GC.run` + `GC.run_finalization` + `GC.class_histogram` Total; exact live bytes at the GC) for B (after `create.rb`),
>   E1 and E2; during the alters `sampler.py` takes `live_heap(finalize=False)` every 2 s (one full GC + histogram per
>   sample, ≈ 0.3 s: perturbation, a full GC of the master every 2 s, accepted) → **P = max(samples) − B**, and
>   **R = E2 − B** (non-memstore heap that grew during the arm: retained completed procedures, new store-file readers,
>   MSLAB pool chunks of the small cells). Replaces the 10 s `jcmd | tail -1` loop and `jstat` (the GC log is kept,
>   recorded only). No JMX agent is started (`live-heap` needs only jcmd).
> - MSLAB: the procedure cells (≈ 0.5 MiB) are larger than `hbase.hregion.memstore.mslab.max.allocation` (256 KiB,
>   `MemStoreLAB.java:58`) and are not copied into chunks (`Segment.java:157-169`), so they are freed after each flush:
>   the master's live heap follows the memstore rather than a chunk-pool high-water mark (instcheck: live
>   `KeyValue` 2 → 16 → 2 across flushes). The bands below use this.
> - (2) disk listings, (4) `RegionTooBusyException`/abort counts and E1 − E2: recorded only (abort is a validity check).
> - Allowance for non-memstore heap that changes inside an arm: `R` + 16 MiB (objects pending finalization in samples
>   taken without finalization, 7.2 MB in order 3; chores and metrics).

"""
AM['**B4. Risks and cleanup.**'] = """> **A9 (2026-12-08, stage-4 audit, before run 1) — B3f frozen bands and B3g rows** (the B3f "expected" values are
> recorded only). Script: `analyze_cluster.py` (frozen with this file). Per arm, with `CEIL = 4F + 1 MiB` (one alter's
> largest cell is ≈ 0.5 MiB):
> - **Validity:** `Constructor flushSize=F` in the master log; no abort line; ≥ 80 % of the samples readable;
>   **W ≥ 64 MiB** (else B3g row 7, Not confirmed).
> - **C2** (W > F): every workload flush heap ≤ CEIL and `h_forced` ≤ CEIL; at most one workload flush heap < F (the
>   race of A5).
> - **C3** (W > F): `n_w ≥ 1` and `⌊(W − h_forced)/CEIL⌋ ≤ n_w ≤ ⌊(W − h_forced)/F⌋ + 1`.
> - **C5** (F = 8 and 32 MiB, real heap): `P ≤ 4F + 1 MiB + R + 16 MiB`.
> - **C4′/C5c′** (F = 128 MiB with W > F, the control): `m ≥ F` and `P ≥ 0.75 F` (the same workload moves memstore and
>   live heap to the cap; the 2 s sampling allowance is ≤ 25 %). If W ≤ F instead: **C4** `n_w = 0` and `h_forced = W`,
>   **C5c** `P ≥ 0.75 W`.
> - Relations over the rep means: **C6** `m(8) < m(32) < m(128)`; **C7** `P(8) < P(128)` and `P(32) < P(128)`.
>   `P(8)` vs `P(32)`: recorded only (their difference is within the allowance).
> - Rows (B3g): all hold → Confirmed — caps (row 1). Refuted: a C2 upper violation (row 3, the ceiling did not bind),
>   `n_w = 0` at F = 8 or 32 MiB (row 5), C6 or C7 failing (row 2: usage does not follow F), **(added)** C5 failing
>   (the operand is capped but the master's live heap is not). Not confirmed: validity failing (row 7, or row 8 for an
>   abort), more than one sub-F flush (row 4, a control failed), C3 count off, C4/C5c failing, missing or NA data.

"""


def main():
    p = sys.argv[1]
    s = open(p).read()
    for anchor, text in AM.items():
        assert s.count(anchor) == 1, anchor
        s = s.replace(anchor, text + anchor)
    open(p, 'w').write(s)


if __name__ == '__main__':
    main()
