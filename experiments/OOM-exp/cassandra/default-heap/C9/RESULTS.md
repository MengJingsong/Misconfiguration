# C9 at the shipped default budget (A11 batch A1, W1) — results

| Field | Value |
|---|---|
| Case | **C9** — `compressed_read_ahead_buffer_size`: one 256 KiB direct read-ahead buffer per sstable per range-read command (convergence by multiplicity, direct endpoint); verified test arm **T2** — [case file](../../cases/compressed_read_ahead_buffer_size--range-read-scanner-per-sstable/compressed_read_ahead_buffer_size--range-read-scanner-per-sstable.md) |
| Node | `pc34` (`node0.jason92-331069`, 2 × E5-2660 v3, 40 CPUs, 2 NUMA nodes, 251 GiB, `/mydata` HDD), OpenJDK 11.0.33.1 (full JDK: `jcmd`, `javac`); node `taskset -c 0-19`, client/sampler 20–31 as stage 2 |
| Date | 2026-12-17, runs 10:46–11:18 EST (golden 09:40–10:40, instcheck 10:42, freeze 10:44); lock `jingsong-a11 C9` (untouched) |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize=33285996544`, `InitialHeapSize` same), direct **15,872 MiB** (`MaxDirectMemorySize=16642998272`), G1, `ParallelGCThreads`/`ConcGCThreads` 40 — every run's [`vmflags.txt`](run/DT-1/vmflags.txt); `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`jvmargs.txt`](run/DT-1/jvmargs.txt)); launch environment without `MAX_HEAP_SIZE`/`HEAP_NEWSIZE`/`MAX_DIRECT_MEMORY_SIZE` ([`launch-env.txt`](run/DT-1/launch-env.txt)) |
| D-T | **3/3 `OutOfMemoryError: Direct buffer memory`** on a ReadStage thread in the scanner-opening loop of `PartitionRangeReadCommand.queryStorage`, first OOM at load+29.1 / 11.8 / 12.0 s; D1 (read-ahead buffers) 14,904 MiB = 59,618 × 256 KiB = 94 % of the limit in each run |
| D-C | **0/1**: alive to the 1,395 s cap, direct peak 4,423 MiB (27.9 % of the limit), 510 pages, 0 errors, STW60 0.0014 |
| Category | **yes** ([`run/verdict.txt`](run/verdict.txt)) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 of `DESIGN.md` at freeze `4efc9cb2003276e918cc51e7c4e07e0c4ee95b181a3594fd19077b27275874f0` ([`run/design.sha256`](run/design.sha256)) |

Full run data: `pc34:/mydata/jingsong-oom/a11-C9/runs/<run>/` (`system.log`, `debug.log`, `gc.log*`, `samples.csv`,
`rss.csv` gzipped when > 200 kB; `client/w*.csv`, `session.log`, `notes.txt`, `vmflags.txt`, `c9a.json`, `summary.txt`).
Excerpts here in [`run/<run>/`](run/) (per-run `c9a.json`, `summary.txt`, `d1.txt`, `first-oom.txt`, holder histogram
lines, last 15 s and 1 s samples, GC pause tail, flags, yaml diff); golden data facts in [`run/golden/`](run/golden/);
queue log [`run/queue.log`](run/queue.log).

## Load as frozen (DESIGN §4)

N = ⌈2,000 × 15,872 / 2,048⌉ = **15,500 sstables** (T2's demand/limit margin 8.33 kept: 60 + 32 × 15,500 × 272 KiB =
131,810 MiB = 8.30 × D), C = 40 (D-T) / 1 (D-C), fetch 1,000; caps D-T 2,325 s, D-C 1,395 s (stage 2's 300 / 180 s × 7.75).
The golden data set: 15,500 rounds × 1,000 rows + one JMX flush each, built in 3,519 s; `nodetool tablestats` SSTable
count 15,500, 15,500 `Data.db` of 322,253–322,923 B (median 322,622), `sstablemetadata` of three sstables spans the ring
(first token ≈ −9.2e18, last ≈ +9.2e18), 5.4 GB ([`run/golden/`](run/golden/)). Every run passed the gate:
`LiveSSTableCount` = 15,500 at start, `c9.t` pending compactions 0, budget flags exact, every worker sent its first
request ([`run/<run>/notes.txt`](run/DT-1/notes.txt), `c9a.json` `problems: []`). No run was INVALID, none re-run.

## Per-run results

Order as frozen: DT-1, DC-1, DT-2, DT-3 (`c9d.py queue`, [`run/queue.log`](run/queue.log)). Every run from a fresh `cp -a`
of the golden into a fresh instance directory and a fresh JVM, one Cassandra JVM at a time. Readings from each run's
`c9a.json` / `d1.txt` / `summary.txt` unless named. Times from load start (client `go`).

| | DT-1 | DC-1 | DT-2 | DT-3 |
|---|---|---|---|---|
| load start (EST) / node up after | 10:46:26 / 71 s | 10:49:11 / 80 s | 11:14:43 / 79 s | 11:17:10 / 79 s |
| B0 (10 s idle): direct MemoryUsed / Count / chunk-cache pool | 52.1 MiB / 97 / 16 MiB | same | same | same |
| direct peak (MemoryUsed) / at | **15,872 MiB = 100 % of D** / +27.4 s | 4,423 MiB = 27.9 % / +15.1 s | **15,872 MiB** / +6.2 s | **15,872 MiB** / +6.4 s |
| D1 at peak = ΔMemoryUsed − Δpool (`c9_d1.py`) | 14,904 MiB = 59,618 × 256 KiB | 3,875 MiB = 15,501 × 256 KiB | 14,904 MiB = 59,618 × 256 KiB | 14,904 MiB = 59,618 × 256 KiB |
| chunk-cache pool at peak (size / overflow) | 931 / 419 MiB | 512 / 0 MiB | 931 / 419 MiB | 931 / 419 MiB |
| ΔCount at peak (D1 buffers + pool-overflow chunks) | 86,555 | 15,566 | 86,561 | 86,559 |
| ReadStage active / pending at peak | 31 / 0 (32 max) | 1 / 0 | 32 / 8 | 32 / 8 |
| D1 buffers per executing command at peak (D1 / 32) | ≈ 1,863 of 15,500 | 15,501 (one command) | ≈ 1,863 | ≈ 1,863 |
| **first OOM** (`system.log`) | **+29.1 s, ReadStage-51**, `Direct buffer memory` at `ThreadLocalReadAheadBuffer.getBlock:84` ← … ← `SSTableScanner.<init>:78` ← `PartitionRangeReadCommand.queryStorage:340` (class `NIO-RAB`) | none in 1,395 s | **+11.8 s, ReadStage-47**, `Direct buffer memory` at `BufferPool.allocate:238` ← `BufferManagingRebufferer.<init>:45` ← `CompressedChunkReader.instantiateRebufferer:95` ← … ← `SSTableScanner.<init>:78` ← `PartitionRangeReadCommand.queryStorage:340` (class `NIO-OTHER(counts)`: D1 0.93 × D at the last sample) | **+12.0 s, ReadStage-49**, same stack as DT-2 (`NIO-OTHER(counts)`, D1 0.92 × D) |
| histogram printed on the OOM: `BigTableScanner` / `ThreadLocalReadAheadBuffer$Block` / `DirectByteBuffer` | 59,633 / 63,699 / 123,761 | — | 59,619 / 61,547 / 123,707 | 59,619 / 61,677 / 123,706 |
| heap after the histogram's full GC (`Heap Inspection Initiated GC`, `gc.log`) | 719 → **331 MiB** of 31,744 | (after-GC max in the window 306 MiB) | 303 → **271 MiB** | 311 → **271 MiB** |
| GC pauses between load start and the first OOM / STW share over 60 s | 0 / — (window < 60 s) | 3 young (66–84 ms) / **0.0014** | 0 / — | 0 / — |
| forced heap OOM (`Force heap space OutOfMemoryError in the presence of`) / JVM gone | +33.2 s / **+38.1 s** | — (alive at the cap) | +17.9 s / **+21.9 s** | +17.6 s / **+22.5 s** |
| client | 0 pages; 80 ReadTimeout, 40 `NoHostAvailable` (first error +16.7 s) | **510 pages, 0 errors**, page median 2,887 ms, p99 3,435 ms | 0 pages; 39 ReadTimeout, 1 ReadFailure, 80 `NoHostAvailable` (first +12.0 s) | 0 pages; 39 ReadTimeout, 1 ReadFailure, 40 `NoHostAvailable` (first +11.9 s) |
| kernel oom-kill lines (`journalctl -k`) | 0 | 0 | 0 | 0 |
| **outcome** (`verdict.py`) | **OOM** | **NONE** (no service loss) | **OOM** | **OOM** |

Sources: [`run/DT-1/c9a.json`](run/DT-1/c9a.json), [`run/DT-1/first-oom.txt`](run/DT-1/first-oom.txt),
[`run/DT-1/histogram-holder-lines.txt`](run/DT-1/histogram-holder-lines.txt), [`run/DT-1/d1.txt`](run/DT-1/d1.txt),
[`run/DT-1/gc-pauses-tail.txt`](run/DT-1/gc-pauses-tail.txt), [`run/DT-1/summary.txt`](run/DT-1/summary.txt), and the same files
under `run/DT-2/`, `run/DT-3/`, `run/DC-1/` (DC-1 also [`direct-end.json`](run/DC-1/direct-end.json): 575 MB direct at the
cap, i.e. the pool and B0 only, every scanner buffer released); kernel counts `run/<run>/kernel-oom-count.txt`.
The forced-heap-OOM times are the `JVMStabilityInspector.java:197` log lines minus load start (log clock UTC, node MST).
The heap reaching 9.3–25 GiB in the samples is that deliberate forced fill, not the workload.

**Initiating failure (V5).** In all three D-T runs the first error is `ERROR [ReadStage-NN] JVMStabilityInspector.java:70
- Exception in thread …` / `java.lang.OutOfMemoryError: Direct buffer memory` at `Bits.reserveMemory` ←
`ByteBuffer.allocateDirect`, inside the loop that opens one scanner per intersecting sstable before any merge
(`SSTableScanner.<init>:78` ← `BigTableReader.partitionIterator` ← `PartitionRangeReadCommand.queryStorage:340` ←
`ReadCommand.executeLocally` ← `StorageProxy$LocalReadRunnable`). DT-1 failed at the claimed allocation itself
(`ThreadLocalReadAheadBuffer.getBlock:84`, the 256 KiB read-ahead buffer); DT-2 and DT-3 failed one call earlier in the same
scanner constructor, at the scanner's 16 KiB chunk taken from the chunk-cache `BufferPool`, which at this load overflows into
`allocateDirect` (`BufferPool.allocate:238`). Which of the two allocations of a scanner crosses the limit first is a race; at
the failure the direct memory is the read-ahead buffers either way (D1 = 14,904 MiB = 94 % of D; 59,619–59,633 live
`BigTableScanner` in the printed histogram = D1 / 256 KiB). Then Cassandra's forced heap OOM and the shipped
`-XX:OnOutOfMemoryError=kill -9 %p` (JVM gone 9–10 s after the first OOM line). No heap dump (disabled, DESIGN §3).

## V-items at this budget

| | Evidence |
|---|---|
| V1 Repetition | D-T 3/3 direct OOM from clean golden copies and fresh JVMs (DT-1/2/3) |
| V2 Matched control (single, brief) | DC-1: same build, budget, data (N = 15,500) and client with C = 1: no OOM in 1,395 s, peak 27.9 % of D, 510 pages, 0 errors |
| V3 Measurement | U(D1) from the JDK's own `java.nio` direct pool (`MemoryUsed` − chunk-cache pool `Size`, against the idle baseline): 14,904 MiB = 59,618 × 256 KiB at the D-T peaks; no Cassandra counter covers D1 (K = none); D2 from the pool's own counters (931 MiB, 419 MiB overflow); printed histogram 59,619–59,633 `BigTableScanner` |
| V5 Initiating failure | first error and stack above, thread named (ReadStage-51/47/49); histogram printed on the OOM showing the holder; kernel: no oom-kill |
| V6 Default constraints | yaml diff = the five directory keys ([`run/DT-1/yaml.diff`](run/DT-1/yaml.diff)); `compressed_read_ahead_buffer_size` 256 KiB, `concurrent_reads` 32, `file_cache_size` → 512 MiB and `networking_cache_size` → 128 MiB at this heap ("Global buffer pool limit is 512.000MiB for chunk-cache and 128.000MiB for networking", [`run/IC-1/startup-lines.txt`](run/IC-1/startup-lines.txt)), LZ4 16 KiB chunks |
| V7 Acceptable budget | the shipped default `cassandra-env.sh` resolves on this node (31,744 / 15,872 MiB, G1); the same on the 125 GiB nodes |
| V4 Intervention | not re-run at this budget (not part of the A11 arms); stage 2's I2 (`0KiB`) stands at its budget |

**CPU-derived defaults.** Cassandra's CPU-derived values follow the JVM's `availableProcessors` = 20 (taskset 0–19, as on
pc99): `concurrent_compactors` 2, `memtable_flush_writers` 2, `SSTableBatchOpen` 20, `MAX_CONCURRENT_RANGE_REQUESTS` 200
(DESIGN §3). `concurrent_reads` (32, the A cap) is a constant and the pool sizes are heap-derived caps, so nothing in the
claimed path differs from stage 2's node. The one CPU-derived value that differs is the GC thread count:
`cassandra-env.sh` sets `ParallelGCThreads` = `ConcGCThreads` = the `/proc/cpuinfo` count = 40 on pc34 (32 on pc99); no GC
pause occurred between load start and the OOM in any D-T run, so it did not enter the result.

## What differs from stage 2's readings at the lower budgets

- **The OOM holds at the shipped default** once N is scaled with the direct limit: 3/3 at 15,872 MiB direct, where stage 2
  had only T16 (16,384 MiB direct, N = 2,000) and it survived while touching the limit. At N = 2,000 the shipped limit is a
  boundary (demand 1.07 × D, paper check); at N = 15,500 (8.30 × D, T2's margin) it fails in 12–29 s, about as fast as T2
  (6–17 s) and T8 (17–33 s).
- **First-OOM site:** stage 2's 10/10 OOM runs failed at `ThreadLocalReadAheadBuffer.getBlock`; here 1/3 did, and 2/3 failed at
  the scanner's 16 KiB chunk in the same scanner constructor. Reason: at N = 15,500 the 32 commands' ≈ 1,863 scanners each
  ask the chunk-cache pool for 32 × 1,863 × 16 KiB ≈ 931 MiB, above its 512 MiB cap, so the pool overflows into
  `allocateDirect` (419 MiB) and both allocations of a scanner race for the last bytes of D (stage 2's T8 had no overflow).
  The frozen rule counts the other-stack OOM because D1 was ≥ 0.8 × D; the holder is the same.
- **Per-command share at the limit:** ≈ 1,863 read-ahead buffers per executing command (T2 ≈ 220, T8 ≈ 927), each command
  12 % of the way through its 15,500 sstables: the limit is the sum over the 32 commands, as in stage 2.
- **The heap plays no part:** 271–331 MiB live after the histogram's full GC at failure, of 31,744 MiB; no GC pause in any
  D-T window before the OOM. The 31 GiB heap changes nothing in the mechanism; only the direct limit (heap/2) moved.
- **Control margin:** one scan at a time holds 27.9 % of D (stage 2's K1: 51 %), so the control is further from the limit
  than in stage 2.

## Deviations, not readings, and notes

- **Golden attempt 1 aborted** (no reading): built on the HDD it ran at 2.3 sstables/s (per-flush fsyncs) and was stopped at
  ≈ 180 sstables; the golden was rebuilt with its instance on tmpfs (DESIGN §3), [`run/golden-disk-attempt1.out`](run/golden-disk-attempt1.out).
  The runs read the golden copy on `/mydata` as stage 2 did.
- **`-XX:-HeapDumpOnOutOfMemoryError`** (DESIGN §3): acts only after the first OOM; no dump written, none to delete.
- **Instcheck IC-1** (C = 1, 30 s, before the freeze; not a reading): 31,408 open fds and 16,072 maps with 15,500 sstables
  open, trace `Executing seq scan across 15500 sstables` ([`run/IC-1/`](run/IC-1/)).
- **Prediction check (frozen §5):** OOM within ≈ 10–90 s — 11.8–29.1 s; MemoryUsed ≥ 0.98 × D — 1.00; `BigTableScanner`
  55,000–65,000 — 59,619–59,633; heap after GC < 3 GiB — 271–331 MiB; D-C ≈ 28 % — 27.9 %, pages 2–4 s — median 2.9 s. Missed:
  ΔCount 58,000–62,000 predicted, 86,555–86,561 read, because ΔCount also counts the 16 KiB pool-overflow chunks the design did
  not price (D1 alone = 59,618 buffers, inside the band); and the predicted `getBlock` first stack held in 1/3 (above).
- Client and sampler on the same host (CPUs 20–31), node on 0–19, single node, RF 1, as stage 2.

## Lessons

1. For a multiplicity case the load that scales with the budget is the multiplicand the attacker controls (here N), not the
   client count; keeping the verified arm's demand/limit margin (N × 7.75) gave a clean 3/3 where the unscaled N sits at the
   boundary.
2. At large N the scanner's 16 KiB chunk-cache allocation overflows the 512 MiB pool and can be the allocation that throws:
   an endpoint rule that names only the claimed frame would have scored 2/3 as "other stack"; the D1 ≥ 0.8 × D fallback
   (from stage 2's outcome table) kept the reading on the measured holder.
3. A 15,500-sstable golden needs ≈ 1 h at 4.4 sstables/s even on tmpfs; per-flush fsyncs on an HDD make it 2–3× slower.
4. measure-lib `jvm.py` (`snapshot`, `direct`, `leftovers`) works against a Cassandra 5.0.9 JVM on a full JDK 11 node (pc34);
   its first Cassandra use.
5. Waiting on node logs with `grep -E '…|Error'` matches `OutOfMemoryError` in the JVM argument line; match exact markers.

## Node state at the end

Nothing of this case running on pc34: no Cassandra JVM, client or sampler; nothing listening on 9042/7199/7000;
no `c9a11-*` user scope; `/dev/shm` empty (`jvm.py leftovers` lists only another worker's `tail -F … old-branches/runs/summary.txt`
+ `grep` pair, running since 2026-12-12, not touched). Run folder `pc34:/mydata/jingsong-oom/a11-C9/` trimmed to **22 MB**
(distribution copy, 5.4 GB golden and instance directories deleted; large logs gzipped). Lock file untouched.
