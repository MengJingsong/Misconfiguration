# R22 at the shipped default heap (A17, W1) — results

| Field | Value |
|---|---|
| Case | **R22** (retry of R17 / U11), verified test arm **T**: forced RangeTombstoneList copy thrash on one hot partition + 12 MiB local writes queued in MutationStage — [case file](../../cases/range-tombstone-list--forced-thrash-queues-large-local-writes/range-tombstone-list--forced-thrash-queues-large-local-writes.md) |
| Node | `pc89` (`node2.jason92-330682`, 2 × E5-2667 v2, 32 CPUs, 125.8 GiB, `/dev/shm` 63 GiB), OpenJDK 11.0.33.1 (JRE; JDK 8 `jcmd`/`javac`) |
| Date | 2026-12-10, 00:11–01:09 EST (runs); lock `jingsong-a17 R22` (untouched) |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize=33285996544`, `InitialHeapSize` same), direct **15,872 MiB** (`MaxDirectMemorySize=16642998272`), G1, 16 MiB regions (1,984), `ParallelGCThreads`/`ConcGCThreads` 32 — every run's [`vmflags.txt`](run/D-T-1/vmflags.txt); [`cmdline.txt`](run/D-T-1/cmdline.txt) `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` (`driver.log`: `MAX_HEAP_SIZE=<unset> HEAP_NEWSIZE=<unset>`) |
| D-T | **3/3 Java heap OOM at W+518, 507, 524 s** (MutationStage local-write backlog: 1,755–1,763 queued 12 MiB blob arrays, 20.6 GiB) |
| D-C | **0/1 OOM**: alive for W_CI = 655 s, backlog 0, STW60 0.002 |
| Category | **yes** ([`run/category.json`](run/category.json)) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 of `DESIGN.md` at freeze `6305185e017889ef99a61d0c9c7113734e13cbade7c0ae6bd3bd59c6ad949124` ([`run/design.sha256`](run/design.sha256)) |

Full run data: `pc89:/mydata/jingsong-oom/a17-R22/<run>/` (`logs/` with `driver.log, poll.log, hot*.csv, blob*.csv,
gc.log*, system.log, debug.log, stdout.txt, rss.log, shm.log`, `hist/` with `L0.txt`, `L1.txt`, `hprof-hist.txt`).
Excerpts here in [`run/<run>/`](run/) (`analysis.json` from stage 2's `analyze.py`, `verdict.json` from the frozen
`verdict.py`, poll/client series every 10 s, GC excerpt, histograms, OOM lines). Sequence log [`run/seq.log`](run/seq.log).

## Per-run results

Order as frozen: D-T-1, D-T-2, D-T-3, then D-C-1 (W_CI needs the D-T times, DESIGN §3.1/§4). Every run from fresh run and
data directories and a fresh JVM, one Cassandra JVM at a time; no run was INVALID, none re-run. Readings from each run's
`verdict.json` / `analysis.json` unless named.

| | D-T-1 | D-T-2 | D-T-3 | D-C-1 |
|---|---|---|---|---|
| W start (EST) | 00:16:14 | 00:29:32 | 00:44:10 | 00:57:27 |
| F: tombstones / partitions / K / B per tombstone / s | 2,461,000 / 1 / 1,252.7 MB / 509.0 / 198 | same / 110 | same / 200 | 3,852,000 / 1,000 / 1,250.2 MB / 324.6 / 87 |
| entry W+40 (MutationStage active / pending) | 32 / 662 | 32 / 689 | 32 / 610 | 0 / 0 |
| active mean after W+30 | 32.0 | 32.0 | 32.0 | 0.2 |
| λ_h (hot issued/s over W) / μ_h (applied/s to the last JMX sample) | 12.1 / 1.51 | 12.5 / 1.53 | 12.2 / 1.51 | 16.2 / 16.2 |
| blob issued/s over W / applied/s | 3.65 / 0.40 | 3.70 / 0.39 | 3.66 / 0.42 | 3.99 / 4.00 |
| blob slots capped (of 4/s) | 189 (min 7–8 only) | 165 | 190 | 0 |
| backlog at W+60 / 180 / 300 / 420 s (queued 12 MiB writes) | 207 / 630 / 1,059 / 1,520 | 212 / 642 / 1,060 / 1,512 | 203 / 617 / 1,044 / 1,492 | 0 / 0 / 0 / 0 |
| backlog peak (last JMX sample W+s) | 1,739 (502) | 1,757 (502) | 1,739 (520) | 0 |
| backlog slope first 180 s (MiB/s of 16 MiB regions) | 55.6 | 56.1 | 54.5 | 0 |
| hot ok / server timeout / error | 28 / 6,608 / 51 | 22 / 6,700 / 50 | 28 / 6,716 / 50 | 10,594 / 0 / 0 (p99 2.4 ms) |
| MutationStage pending max; NTR active max | 7,454; 103 | 7,593; 102 | 7,591; 94 | 1; — |
| commit log max | 3,072 MiB | 2,976 MiB | 3,296 MiB | 8,416 MiB (cap) |
| `r22.rt` switches | 0 | 0 | 0 | 5 × `COMMITLOG_DIRTY` from W+128 s (as predicted; harmless in C) |
| G1 pauses / Full GCs in W | 1,381 / 182 | 1,342 / 174 | 1,377 / 185 | 15 / 0 |
| heap after the last 5 Full GCs (MiB of 31,744) | 31,310–31,358 | 31,070–31,214 | 31,422–31,454 | — (max after a pause 5,033) |
| humongous regions max (of 1,984) | 1,937 | 1,938 | 1,937 | 1,334 (memtable blobs, freed) |
| STW share max over 60 s / whole W | 0.915 / 0.405 | 0.923 / 0.406 | 0.940 / 0.403 | 0.002 / 0.001 |
| RssAnon max | 33,847 MiB | 34,150 MiB | 33,816 MiB | 33,530 MiB |
| **endpoint** (`verdict.py`) | **heap_OOM at W+518 s** | **heap_OOM at W+507 s** | **heap_OOM at W+524 s** | `protective_flush` = alive, no OOM, 655 s (C's flush switches) |
| heap dump (then scanned and deleted) | 33.66 GB in 29.2 s | 33.55 GB in 32.3 s | 33.79 GB in 29.9 s | none |

OOM time = the dump file's first appearance (1 s polling, `driver.log`); the GC-log gap gives W+517.5 / 515.8 s for D-T-1/2
(D-T-3's GC log has no ≥ 10 s gap). The node then died at W+551 / 544 / 556 s (dump, then the shipped `kill -9`).

**Initiating failure (V5).** Each D-T `stdout.txt` holds `java.lang.OutOfMemoryError: Java heap space`, `Dumping heap to
/dev/shm/r22a/dump-D-T-<n>/…`, `Heap dump file created [… bytes in … secs]` ([`run/D-T-1/oom-stdout.txt`](run/D-T-1/oom-stdout.txt)),
then the JVM is gone. HotSpot names no thread for the first OOM (as in stage 2). In D-T-2 a second OOM was logged before
the kill ([`run/D-T-2/oom-system-log.txt`](run/D-T-2/oom-system-log.txt)): `ERROR [MutationStage-9] … OutOfMemoryError:
Java heap space at Arrays.copyOf ← RangeTombstoneList.copy:111 ← MutableDeletionInfo.mutableCopy ←
BTreePartitionUpdater.merge:120 ← AtomicBTreePartition$Updater.tryUpdateData:184 ← … ← StorageProxy$4.runMayThrow:1682 ←
StorageProxy$LocalMutationRunnable$1.runMayThrow:2651 ← StorageProxy$HintRunnable.run:2721` — a MutationStage writer
copying the hot partition's RTL (D1) while applying an expired local write re-submitted as a hint runnable (D3's path),
the same trace 3-b recorded at 15,872 MiB.

**Dump histograms at failure** (`hprofhist.py`, stage 2's, shallow bytes; [`run/D-T-1/hprof-hist.txt`](run/D-T-1/hprof-hist.txt),
[`D-T-2`](run/D-T-2/hprof-hist.txt), [`D-T-3`](run/D-T-3/hprof-hist.txt)):

| | D-T-1 | D-T-2 | D-T-3 | L0 before W (`jcmd`, D-T-1) |
|---|---|---|---|---|
| total | 31,090 MiB | 30,985 MiB | 31,174 MiB | 702 MiB |
| `byte[]` ≥ 12,000,000 B (12 MiB blob values) | **1,761 arrays, 21,132 MiB** | **1,755, 21,060 MiB** | **1,763, 21,156 MiB** | — |
| `int[]` ≥ 1 M elements (G1 humongous-tail fillers) | 1,836, 7,655 MiB | 1,832, 7,609 MiB | 1,844, 7,686 MiB | — |
| `ClusteringBound[]` + `long[]` (RTL arrays: D2 + in-flight D1 copies) | 817 + 723 = 1,540 MiB | 817 + 714 = 1,531 MiB | 855 + 733 = 1,588 MiB | small |
| `Mutation` = `PartitionUpdate` = `StorageProxy$4` = `WriteResponseHandler` (queued local writes) | 7,557 | 7,643 | 7,626 | 0 |
| `StorageProxy$LocalMutationRunnable$1` (expired writes re-submitted) | 2,548 | 1,985 | 1,353 | 0 |

≈ 1,760 × 16 MiB = 27.5 GiB of the 31 GiB heap are regions of 12 MiB blob values (20.6 GiB of bytes + 7.5 GiB of
humongous-tail filler); ≤ ≈ 120 of them are the live blob memtable (`K_blob` max 1,440 MiB counted), the rest (≈ 1,640,
matching the poller's backlog of 1,739–1,757) are queued writes. D3 is the dominant holder; D1/D2 arrays 1.5–1.6 GiB present.

**D-C-1** ([`run/D-C-1/`](run/D-C-1/)): the same K₀, streams, caps and bursts with the hot statements over 1,000
partitions (≤ 3,852 tombstones each). Both streams applied as offered (hot 16.2/s, blobs 4.0/s, 0 timeouts, blob p99
≤ 209 ms), MutationStage pending ≤ 1, backlog 0 at every 60 s step, no Full GC, STW60 0.002, live heap 5 s after W
2,567 MiB (`hist-L1.txt`; of which `byte[]` 1,889 MiB = the blob memtable). tmpfs free never below 24 GiB (`shm-every10s.txt`),
so the storage safety stop did not act. `verdict.py` labels the run `protective_flush` because `r22.rt` was switched for
`COMMITLOG_DIRTY` (predicted in DESIGN §4, "recorded, harmless in C"); the category rule counts it as "not OOM".

**W_CI** = min(1,800, max(600, ⌈1.25 × 524⌉), 1,100) = **655 s** ([`run/wci.txt`](run/wci.txt)), so the storage cap of
DESIGN §3.2 did not bind and D-C ran longer than the slowest D-T's 524 s.

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition (3 clean starts) | **yes, 3/3** | D-T-1..3 `verdict.json`: heap_OOM at W+518, 507, 524 s; fresh directories and JVM each ([`run/seq.log`](run/seq.log)) |
| V2 matched control (single run here) | **yes, 0/1** | D-C-1: alive 655 s (≥ 1.25 × the slowest D-T), backlog 0, STW60 0.002, live 2.5 GiB; the same streams at the same budget |
| V3 measurement (U independent of K) | **yes** | D3 has no counter; U = blobs issued − applied (poller) = 1,739–1,757 queued at the last JMX sample, slope 54.5–56.1 MiB/s of regions; physically 1,755–1,763 `byte[12 MiB]` (20.6 GiB) + 1,832–1,844 tail fillers and 7,557–7,643 queued `Mutation`s in the dumps; GC-log humongous regions 1,937–1,938 of 1,984 |
| V5 initiating failure | **yes** (first thread not recorded) | `stdout.txt` banner + dump + `kill -9` per run; D-T-2's `MutationStage-9` OOM trace in `RangeTombstoneList.copy` on a re-submitted local write; GC log: back-to-back Full GCs with 31.1–31.5 GiB left |
| V6 default constraints | **yes** | `settings.json` per run: `concurrent_writes` 32, growth factor 1.5, `memtable_heap_space` 7936MiB (heap/4), cleanup 0.33333334, `commitlog_total_space` 8192MiB, `max_mutation_size` 16384KiB, NTR 128, in-flight heap/10 and heap/40, `write_request_timeout` 2000ms, hints on, `enforce_native_deadline_for_hints` false; `conf.diff` = ports, names, directories, JMX port, GC log line |
| V7 acceptable budget | **yes** | the shipped default itself: 31,744 MiB heap / 15,872 MiB direct resolved by `cassandra-env.sh` (G1 branch); no container memory limit (`jvmpy-proc-W0.json`: `memory.max` max, `oom_kill` 0) |

V4 (intervention) was not part of this re-run (brief: D-T and D-C only).

## What differs from stage 2's reading at the lower budget

- **Same endpoint, about the same time, twice the queue.** Stage 2 at 15,872 MiB (`pc72`): OOM 3/3 at W+446–580 s
  with 885–891 queued 12 MiB arrays. Here at 31,744 MiB (`pc89`): OOM 3/3 at **W+507–524 s** with 1,755–1,763. The larger
  heap did not delay the OOM because the hot partition is twice as large (n₀ 2.46 M vs 1.23 M, since K₀ ∝ heap): the
  thrashing stage applied only **1.51–1.53** hot writes/s (stage 2: 2.0–3.8) and **0.39–0.42** blobs/s (0.9–1.1), so ≈ 90 %
  of the blob stream queued, and the blob client kept its full 4/s for 6–7 minutes (capped slots only in the last ≈ 1.5
  minutes; stage 2's 84 slots filled after 3–4 minutes). Backlog slope 54.5–56.1 MiB/s vs 41–43 MiB/s.
- **The commit-log race the design flagged did not come close:** 3.0–3.3 GiB at OOM (stage 2 5.6–6.3 GiB), because the
  thrash applies fewer blobs at the larger n₀; the 8 GiB cap (not heap-scaled) would have needed ≈ 2.5 × more applies.
- **Predictions (DESIGN §4):** μ_h, blob applies, slope, humongous regions, dump counts all inside their ranges. The OOM
  time (507–524 s) is inside the "arrivals held 4/s" band (410–620 s) but below the "with stage 2's late slowdown" band
  (650–1,400 s, central 900 s): the slowdown that cut stage 2's arrivals did not happen until the last 1.5 minutes.
- **D-C at 31,744 MiB** behaved as stage 2's C (no stall, backlog 0, STW ≤ 0.5 %); C's fill reached K₀ with 3.85 M
  tombstones at 324.6 B each (stage 2: 1.47 M at 424.6 B) — the matched quantity, K₀, was met.

## Deviations and limits

- Node `pc89` (stage 2: `pc72`): faster CPU model (E5-2667 v2 = R17's `pc96`), 32 vs 40 CPUs, so `ParallelGCThreads`/
  `ConcGCThreads` resolve to 32 (stage 2: 40); the node is pinned to the same 8 CPUs (24–31) as stage 2.
- JDK 8 `jcmd`/`javac` with the JDK 11 JRE (DESIGN §3); `measure-lib/jvm.py` used for `proc` and `leftovers` only
  (snapshot/direct/live-heap refuse a JRE); heap readings from the poller, GC log and histograms.
- Added instruments only (dump-file time, `shm.log`, `jvm.py proc`); D-T-2's last poll row had `-1` (JMX refused) for the
  dropped-mutation and timeout counters (its `dropped_mut_delta`/`wr_timeouts_delta` read −1; not used).
- No dump kept (each scanned on the node with `hprofhist.py`, then deleted; `hprof-hist.txt` kept).
- Harness changes from stage 2 (before the freeze, listed in DESIGN §3, §7.1): `run.sh`, `seq.sh`, `excerpt.sh` (paths,
  budget, caps, instruments); new `verdict.py`, `kat.py`, `kat-hprof.sh`, `KAHprof.java`. `client.py`, `Poll.java`,
  `analyze.py`, `hprofhist.py` byte-identical to the case folder's ([`harness/stage2-orig.sha256`](harness/stage2-orig.sha256)).
- No script, band, cap or mapping changed after a reading; no owner call; no re-run; no extra arm.

## Analysis scripts

Known answers before the freeze: [`run/kat-prefreeze.txt`](run/kat-prefreeze.txt) (27/27, node),
[`run/kat-prefreeze-local.txt`](run/kat-prefreeze-local.txt), [`run/kat-hprof-prefreeze.txt`](run/kat-hprof-prefreeze.txt)
(3/3), real instcheck [`run/IC_pre/`](run/IC_pre/) (valid, `none` at 60 s, entry 32/648). Hashes of the harness as run:
[`run/harness.sha256`](run/harness.sha256) (node copy identical at freeze).

## Lessons

1. For a holder whose stall source grows with the heap-scaled fill (here K₀ ∝ heap), a larger default heap does not
   delay the OOM: the stall deepens as the headroom grows. Read the heap dependence of the stall, not only of the queue.
2. Trace the README's "at 15,872 MiB" to its arm: for R22 it was the verified T arm, run with an exported
   `MAX_HEAP_SIZE=15872M`; the G1 default branch of `cassandra-env.sh` had never been exercised.
3. Size the storage of a scaled control before the run: C's 48 MiB/s blob intake fills the 63 GiB tmpfs in ≈ 20 min and
   `pc89`'s `/mydata` disk writes only ≈ 33 MB/s, so the cap had to be written into the design (it did not bind).
4. A 3-column `rss.log` silently dropped `analyze.py`'s RssAnon reading in the instcheck; keep added instruments in
   their own files so frozen parsers keep working.

## Node state

Nothing running on `pc89` (no Cassandra JVM, client, poller or sampler; ports 7710/7711/9742/7799 free;
`jvm.py leftovers` clean, [`run/leftovers-final.txt`](run/leftovers-final.txt)). `/dev/shm` empty (`r22a` removed). Run
folder `pc89:/mydata/jingsong-oom/a17-R22/` trimmed to **31 MB** (distribution copy, poller classes, data, commit logs,
sstables and all three dumps deleted); kept: per-run `logs/` and `hist/`, `excerpts/`, `h/` (harness), `seq.log`.
`/mydata/s4/NODE-LOCK` untouched.
