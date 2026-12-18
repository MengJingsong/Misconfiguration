# B20 at the shipped default heap (A11 batch B, W1) — results

| Field | Value |
|---|---|
| Case | **B20** (OC-504), verified test arm **T**: one `CREATE INDEX` on a table of many small partitions plus one wide partition; the legacy index build sizes its page from the table-wide mean row and copies the whole wide partition into one `ImmutableBTreePartition` — [case file](../../cases/indexing_target_page_size--table-mean-page-on-wide-partition/indexing_target_page_size--table-mean-page-on-wide-partition.md) |
| Node | `pc89` (2 × E5-2667 v2, 32 CPUs, 125.8 GiB, `/dev/shm` 63 GiB, `/mydata` one spinning disk: 28 MB/s write, 118 MB/s cold read), OpenJDK 11.0.33.1 (JRE; JDK 8 `jcmd`) |
| Date | 2026-12-18; design frozen 01:37:52 EST; prep 01:31–02:54; runs 02:54–03:13 EST; lock `jingsong-a11 B20` (untouched) |
| Budget resolved | heap **31,744 MiB** (`MaxHeapSize=33285996544`, `InitialHeapSize` same), direct **15,872 MiB** (`MaxDirectMemorySize=16642998272`), G1, `G1HeapRegionSize=16777216`, `ParallelGCThreads`/`ConcGCThreads` 32 — every run's [`vmflags.txt`](run/D-T-1/vmflags.txt); command line `-Xms31744M -Xmx31744M -XX:MaxDirectMemorySize=15872M` written by `cassandra-env.sh` ([`cmdline.txt`](run/D-T-1/cmdline.txt); `MAX_HEAP_SIZE`, `HEAP_NEWSIZE`, `MAX_DIRECT_MEMORY_SIZE` unset); `system.log` `Heap size: 31.000GiB/31.000GiB` ([`run.meta`](run/D-T-1/run.meta)) |
| D-T | **3/3 `OutOfMemoryError: Java heap space` in the index build at trigger + 234.0 / 244.5 / 78.7 s**; holder 3,956 × 7 MiB values = 29.04 GB (87 % of the heap) in D-T-1's dump, one `ImmutableBTreePartition` |
| D-C | **0/1 OOM**: build complete in 283.2 s, `Calculated page size 4`, max post-GC heap 105 MiB |
| Category | **yes** ([`run/category.json`](run/category.json)) — with a changed data shape (owner ruling 2026-12-18); **at the verified data shape (1 MiB rows) B20 is "no OOM by its own bound"** at this heap (page ≤ 10,000 × 1 MiB = 0.315 × heap; [DESIGN §3.2](DESIGN.FROZEN.md)) |
| Frozen design | [`DESIGN.FROZEN.md`](DESIGN.FROZEN.md), sha256 of `DESIGN.md` at freeze `b39eeb6ca0bade9361b8b1afeb2e6cb2d10bd24703d7d171f978beb66646ff75` ([`run/design.sha256`](run/design.sha256)) |

Full run data: `pc89:/mydata/jingsong-oom/a11-B20/runs/<run>/` (`logs/` with gzipped `gc.log*`, `classhisto.log*`,
`system.log`, `debug.log`; `stdout.log`, `heap.csv`, `cstats.log`, `result.txt`, `summary.txt`, `verdict.json`).
Excerpts here in [`run/<run>/`](run/) (`excerpt.sh`), the sequence log [`run/seq.log`](run/seq.log), prep evidence
[`run/prep/`](run/prep/), the instcheck [`run/IC-T/`](run/IC-T/), [`run/IC-C/`](run/IC-C/), [`run/prep-IC/`](run/prep-IC/).

## Data shape and load (the changes, DESIGN §3)

Owner ruling 2026-12-18 (A11 batch B item 4): the client-chosen data shape may change within shipped limits so the
shipped heap can be reached. Exactly these changed (prep evidence [`run/prep/prep.log`](run/prep/prep.log)):

| Item | Stage 2 T2 (2 GiB) | Here (31,744 MiB) | Read back |
|---|---|---|---|
| wide row value R | 1,048,576 B | **7,340,032 B** (non-humongous under 16 MiB G1 regions; < 16 MiB mutation/frame limits) | writer logs: 8,858 rows sent, 0 errors ([`prep.log`](run/prep/prep.log)) |
| wide rows n | 4,000 | **8,858** = ⌈4,194,424,040 × 31,744/2,048 / 7,340,062⌉ (page 65.02 GB = **1.953 × heap**, T2's own P/H) | `sstablemetadata` `totalRows` 4,429 + 4,429 ([`meta-T-nb-1/2`](run/prep/meta-T-nb-1-big-Data.txt)) |
| small partitions S | 1,000,000 | **26,500,000** = 1.32 × S_min (stage 2's margin) | `totalRows` 26,500,000 ([`meta-T-nb-3`](run/prep/meta-T-nb-3-big-Data.txt)), 0 write errors |
| wide key | `pk = 0` (after 66.0 % of the small partitions) | **`pk = −1066`**, after **245,949** of 26,500,000 (0.928 %) | [`rank.txt`](run/prep/rank.txt) |
| layout | W (one sstable, major-compacted) + S | W as **2 fragments** of 4,429 rows (32,655,933,664 / …667 B, same inodes in both sets) + S one sstable (2,241,199,014 B) | [`prep.log`](run/prep/prep.log) |
| offline K | K_T = 6,618, K_C = 32 | **K_T = 10,000** (meanPartitionSize 2,888.26 B, meanCells 1; predicted 2,888) ≥ n = 8,858 → **GATE PASS**; **K_C = 4** (predicted 4) | [`kcalc-T.txt`](run/prep/kcalc-T.txt), [`kcalc-C.txt`](run/prep/kcalc-C.txt) |
| cap per lifetime | 480 s | **7,440 s** (× 15.5) — not reached | — |

## Per-run results

Order as frozen: D-T-1, D-C-1, D-T-2, D-T-3 ([`run/seq.log`](run/seq.log)); every run from a fresh clone of its pristine set
and a fresh JVM; none INVALID, none re-run. Readings from each run's `verdict.json`, `summary.txt`, `result.txt` unless named.

| | D-T-1 | D-C-1 | D-T-2 | D-T-3 |
|---|---|---|---|---|
| trigger (EST) | 02:55:42 | 03:01:11 | ≈ 03:06:50 | ≈ 03:12:20 |
| set / options | T, shipped dump | C, TRACE | T, `-XX:-HeapDumpOnOutOfMemoryError` | T, same |
| budget check, compaction at trigger, trigger rc | OK, 0 active, 0 | OK, 0, 0 | OK, 0, 0 | OK, 0, 0 |
| live heap before the trigger (class histogram total) | 74.4 MiB | 74.2 MiB | 74.4 MiB | 74.4 MiB |
| **endpoint** (`verdict.py`) | **heap_OOM at t + 234.0 s** | **completed at t + 283.2 s** | **heap_OOM at t + 244.5 s** | **heap_OOM at t + 78.7 s** |
| first error ([`stdout-oom.txt`](run/D-T-1/stdout-oom.txt)) | `java.lang.OutOfMemoryError: Java heap space`, dump 29,260,179,917 B in 22.9 s, `kill -9` | none | `# java.lang.OutOfMemoryError: Java heap space`, `kill -9` | same |
| heap growth after the trigger (`heap.csv`) | ≈ 0.18 GB/s to 30.4 GiB used at t + 186 s | ≤ 16 GiB used (young), post-GC ≤ 105 MiB | ≈ 0.18 GB/s to 28.2 GiB at t + 189 s | ≈ 1 GB/s to 27.2 GiB at t + 52 s |
| last Full GCs (MiB of 31,744) | 27,842 → 27,826 | — (0 Full GCs after the trigger) | 27,821 → 27,805 | 27,860 → 27,844 |
| last class histogram (`classhisto-last.txt`) | after Full GC: total 27,837 MiB, `byte[]` 27,717 MiB (99.6 %) | before the trigger only (74 MiB) | `byte[]` 27,703 MiB (99.6 %) | `byte[]` 27,731 MiB (99.6 %) |
| holder (frozen rule ≥ 0.6 × H) | **confirmed, hprof**: `A11 byte[7340032]` **3,956 arrays = 29.04 GB** | — | **confirmed, class histogram** | **confirmed, class histogram** |
| STW share (`gcwin.py`, retained GC log) | max60 21 %, 73 Full GCs, 12 s paused (log retains uptime 255–306 s only) | 0 % | 17 %, 68 Full, 10 s (retains 262–288 s) | 16 %, 47 Full, 9 s (whole run) |
| GC pauses ≥ 200 ms over the whole lifetime (`GCInspector`, `system.log`) | 16, 36.9 s in total, max 11.6 s | 1, 0.4 s | 23, 33.8 s, max 8.1 s | 27, 16.7 s, max 2.9 s |
| K | offline 10,000 | TRACE **4** `(3.6904729268E10/4768/4768/7740085.836409396)` | offline 10,000 | offline 10,000 |
| useful work | — | `ck = 1` → **1** | — | — |
| RssAnon max | 33,356 MiB | 33,254 MiB | 33,355 MiB | 33,328 MiB |

**Initiating failure (V5), D-T-1 dump** ([`hprofhist.txt`](run/D-T-1/hprofhist.txt), [`hprofstacks.txt`](run/D-T-1/hprofstacks.txt);
dump parsed on the node, then deleted). Total shallow 27,858 MiB; **3,956 `byte[7340032]` = 27,692 MiB (99.4 % of the live
dump, 87.2 % of the heap)** — the wide partition's first 3,956 of 8,858 rows (44.7 % of the page; predicted 3,700–3,960);
**one `ImmutableBTreePartition`**; the rest is the index memtable and key cache for the 245,949 small partitions built
before the wide key (250,680 `BTreeRow`, 245,977 `KeyCacheKey`, 246,714 `BufferClustering`, ≈ 0.1 GiB). The only stack
with `SecondaryIndexManager` (thread serial 61, 47 frames): `ByteArrayAccessor.read(ByteArrayAccessor.java:102)` ←
`AbstractType.read:599` ← `Cell$Serializer.deserialize:339` ← `UnfilteredSerializer.readSimpleColumn:652` ← … ←
`ImmutableBTreePartition.create:114/97/66` ← **`SecondaryIndexManager.indexPartition:1066`** ←
**`CollatedViewIndexBuilder.build:82`** — stage 2's chain (`case.md:500-506`); this dump has no `OutOfMemoryError.<init>`
frame on top (stage 2's had), the allocating frame is the same `new byte[]` at `ByteArrayAccessor.java:102`. No VM-limit
line in any run. `Index build of t_ck complete` never logged in D-T ([`log-lines.txt`](run/D-T-1/log-lines.txt)).

**D-C-1** ([`run/D-C-1/`](run/D-C-1/)): the same two W fragments (same inodes) without the small partitions; the running
node computed `Calculated page size 4`, the build read the whole 65.0 GB partition in 2,215 pages and completed in 283.2 s,
`ck = 1` → 1; no Full GC after the trigger, max post-GC heap 105 MiB (live baseline 74 MiB). Reading the 65 GB partition
through the same builder is not itself an OOM; the skew is.

**Why D-T-3 was 3 × faster.** The page bytes come from the 61 GiB of W on a disk that reads 118 MB/s cold; D-T-1 and
D-T-2 filled the heap at ≈ 0.18 GB/s (read-bound), D-T-3 at ≈ 1 GB/s because D-T-2 had just read the same first 29 GB into
the page cache (125.8 GiB RAM − 33 GiB victim). D-T-1's 29 GB dump on tmpfs and D-C-1's full 65 GB read evicted it
before D-T-1/D-T-2. The endpoint and the holder are the same; only the time to fill the heap differs.

## V-items at this budget

| Item | Met? | Evidence |
|---|---|---|
| V1 repetition (3 clean starts) | **yes, 3/3** | D-T-1..3 `verdict.json`: heap_OOM at t + 234.0, 244.5, 78.7 s; each from a fresh clone and JVM ([`run/seq.log`](run/seq.log)) |
| V2 matched control (single run) | **yes, 0/1** | D-C-1: same node, build, budget, schema, statement, the same W inodes; only the skew absent; build complete, K = 4, post-GC ≤ 105 MiB |
| V3 measurement (U independent of K) | **yes** | U: 3,956 values of 7 MiB = 29.04 GB in D-T-1's dump against the 32 MiB page target (≈ 865 ×), class histograms at the last Full GC 27.7 GiB `byte[]` in D-T-2/3, GC log 27.8 GiB live after back-to-back Full GCs; K: offline `kcalc.py` 10,000 (T) and 4 (C), D-C's TRACE 4 from the running node |
| V5 initiating failure | **yes** | first error `java.lang.OutOfMemoryError: Java heap space` 3/3 (`stdout-oom.txt`); D-T-1's throwing stack in `SecondaryIndexManager.indexPartition:1066` ← `CollatedViewIndexBuilder.build:82`; dump holder = the page's 7 MiB values; histograms for D-T-2/3 |
| V6 default constraints | **yes** | `run.meta` `config:` lines: `concurrent_index_builders` 2, `default_secondary_index` legacy_local_table, `secondary_indexes_enabled` true, `memtable_heap_space` unset (→ `Global memtable on-heap threshold … 7936MiB`), `memtable_allocation_type` heap_buffers, `key_cache_size` unset, `column_index_size` unset, `partition_size_fail_threshold` / `column_value_size_fail_threshold` null, `commitlog_segment_size` 32MiB, `native_transport_max_frame_size` 16MiB, `auto_snapshot` true; page target and 10,000-row ceiling hard-coded; `yaml.diff` = the five directory lines; `durable_writes` true in both pristine sets (the loader-only settings of §5 never reached an arm) |
| V7 acceptable budget | **yes** | the shipped default itself: 31,744 MiB / 15,872 MiB resolved by `cassandra-env.sh` (G1 branch); no container limit (`jvmpy-proc-pre.json`: `memory.max` max, `oom_kill` 0) |

V4 (intervention) was not part of this re-run (brief: D-T and D-C only).

## What differs from stage 2's reading at the lower budget

- **Same endpoint, same holder, same stack**; stage 2 at 2 GiB (`ms0640`, aarch64): OOM 3/3 at 174.6–178.8 s with
  1,665–1,668 values of 1 MiB live (81 % of the heap); here 3/3 at 78.7–244.5 s with 3,956 values of 7 MiB (87 %). The
  page needed a new data shape: **at the verified 1 MiB rows the 10,000-row ceiling caps a page at 0.315 × the shipped heap,
  so the verified shape cannot OOM here (no OOM by its own bound)**; with 7 MiB rows the same code path holds 1.95 × the heap
  per page.
- The heap fills to **87.7 %** of 31,744 MiB by G1's count (last Full GCs 27.8 GiB) before the OOM, not ≈ 95 % as at 2 GiB:
  two 7 MiB values fill a 16 MiB region to 14 MiB, so the heap runs out of regions while G1 counts 12.5 % less used.
  The design predicted ≥ 30,500 MiB here — a wrong band (region packing not counted); it is not a verdict input.
- Time to OOM depends on where the page is read from (disk 118 MB/s vs page cache), not on GC: STW stayed ≤ 21 % over
  any retained 60 s window (stage 2: 13–35 %), no service-loss window.
- Predictions (DESIGN §4) inside their bands: endpoint 3/3, time 60–900 s, arrays 3,700–3,960 (3,956), class histogram
  `byte[]` ≥ 26 GiB, STW ≤ 60 %, K_T 10,000 and K_C 4, D-C build 3–15 min (4.7) with post-GC ≤ baseline + 1 GiB. Missed:
  the last-Full-GC band (above).

## Deviations and limits

- **Data preparation, before the freeze:** a first wide load with a 48 GiB loader and `memtable_heap_space: 40GiB` flushed
  for `MEMTABLE_LIMIT` at ≈ 4,100 rows (the pool counts ≈ 1.33 × the value bytes; [`run/aborted/PREP-W-1-flush.txt`](run/aborted/PREP-W-1-flush.txt));
  aborted, nothing kept; loader 56 GiB / `56GiB` (DESIGN §5, frozen with it).
- **Data preparation, after the freeze, before any run (no reading existed):** the first small load (16 writer processes,
  each holding every result object) exhausted the node's memory; the kernel OOM killer killed the 56 GiB loader JVM
  (`Out of memory: Killed process 265368 (java)`, [`run/aborted/small-1-dmesg.txt`](run/aborted/small-1-dmesg.txt)) and
  pc89 did not answer ssh for ≈ 10 min. `writer.py` now streams results in chunks of 100,000 (`results_generator=True`) and
  `prep.sh` runs 8 processes and re-clones `work/` from `pristine-C`; the small load was redone in 10 min with 0 errors.
  Both are prep tools (load rate and client memory), not analysis scripts; hashes at freeze [`run/harness-local.sha256`](run/harness-local.sha256),
  as run [`run/harness-asrun.sha256`](run/harness-asrun.sha256) (only `prep.sh` and `writer.py` differ). Not an owner call (no reading existed).
- **GC log retention:** the shipped `-Xlog:gc…:filecount=10,filesize=10485760` with `heap*=trace` rotated away the start of
  D-T-1's and D-T-2's GC logs (retained: the last 51 s and 26 s before the end). Their service-loss check therefore rests on
  the retained window plus two complete sources: the 2-s `GC.heap_info` sampler never paused more than 12.3 s (D-T-1, at
  t + 231 s) / 2.7 s (D-T-2), and all GC pauses ≥ 200 ms in `system.log` (`GCInspector`) sum to 36.9 s / 33.8 s over the whole
  lifetimes — fewer than the 54 s a 60 s window of ≥ 90 % would need. D-T-3's GC log is complete (max60 16 %). The endpoint
  rule does not depend on this (an OOM line comes first).
- `classhisto.log` rotates too (UL default 5 × 20 MB); the current file holds the last histograms, which is what
  `classhisto.py` reads; its `histograms=` count is of the retained part only.
- The design's §8.1 header says "01:45 EST"; the sha256 was taken at 01:37:52 EST (`run/design.sha256`, shell clock).
- `clone.sh` (stage 2's, unchanged) hard-links every `ks/t` Data.db ≥ 1 GB, so S (2.24 GB) was hard-linked as well as the W
  fragments; no lifetime compacted or rewrote a base sstable (3 sstables, below STCS `min_threshold`; `cstats-pre.txt` 0 active).
- Node `pc89` (x86_64, 32 CPUs) instead of stage 2's `ms0640` (aarch64, 8 CPUs); jar sha256 `c9caf71d…` is pc89's build of
  the same pinned source. W as 2 fragments instead of one major-compacted sstable (pc89's 28 MB/s disk).
- Instrument added to every arm: `-Xlog:classhisto*=trace` (a heap walk at each Full GC only; D-C had none after the trigger).
  D-T-2/3 ran without the heap dump (as stage 2's T4-2/3). `measure-lib/jvm.py` used for `proc` and `leftovers` only.
- A session keeper (`ssh pc89 sleep`) stayed open during the work because logind's `RemoveIPC` deletes a user's `/dev/shm`
  files when the user's last session closes (DESIGN §5); closed at the end.
- No band, script, cap or mapping changed after a reading; no owner call; no re-run; no extra arm.

## Analysis scripts

Known answers before the freeze: [`run/kat-prefreeze.txt`](run/kat-prefreeze.txt) (37/37 on the node),
[`run/kat-prefreeze-local.txt`](run/kat-prefreeze-local.txt) (37/37), [`run/kat-hprof-prefreeze.txt`](run/kat-hprof-prefreeze.txt)
(real JDK 11 dump: 20 × `byte[7340032]` found; truncated dump 0; stack; class-histogram log); real instcheck at the
default budget [`run/IC-T/`](run/IC-T/), [`run/IC-C/`](run/IC-C/) (valid, `completed`, flags 31,744 / 15,872 MiB, K_C TRACE
4). Table: [DESIGN §8.1](DESIGN.FROZEN.md). Stage 2 originals and their hashes: [`harness/stage2-orig/`](harness/stage2-orig/),
[`harness/stage2-orig.sha256`](harness/stage2-orig.sha256).

## Lessons

1. A page bounded by a row ceiling caps the reachable heap at ceiling × row size: check that product against the shipped
   heap before re-running a verified shape (here 10,000 × 1 MiB = 0.315 × 31 GiB → "no OOM by own bound" at the verified
   shape; 7 MiB rows reach it).
2. On a spinning-disk node, size data preparation by disk writes, not by row counts: 65 GB took 2 × 20 min to flush at
   28 MB/s; `durable_writes = false` during the load and explicit flushes into ≤ 3 fragments avoided a further 130 GB of
   commit-log and compaction I/O.
3. A client that keeps every result of a 26.5 M-row `execute_concurrent` run in memory can take the node down (OOM killer
   on the loader JVM, ssh unreachable for 10 min): stream results (`results_generator=True`) and chunk.
4. G1's "used" after Full GC stops at ≈ 87.5 % of the heap when the holder is two 7 MiB arrays per 16 MiB region; predict
   region occupancy, not bytes, for values near ½ region.
5. The shipped GC-log rotation (10 × 10 MiB at `heap*=trace`) keeps only the last ≈ 30–50 s of a 31 GiB OOM run; keep an
   independent pause record (`GCInspector` lines, the sampler cadence) for the service-loss check.
6. pc89: `RemoveIPC=yes` deletes `/dev/shm` files between ssh sessions; hold one session open while dumps live there.

## Node state

Nothing running on `pc89` (no Cassandra JVM, client, sampler or keeper; ports free; `jvm.py leftovers` clean,
[`run/leftovers-final.txt`](run/leftovers-final.txt)). `/dev/shm/a11-B20` removed (D-T-1's dump deleted after parsing).
Run folder `pc89:/mydata/jingsong-oom/a11-B20/` trimmed to **79 MB** (distribution copy `tree/`, `pristine-C`, `pristine-T`,
the instcheck sets, `work/`, all sstables and the dump deleted; logs > 1 MB gzipped); kept: `runs/<run>/` (logs, readings),
`runs/prep-*`, `runs/aborted/`, `harness/`, `conf-pristine/`. `/mydata/s4/NODE-LOCK` untouched.
