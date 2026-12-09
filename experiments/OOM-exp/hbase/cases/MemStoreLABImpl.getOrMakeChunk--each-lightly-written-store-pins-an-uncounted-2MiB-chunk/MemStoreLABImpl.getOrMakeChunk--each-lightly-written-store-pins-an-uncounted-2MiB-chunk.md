# S8 — MemStoreLABImpl.getOrMakeChunk: every lightly written store pins a whole 2 MiB MSLAB chunk that no memstore limit charges, and nothing caps the number of stores on a RegionServer  <!-- file: hbase/cases/MemStoreLABImpl.getOrMakeChunk--each-lightly-written-store-pins-an-uncounted-2MiB-chunk/MemStoreLABImpl.getOrMakeChunk--each-lightly-written-store-pins-an-uncounted-2MiB-chunk.md -->

| Field | Value |
|---|---|
| Case ID | `S8` = `hbase:S8` (S = stacked combo case, per [`combo-playbook.md`](../../../combo-playbook.md): multiplicity of stores → accounting gap; README "ID prefixes"; number = wave-1 rank 8) |
| From | `hbase:OC-243` of the phase 1 OOM candidate list (triage 2026-12-08 rank 8, class S; wave-1 rank 8, approved 2026-12-09). The off-heap rows `hbase:OC-369`, `OC-382`, `OC-384`, `OC-388` sit in the same holder by owner ruling 7; their off-heap path is not tested (§1.2) |
| Phase-1 case file | [`hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md) (Jingsong, queue order 64; stage-4 result: true negative, "does not cap", §1.3) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, tag `8b357a8a`, commit `a1fad67`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | `pending` |
| Verdict | `pending` |
| Client type | careless — a table owner pre-splits an ordinary 3-family table and writes one small row per region with the stock Java client (a salted or round-robin key spread); every call is normal API use. At the shipped default heap the same shape needs ≈ 12,400–15,200 written stores on one RegionServer (≈ 4,100–5,100 regions of 3 families), far above the reference guide's "about 100 regions per RegionServer" advice but capped by no setting. A malicious client could reach the same store count with fewer regions and many families (not designed here) |

## Summary

- **Conclusion:** `pending` (stage 2).
- **Hypothesis under test (stage 1):** with the shipped defaults (MSLAB on, 2 MiB chunks, `DefaultMemStore`), the first
  cell a store's active segment receives makes its `MemStoreLABImpl` take a whole 2,097,152-byte on-heap chunk
  (`MemStoreLABImpl.java:319-347` → `ChunkCreator.java:177-209` → `OnheapChunk.java:39-44`), held until that store is
  flushed. The memstore counters charge only the cell (index entry + `cell.heapSize()`, ≈ 130 B for a small cell,
  `Segment.java:301-361`), never the chunk, so the global memstore limit (0.4 × heap, `RegionServerAccounting.java:159-210`)
  and the per-region flush size never see it; the only bound on a lightly written store is the 1-hour periodic flush
  (`HRegion.java:2658-2692`). Nothing caps the number of stores (regions × families) on a RegionServer. So a table
  pre-split into R regions of 3 families, with one small Put per region, makes the RS hold 3R × 2 MiB of heap while its
  memstore counter reads a few MiB at most.
- **Predicted endpoint:** RegionServer **heap exit via `kill -9`** (`java.lang.OutOfMemoryError: Java heap space` or `GC
  overhead limit exceeded`, then the stock `-XX:OnOutOfMemoryError="kill -9 %p"`, `bin/hbase:894-897`), with no memstore
  flush before it. At a 2 GiB RS heap: after **774–970 written stores** (400 regions × 3 families pre-split, all 1,200
  stores written, ≈ 400 Puts of 3 × 46 B), within seconds of the write. At the shipped default heap (30.0 GiB on these
  nodes): after **12,413–15,185 written stores** (6,100 regions × 3 families, 18,300 written). Every region of the RS
  (all users' tables and `hbase:meta` in this one-RS deployment) goes offline.
- **Root cause claimed:** mixed (combo): multiplicity of an uncapped owner (stores, each holding one 2 MiB chunk) plus an
  accounting omission in the control that claims memstore memory (the global memstore limit counts cell bytes, not chunk
  capacity: U > C with K ≪ C). Prior art: **known** — HBASE-21436 (same holder and trigger, resolved *Incomplete*, not
  fixed) and **documented** as regions-per-server advice in the reference guide (§1.4); not a known-fixed bug, so not a
  positive control.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-243 | 2026-12-07 | `hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous` | autonomous | RegionServer: Every store whose memstore holds even one cell pins a whole 2 MiB MSLAB chunk. Memstore accounting counts only cell bytes plus object overhead, about 150 B for a small cell, not the chunk. So neither the global memstore limit nor the flush size sees the chunks. Light writes across N stores (regions × families) on one RS keep N × 2 MiB live for up to the 1-hour periodic flush. That is 4 GiB at 2,048 stores. [details](runs/p1-hbase-2026-12-08.md#oc-243) | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-243`), in short: holder = the active segment's MSLAB; the first cell makes
`getOrMakeChunk()` allocate a full C = 2,097,152-byte chunk, referenced through `chunks` and `chunkIdMap` until the
segment's LAB is closed after a flush; accounting adds `getCellLength` as data and index entry + `cell.heapSize()` as heap
(`FIXED_OVERHEAD + length` for a chunk-backed cell); the global guard and per-region trigger compare accounted sizes; the
only other bound is the 1-hour age flush; the data chunk pool does not bound the count (unpooled on-heap fallback);
retired chunks also waste up to 256 KiB of tail; "N = 2,048 … gives 4 GiB of chunks against about 300 KB counted";
during a flush a store briefly holds 2 chunks.

Triage (`runs/triage-2026-12-08.md`): §1 group 8 "RS MSLAB: each written store takes a whole 2 MiB chunk that memstore
accounting never charges (cells only); only the 1 h periodic flush frees an idle store's chunk: → OC-243; … (39 rows;
OC-369/382/384/388 are the off-heap-memstore variants, merged by owner ruling 7)"; §3 rank 8, class S, default-reachable
yes (`MemStoreLABImpl.java:318-345`, `ChunkCreator.java:177-207`, `Segment.java:346-361`, MSLAB on with 2 MiB chunks),
single node, RS, privilege "unauth. [table creator (pre-split) + writer]", client "careless (a table owner pre-splits into
many regions and writes lightly)", "Size: 2 MiB per store: about 1 GiB at 500 stores, 4 GiB at 2,000. Run: minutes. Heap
endpoint. Convergence (one bounded chunk per store × uncapped stores) stacked with an accounting bypass. It may be read as
documented (regions-per-RS sizing)". §4 notes: "Not a JIRA: OC-243's 2 MiB per store is probably in the reference guide's
regions-per-RS sizing"; merge note "OC-300/302 stress the tail waste with cells just over 256 KiB; OC-297 adds the LRU
overshoot as a second term"; ruling-7 note "OC-369/382/384/388 … the off-heap-memstore form of the same per-store chunk;
they add no in-scope path, and only the default-path representative is tested". Wave plan: "500–2,000 stores at 1–4 GiB;
≈ 15,000 at the default heap; pre-split table; 10–16 h; should start early on a 40-core node".

**Checked against the source (§2.1); corrections and additions to the row:**
- **The chunk is lazy, per segment.** A store that is open but never written holds no chunk: the MSLAB is created with
  each mutable segment (`SegmentFactory.java:79-81`, `AbstractMemStore.java:93`) and takes its first chunk only in
  `copyCellInto`/`copyBBECellInto` (`MemStoreLABImpl.java:157`, `:194`). The reference guide's "it's not even storing data
  yet" (§1.4) is out of date for 2.x: the count that matters is *written* stores. Open stores still cost a per-store and
  per-region object footprint (measured as the baseline B, §2.4).
- **The counter is slightly more than cells.** Each open store's mutable segment also charges its fixed `DEEP_OVERHEAD`
  (a few hundred bytes, `MutableSegment.java:40-50`), so K ≈ 0.3–0.5 KB per open store + ≈ 130 B per cell: still
  < 0.1 % of the limit in every arm (§2.4).
- **The data chunk pool is on at defaults** (`hbase.hregion.memstore.chunkpool.maxsize` = 1.0, `MemStoreLAB.java:62-65`;
  pool created in `HRegionServer.java:1804-1825`): the first ⌊0.4 × heap × 0.9 / 2 MiB⌋ chunks are pool chunks, the rest
  unpooled; both are 2 MiB on-heap arrays, so U does not depend on which (`ChunkCreator.java:189-203`, `:237-270`, `:482`).
- **No family-count or region-count limit exists** (§2.2 row G9), and **no heap-occupancy action**: the
  `HeapMemoryManager` chore only logs a WARN above 95 % occupancy when the tuner is off (`HeapMemoryManager.java:276-316`).

### 1.2 Duplicates and what this design covers

| Row(s) | Holder and trigger | Covered here |
|---|---|---|
| `OC-243` | on-heap MSLAB chunk per written store; many lightly written stores (regions × families) | **yes** (primary) |
| `OC-369`, `OC-382`, `OC-384`, `OC-388` | the same per-store chunk with the **off-heap** memstore on: past ⌊0.9·L / 2 MiB⌋ pooled direct chunks, further chunks are 2 MiB `OnheapChunk`s charged to the off-heap counter (`ChunkCreator.java:189-203`, `:241-245`; `MemStoreLABImpl.java:391-394`) | **holder yes, path no.** Their spill path needs `hbase.regionserver.offheap.global.memstore.size` = L > 0 (shipped 0, `hbase-default.xml:785-786`; `MemorySizeUtil.java:232-250`), a capacity constraint changed from its default, so it is out of scope (verification protocol, "Default constraints only"). At defaults their per-store chunk is exactly this case's holder. Recommendation (§2.9): keep them merged under ruling 7 as "adds no in-scope path"; they take this case's verdict for the shared holder |
| `OC-300`, `OC-302` | same holder; adds the retired-chunk tail (up to 256 KiB per chunk) for cells just under `max.allocation` | **no**: tail waste is bounded at ≈ 1.14 × the counted bytes (triage `OC-306` skip); this design writes one small cell per store |
| `OC-297` | same holder plus an LRU block-cache overshoot as a second term | **no**: the block cache stays empty in every arm (no HFile reads), so the endpoint is the chunk term alone (combo stage 2 not needed, §2.1) |
| the other 30 rows of triage group 8 | restate the per-store chunk from other keys' case files | yes (same holder and trigger) |

Stage 1 changes no Status in the repository; the coordinator marks `OC-243` `picked: hbase:S8`.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case** (`hbase.hregion.memstore.mslab.chunksize`, check
  [`Chunk.java:160`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Chunk.java#L160)
  `if (oldOffset + size > data.capacity())`), estimate `negative`: the check only keeps a slice inside a chunk that was
  already allocated in full at `init()`; on failure the MSLAB retires the chunk and takes another, with no bound, so the
  chunk size sets the step of MSLAB growth, not a cap. It notes the pool keeps up to `globalMemStoreSize × maxsize / C`
  chunks after flushes. It does not consider many stores.
- **Stage 4, order 64** (`pc91`, 2026-12-08/09; [results](../../../../capacity-enforcement-exp/hbase/stage4-runtime-verification/jingsong/results/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md)):
  **true negative**, unit and cluster tiers "Confirmed — does not cap". Relevant readings: 65.5 MB of cells held 66.1–67.1 MB
  of chunks at C = 64 KiB, 2 MiB, 8 MiB alike; a 16 MiB flush size bounded the same memory. **Finding 2** ("Idle chunks
  are invisible to memstore accounting"): at the idle baseline the 2 GiB RS held 3 chunks for 4,709 B of memstore data,
  and its live heap differed by 3 × C between arms (24.8 / 30.9 / 50.2 MB at 64 KiB / 2 MiB / 8 MiB); "With many regions,
  a large chunk size costs stores × C of heap on its own." Also: a single cell in (C−4, maxAlloc] loops chunks to an OOME
  (needs a raised `max.allocation`: the skipped `OC-242/245` group, not this case). Instrument lessons used in §2.6: the RS
  GC log must be per-pid (`hbase-daemon.sh` `cleanAfterRun` starts a `zkcli` JVM with the RS options that overwrote it),
  the RS should run with `HBASE_NO_REDIRECT_LOG=1` (the wrapper's "Killed" line overwrote the start of the `.out` holding
  the `OnOutOfMemoryError` report), and the RS `.log` appears only a moment after `hbase-daemon.sh start` (defect R1).
- **Stage 4, order 65** (`hbase.hregion.memstore.chunkpool.maxsize`, running on `pc72`): no results file when read
  (2026-12-09 ≈ 05:15 UTC); not waited for. The pool's maximum does not bound in-use chunks (§2.2 row G6), so its result
  cannot remove this endpoint; it may refine how many chunks stay pooled after a flush (relevant only to arm I2).

### 1.4 JIRA prior art and documentation (read-only; nothing posted)

Snapshot 2026-12-09 05:10–05:12 UTC, `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 2 s apart (3 s
used). Raw JSON in `jira/` here (`q1.json`–`q8.json`; issue files `<KEY>.json`).

| # | JQL (after `project = HBASE AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "MSLAB" AND text ~ "regions" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 16 | **HBASE-21436**; HBASE-18294, HBASE-17338, HBASE-16205, HBASE-19779 related; rest off point |
| q2 | `(summary ~ "MSLAB" OR summary ~ "MemStoreLAB" OR summary ~ "chunk pool") AND (text ~ "regions" OR text ~ "idle")` | 12 | none on point (leaks/releases: HBASE-19732, HBASE-16164, HBASE-27941, HBASE-18375; HBASE-27805 G1 fragmentation) |
| q3 | `text ~ "MSLAB" AND text ~ "2MB" AND text ~ "region"` | 18 | **HBASE-21436**, **HBASE-7630**, HBASE-5138 (ref-guide region-count discussion), HBASE-15513 (pool default) — related; HBASE-11165 (1M regions) related |
| q4 | `text ~ "\"many regions\"" AND (text ~ "OutOfMemoryError" OR summary ~ "OOM")` | 4 | **HBASE-21436**; HBASE-7092 (Invalid) off point |
| q5 | `text ~ "MemStoreLABImpl" AND text ~ "OutOfMemoryError"` | 4 | none on point |
| q6 | `text ~ "chunk" AND text ~ "memstore" AND text ~ "accounting" AND text ~ "heap"` | 20 | **HBASE-21436**; HBASE-16194, HBASE-17338, HBASE-15950 (accounting of cells, not chunks) related |
| q7 | `(text ~ "MSLAB" OR text ~ "MemStoreLAB") AND created >= 2019-01-01 AND (text ~ "flush" OR text ~ "OOM")` | 6 | none on point (HBASE-22929 leak, HBASE-30320 test-only unbounded off-pool chunks — related) |
| q8 | `summary ~ "chunk" AND (summary ~ "flush" OR summary ~ "account" OR summary ~ "regions")` | 2 | none |

Closest issues, read in full:
- **HBASE-21436** "Getting OOM frequently if hold many regions" (2018-11-05, **Resolved, Incomplete**, no fix version):
  "each RS has 3k regions and heap size of 4G … a lot of Chunk objects (counts as much as 1700) … The root cause is that
  global flush is triggered by size of all memstores, rather than size of all chunks. A chunk is always allocated for each
  region, even we only write a few data to the region." Comments: Allan Yang "when reclaim memory, we only count the size
  of memstore's data occupied. So none of the regions will be flushed until we reach OOM"; Vladimir Rodionov "I do not
  see anything worth of fixing here … 2MB per Region is the overhead customer must accept … 3K regions per RS is too high
  for 4GB heap"; Anoop Sam John "The 2 MB chunk size is configurable … As per the better accounting, I agree with Allan …
  we need a better accounting." Patch: a unit test only. **Exact** (same holder and trigger), **not fixed**.
- **HBASE-7630** "support large number of small regions" (Closed, Not A Problem, 2013): Stack lists "if mslab enabled, its
  at least a 2MB allocation each if an entry". **Related** (cost named, no OOM, no accounting).
- **HBASE-15513** (Fixed 2.0.0): turned the chunk pool on by default (`maxsize` 1.0); **related** (the pool retains idle
  chunks but does not bound in-use ones).
- **HBASE-27805** (Fixed 4.0.0-alpha-1, docs only): 2 MiB chunks become G1 humongous objects; **related** (fragmentation,
  not count; this deployment runs CMS).
- **HBASE-30320** (Fixed 2.6.8, test-only): `TestMemStoreLAB` OOM from "unbounded off-pool chunk allocation"; **related**.
- History after the tag: `git log rel/2.6.7..master` and `..branch-2` on `MemStoreLABImpl.java`, `ChunkCreator.java`,
  `Segment.java`, `RegionServerAccounting.java` show no change that charges chunk capacity (refactors, metrics, RefCnt
  only).

**Documented:** the reference guide (master, `hbase-website/.../architecture/regions.mdx`, "Why should I keep my Region
count low?", item 1): "MSLAB (MemStore-local allocation buffer) requires 2MB per MemStore (that's 2MB per family per
region). 1000 regions that have 2 families each is 3.9GB of heap used, and it's not even storing data yet. NB: the 2MB
value is configurable." with "Usually right around 100 regions per RegionServer has yielded the best results"; the
"Number of regions per RS - upper bound" formula (`operational-management/region-and-capacity.mdx`) sizes regions from
the memstore fraction and flush size and ignores chunks. The source copy `~/hbase-2.6.7` has no reference guide; the
`rel/2.6.7` tree has no `src/main/asciidoc`. Advice, not a control: no setting enforces it.

**Prior-art verdict: known (exact: HBASE-21436, resolved Incomplete, not fixed) and documented (reference guide, as
sizing advice).** Not a known-fixed bug, so the case is a real candidate, not a positive control. Stage 3-a repeats the
check on the verified mechanism and assigns the label (§2.9 question 1).

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **S — stacked combo**, combo-playbook stage 0 → stage 1 multiplicity (owners = written stores) → stage 3 accounting gap (chunk capacity uncharged); the stage-2 "stack" layer is not needed because stages 1 + 3 alone reach the heap; expected protocol classification **mixed**)

Path of one small Put on the default deployment (stock client → RS 16020, `simple` auth), for a store that holds no
chunk yet:

1. **Client and front door.** `Table.put(List<Put>)` groups Puts per server into one multi; each Put of 3 cells
   (families `a`, `b`, `c`) is ≈ 0.2 KB. The request is charged against `hbase.ipc.max.request.size` (256 MiB) and the
   1 GiB call queue in request bytes; the request buffer is a pooled `ByteBuff` released after the call. Not involved.
2. **Region.** `RSRpcServices.multi` → `HRegion.batchMutate` → `checkResources()` compares the region's accounted heap
   + off-heap size with `blockingMemStoreSize` = 4 × 128 MiB (`HRegion.java:942`, `:5106-5126`) → passes; WAL append
   (one small WALEdit, released after sync); `applyToMemStore` → `HStore.add(cell, memstoreAccounting)`
   (`HRegion.java:5169-5183`).
3. **Store.** `DefaultMemStore` (in-memory compaction ships `NONE`: `CompactingMemStore.java:56-57`, `HStore.java:362-393`)
   → `AbstractMemStore.doAdd` (`:156-171`) → `Segment.maybeCloneWithAllocator` (`Segment.java:157-170`) →
   `MemStoreLABImpl.copyCellInto` / `copyBBECellInto` (`MemStoreLABImpl.java:115-120`, `:147-175`, `:182-212`): the cell
   (46 B) is ≤ `maxAlloc` 256 KiB, so `getOrMakeChunk()` (`:319-347`) finds `currChunk` null and calls
   `chunkCreator.getChunk()` (`:335`).
4. **Chunk.** `ChunkCreator.getChunk(DATA_CHUNK, 2 MiB)` (`ChunkCreator.java:177-209`): the data pool hands out a new
   pooled chunk while `chunkCount < maxCount` (`:360-380`), else returns null and an **unpooled** chunk is created
   (`:201-203`, logged only at TRACE `:192-197`); either way `createChunk` builds an `OnheapChunk` (`:245`) registered in
   `chunkIdMap` (`:267`), and `chunk.init()` (`Chunk.java:109-124`) runs `ByteBuffer.allocate(2,097,152)`
   (`OnheapChunk.java:41`). The MSLAB keeps it as `currChunk` and in `chunks` (`MemStoreLABImpl.java:338-339`). The cell
   is copied into the first 46 B after the 4-byte header; ≈ 2,097,102 B of the chunk stay unused.
5. **Accounting (the gap).** `Segment.updateMetaInfo` (`Segment.java:307-336`) charges data `getCellLength` = 46 B and heap
   `heapSizeChange` = align(CSLM entry + `cell.heapSize()`) (`:346-361`; `MutableSegment.java:126-128`;
   `ByteBufferKeyValue.java:263-268`: `FIXED_OVERHEAD + length` for an array-backed chunk) ≈ 130 B. The chunk's 2 MiB is
   charged nowhere: not to the segment, region (`HRegion.java:1346-1348`) or `RegionServerAccounting`.
6. **Flush triggers that would free it, none of which fires:** the global marks compare the accounted heap size
   (`RegionServerAccounting.java:159-210`; on-heap branch `:163`, `:195`); the region trigger compares accounted heap +
   off-heap with 128 MiB (`HRegion.java:5225-5227`, `:8613-8615`); the periodic flusher (every 10 s,
   `HRegionServer.java:648`, `:2066-2101`, `:2375`) requests a flush only when the region's last flush (set to the open time,
   `HRegion.java:1069-1072`) and a store's oldest edit are both older than 1 h (`:2658-2692`, `:803-804`,
   `DEFAULT_CACHE_FLUSH_INTERVAL` `:1550`), plus a random 0–5 min delay; flush-per-changes needs 30 M edits (`:805`,
   `:2661-2666`); the WAL-count flush needs more than `maxLogs` rolled WALs (`AbstractFSWAL.java:383-389`, `:496`,
   `:695-720`), and the light writes are a few MB of WAL against a ≈ 32 MiB roll size.
7. **Release (not reached in the test arms):** a flush closes the snapshot segment's MSLAB (`MemStoreLABImpl.java:263-270`),
   `recycleChunks` (`:294-299`) → `ChunkCreator.putbackChunks` (`:594-622`): pooled chunks go back to the pool (kept while
   the pool holds < `maxCount`), unpooled ones leave `chunkIdMap` and are garbage.

**Multiplicity (combo stage 1).** One chunk per written store's active segment; stores = regions × families, all
independent owners on one RS. Nothing bounds their number: region count per RS, families per table and the pre-split
count are not capacity-checked (§2.2 G9). **Accounting gap (combo stage 3).** The control whose contract claims
memstore memory — the global memstore limit, 0.4 × heap, which HBase's heap model reserves for memstores beside 0.4 for
the block cache and ≥ 0.2 free (`HeapMemoryManager.java:233-255`, `hbase.regionserver.free.heap.min.memory.size`) —
counts ≈ 130 B per written store and ≈ 0.3–0.5 KB per open store, while the store holds 2 MiB. Prediction by the
protocol's measurement table: per written store U ≈ 2 MiB vs K ≈ 130 B; in aggregate U (chunks) > C (0.4 × heap) while
K ≤ 0.1 % of C → bypass by accounting omission, reached through multiplicity → **mixed**. No other pool is needed (block
cache empty), so combo stage 2 is not run (playbook: "Stop as soon as a stage reaches the endpoint").

**Every retained copy per written store** (counted before the freeze, Hadoop wave lesson): (a) the chunk array
`byte[2,097,152]` (2,097,168 B with header); (b) `OnheapChunk` + `HeapByteBuffer` + 2 `AtomicInteger`s (≈ 140 B); (c) the
`chunkIdMap` entry (`ConcurrentHashMap` node + `Integer`, ≈ 50 B) and the MSLAB `chunks` set entry
(`ConcurrentSkipListSet` node + `Integer`, ≈ 60 B); (d) the memstore cell object (`NoTagByteBufferChunkKeyValue`, ≈ 40 B)
and its skip-list node and index (≈ 60 B); (e) the WAL `SequenceIdAccounting` lowest-unflushed entry for the
(region, family) (≈ 100–150 B). Total u ≈ 2,097,650 B ≈ **2.0005 MiB**. **Transient** (garbage after the call): the
pooled request buffer, the `WALEdit` until sync, the response. **Per open store, written or not** (baseline, measured as
B): `HStore`, `DefaultMemStore`, `MutableSegment`, an empty `MemStoreLABImpl`, the store engine, compaction policy,
`CacheConfig`; per region `HRegion`, `HRegionFileSystem`, MVCC, locks, region metrics; plus `hbase:meta` rows for the
region (on this RS). **Not present in the test arms:** a flush snapshot's second chunk (no flush), idle pooled chunks
(no flush returns any), block-cache blocks (no HFile reads), tail waste (one 46 B cell per chunk).

### 2.2 Protection map (pinned source; resolved at heap H)

| Row | Allocation domain / control | Holder or counter | Contract (C, resolved) | Scope and multiplicity | At the limit | Covers D1? |
|---|---|---|---|---|---|---|
| **D1** | **MSLAB data chunk of a written store** (heap) | `OnheapChunk.data` = `byte[2,097,152]`, owned by the active segment's `MemStoreLABImpl` (`currChunk`, `chunks`) and `ChunkCreator.chunkIdMap`; allocated `OnheapChunk.java:41`; released on flush (`MemStoreLABImpl.java:263-299`, `ChunkCreator.java:594-622`) | none on the count; size per chunk 2 MiB (`MemStoreLAB.java:53-54`, `hbase-default.xml:780-781`) | one per written store (regions × families on the RS); uncapped (G9) | — (no refusal: a pool miss falls back to an unpooled chunk, `ChunkCreator.java:189-203`) | — |
| G1 | global memstore limit | K = Σ accounted heap size (`RegionServerAccounting.java:163`, `:195`): CSLM entry + `cell.heapSize()` per cell + segment `DEEP_OVERHEAD` per open store | 0.4 × heap max (`MemorySizeUtil.java:53`, `:232-262`); low mark 0.95 × (`:55`); ≈ 792 MiB at H = 2 GiB, ≈ 12.2 GiB at the default heap (logged as `globalMemStoreLimit=` by `MemStoreFlusher.java:130-136`) | per RS | block updates, flush the largest region | **claims to** (memstore budget of the heap model) but **does not charge D1** → accounting omission |
| G2 | per-region flush and blocking size | region accounted heap + off-heap (`HRegion.java:5225-5227`, `:5106-5126`) | 128 MiB flush (`hbase-default.xml:723-724`), 4 × = 512 MiB block (`:759-760`) | per region | flush / `RegionTooBusyException` | no (K ≈ 1.6 KB per region) |
| G3 | periodic flush | age of the oldest edit and of the region's last flush/open | 1 h (`hbase-default.xml:343-344`, `HRegion.java:1550`) + 0–5 min random delay (`HRegionServer.java:2068`, `:2091`); system tables 5 min | per region, chore every 10 s | flush (frees D1) | time, not memory; never within a run (each run writes < 45 min after region open and ends < 1 h after it) |
| G4 | flush per changes | MVCC read point vs last flushed seq id | 30,000,000 edits (`HRegion.java:805`, `:2661-2666`) | per region | flush | no (≤ 3 edits per region) |
| G5 | WAL count | rolled WAL files | `maxLogs` = max(32, 2 × 0.4 heap / roll size) (`AbstractFSWAL.java:383-389`, `:496`); roll at 0.5 × WAL block size (2 × the local FS default, ≈ 32 MiB roll; logged `WAL configuration:` at `:498-501`) | per RS | force-flush the oldest regions (`:695-720`) | no (a few MB of WAL in a run) |
| G6 | data chunk pool | pool `chunkCount`, `reclaimedChunks` | `maxCount` = ⌊0.4 × heap max × 1.0 × 0.9 / 2 MiB⌋ (`ChunkCreator.java:95-97`, `:482`; `MemStoreLAB.java:55-56`, `:62-65`; `HRegionServer.java:1804-1825`): ≈ 356 at 2 GiB, ≈ 5,490 at the default heap; logged `Allocating data MemStoreChunkPool with chunk size 2 MB, max count …` (`:488-489`) | per RS | **retention cap only**: past it, chunks are made unpooled; it bounds idle chunks kept after flushes, not in-use chunks | no |
| G7 | heap occupancy alarm | `used / committed` heap, every 60 s chore (`HeapMemoryManager.java:276-316`) | 0.95 (`hbase.heap.occupancy.low_water_mark`) | per RS | WARN log + metric only; the tuner is off at defaults (no range keys) | no |
| G8 | startup heap check | configured fractions | memstore 0.4 + block cache 0.4 + free ≥ 0.2 (`HeapMemoryManager.java:233-255`) | once at start | RS refuses to start | configuration check only; defines G1's share |
| G9 | number of stores on a RS | none | no per-RS region cap; `hbase.regionserver.regionSplitLimit` = 1000 only stops automatic splits (`CompactSplit.java:508`, `hbase-default.xml:375-376`); namespace quota `hbase.namespace.quota.maxregions` unset → `Long.MAX_VALUE` (`TableNamespaceManager.java:347-359`); `TableDescriptorChecker` requires ≥ 1 family only (`:141`) | — | — | **no control** (multiplicity uncapped) |
| G10 | LRU block cache (heap) | cached block bytes | 0.4 × heap (`hbase-default.xml:1015-1016`) | per RS | evict | other pool; empty in all arms (no HFile reads); recorded |
| G11 | RPC request size, call queue | request bytes | 256 MiB, 1 GiB | per request / RS | refuse | other domain; ≈ 20–60 KB per multi |

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7`, copied per run to `/mydata/jingsong-oom-hbase/S8/<arm>-<n>/hbase`
  (`cp -a`); never edited. Arm I2 only uses a separate copy whose `lib/hbase-server-2.6.7.jar` is rebuilt from a patched
  source copy (§2.8, diff saved in `harness/`). Record OS, kernel, `free -g`, `swapon --show` (none expected), `nproc`,
  and the RS's `/proc/<pid>/cgroup` + `memory.max` (no limit expected).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). `bin/hbase:158-170` sets
  `HBASE_OPTS=-XX:+UseConcMarkSweepGC` only when `HBASE_OPTS` is unset: leave `HBASE_OPTS` unset; pass instrumentation in
  `HBASE_REGIONSERVER_OPTS` (appended at `bin/hbase:642`). Record `jcmd <pid> VM.flags` (expect `UseConcMarkSweepGC`,
  `UseParNewGC`, `MaxHeapSize`, `MaxNewSize`, `NewSize`, `OldSize`, `ParallelGCThreads`, `UseGCOverheadLimit`).
- **Deployment (node-requirements.md):** pseudo-distributed; ZooKeeper, HMaster and RegionServer as separate JVMs started
  with `hbase-daemon.sh`; `hbase.rootdir` on the local filesystem under the run folder. Changed from the shipped
  `conf/hbase-site.xml` only: `hbase.tmp.dir=<run>/tmp`, `hbase.cluster.distributed=true` (environment); the shipped
  `hbase.unsafe.stream.capability.enforce=false` stays. `conf/hbase-env.sh` as shipped. `hbase-default.xml` unchanged.
  `simple` auth, no authorization. Arm I1 adds `hbase.hregion.memstore.mslab.enabled=false` (an intervention-arm
  constraint change, V6 exception).
- **Capacity constraints on the path (all at shipped defaults in T, CA, CB, CAL; V6), recorded per run from
  `curl -s localhost:16030/conf`:** `hbase.hregion.memstore.mslab.enabled` = true (`hbase-default.xml:770-771`);
  `hbase.hregion.memstore.mslab.chunksize` = 2097152 (`:780-781`); `hbase.hregion.memstore.mslab.max.allocation` = 262144
  (`:795-796`); `hbase.hregion.memstore.chunkpool.maxsize` = 1.0 and `.initialsize` = 0.0 (code defaults,
  `MemStoreLAB.java:62-65`); `hbase.regionserver.offheap.global.memstore.size` = 0 (`:785-786`);
  `hbase.regionserver.global.memstore.size` and `.lower.limit` empty → 0.4 and 0.95 (`:301-332`, `MemorySizeUtil.java:53-55`);
  `hbase.hregion.memstore.flush.size` = 134217728 (`:723-724`); `hbase.hregion.memstore.block.multiplier` = 4 (`:759-760`);
  `hbase.regionserver.optionalcacheflushinterval` = 3600000 (`:343-344`); `hbase.server.thread.wakefrequency` = 10000
  (`:709-710`); `hbase.regionserver.flush.per.changes` = 30000000 (code); `hbase.regionserver.maxlogs` unset (computed);
  `hbase.hregion.compacting.memstore.type` = NONE (`CompactingMemStore.java:56-57`); `hfile.block.cache.size` = 0.4
  (`:1015-1016`); `hbase.regionserver.regionSplitLimit` = 1000 (`:375-376`); `hbase.regionserver.region.split.policy` =
  `SteppingSplitPolicy` (no split happens: regions hold one row); `hbase.regionserver.handler.count` = 30;
  `hbase.regionserver.executor.openregion.threads` = 3 (code). **Resolved from the heap:** G1 = 0.4 × `MemoryMXBean` max
  (log line), pool `maxCount` (log line), block cache 0.4 × H, `maxLogs` (log line).
- **Table and data (workload, not constraints; schema choices of a table creator, owner ruling 4):** table `trickle` of
  user `tenant`, families `a`, `b`, `c` with shell defaults (VERSIONS 1, no TTL, BLOCKSIZE 64 KiB, no table or family
  `CONFIGURATION`), pre-split with split keys `r00001` … `r{R−1:05d}` into **R regions** (R per heap, §2.4); table
  `victim` of user `victim`, one family `f`, one region, 100 rows × 1 KiB, created before `trickle`. No flush, no reads of
  `trickle`.
- **Budget (V7): the RS Java heap, set per arm** with `HBASE_HEAPSIZE` exported only in the shell that starts the RS
  (`bin/hbase:184-186` → `-Xmx`), labelled *explicit deployment budget*: **2 GiB** (ideal; the main condition for
  V1–V5); **4, 8, 16 GiB** (upward search, one run each); **shipped default** (`HBASE_HEAPSIZE` unset) → `MaxHeapSize` =
  32,210,157,568 B (30.0 GiB, ¼ of RAM; environment.md §4), recorded per run. ZooKeeper and HMaster keep the shipped
  default (no `-Xmx`). Direct memory: `HBASE_OFFHEAPSIZE` unset → `MaxDirectMemorySize` = heap (record); not the claimed
  domain (Netty pooled RPC buffers ≤ ≈ 118 MiB). Container: none.

### 2.4 Ceiling sheet (combo stage 0) and arithmetic

| Pool | Domain | Contract C (default rule, resolved) | Reachable multiplicity (bound, source) | Predicted max U | Counting basis of K |
|---|---|---|---|---|---|
| D1 MSLAB chunks of written stores | heap | none per store; G1 claims 0.4 × heap for all memstore memory | stores written in < 1 h (G3); stores on the RS uncapped (G9), set by the table creator | u × n, n = written stores (2.0005 MiB each) | G1 charges ≈ 130 B per written store |
| Open-store and region objects (baseline B) | heap | none | R regions × 3 stores | B = B_idle + R × r | ≈ 0.3–0.5 KB per open store (segment overhead) |
| Block cache | heap | 0.4 × heap | — | 0 (no reads) | own counter |
| Pooled idle chunks | heap | `maxCount` × 2 MiB | 0 in T arms (no flush returns any) | 0 | none |

- **u** = 2.0005 MiB per written store (§2.1 copy list). **B_idle** (RS with `hbase:meta`, `hbase:namespace`, `victim` and
  3 idle chunks, before `trickle`): 30–80 MiB (stage-4 order 64 measured 30.9 MB live at 2 GiB). **r** (one open,
  unwritten region of 3 families, including its `hbase:meta` rows): estimated 20–200 KiB; measured per run as
  B = live total from `GC.class_histogram` after all regions are open and before the write.
- **Usable heap (CMS/ParNew, JDK 8 ergonomics):** `MaxNewSize` = min(H / 3, 64 MiB × ParallelGCThreads × 1.3), with
  ParallelGCThreads = 28 on 40 cores (23 on 32) → cap 2,330 (1,914) MiB; SurvivorRatio 8 → one survivor S ≈ young / 10.
  The live chunks can fill old gen, eden and one survivor: usable ≈ H − S − B. All chunks are reachable, so no collector
  frees them.
- **Prediction band** for written stores alive at the OOM: **n_reached ∈ [0.85 × (H − S − B_max)/u, (H − S − B_min)/u]**
  (the 0.85 factor covers `GC overhead limit exceeded` and fragmentation; stage 2 recomputes it with the measured B and
  `VM.flags`). The write covers ≥ 1.2 × the upper bound, so the endpoint does not depend on the estimate of r.

  | H (RS heap) | young / S (MiB) | R regions × 3 families | stores written | B (MiB) | **predicted n_reached** (regions' worth) | C = G1 (MiB) | U at the endpoint | K at the endpoint |
  |---|---|---|---|---|---|---|---|---|
  | **2 GiB** | 683 / 68 | **400** | **1,200** | 38 – 158 | **774 – 970** (258 – 324) | ≈ 792 | 1.51 – 1.90 GiB (U/C 2.0 – 2.4) | ≤ 1 MiB |
  | 4 GiB | 1,365 / 137 | 800 | 2,400 | 46 – 236 | 1,582 – 1,956 | ≈ 1,583 | 3.1 – 3.8 GiB | ≤ 2 MiB |
  | 8 GiB | 1,914–2,330 / 191–233 | 1,600 | 4,800 | 61 – 392 | 3,215 – 3,969 | ≈ 3,190 | 6.3 – 7.8 GiB | ≤ 3 MiB |
  | 16 GiB | same / 191–233 | 3,250 | 9,750 | 93 – 715 | 6,559 – 8,048 | ≈ 6,470 | 12.8 – 15.7 GiB | ≤ 6 MiB |
  | **shipped default 30.0 GiB** (30,718 MiB) | same / 191–233 | **6,100** | **18,300** | 149 – 1,271 | **12,413 – 15,185** (4,138 – 5,062) | ≈ 12,200 | 24.3 – 29.7 GiB (U/C 2.0 – 2.5) | ≤ 12 MiB |

- **K:** ≤ 0.5 KB × 3R (segment overhead of open stores) + ≈ 0.15 KB × n: ≤ 0.1 % of C in every row. **U/K** per written
  store ≈ 2 MiB / 130 B ≈ 16,000; in aggregate ≥ 1,500.
- **Feasibility:** convergence needs U + B > H − S; U grows by 2 MiB per written store with no cap, and the write
  covers ≥ 1.2 × the upper bound. No contract capacity stops U before the full write, so a T run that survives the full
  write refutes the endpoint at that heap (O9); it is not a margin.
- **Low-multiplicity control CB (2 GiB):** n = 387 written stores (129 regions, = 0.5 × the lower bound): U ≈ 774 MiB,
  heap ≈ B + 774 ≈ 0.40–0.46 H; predicted to survive with a 50 % margin (≥ 30 %).
- **Matched control CA:** the same 3R cells, sizes and batches, all into region 0's 3 stores: U ≈ 3 chunks (each store
  receives R × 46 B ≤ 281 KB < 2 MiB), predicted heap ≈ B + 6–10 MiB.

### 2.5 Workload and environment

- **Node:** one 40-core HBase stage-4 node (`pc75`, `pc72` or `pc82`; 125 GiB RAM), under the node lock
  `/mydata/s4/NODE-LOCK` (node-requirements.md). One victim RS per node; the clients run on the same node (they are small
  JVMs, ≤ 2 GiB each; record). No second node.
- **Per run (clean start):** new run folder `/mydata/jingsong-oom-hbase/S8/<arm>-<n>/`; `cp -a` the distribution (I2: the
  patched copy); fresh `conf/` with `hbase.rootdir=file://<run>/root`, `hbase.zookeeper.property.dataDir=<run>/zk`,
  `hbase.tmp.dir=<run>/tmp`, `hbase.cluster.distributed=true` (I1: plus `mslab.enabled=false`); `export JAVA_HOME=…`,
  `HBASE_CONF_DIR`, `HBASE_LOG_DIR`, `HBASE_PID_DIR` to the run folder; `hadoop` off `PATH`. Start ZooKeeper, HMaster,
  then the RS with `HBASE_HEAPSIZE` per arm. **Optional speed-up (same state, record which):** for an R ≥ 3,250 image,
  create `victim` and `trickle` once per R, stop HBase cleanly (`hbase-daemon.sh stop regionserver`, then master and
  ZooKeeper; all regions closed, WAL empty of edits), keep `root/` and `zk/` as a golden copy, and start each run from a
  `cp -a` of it (the master reassigns all R regions at start, as after any clean restart). A golden copy is never reused
  after a run that wrote to it.
- **Harness** (Java against the distribution's client jars, classpath from `bin/hbase classpath`; files under
  `harness/`):
  - `S8Setup R`: as user `victim` (`HADOOP_USER_NAME=victim`) creates `victim` and loads 100 rows; as user `tenant`
    creates `trickle` with `Admin.createTableAsync(desc, splitKeys)` (split keys `r00001`…), then waits until
    `RegionLocator.getAllRegionLocations()` returns R located regions and the RS JMX `regionCount` = R + 3; logs the time.
    Stopping budget for this step: 30 min (else invalid run, O8).
  - `S8Write <mode> <n_regions> <batch=100> [step]`: as user `tenant`, `Table.put(List<Put>)` per batch of 100 Puts; each
    Put has the 3 cells `a:q`, `b:q`, `c:q` with a 16-byte value (cell serialized size 46 B). Mode `spread`: row
    `r%05d-00000` for region i = 0 … n−1 (one row per region → 3 new stores per Put). Mode `concentrated`: rows
    `r00000-%05d` for i = 0 … n−1 (all in region 0; same row length, cells, sizes and batches). Logs per batch
    `ACK batch=<j> stores=<3·acked Puts> t=<ms>` or the exception. Step mode (CAL): after each batch it waits for a
    marker file written by the runner after the readings.
  - `S8Victim`: as user `victim`, one Get of a random `victim` row every 200 ms (operation timeout 5 s), logging success
    and latency.
  - `sampler.sh`: every 1 s `VmRSS` of the RS and `jstat -gc`; every 2 s the RS JMX
    `Hadoop:service=HBase,name=RegionServer,sub=Server` (`memStoreSize`, `memStoreHeapSize`, `memStoreOffHeapSize`,
    `regionCount`, `storeCount`, `blockCacheSize`, `flushQueueLength`); process-alive flag.
  - `readings.sh`: `jcmd <rs> GC.class_histogram` (lines `OnheapChunk`, `[B`, `Total`) + one JMX scrape + `VmRSS`.
- **Order inside a run:** start sampler → daemons → `S8Setup R` → 60 s idle → `readings.sh` (baseline B, OnheapChunk_0,
  K_0) → start `S8Victim`, 30 s → `S8Write` (arm's mode and n) → wait for the endpoint or the stopping budget (§2.7) →
  final readings if the RS is up (`readings.sh`, RS log grep) → stop clients → stop daemons (RS first if alive; `kill` a
  daemon that does not stop in 120 s) → leftovers check (no HBase/ZooKeeper JVM, no listener on 2181, 16000–16030) →
  trim (keep histograms, GC logs, logs; drop hprofs after extracting the summary, except one 2 GiB dump).
- **Fallback for the large heaps, pre-declared (not a drift):** if `S8Setup 6100` does not bring all regions online within
  30 min in the first default-heap attempt (master assignment of many regions on one RS is slow by design), the
  default-heap arms (T-def, CA-def, I1-def) use **6 families (`a`–`f`) × R = 3,050** (the same 18,300 stores; a table
  creator's schema choice) with everything else unchanged, and the 16 GiB step uses 6 × 1,625. Record which shape ran.
- **Realistic fault / extra multiplicity:** none needed (no fault; multiplicity = written stores).

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, holder** | count of `org.apache.hadoop.hbase.regionserver.OnheapChunk` and bytes of `[B` in class histograms: `jcmd GC.class_histogram` at the baseline and (CAL) per step; `-XX:+PrintClassHistogramBeforeFullGC` in the GC log during the write and up to the endpoint. U = (OnheapChunk − OnheapChunk_0) × 2,097,168 B | per step / each full GC | yes |
| **U, heap** | GC log (`-verbose:gc -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime -Xloggc:<run>/logs/gc-rs-%p.log`, per-pid name: stage-4 order 64 lesson), old-gen occupancy after each full GC; `jstat -gc` | each GC / 1 s | yes |
| **U, process** | `VmRSS` of the RS | 1 s | yes |
| **U, dump (V5)** | `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/dump/` in T-2G runs 1–3 and T-def run 3: count of `byte[]` of length exactly 2,097,152 and their share of used heap; stack of the thread that threw (expected an RPC handler `RpcServer.default.FPBQ.Fifo.handler=…` in `OnheapChunk.allocateDataBuffer` ← `ChunkCreator.getChunk` ← `MemStoreLABImpl.getOrMakeChunk`); read with a streaming HPROF reader (`harness/`, as hbase:B1's) | at the OOM | yes |
| **K, counters** | RS JMX `memStoreHeapSize`, `memStoreSize`, `memStoreOffHeapSize`; per-region sizes from `/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Regions` only at the baseline and final readings (large) | 2 s | it is K |
| **C, limits** | RS log: `globalMemStoreLimit=…, globalMemStoreLimitLowMark=…` (`MemStoreFlusher.java:130-136`), `Allocating data MemStoreChunkPool with chunk size 2 MB, max count …` (`ChunkCreator.java:488-489`), `WAL configuration: blocksize=…, rollsize=…, maxLogs=…` (`AbstractFSWAL.java:498-501`) | per run | — |
| **No flush (G1–G5 silent)** | RS log grep for `trickle` regions: `Flushing`, `Finished flush`, `requesting flush`, `due to global heap pressure`, `Blocking updates`, `Too many WALs`; JMX `flushQueueLength` | per run | — |
| **Endpoint** | RS run with `HBASE_NO_REDIRECT_LOG=1` and stdout/stderr appended by the runner to `<run>/logs/rs.stdout` (stage-4 order 64 lesson): `# java.lang.OutOfMemoryError: …`, `# -XX:OnOutOfMemoryError="kill -9 %p"`, `Executing /bin/sh -c "kill -9 <pid>"`; RS `.log` last lines (wait for the file to exist before reading, stage-4 defect R1); process gone (sampler); `dmesg -T` (no kernel OOM-kill expected); HMaster log (RS expired) | per run | — |
| **Other users** | `S8Victim` success rate and latency before, during and after the write | 200 ms | — |
| **Client** | `S8Write` per-batch ACK log (stores acked, time, exception) | per batch | — |
| **Flags and config** | `jcmd <pid> VM.flags`, `/conf` extract of every key in §2.3, `ps -o args` of the RS | per run start | — |

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (T arms):** after the baseline, every `spread` batch adds 300 written stores and ≈ 600 MiB (2 GiB arm) of
live chunks; old gen fills, CMS concurrent cycles and then stop-the-world full GCs free nothing; the RS throws
`OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) and the stock hook kills it with `kill -9`, at
n_reached in the band of §2.4 (2 GiB: 774–970, i.e. during batch 3 or 4; default: 12,413–15,185, i.e. during batch 42–51
of 61). From the first OOM to the process exit: < 5 s at 2 GiB, < 2 min at the default heap. Before the endpoint: no flush
line for `trickle`, JMX `memStoreHeapSize` ≤ 1 MiB (2 GiB) / ≤ 12 MiB (default), `OnheapChunk` − OnheapChunk_0 =
acked stores ± 3 (the last batch may be partly applied). The victim's Gets fail from the kill on (and may slow during the
last full GCs).

| Row | Observation | Reading |
|---|---|---|
| O1 | RS killed by `OnOutOfMemoryError` (or halted by `checkOOME`); first OOM in an RPC handler in the chunk allocation path; `OnheapChunk` in the last pre-full-GC histogram (or the dump) = written stores ± 3 and chunk bytes ≥ 85 % of used heap; no flush of `trickle`; K ≤ 0.1 % of C; victim loses service | **mechanism confirmed; endpoint heap exit via `kill -9`** → with V1–V7, `verified-OOM · deployment` → true positive |
| O2 | as O1, but the first OOM is in another thread (WAL consumer, metrics, chore, Netty) while chunks hold ≥ 85 % of used heap | mechanism confirmed; record the thread; same endpoint |
| O3 | a flush of `trickle` regions (global pressure, region size, WAL count or periodic) runs before the endpoint and frees chunks, and the RS survives the full write | a control was missed → mechanism refuted at defaults → false positive (if the load was reached); record which trigger and its counter |
| O4 | `OnheapChunk` grows by much less than 1 per written store (e.g. stores share chunks) | the source reading is wrong → refuted; record |
| O5 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) until the stopping budget, no OOM event | `verified-gap · service-loss` → retry (write more stores) |
| O6 | n_reached outside the band, holder confirmed (e.g. r or B far from the estimate) | O1 with the arithmetic corrected (record B, r, `VM.flags`) |
| O7 | the RS fails or OOMs while opening the R regions, before any write | not the claimed mechanism (open-region footprint); invalid run: record r, lower R by 25 % for that heap (keeping the write ≥ 1.2 × the recomputed upper bound) and rerun |
| O8 | regions not all online within 30 min, client failure before the write, or the write reaches less than the planned stores for a reason other than the endpoint | invalid run; fix (for the default heap use the pre-declared 6-family fallback, §2.5) and rerun |
| O9 | the full write is acked, no flush, and the RS survives 20 min with U at the predicted level | refutation of the endpoint at that heap (U plateau below H − S − B): `negative` at that heap; check the arithmetic (S, B) before concluding |

**Stopping budget:** per run: region setup ≤ 30 min; the write ≤ 10 min (2 GiB: seconds); endpoint wait ≤ 20 min after
the last batch was acked or failed; every run ends < 60 min after the regions opened (so G3 cannot fire). Per arm: the
planned runs plus at most 2 reruns of invalid runs. Case total: 12 h of node time; if reached, stop after the 2 GiB
condition and the largest heap completed, and report the largest heap that reached the endpoint with its n/N.

### 2.8 Controls and intervention

| Arm | Runs | Budget | Load | Prediction |
|---|---|---|---|---|
| **CAL** (calibration, diagnostic) | 1 | 2 GiB | R = 400; `spread`, step mode, batches of 25 regions (75 stores) with `readings.sh` after each | ledger U(n) = B + u·n linear (slope 2.0005 MiB ± 1 %), K(n) ≤ 1 MiB, no flush; RS dies between steps 11 and 13 (n 774–970). Fits u and r, recomputes the band before T-2G |
| **T-2G** (test) | 3 | 2 GiB | R = 400; `spread` n = 400 regions (1,200 stores) | O1 at n_reached 774–970, within seconds |
| **CA-2G** (matched control, V2) | 3 | 2 GiB | R = 400; `concentrated` n = 400 (same 1,200 cells, sizes, batches) | RS alive; OnheapChunk − OnheapChunk_0 ≤ 3; heap ≈ B + 6–10 MiB; victim 100 % |
| **CB-2G** (low multiplicity; multiplicity intervention) | 3 | 2 GiB | R = 400; `spread` n = 129 regions (387 stores) | RS alive 20 min; U ≈ 774 MiB (0.40–0.46 H); K ≤ 0.5 MiB; no flush |
| **I1-2G** (intervention: remove the holder, V4) | 3 | 2 GiB | as T-2G; RS-level `hbase.hregion.memstore.mslab.enabled=false` | RS alive; no `MemStoreChunkPool` log line, OnheapChunk = 0; heap ≈ B + 1,200 × ≈ 0.2 KB; all 1,200 stores acked (throughput recorded) |
| **I2-2G** (intervention: close the gap, diagnostic patch) | 3 | 2 GiB | as T-2G, patched build | RS alive; global-pressure flushes start near K ≈ 0.95 × C (≈ 375 written stores) and continue (≥ 200 `due to global heap pressure` flushes); peak live heap ≤ B + 0.45 H; all stores acked, slower (record throughput and blocked time) |
| **UP** (upward search, V7) | 1 each | 4, 8, 16 GiB | R = 800 / 1,600 / 3,250; `spread` all | O1 at 1,582–1,956 / 3,215–3,969 / 6,559–8,048 |
| **T-def** (test at the shipped default heap) | 3 | default 30.0 GiB | R = 6,100 (or 6 × 3,050); `spread` all (18,300 stores) | O1 at 12,413–15,185; dump in run 3 |
| **CA-def** | 1 | default | R = 6,100; `concentrated` n = 6,100 | RS alive; ≤ 3 new chunks |
| **I1-def** | 1 | default | as T-def with MSLAB off | RS alive; no chunks |

**I2 diagnostic patch** (separate build; `harness/S8-I2-charge-chunk.diff`; rebuild only `hbase-server` from a patched
source copy made with the node's `copy-source.sh`, then replace `lib/hbase-server-2.6.7.jar` in the I2 copy of the
distribution; record the jar's sha256). It charges a chunk's full capacity to the segment (and so to the region and
`RegionServerAccounting`) at the moment the chunk is taken, and nothing else:

```diff
--- a/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
+++ b/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreLABImpl.java
@@ class MemStoreLABImpl
   private final AtomicBoolean reclaimed = new AtomicBoolean(false);
+  // OOM-exp hbase:S8 diagnostic: capacity of chunks taken by this MSLAB and not yet charged
+  private final java.util.concurrent.atomic.AtomicLong unchargedChunkBytes =
+    new java.util.concurrent.atomic.AtomicLong();
@@ private Chunk getOrMakeChunk()
           currChunk.set(c);
           chunks.add(c.getId());
+          unchargedChunkBytes.addAndGet(c.size);
           return c;
@@
+  /** OOM-exp hbase:S8 diagnostic: returns and clears the chunk capacity not yet charged. */
+  long drainUnchargedChunkBytes() {
+    return unchargedChunkBytes.getAndSet(0);
+  }
--- a/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
+++ b/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/Segment.java
@@ protected void updateMetaInfo(Cell cellToAdd, boolean succ, boolean mslabUsed, …)
     long heapSize = heapSizeChange(cellToAdd, succ || mslabUsed);
+    // OOM-exp hbase:S8 diagnostic: charge whole MSLAB chunks when they are taken
+    if (mslabUsed && memStoreLAB instanceof MemStoreLABImpl) {
+      heapSize += ((MemStoreLABImpl) memStoreLAB).drainUnchargedChunkBytes();
+    }
     long offHeapSize = offHeapSizeChange(cellToAdd, succ || mslabUsed);
```

(`Chunk.size` is `protected final`, same package, `Chunk.java:48`; `updateMetaInfo` runs right after the copy in the same
add, `Segment.java:301-336`; the flush subtracts the snapshot segment's whole size, so the charge is released when the
chunk is.) The unmodified build reproduces the endpoint in T-2G; I2 reuses T-2G's load exactly.

**Attribution plan (combo playbook "one intervention per ingredient"):** multiplicity → CB (fewer written stores, same
everything else); holder → I1 (no chunks); accounting gap → I2 (chunks charged, so G1 bounds them). The endpoint is
attributed to the per-store chunk if CA and I1 survive while T dies, and to the accounting gap if I2 survives at the same
load; an endpoint that only CB and I1 remove (I2 dies) is reported as a convergence of chunks the limit cannot shed fast
enough, and the label drops "mixed".

**V-mapping:** V1 = T-2G (3/3) and T-def (3/3); V2 = CA-2G (3), CB-2G (3), CA-def (1); V3 = U from class histograms /
GC log / dump vs K from JMX `memStoreHeapSize` and C from the log lines; V4 = I1-2G (3/3) and I2-2G (3/3), I1-def (1);
V5 = `rs.stdout` first OOM + dump thread stack and chunk count (T-2G, T-def run 3) + pre-full-GC histograms; V6 = every
capacity setting at its default in T, CA, CB, CAL (`/conf` extract); V7 = 2 GiB (standing rule) up to the shipped
default heap (no boundary below the default is predicted: U grows without cap). Client type: careless, stock client.

**Node time (stage 2), one 40-core node:** harness ≈ 1.5 h; patched `hbase-server` build ≈ 0.5 h; 2 GiB arms (CAL 1 + T 3 +
CA 3 + CB 3 + I1 3 + I2 3 = 16 runs × 6–10 min) ≈ 2–2.5 h; upward search (3 runs × 8–20 min) ≈ 0.7 h; default heap (T 3 +
CA 1 + I1 1 = 5 runs × 20–45 min, the regions-online step dominating) ≈ 2–3.5 h; analysis and cleanup ≈ 0.5–1 h.
**≈ 7.5–10 h; no second node.**

**Where the default-heap arm can be shortened without losing V7** (V7 is met by the 2 GiB condition under the standing
rule; the default-heap runs serve the W1 report at the shipped heap): (1) V1–V5 rest on the 2 GiB condition; the default
heap runs 3 T + 1 CA + 1 I1 instead of 3 each; (2) the upward search is one run per step, and the 16 GiB step may be
dropped if time is short (the line through 2, 4, 8 GiB and the default-heap runs is enough to name the boundary as "none
below the default"); (3) a golden root copy per R (§2.5) removes the table creation from every run (region assignment at
start remains); (4) no separate default-heap calibration: U(n) at the default comes from the pre-full-GC histograms and
the GC log of the T runs; (5) the pre-declared 6-family shape halves the number of regions to assign if 6,100 regions is
too slow. If time still runs out, the Result names the largest heap reached with its n/N as the boundary searched, which
stays ≥ 2 GiB (V7 met).

### 2.9 Owner calls before stage 2

1. **Known and documented.** HBASE-21436 reports this exact holder and trigger (3k regions, 4 GiB, 1,700 chunks) and was
   closed *Incomplete* with a committer calling 2 MiB per region "the overhead customer must accept"; the reference guide
   advises ≈ 100 regions per RS and names 2 MB per memstore. Recommendation: **run it**. The guide's advice is not a
   capacity control (no setting enforces a store count), the global memstore limit claims this memory and does not count
   it, and stage 3-a labels prior art (expected `known-open`/`by design` with `documented`), not stage 1.
2. **OC-369/382/384/388.** Their per-store chunk is this holder; their off-heap spill path needs
   `hbase.regionserver.offheap.global.memstore.size` > 0 (shipped 0). Recommendation: keep them merged under ruling 7 as
   "adds no in-scope path" and give them this case's verdict; do not test the off-heap mode (it would be a non-default
   constraint, a false positive by rule).
3. **Store count at the default heap.** The default-heap arm needs ≈ 12,400–15,200 written stores on one RS (6,100
   regions × 3 families planned, or 3,050 × 6 as the pre-declared fallback). Recommendation: accept as a table creator's
   schema choice (owner ruling 4; no store-count limit exists at defaults) and keep the client type **careless**, noting
   that the default-heap shape is far beyond the documented guidance; the 2 GiB condition (≈ 260–325 regions) is the
   ordinary one.
4. **Label.** Designed as **S** (multiplicity of stores + accounting omission; measured class expected **mixed**), as in
   the triage. If I2 does not remove the endpoint, §4 records the measured class and the ID stays `hbase:S8`.
   Recommendation: keep S.

`sha256 of §1–§2 at freeze: 57e9b6438814eee9bc48ebd4fbb73ad859260d291d6ae2c57524769381823a3b` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
