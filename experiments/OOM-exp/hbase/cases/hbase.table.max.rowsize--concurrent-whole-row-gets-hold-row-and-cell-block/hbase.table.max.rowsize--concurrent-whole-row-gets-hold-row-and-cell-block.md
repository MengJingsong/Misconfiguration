# C7 — hbase.table.max.rowsize: concurrent whole-row Gets of legal ≈ 1 GiB rows each hold the row's HFile blocks plus a full response cell block (≈ 2 × the row), and nothing bounds their sum on the RegionServer heap  <!-- file: hbase/cases/hbase.table.max.rowsize--concurrent-whole-row-gets-hold-row-and-cell-block/hbase.table.max.rowsize--concurrent-whole-row-gets-hold-row-and-cell-block.md -->

| Field | Value |
|---|---|
| Case ID | `C7` = `hbase:C7` (C = convergence case; README "ID prefixes"; the number is the wave-1 rank, `../../wave1-plan.md`) |
| From | `hbase:OC-411` of the phase 1 OOM candidate list (triage rank 7 of 2026-12-08; duplicate group §1 item 7, 15 rows) |
| Phase-1 case file | [`hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous.md) (Jingsong, order 101; sibling: [`hbase.table.max.rowsize-next-maxRowSize--autonomous`](../../../../capacity-enforcement-exp/hbase/stage3-ai-deep-read/jingsong/cases/hbase.table.max.rowsize-next-maxRowSize--autonomous.md), order 100; no stage-4 result for either) |
| System / pinned source | HBase 2.6.7 (`rel/2.6.7`, `~/hbase-2.6.7`); built distribution `/mydata/jingsong-s4-hbase/hbase-2.6.7` on the HBase stage-4 nodes; OpenJDK `1.8.0_514` |
| Stage 1 (design) | fresh OOM agent (stage 1), 2026-12-09 |
| Stage 2 (verify) | fresh OOM agent (stage 2), 2026-12-09 (2026-12-08 23:55 – 2026-12-09 05:07 MST on pc75's clock), `pc75`: 34 runs plus the load, ≈ 5.2 h of node time; harness records H1–H6 and amendment A1 (DIAG-D also dumps at the OOM) in [`amendments.md`](amendments.md) |
| Verdict | **true positive** — `verified-OOM · deployment` (RS heap OOM and `kill -9` exit at 2 GiB 3/3 with 2 Gets and at the shipped default 30 GiB 3/3 with 30 Gets; controls and intervention 0/12) |
| Client type | careless (confirmed as run, stage 2) — the stock 2.6.7 client issues ordinary whole-row `Get`s of rows the same user wrote with ordinary `Put`s; every row is legal (each cell ≤ the 10 MiB cell limit, each row ≤ the 1 GiB row limit) and the concurrency (2 readers at the small budget, 30 at the default heap, never more than the 30 handlers) is that of a multi-threaded reader of a table of large rows (README scope rule, owner 2026-12-08). A malicious form exists and is noted, not relied on: a user who writes such rows on purpose and fires concurrent Gets at one RegionServer (owner question 1 in the stage-1 report) |

## Summary

- **Conclusion (stage 2):** **true positive**, `verified-OOM · deployment`. Two concurrent stock-client Gets of two legal
  ≈ 1 GiB rows killed a 2 GiB RegionServer in 7–8 s (3/3; heap OOM while reading HFile blocks, `kill -9`), and 30 such
  Gets killed the shipped default 30 GiB heap in 88–130 s (3/3; boundary 17–20 Gets); quarter rows, 8 rows at 30 GiB and
  a 256 MiB cap survived (0/12). One Get holds ≈ 2 × the row (blocks + cell block): one Get survives 2 GiB but exits a
  1.5 GiB RS (3/3, reported only). §3, §4.
- **Hypothesis under test (stage 1):** the only size bound on a user `Get` is `hbase.table.max.rowsize` = 1 GiB, counted
  per column family and per call (`StoreScanner.java:610`, `:667-689`; `RegionScannerImpl.java:124`, `:250`). Under the
  shipped LRU block cache a Get reads every HFile block of the row **into the heap** (`HFileReaderImpl.java:1312-1330`,
  `:1418-1419`; `HFileBlock.java:1699-1700`, `:1805`), its result cells point into those blocks, and the handler then
  encodes the whole row a second time into the response cell block (`ServerCall.java:307-310`,
  `CellBlockBuilder.java:214-223`) while the blocks are still referenced. One Get of a legal row of 107 × 10 MB cells
  (≈ 1,020 MiB, just under the cap) therefore needs ≈ 1.9–2.0 GiB of heap; concurrent Gets of different rows add up with
  no aggregate bound but the 30 handlers.
- **Predicted endpoint:** heap exit. At a 2 GiB RegionServer heap, **two** concurrent Gets of two such rows end in
  `java.lang.OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`) in an `RpcServer.default.FPBQ.Fifo.handler`
  thread while reading blocks (or building a cell block), and `-XX:OnOutOfMemoryError="kill -9 %p"` ends the RegionServer
  within a minute. At the shipped default heap (30 GiB on these nodes), **30** concurrent Gets of 30 such rows end the same
  way within 5 minutes (boundary k\* expected between 15 and 29). A single Get of one such row is at the 2 GiB boundary
  (reported, not relied on). Matched controls (the same Gets of quarter-size rows at 2 GiB; 8 concurrent full-row Gets at
  30 GiB) and the intervention (`hbase.table.max.rowsize` = 256 MiB, which rejects the same Gets) survive.
- **Root cause claimed:** convergence. Each Get stays within its local control (row ≤ 1 GiB per family), but the control
  counts the row once while a Get holds it twice (blocks + cell block), the 1 GiB default is fixed (not derived from the
  heap; HBASE-10925 called it "fine for first cut"), and nothing sums the rows of concurrent Gets. A
  configuration-sizing gap, not a bypass.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-09)

> | OC-411 | 2026-12-08 | `hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous` | autonomous | RegionServer: A whole-row user Get keeps every cell of the row, plus the HFile blocks they sit in, until the RPC response is built, and the response cellblock is a second copy of the row. The only cap is hbase.table.max.rowsize. Its default is 1 GiB, counted separately per column family and per request. Gets have no size limit like the one Scans have. So one Get can hold about 2 GiB per family, and the 30 handlers can hold up to about 60 GiB together. [details](runs/p1-hbase-2026-12-08.md#oc-411) | — | open |

Details (`runs/p1-hbase-2026-12-08.md#oc-411`), in short: `RSRpcServices.get` opens a `RegionScannerImpl` and calls
`next(results)` once; one `StoreScanner` per family; seek check (`StoreScanner.java:426-437`) and `next()` check
(`:610`, `:667`, `:682-689`) both local to one store scanner; the Get's `ScannerContext` has only a batch limit; the
scanner is closed by the call callback only after the cell block is built (`ServerCall.java:306-313`, `:354-356`);
"all but about 118 MiB on the heap"; HBASE-10925 brought the limit in; with the shipped `HBASE_HEAPSIZE` suggestion
(`1G`, commented) one Get already exceeds the heap.

Triage (`runs/triage-2026-12-08.md`): duplicate group §1 item 7 ("RS whole-row read bounded only by
`hbase.table.max.rowsize` … results plus a second copy in the response cell block", OC-411 plus OC-36, OC-39, OC-281,
OC-313, OC-316, OC-319, OC-320, OC-394, OC-397, OC-399, OC-404, OC-405, OC-408, OC-412); §3 rank 7: class C, RS, single
node, "unauth. [table writer + reader]", careless ("an ordinary user reads back a ~1 GiB row it wrote; the malicious form
adds concurrent Gets"), "write a row of about 100 × 10 MiB cells in one family (about a minute), then Get it … one Get OOMs
a 1–2 GiB RS; 2–3 concurrent Gets, or 2 families, OOM a 4 GiB RS. Run: minutes. Heap endpoint. Stage 3-a may read the
1 GiB default as documented (HBASE-10925)." §4 source check: `get` calls `scanner.next(results)` once
(`RSRpcServices.java:2682`); `defaultScannerContext` has only a batch limit; `totalBytesRead` is a call local; the check
runs after `outResult.add`. Merge note: OC-411 is the plain-Get representative; OC-36/39/320/394/399 are the filter-row
scan arm, OC-313 the Gets-in-multi arm. Wave plan row 7: "stock client; 8–12 h".

**Checked against the source (§2.1), four corrections to the row and the triage:**
- **Blocks are on the heap, all of them.** With the shipped cache (LRU only: `hbase.bucketcache.ioengine` empty,
  `hbase-default.xml:1044`) and `cacheBlocks` = true (Get default, family `BLOCKCACHE` default true),
  `shouldUseHeap` returns true (`HFileReaderImpl.java:1312-1330`) and the block is read with `HEAP.allocate`
  (`HFileBlock.java:1699-1700`, `:1805`). The ≈ 118 MiB pool is used only by the **cell block**, and only for the first
  1,860 buffers of all cell blocks in flight together.
- **The blocks outlive the Get.** A 10 MB block is below `hbase.lru.max.block.size` (16 MiB, `LruBlockCache.java:148`,
  `:396`), so it is also inserted in the LRU cache (`HFileReaderImpl.java:1449-1457`; no copy for a heap block,
  `LruBlockCache.java:429`). After the Get, the blocks stay live until evicted (cache contract 0.4 × heap, eviction above
  0.99 × that, inserts refused above 1.2 ×, `LruBlockCache.java:133-141`, `:413-429`). Concurrent Gets of the **same** row
  share cached blocks, so the design uses **distinct rows** per concurrent Get.
- **One Get of a cap-size row is at, not above, a 2 GiB heap** (≈ 1.88–1.99 GiB plus baseline against ≈ 1.93 GiB usable,
  §2.4). The triage's "one Get OOMs a 1–2 GiB RS" holds at 1 GiB (the blocks alone exceed it) and is a boundary at 2 GiB.
  The small-budget test arm therefore uses **two** concurrent Gets; the single Get is a reported boundary arm.
- **Two families do not double the cell block safely:** a response's size is an `int` (`ServerCall.java:432-433`); two
  1,070,003,852-byte families give 2,140,007,704 B, 7.5 MB below 2^31 − 1. The design keeps one family per row and
  multiplies rows, not families.

### 1.2 Overlaps and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-411` | plain whole-row Get: row blocks + response cell block, ≤ 1 GiB per family | yes (primary) |
| `OC-412` | the same holder, stated as `HRegion.getInternal` results + cell block; adds a third copy for off-heap cells | the two-copy part yes; the third copy **no** (the RPC `get` path does not call `cloneIfNecessary`, and the blocks are heap blocks under the shipped LRU cache) |
| `OC-313` (Gets in a multi) | each Get of a multi up to the cap; the multi cap is checked only before each action | **no** (single Gets only); `hbase:B6` (rank 6) covers the multi with its cap skipped |
| `OC-36/39/320/394/399` | filter-row scans (`hasFilterRow()`), row read whole | **no** |
| `OC-409` (rank 15) | small qualifiers next to 10 MB cells pin whole blocks charged at ≈ 100 B | **no**: every cell here is returned and charged |
| `OC-7`, `OC-66` | a wide row OOMs another user's **client** (owner ruling 3) | **no**: the endpoint here is the RegionServer; the harness client is sized so it does not fail first |

Stage 1 changes no Status in the repository; the coordinator marks `OC-411` `picked: hbase:C7`.

### 1.3 Phase-1 cases and stage 4

- **Order 101** (autonomous, `positive`): constraint `hbase.table.max.rowsize` = 1,073,741,824 (`HConstants.java:449-454`,
  `hbase-default.xml:1379-1385`), check `StoreScanner.java:428` in `seekScanners` (bytes peeked by the store-file scanners
  sought so far). A3 lists the bypasses (parallel or lazy seek, last scanner unchecked, per store); A4 names concurrent
  requests and the block cache as other consumers ("the cap is per scanner, not per server"). Its B-tiers measure bytes
  read per Get against a lowered cap; they do not test memory at the default cap.
- **Order 100** (`next` check, `StoreScanner.java:682`): same constraint, the per-row `totalBytesRead` counter.
- **Stage 4:** none for orders 100 and 101 (no `results/<stem>.md`, no `case-notes.md` row).

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-09, public REST API `https://issues.apache.org/jira/rest/api/2/search`, requests ≥ 3 s apart. Raw JSON
in `jira/` in this folder (`q1.json`–`q7.json`, issue files `<KEY>.json`).

| # | JQL | Hits | On point |
|---|---|---|---|
| q1 | `project = HBASE AND text ~ "hbase.table.max.rowsize"` | 11 | HBASE-10925 (origin), HBASE-26122, HBASE-12930 related; HBASE-15496, HBASE-11893, HBASE-20618, HBASE-27263, HBASE-28599, HBASE-28545, HBASE-29104, HBASE-13825 off point |
| q2 | `project = HBASE AND text ~ "RowTooBigException"` | 25 | the q1 set plus HBASE-24077 (log the row), HBASE-17288 (warn on huge cells, Patch Available); rest annotation/cleanup issues |
| q3 | `project = HBASE AND (summary ~ "Get" OR summary ~ "Gets") AND (summary ~ "OOM" OR summary ~ "OutOfMemory" OR summary ~ "OOME")` | 1 | none (HBASE-21436, many regions) |
| q4 | `project = HBASE AND (text ~ "large row" OR text ~ "wide row" OR text ~ "big row" OR text ~ "huge row") AND (text ~ "OutOfMemoryError" OR text ~ "OOME" OR text ~ "OOM")` | 62 | HBASE-10925, HBASE-3421 (0.90 wide-row OOME, fixed by the in-row scan), HBASE-12930, HBASE-26183 (client-side multi-get question); rest scans, bulk load, compaction or off point |
| q5 | `project = HBASE AND text ~ "maxRowSize"` | 4 | HBASE-10925, HBASE-17288; rest off point |
| q6 | `project = HBASE AND (text ~ "cellblock" OR text ~ "cell block") AND (text ~ "OutOfMemoryError" OR text ~ "OOM") AND (summary ~ "get" OR summary ~ "row")` | 2 | none |
| q7 | `project = HBASE AND summary ~ "row" AND (summary ~ "max size" OR summary ~ "row size" OR summary ~ "rowsize") AND created >= 2015-01-01` | 4 | HBASE-12930; rest off point |

Closest issues, read in full:

| Issue | State | Match | Note |
|---|---|---|---|
| HBASE-10925 "Do not OOME, throw RowTooBigException instead" | Fixed 0.99.0 | related (origin of the cap) | 2014-04-11 M. Antonov: compare the row size "with configurable threshold (not more than 2 gb), or with fraction of the JVM/RS node memory available (like not more than 20% thereof)"; 2014-04-23 M. Stack: "1Gig seems fine for first cut". The 1 GiB fixed default was never revisited against the heap; the issue speaks of one request, not concurrent ones |
| HBASE-26122 "Limit max result size of individual Gets" | Won't Fix (2021-12-09) | **partial** | "Neither of these really accounts for a single Get of a too-large row. Such too-large Gets can cause substantial GC pressure or worse if sent at volume." A partial-result Get was merged to branch-2 and reverted; closed "as we decided to utilize hbase.table.max.rowsize instead" |
| HBASE-12930 "Check single row size not exceed configured max row size across families for Get/Scan" | Closed, Incomplete | related | per-family counting "may cause the region server fail because of OOM"; pointed at the partial-results work (scans) |
| HBASE-20618, HBASE-17288, HBASE-26183 | Won't Fix / Patch Available / Open | related | skip big rows (scan); warn on huge cells; a client-side multi-get question |

Git history after `rel/2.6.7` (`~/jira-s3/hbase-history.git`, commit messages): no change to the Get size limit or the row
cap; the only later `RSRpcServices` changes are metrics and access checks (e.g. HBASE-30337, access control).
`hbase-default.xml:1381-1385` documents the key as "Maximum size of single row in bytes (default is 1 Gb) for Get'ting or
Scan'ning without in-row scan flag set"; it says nothing about memory, heap size or concurrent requests. The reference
guide is not in the 2.6.7 source tree.

**Prior-art verdict: `new` for the exact mechanism** (concurrent Gets of rows inside the cap; two copies per Get), with
**HBASE-26122 as a partial match closed Won't Fix** in favour of this very cap. Not known-fixed, so not a positive control.
Stage 3-a may read HBASE-26122 as "by design / use `hbase.table.max.rowsize`"; this design records that the shipped value
of that key is what admits the rows.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (pinned source; direction: convergence — concurrency/surge with temporary overlap; technique note: `default-convergence-playbook.md`)

1. **The Get.** `RSRpcServices.get` (`RSRpcServices.java:2573`) checks a quota (`:2598`; quotas off → no-op) and calls the
   private `get` (`:2606`, `:2658`): `region.getScanner(scan)` and **one** `scanner.next(results)` (`:2681-2682`); the
   scanner is handed to the call as its callback (`:2690`), so it is closed only after the response is built
   (`ServerCall.java:354-356`). For a 2.x client with a codec the cells go into the controller's cell scanner
   (`:2626-2632`) and `addSize` adds each cell's `estimatedSerializedSizeOf` to the call's `responseCellSize`
   (`:2632`, `:1425-1431`).
2. **No size limit on the Get's context.** `next(List)` uses `defaultScannerContext`, built with a batch limit only
   (`RegionScannerImpl.java:124`, `:248-251`). `RegionScannerImpl` makes one `StoreScanner` per family
   (`:171-173`). The pread-to-stream switch does not apply (`readType` = PREAD for a Get, `StoreScanner.java:196-198`,
   `:618-634`).
3. **The only check.** `StoreScanner.next` adds every included cell to `outResult` (`StoreScanner.java:667`), adds its
   size to the call-local `totalBytesRead` (`:610`, `:671`) and throws `RowTooBigException` only when that exceeds
   `maxRowSize` (`:682-689`), i.e. after the crossing cell. `maxRowSize` = `hbase.table.max.rowsize` = 1,073,741,824
   (`StoreScanner.java:194`; `ScanInfo.java:92`; `HConstants.java:449-454`; `hbase-default.xml:1379-1380`), read per
   store from the site/table/family configuration. The seek-time check (`:426-437`) counts one peeked cell per store
   file and does not bind with one store file. Nothing sums across families, calls or handlers.
4. **Copy 1, the row's blocks.** Each cell is read with its HFile block: `HFileReaderImpl.readBlock`
   (`HFileReaderImpl.java:1341`) misses the cache and calls `fsBlockReader.readBlockData(…, shouldUseHeap(…))`
   (`:1418-1419`). With an LRU-only cache and `cacheBlocks` true, `shouldUseHeap` is true (`:1312-1330`, "Block to cache in
   LruBlockCache must be an heap one"), so `FSReaderImpl.allocate` uses `HEAP.allocate` (`HFileBlock.java:1699-1700`,
   `:1805`), a plain `byte[]` of the on-disk block plus the next header. A cell larger than the 64 KiB block size fills its
   own block, so a 10 MB cell costs one ≈ 10,002,578-byte array. `getCell` returns a `SizeCachedNoTagsKeyValue` that wraps
   the block's array (`HFileReaderImpl.java:806-817`); the result list keeps every block of the row reachable. The block is
   also cached (`:1449-1457`; below 16 MiB, `LruBlockCache.java:148`, `:396`; heap block kept as is, `:427`).
5. **Copy 2, the cell block.** `RpcServer.call` returns (logging `(responseTooLarge)` with the response size when it
   exceeds 100 MiB, `RpcServer.java:463-486`, `:604-610`), `CallRunner.run` calls `call.setResponse(param, cells, …)`
   with the cell scanner still referencing the cells (`CallRunner.java:114`, `:124`, `:158-160`), and with the reservoir
   on (default) `ServerCall.setResponse` calls `CellBlockBuilder.buildCellBlockStream` (`ServerCall.java:307-310`;
   `CellBlockBuilder.java:214-223`): `KeyValueCodec` writes every cell (`4 + key + value`, `KeyValueCodec.java:58-63`)
   into 65 KiB buffers, pooled direct while fewer than 1,860 are out (≈ 118.1 MiB shared by all calls), else
   `ByteBuffer.allocate(66,560)` on the heap (`ByteBuffAllocator.java:121`, `:182-185`, `:284-297`, `:376-398`). The whole
   cell block exists before the scanner callback runs; the blocks become unreachable only when `CallRunner.run` returns
   (and stay live in the cache until evicted). The cell block is held until the response is written
   (`ServerCall.java:161-165`).
6. **The write** (as found for `hbase:B6`, §2.1 step 4 there): Netty's epoll transport copies a response with heap
   components into one direct buffer of the full response size before writing (shaded Netty, not in the pinned tree;
   stage 2 reads `nettyDirectMemoryUsage`). Direct limit = heap unless set. With one client connection, finished
   responses are written one after another, so finished cell blocks wait in turn.
7. **The endpoint path.** A VM-raised `OutOfMemoryError` fires `-XX:OnOutOfMemoryError="kill -9 %p"` at once
   (`bin/hbase:894-897`). If it is thrown inside the Get (reading blocks) it is wrapped by `RpcServer.call` as an
   `IOException` and logged "Unexpected throwable object" (`RpcServer.java:496-514`); if thrown in the build,
   `CallRunner`'s `catch (OutOfMemoryError)` calls `checkOOME` → `exitIfOOME` (FATAL "Run out of memory; RSRpcServices
   will abort itself immediately", `Runtime.halt`) (`CallRunner.java:163-170`; `RSRpcServices.java:1638-1659`).

**Direction.** Convergence, sub-direction **concurrency/surge** (k overlapping Gets, each individually bounded) with a
**temporary overlap inside each Get** (blocks + cell block). By measurement (protocol table): per domain U ≤ C (each
Get's blocks and its cell block are each ≈ K ≤ 1 GiB; K = the cap's counter), ΣU (simultaneous) + baseline > budget.
Feasibility at defaults (§2.4): Σ contract capacities ≫ budget, so convergence is possible. **Interpretation:**
configuration-sizing gap (a fixed 1 GiB per family per call that does not follow the heap and is not summed), not a
suspected implementation defect; HBASE-26122 shows the project prefers this cap to a Get size limit.

### 2.2 Protection map

| Domain | Allocation and owner; release | Control (contract) | Scope and multiplicity | Aggregate coverage | Budget |
|---|---|---|---|---|---|
| **D1 row blocks (claimed holder, copy 1)** | one heap `byte[]` per HFile block (≈ 10,002,578 B per 10 MB cell), read by the handler's `StoreScanner`, referenced by the result cells until `CallRunner.run` returns; then live only while cached | `hbase.table.max.rowsize` = 1 GiB of included cell bytes per family per Get, checked after each add (contract ≤ 1 GiB + one cell, ≤ 10 MiB) | per Get per family; concurrent Gets ≤ 30 handlers | none: no per-server sum; the LRU cache accounts these blocks while cached but cannot free a block a Get still references | heap |
| **D2 response cell block (claimed holder, copy 2)** | 65 KiB buffers in the call's `ByteBufferListOutputStream` (heap past the pool), built by the handler; released after the write (`ServerCall.done`) | none of its own; bounded only through D1's row cap (cell bytes = K) | per Get; ≤ 30 building + any number waiting to be written | none: `hbase.ipc.server.max.callqueue.size` counts request bytes and is returned before the build (`CallRunner.java:147-149`); `hbase.ipc.warn.response.size` (100 MiB) only logs | heap (+ D3) |
| D3 pooled direct cell-block buffers | first ≤ 1,860 × 65 KiB of all cell blocks in flight | pool cap 1,860 (≈ 118.1 MiB); heap fallback | all calls | the pool cap | direct |
| D4 Netty write copy | one direct buffer per response being written | none; Netty counter vs `MaxDirectMemorySize` (= heap) | per response written | none | direct |
| D5 LRU block cache | the D1 arrays while cached (no extra copy) | `hfile.block.cache.size` 0.4 × heap; evict above 0.99 ×, refuse inserts above 1.2 × (`LruBlockCache.java:133-141`) | per RS | yes, for cached blocks only; it keeps D1 arrays live after their Get | heap |
| D6 memstore | empty during the Gets (all data flushed and major-compacted before) | 0.4 × heap global; 128 MiB flush | — | — | heap |
| D7 baseline B₀ | idle RegionServer (≈ 34 regions, meta) | — | — | — | heap |

### 2.3 Configuration and budget audit (2.6.7 shipped defaults, resolved)

Deployment as in `../../node-requirements.md` "Default deployment": pseudo-distributed (ZooKeeper, HMaster and
RegionServer JVMs via `hbase-daemon.sh`), `hbase.rootdir` on the local filesystem, shipped `hbase-default.xml` and
`hbase-env.sh`; `hbase-site.xml` holds only `hbase.cluster.distributed=true`, `hbase.rootdir`, `hbase.tmp.dir`,
`hbase.zookeeper.property.dataDir` and the shipped `hbase.unsafe.stream.capability.enforce=false`. Security `simple`, no
authorization. **Schema (labelled, not a capacity setting):** table `c7`, one family `f` with shipped attributes
(`BLOCKCACHE` true, `BLOCKSIZE` 64 KiB, compression and encoding NONE, `VERSIONS` 1), **pre-split** so that each row is
its own region (a table creator's choice, `node-requirements.md` "Schema choices"; it prevents split churn during loading
and changes no per-Get bound).

| Setting | Value (resolved) | Role |
|---|---|---|
| `hbase.table.max.rowsize` | 1,073,741,824 (`hbase-default.xml:1379-1380`) | the per-Get control; default in every test and control arm; 268,435,456 only in the intervention arms |
| `hbase.server.keyvalue.maxsize` / `hbase.client.keyvalue.maxsize` | 10,485,760 / 10,485,760 (`:591`, `:581`) | each cell is 10,000,036 B serialized: legal |
| `hbase.regionserver.handler.count` | 30 (`:199-200`) | concurrent Gets (and the 3 call queues, handler factor 0.1) |
| `hfile.block.cache.size` | 0.4 (`:1015-1016`) → 819 MiB at 2 GiB, 12 GiB at 30 GiB | D5 |
| `hbase.lru.max.block.size` | 16 MiB (`LruBlockCache.java:148`) | 10 MB blocks are cached |
| `hbase.bucketcache.ioengine` | empty (`:1044`) → LRU only, not combined | blocks read into the heap |
| `hbase.server.allocator.pool.enabled` / buffer size / max count | true / 66,560 / 1,860 (30 × 31 × 2; `ByteBuffAllocator.java:121`, `:182-185`) | D3 |
| `hbase.server.scanner.max.result.size` | 104,857,600 (`:1587`) | scans and multi only; not on the Get path |
| `hbase.storescanner.parallel.seek.enable` | false (`:997`) | non-parallel seek |
| `hbase.ipc.warn.response.size` | 100 MiB (`RpcServer.java:198`) | log only (K reading) |
| `hbase.quota.enabled` | false | — |
| `hbase.hregion.memstore.flush.size` / `hbase.hregion.max.filesize` / split policy | 128 MiB / 10 GiB / `SteppingSplitPolicy` (`:723`, `:802`, `:364`) | loading only; one row per region, no split |
| `hbase.rs.cacheblocksonwrite` | false (`:1113`) | cache empty after each restart |
| `hbase.rpc.timeout` / `hbase.client.retries.number` / `hbase.client.operation.timeout` | 60 s / 15 / 20 min (`:1119`, `:525`, `:1126`) | client behaviour, stock |
| GC | `bin/hbase:158-170`: `-XX:+UseConcMarkSweepGC` on JDK 8 **only if `HBASE_OPTS` is unset** | stage 2 must not set `HBASE_OPTS`; diagnostics go in `HBASE_REGIONSERVER_OPTS` |
| `-XX:OnOutOfMemoryError="kill -9 %p"` | always (`bin/hbase:894-897`) | heap OOM → exit |

**Budgets (V7), RegionServer only** (ZooKeeper and HMaster: shipped, no `-Xmx`; start them with `HBASE_HEAPSIZE`
unset and export it only in the command that starts the RegionServer; record `jcmd <pid> VM.flags` for all three):

| Arm | `HBASE_HEAPSIZE` | Heap (resolved, CMS) | Direct limit | Note |
|---|---|---|---|---|
| small (S) | `2g` | 2,048 MiB; young ≈ 683 MiB (heap/3), survivor ≈ 68 MiB → usable ≈ 1,980 MiB | unset → = heap | standing rule ≥ 512 MiB; the ideal 2 GiB |
| single-Get boundary (B1) | `2g`; `1536m` only if 2 GiB survives | as set | = heap | careless minimal form |
| search (H) | `4g`, `8g`, `16g` | as set | = heap | V7 upward search |
| default (D) | **unset** (shipped) | JDK 8 ergonomic `MaxHeapSize` = 32,210,157,568 B (30 GiB, `environment.md` §4); young ≈ 1.9–2.3 GiB (ParallelGCThreads × 64 MiB × 1.3) → usable ≈ 29.8 GiB | = heap | the shipped default |

No cgroup limit. Node 125 GiB RAM, no swap expected (record `free -g`, `swapon -s`).

### 2.4 Ceiling arithmetic

- **Sizes** (row key `full-NN`, 7 B; family `f`; qualifier `qNNN`, 4 B; value V = 10,000,000 random bytes): key length 24,
  KeyValue 10,000,032 B; **K per cell** (`estimatedSerializedSizeOf`, = codec bytes per cell) = **10,000,036 B**; block
  read per cell ≈ 10,002,578 B (33 B header + cell with tags-length and mvcc ≈ 10,000,035 + 2,444 B checksums + next
  header 33 B).
- **Rows:** `full-NN` = 107 cells: K = 1,070,003,852 B ≤ 1,073,741,824 (108 cells = 1,080,003,888 B would throw at the
  108th). `qtr-NN` = 26 cells: K = 260,000,936 B (≤ 256 MiB = 268,435,456, so it still passes the intervention cap; 27 cells
  would not). `over-00` = 108 cells (protective-response check).
- **Per full-row Get:** blocks 107 × 10,002,578 = 1,070,275,846 B = **1,020.7 MiB**; cell block 1,070,003,852 B = 16,076
  buffers = **1,020.4 MiB**, of which up to 118.1 MiB pooled direct (first in-flight cell blocks only) → heap per Get at the
  end of its build **1,923–2,041 MiB (1.88–1.99 GiB)**.
- **Per quarter-row Get:** blocks 248.0 MiB; cell block 248.0 MiB → ≤ 496 MiB heap.
- **Contract sum at defaults:** 30 handlers × (1 GiB + 1 GiB) per family = 60 GiB of D1 + D2 in flight, plus cell blocks
  waiting to be written (no bound), plus D5 (0.4 × heap) and D6 (0.4 × heap) contracts: ≫ 30 GiB (and ≫ 2 GiB).
  Convergence is feasible at every tested budget.
- **S (2 GiB), test k = 2 full rows:** the two Gets' blocks alone are 2,041.4 MiB > ≈ 1,980 MiB usable − B₀, so the heap
  fills **before both Gets finish reading**, whatever B₀ is (B₀ expected 80–300 MiB). Full demand ≈ 2 × 1.88–1.99 + B₀ ≈
  3.9 GiB = 2.0 × the heap. At the OOM ≈ 165–190 of the 214 blocks are read.
- **S control k = 2 quarter rows:** 2 × 248.0 (blocks) + 2 × 248.0 − 118.1 (cell blocks on heap) = 873.9 MiB + B₀ ≤
  1,174 MiB = ≤ 59 % of usable → margin ≥ 41 %.
- **B1 (single full-row Get):** 1,923.1 MiB (pool free) + B₀ vs ≈ 1,980 MiB: OOM iff B₀ ≳ 57 MiB plus fragmentation;
  **predicted OOM, at the boundary** (most likely in the build, after the `(responseTooLarge)` line, with ≈ 800–950 MiB of
  cell block built). At 1.5 GiB: 1,923 + B₀ vs ≈ 1,485 MiB → certain (1.4×).
- **D (30 GiB), test k = 30 full rows:** lower bound (every Get holds only its blocks, none ever builds): 30 × 1,020.7 MiB
  = 29.9 GiB + B₀ (0.2–0.4) ≥ 30.1 GiB > 29.8 GiB usable (1.01×). Expected: Gets that finish reading first add their cell
  block while the others still read, finished blocks stay in the 12 GiB cache, and finished cell blocks wait for the one
  connection → demand 45–60 GiB (1.5–2×). **k\*** (smallest failing k) is 15 if all builds overlap, up to 29 if only reads
  overlap; the boundary search (§2.6) measures it.
- **D control k = 8 full rows:** ≤ 8 × 1.99 + 0.4 = 16.3 GiB = 55 % of usable → margin 45 %.
- **Intervention (cap 256 MiB):** each full-row Get throws at its 27th cell after reading 27 × 10,002,578 B = 257.6 MiB;
  S: 2 × 257.6 + B₀ ≤ 0.8 GiB; D: 30 × 257.6 MiB = 7.5 GiB + B₀. The quarter-row Get (26 cells) is still served.
- **Search arms:** k = ⌈1.1 × heap in GiB⌉ distinct full rows, so the blocks alone exceed the heap: 4 GiB → 5, 8 GiB → 9,
  16 GiB → 18 (full demand ≈ 2.4×, 2.2×, 2.2×).

### 2.5 Workload and harness (stage 2 builds it under `harness/`)

- **Node:** one HBase stage-4 node (lock and cleanup per `node-requirements.md`), run data under
  `/mydata/jingsong-oom-hbase/C7/`: one copy of the distribution (`cp -a /mydata/jingsong-s4-hbase/hbase-2.6.7 …`), one
  data directory (`data/`: `hbase.rootdir`, ZooKeeper data, `tmp`), and per run `runs/<arm>-<n>/` (logs, samples). Two conf
  dirs: `conf/` (default deployment) and `conf-int/` (the same plus `hbase.table.max.rowsize` = 268435456, intervention arms
  only). `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`, `hadoop` off `PATH`, `HBASE_CONF_DIR`/`HBASE_LOG_DIR`/`HBASE_PID_DIR`
  set per run.
- **Client code:** Java 8 against `$(bin/hbase classpath)` of the copy (the **stock** 2.6.7 client, `ConnectionFactory`,
  `Table`, `Admin`; default client configuration plus the ZooKeeper quorum); no raw RPC.
  - `C7Load.java` (once per case, with the RegionServer at the shipped default heap): create `c7` (family `f`, shipped
    attributes) pre-split at `full-01` … `full-29`, `over-00`, `qtr-00`, `qtr-01` (33 regions); write rows `full-00` …
    `full-29` (107 cells), `qtr-00`, `qtr-01` (26 cells), `over-00` (108 cells), one `Put` of one cell `f:qNNN` per call,
    values from a seeded PRNG; create `victim` (family `f`) with 100 rows of 1 KB. Then `admin.flush` both tables,
    `admin.majorCompact(c7)`, and wait until `getCompactionState` = NONE, every `c7` region has exactly one store file
    (`RegionMetrics.getStoreFileCount`) and `compactionQueueLength` = 0. Record the data size (`du -sb data/`), load time,
    and per-region store file sizes. Expected ≈ 32.4 GB of HFiles, 30–60 min.
  - `C7Get.java --rows <list> [--m 2] [--deadline s]`: one `Connection` (stock default: one RPC connection per RegionServer),
    one thread per row; each thread waits on one `CountDownLatch`, then calls `table.get(new Get(row))` (whole row, all
    defaults) and records start, end, `Result.size()`, the sum of value bytes, or the exception class and message; it drops
    the `Result` at once. `--m 2` (pre-declared D fallback only): each thread issues its row's Get twice through
    `AsyncTable` at once (60 calls in flight, the second waiting in the call queue). After the latch the main thread logs
    each completion and exits at the deadline (S: RS exit + 30 s or 5 min; D: RS exit + 30 s or 15 min). Client JVM
    `-Xmx24g` (one connection delivers responses one at a time; ≈ 3 GiB per response while decoding).
  - `C7Probe.java` (another user: `HADOOP_USER_NAME=victim`, separate JVM `-Xmx512m`, its own connection): one `Get` of a
    1 KB `victim` row every 200 ms, from 30 s before the latch to 120 s after the RS exit or the last `C7Get` completion;
    logs time, success, latency, exception.
- **Per run (clean start):** stop all HBase JVMs; start ZooKeeper, HMaster, then the RegionServer with the arm's
  `HBASE_HEAPSIZE` and `HBASE_REGIONSERVER_OPTS` (instruments, §2.7); wait until all 35 user regions plus `hbase:meta` and
  `hbase:namespace` are open, no region in transition (after a killed RegionServer also no running `ServerCrashProcedure`),
  each `c7` region has one store file, `compactionQueueLength` = 0, and B₀ is sampled for 60 s; start the samplers and the
  probe; run `C7Get`; wait for the endpoint or the deadline; stop the samplers, the probe and all HBase JVMs. Data is never
  rewritten (Gets do not change it); the page cache is left warm and recorded (`free -g` before and after).

### 2.6 Arms and runs (one node; each run from a clean start)

| Arm | Heap | Conf | Load (rows, all released at once) | Runs | Prediction |
|---|---|---|---|---|---|
| CAL | 2g | default | idle 3 min (B₀ from the GC log after the first old-gen collection, and one `jcmd GC.class_histogram` at the end — calibration only); then `qtr-00` alone; then `over-00` alone (protective check) | 1 | B₀ 80–300 MiB; `qtr-00` returns 26 cells; `over-00` → client `RowTooBigException` (no retries), RS log WARN "Max row size allowed: 1073741824, but the row is bigger than that, the row info: … already have process row cells = 108" (`StoreScanner.java:683-688`), RS survives (peak ≈ 1.03 GiB + B₀) |
| **T-S (test)** | 2g | default | `full-00`, `full-01` (k = 2) | **3** | heap exit 3/3 (O1) within 60 s of the latch; first OOM while reading blocks (or building) |
| **C-S (matched control)** | 2g | default | `qtr-00`, `qtr-01` (k = 2) | **3** | survives 3/3; both return 26 cells (260,000,000 value bytes each); peak heap after GC ≤ 1.2 GiB |
| **I-S (intervention)** | 2g | **cap 256 MiB** | `full-00`, `full-01` (k = 2); then `qtr-00` | **3** | survives 3/3; both full-row Gets → `RowTooBigException` at the 27th cell (rejection 2/2, by design of the lowered cap); `qtr-00` served |
| DIAG-S | 2g | default + `-XX:+HeapDumpOnOutOfMemoryError` | as T-S | 1 | dump at the OOM: ≥ 1.5 GiB in ≈ 10,002,578-byte `byte[]` reachable from handler threads' result lists (`SizeCachedNoTagsKeyValue`) and the LRU map; ≤ 1 cell block of 66,560-byte `byte[]` |
| B1 (single Get) | 2g | default | `full-00` (k = 1) | 3 | OOM n/3, predicted 3/3 but at the boundary (§2.4); if any run survives: 3 runs at `1536m`, predicted 3/3 |
| H (search) | 4g / 8g / 16g | default | k = 5 / 9 / 18 distinct full rows | 1 each | heap exit each |
| **T-D (test, default heap)** | unset (30 GiB) | default | `full-00` … `full-29` (k = 30) | **3** | heap exit 3/3 (O1) within 5 min of the latch |
| K-D (boundary) | unset | default | k = 12, 16, 20, 24 | 1 each | survives at 12; k\* between 15 and 24 (expected) |
| **C-D (matched control)** | unset | default | `full-00` … `full-07` (k = 8) | **3** | survives 3/3; 8 rows returned in full; peak heap ≤ 17 GiB |
| **I-D (intervention)** | unset | **cap 256 MiB** | k = 30 full rows; then `qtr-00` | **3** | survives 3/3; 30/30 `RowTooBigException`; `qtr-00` served; peak ≤ 8 GiB + B₀ |
| DIAG-D (optional) | unset | default | as T-D, one `jmap -histo <pid>` (not `:live`) 10 s after the latch | 1 | ≥ 20 GiB in ≈ 10 MB `byte[]` |

**Pre-declared fallback (T-D only):** if k = 30 with m = 1 does not reach the endpoint in 2 runs, the remaining T-D runs
use `--m 2` (60 Gets of the same 30 rows); that is still the stock client and ordinary concurrency, and it is recorded.

**V2 match:** C-S differs from T-S only in row size (26 vs 107 cells: the component well inside the budget, same k,
code path, heap, build and data state); C-D differs from T-D only in k (8 vs 30, low multiplicity). CAL's `over-00` run is
the protective-response check (the cap does reject a row above it), not a V2 control.

**V4 intervention:** the constraint itself, lowered in the intervention arms only (V6 exception), to a value a 2 GiB heap
can hold twice per Get: it stops the same Gets on the unmodified build. Useful work is recorded: full-row Gets rejected
(they are above the lowered cap by design), the quarter-row Get served. No patched build is needed.

### 2.7 Instruments (U independent of K)

- **U (D1, D2, D5, heap):** GC log on every run via `HBASE_REGIONSERVER_OPTS="-Xloggc:$R/logs/gc-rs.log
  -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime"` (heap after each GC, old-gen occupancy
  across the reads and builds); `jstat -gc <pid> 500`; DIAG dumps (S: hprof at the OOM, histogram offline; D: one
  non-live `jmap -histo`). No `jmap -histo:live` in test runs (it forces a full GC).
- **RS `/jmx` every 1 s:** `Hadoop:service=HBase,name=RegionServer,sub=Server` (`blockCacheSize`, `blockCacheCount`,
  `ByteBuffAllocatorHeapAllocationBytes`, `ByteBuffAllocatorUsedBufferCount`, `storeFileCount`, `compactionQueueLength`),
  `sub=IPC` (`numActiveHandler`, `numActiveGeneralHandler`, `numCallsInGeneralQueue`, `nettyDirectMemoryUsage` — measured
  concurrency, not client threads), `java.nio:type=BufferPool,name=direct`, `java.lang:type=Memory`. RSS and
  `/proc/<pid>/io` `rchar` every 1 s; node `MemAvailable` every 1 s.
- **K:** the RS log's `(responseTooLarge)` WARN per Get that finished reading, with `ResponseSize` (= Σ K over the row,
  expected 1,070,003,852 for a full row; `RpcServer.java:477-486`) and `BlockBytesScanned`; the `RowTooBigException`
  WARN in CAL and the I arms. The cap's own counter (`totalBytesRead`) is a local and equals `ResponseSize` for a
  one-family Get.
- **Endpoint:** RS `.out` (the JVM's `java.lang.OutOfMemoryError` and `OnOutOfMemoryError` lines), RS `.log` (first
  `OutOfMemoryError` with thread and stack: "Unexpected throwable object" from `RpcServer`, or the FATAL "Run out of
  memory; RSRpcServices will abort itself immediately"); exit time and cause; `dmesg` checked for an OOM-killer line (none
  expected).
- **Client side:** per Get start/end, cells, bytes or exception; probe success rate and latency.

### 2.8 Predicted response and endpoint types

| # | Outcome | Prediction |
|---|---|---|
| O1 | **heap exit**: VM-raised `Java heap space` (or `GC overhead limit exceeded`) in an `RpcServer.default.FPBQ.Fifo.handler=…,port=16020` thread, stack either `ByteBuffAllocator.allocateOnHeap` ← `ByteBuffAllocator.allocate` ← `HFileBlock$FSReaderImpl.allocate` ← `readBlockDataInternal` ← … ← `HFileReaderImpl.readBlock` ← … ← `StoreScanner.next` ← `RegionScannerImpl.nextInternal` ← `RSRpcServices.get` (read phase), or `allocateOnHeap` ← `allocateOneBuffer` ← `ByteBufferListOutputStream` ← `KeyValueCodec` encoder ← `CellBlockBuilder.buildCellBlockStream` ← `ServerCall.setResponse` ← `CallRunner.run` (build phase); then `kill -9` (and possibly `halt`) | T-S 3/3 (read phase expected), DIAG-S, B1 (build phase expected), H, T-D 3/3 |
| O2 | caught OOM with the RS up | not expected (`kill -9` and `exitIfOOME`); recorded if seen |
| O3 | Netty `OutOfDirectMemoryError` on a write (RS up) | not expected (direct = heap; at most the C-D responses, ≤ 8 GiB) |
| O4 | GC service loss without OOM (≥ 90 % STW over ≥ 60 s) | possible at D before the OOM; recorded, not the endpoint |
| O5 | single refused allocation | not expected (≤ 10 MB arrays, 65 KiB buffers) |
| O6 | RS abort from ZooKeeper session expiry during GC thrash (90 s) | not an OOM; the run counts as no endpoint and is repeated within the attempt budget |

Probe: Gets succeed before the latch; in O1 runs every probe Get fails from the RS exit to the end of the run (connection
refused, then retries exhausted: all regions, including `hbase:meta`, were on that RS); in C and I runs the probe success
rate stays ≥ 99 % and the RS stays up 120 s after the last Get.

**Error bounds:** T-S demand 2.0× (lower bound 1.03× from the reads alone, independent of B₀); T-D demand 1.5–2×
(lower bound 1.01×; fallback `--m 2`); B1 at the boundary (depends on B₀, measured in CAL); k\* 15–29.

### 2.9 Stopping budget

- Node time ≤ 10 h; per run ≤ 5 min (S, B1, H at 4 GiB) / ≤ 15 min (H at 8–16 GiB, D) from the latch; a run with no endpoint
  by then is recorded as no endpoint.
- Attempts: T-S up to 4 runs for 3 failures; T-D up to 5 runs (2 with m = 1, then m = 2); B1 3 runs (plus 3 at 1,536 MiB only
  if 2 GiB survives); search stops at the first heap that does not fail (that heap is the boundary) or at the default.
- No escalation beyond the listed loads (no k > 30, m > 2, no row above 107 cells in a test arm, no second family).
- After every run: no HBase/ZooKeeper JVM, no client JVM, no listener on 2181/16000–16030; trim the run folder (keep GC
  logs, `/jmx` samples, histograms; drop the hprof after its histogram). At the end of the case delete `data/` (≈ 33 GB).

### 2.10 Node time and nodes

≈ **7–9 h on one node, no second node:** harness ≈ 1 h; load and major compaction ≈ 1 h; S arms (CAL, T-S, C-S, I-S,
DIAG-S, B1: 14–17 runs × ≈ 4 min) ≈ 1–1.25 h; search (3 runs) ≈ 0.5 h; D arms (T-D, K-D, C-D, I-D, DIAG-D: 14 runs × ≈ 10 min,
RS start with 33 regions and a 30 GiB JVM included) ≈ 2.5 h; slack ≈ 1–1.5 h. Memory on the node: RS ≤ 30 GiB heap +
≤ 8 GiB direct (C-D), client ≤ 24 GiB heap + its direct buffers, page cache for ≈ 33 GB of HFiles: fits 125 GiB.
**Pre-declared topology fallback:** if `MemAvailable` falls below 8 GiB in a D run, that run is invalid and the D arms move
`C7Get` and `C7Probe` to a second stage-4 node on the same LAN (recorded as topology; the RegionServer stays alone on the
victim node).

`sha256 of §1–§2 at freeze: 970f4d2323691b14ea150b442860fafefe509d4490b5722daa2bb756be67b816` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-09 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 ran on **2026-12-09** on `pc75` (fresh OOM-agent session working as Jingsong), 23:55 MST on 12-08 (lock) to
05:07 MST on 12-09 (last run ended 05:06:30; lock released 05:07:11). Times are pc75's clock (MST); daemon logs are UTC. The freeze hash was recomputed first (`970f4d23…`, the
stated hash). The node lock `/mydata/s4/NODE-LOCK` was free and was taken (owner `jingsong-hbase-oom C7
hbase.table.max.rowsize--… Tue Dec  8 11:55:45 PM MST 2026`); no java process and no listener on 2181/16000–16030 before
the start. Run data: `/mydata/jingsong-oom-hbase/C7/` (`B1/` next to it, another case's kept data, was not touched).
**34 measured runs plus the load**, ≈ 5.2 h of node time (budget ≤ 10 h). Harness records H1–H6 (with H3b) and
amendment **A1** (DIAG-D also dumps at the OOM, written before any D-arm run) are in [`amendments.md`](amendments.md).
Running notes: [`logs/stage2-notes.md`](logs/stage2-notes.md).

**Harness** ([`harness/`](harness/); node copy `C7/harness/`): `C7Load.java` (table creation, 3,370 Puts, flush, major
compaction, wait), `C7Get.java` (the stock-client reader of §2.5: one `Connection`, regions located first, one thread per
row released by one latch, `table.get(new Get(row))`), `C7Probe.java` (victim user, one 1 KB `Get` every 200 ms; record
H4), `C7Wait.java` (readiness: no RIT, 33 + 1 + meta + namespace regions online, one store file per `c7` region),
`lib.sh` (layout, daemon start in a `systemd-run --user --scope -p MemorySwapMax=0`, kill, golden-copy restore),
`load.sh`, `run.sh` (one run, §2.5 "Per run"), `batch.sh` / `chain.sh` / `spec-*.txt` (sequential drivers; each run gets a
private copy of `run.sh`), `sampler.py` (1-s `/jmx` and `/proc` samplers), `summarize.py` (one JSON line per run),
`dump-analyze.sh` + `hprof-stacks.py` (from `hbase:B6`: stacks stored in the dump, `jhat` OQL), `excerpt.sh`. Per-run
excerpts: [`logs/`](logs/)`<run>/` (run log, endpoint extraction, summary line, VM flags, histograms, dump analysis);
all summary lines in `logs/summary-all.jsonl`.

**Environment.** `pc75` (the JVM calls it `node3.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), Ubuntu 22.04,
kernel `5.15.0-203-generic`, 2 × Xeon E5-2660 v2 (40 threads), 125 GiB RAM (135,109,963,776 B), 8 GiB swap (the
RegionServer ran in a user scope with `MemorySwapMax=0`, `MemoryMax=infinity`; swap use stayed at 1.8 MB, not ours),
cgroup v2, no memory limit. OpenJDK `1.8.0_514`; CMS + ParNew (`bin/hbase` sets `-XX:+UseConcMarkSweepGC` because
`HBASE_OPTS` was unset); `-XX:OnOutOfMemoryError="kill -9 %p"` on every daemon. Distribution: one copy
`C7/hbase` of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (sha256 `hbase-server-2.6.7.jar` `c28a65af…`, `hbase-common`
`e139dcce…`, `hbase-client` `b088f0f2…`), never edited. `conf/` differs from the shipped conf only in
`hbase.cluster.distributed=true` and `hbase.tmp.dir=/mydata/jingsong-oom-hbase/C7/data` (`hbase.rootdir` and the ZooKeeper
data dir follow it); `conf-int/` adds only `hbase.table.max.rowsize=268435456` (I arms). The RegionServer's `/conf` in
every run showed the §2.3 values: `hbase.table.max.rowsize` 1073741824 (I arms 268435456), handler count 30,
`hfile.block.cache.size` 0.4, no `hbase.bucketcache.ioengine`, key-value max 10485760 (server and client), parallel seek
false, `cacheblocksonwrite` false, `simple` auth, no authorization, no quota; allocator, LRU max block, warn-response size
and call-queue size unset (code defaults). Resolved RegionServer heaps (`jcmd VM.flags`): **2g** → MaxHeapSize
2,147,483,648, NewSize 703,922,176, MaxNewSize 715,784,192, GC-log capacity 1,969.6 MiB; **1536m** → MaxHeapSize 1,610,612,736, NewSize = MaxNewSize 536,870,912, OldSize 1,073,741,824, GC-log capacity 1,484.8 MiB; **4g / 8g /
16g** → GC-log capacity 3,334.9 / 6,466.6 / 14,658.6 MiB at the first Full GC; **default** (no `HBASE_HEAPSIZE`) →
MaxHeapSize **32,210,157,568 B (30 GiB)**, MaxNewSize 2,442,723,328, no `-Xmx`. `MaxDirectMemorySize` never set (= heap).
ZooKeeper and HMaster: no `-Xmx`, MaxHeapSize 32,210,157,568, CMS. Client JVMs: `C7Get` `-Xmx24g`, `C7Probe` `-Xmx512m`.

**Data (load, H1–H2).** `load.sh` 00:01–00:22 MST with the RS at the default heap: 3,370 Puts of 10,000,000-B values
(8 writer threads, 502 s; the stock client retried `RegionTooBusyException` "Over memstore limit=512.0 M"), flush, major
compaction (≈ 12 min), until 33/33 `c7` regions had one store file: **1,070,277,506 B per full row** (107 blocks; §2.4's
1,070,275,846 B of blocks plus index and trailer), 248 MB per quarter row, 1,030 MB for `over-00`; golden copy
33,777,002,542 B. Every run restored `data/` from it (rsync + hard-linked read-only store files, 0–1 s).
**B₀** (idle RS, CAL): **28.7 MB live** (`GC.class_histogram` after 180 s idle; predicted 80–300 MiB); heap used before the
latch 40–71 MiB in every run.

### 3.1 Runs and readings

**Exit** = seconds from the latch to the RegionServer process's disappearance (0.5-s polling). Every exit was a heap OOM:
the VM output log (`-XX:+LogVMOutput`) shows `java.lang.OutOfMemoryError: Java heap space` and `Executing /bin/sh -c
"kill -9 <pid>"`; `dmesg` had no OOM-killer line in any run; the RS `.log` never logged the error (H5). **Done reading** =
`(responseTooLarge)` WARN lines (one per Get that finished reading its row; `ResponseSize` 1,070,003,858 for a full row,
260,000,916 for a quarter row). **Peak** = jstat old-gen peak / live heap after the last Full GC (GC log); **cache** = peak
`blockCacheSize`; **direct** = peak `nettyDirectMemoryUsage`. **Probe** = victim Gets OK / attempts from the latch to the
end of the run.

| Run | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| cal | CAL | 2g | idle 180 s; `qtr-00`; `over-00` | none (by design) | B₀ 28.7 MB live; `qtr-00` 26 cells, 260,000,000 value bytes in 7.2 s; `over-00` → client `RowTooBigException` after 2.5 s, no retry, RS WARN "Max row size allowed: 1073741824, but the row is bigger than that … already have process row cells = 108" (protective check works); RS alive; live after Full GC 773 MiB; probe 678/678 |
| ts-1 | **T-S** | 2g | `full-00`, `full-01` (k = 2) | **heap OOM, RS exit +7.6 s** | 0 Gets done reading; old gen 1,363.9 MiB (full) and heap full after 10 Full GCs (3 concurrent-mode failures); live after Full GC 1,973.1 of 1,969.6 MiB capacity; no Get returned; probe 25/315 |
| ts-2 | **T-S** | 2g | k = 2 | **heap OOM, exit +8.1 s** | as ts-1 (11 Full GCs, live 1,973.1 MiB); probe 26/315 |
| ts-3 | **T-S** | 2g | k = 2 | **heap OOM, exit +7.1 s** | as ts-1 (10 Full GCs, live 1,973.0 MiB); probe 24/313 |
| diag-s | DIAG-S | 2g, `HeapDumpOnOutOfMemoryError` | k = 2 | **heap OOM, exit +9.1 s** | dump 2,093,945,220 B (sha256 `1db88e6f…`, deleted after analysis): **throwing thread** (frame `OutOfMemoryError.<init>`) an RPC handler (`RpcHandler.run` ← `CallRunner.run(CallRunner.java:124)` ← `RpcServer.call(RpcServer.java:447)` ← `RSRpcServices.get(RSRpcServices.java:2606)` ← `RSRpcServices.get(:2682)` ← `RegionScannerImpl.next` ← `StoreScanner.next(StoreScanner.java:714)` ← `HFileReaderImpl$HFileScannerImpl.readNextDataBlock(:778)` ← `HFileReaderImpl.readBlock(:1418)` ← `HFileBlock$FSReaderImpl.readBlockDataInternal(HFileBlock.java:1805)` ← `FSReaderImpl.allocate(:1700)` ← `ByteBuffAllocator.allocate(:312)` ← `allocateOnHeap(:297)` ← `ByteBuffer.allocate`): the **read phase** of §2.8 O1; the other handler in `readBlockDataInternal(:1836)` (checksum check of its next block). **204 block-size `byte[]` (10.0–10.01 MB) = 2,040,518,739 B** (95 % of the heap; 204 of the 214 blocks of the two rows), 93 of them also in the LRU cache (`LruCachedBlock` sizes 810,401,112 B, the 0.4 × heap cache), **0** heap cell-block buffers (66,560 B), 1 pooled direct one; 2 `NettyServerCall`s, neither with a cell block |
| cs-1..3 | **C-S** | 2g | `qtr-00`, `qtr-01` (k = 2) | **none** 3/3 | both Gets 26 cells, 260,000,000 value bytes, 7.5–8.1 s; 2 done reading per run; old gen peak 839.5–839.9 MiB; live after Full GC **524.7–524.8 MiB** (27 % of the 1,969.6 MiB capacity; predicted ≤ 1.2 GiB peak after GC); probe 647/647, 650/650, 650/650 |
| is-1..3 | **I-S** | 2g, cap 256 MiB | k = 2 full rows, then `qtr-00` | **none** 3/3 | **2/2 full-row Gets rejected** per run (`RowTooBigException` "Max row size allowed: 268435456", 1.1 s; RS WARN at the 27th cell); `qtr-00` then served (26 cells, 6.9–7.3 s); live after Full GC 772.6–772.9 MiB (the 0.4 × heap cache full of the rejected rows' blocks); probe 669/669, 671/671, 672/672 |
| b1-1..3 | B1 single Get (reported only) | 2g | `full-00` (k = 1) | **none** 0/3 | RS alive in all three; the Get finished reading in 2.7–3.1 s (`ResponseSize` 1,070,003,858), but the client received no row in 300 s (H6 below), and the stock client re-sent the Get at +91, +181, +271 s: **4 full-row Get executions** per run; live after Full GC up to 1,845.6 / 1,854.7 / 1,844.6 MiB of 1,969.6; direct 1,052.4 MiB (the Netty write copy, D4); probe 2,075/2,075, 2,069/2,069, 2,075/2,075 |
| b1x-1..3 | B1 single Get (reported only; §2.6: a 2g run survived) | **1536m** | `full-00` (k = 1) | **heap OOM 3/3, RS exit +7.0 / +4.5 / +6.0 s** | in each run the Get **finished reading** first (1 `responseTooLarge`, `ResponseSize` 1,070,003,858) and the heap ran out after that, so in the cell-block build (build phase of §2.8 O1; inferred from the order, no dump in B1); live after Full GC 1,484.6–1,484.7 of 1,484.8 MiB; probe 24/313, 18/308, 18/308 |
| h-4g | H | 4g | k = 5 | **heap OOM, exit +11.5 s** | 0 done reading; cache 1,546.7 MiB; live after Full GC 3,949.2 MiB (full) |
| h-8g | H | 8g | k = 9 | **heap OOM, exit +24.1 s** | 0 done reading; cache 3,150.6 MiB; live 7,946.7 MiB (full) |
| h-16g | H | 16g | k = 18 | **heap OOM, exit +45.0 s** | 0 done reading; cache 6,186.6 MiB; live 16,141.8 MiB (full) |
| td-1 | **T-D** | default (30 GiB) | `full-00` … `full-29` (k = 30) | **heap OOM, exit +88.2 s** | 30/30 general handlers active (`numActiveGeneralHandler` 30), call queue ≤ 6; **10 Gets done reading** (processing 10.5–61.8 s, all started at the latch); cache **12,067 MiB** (the 0.4 × heap limit); old gen 28,388 MiB; live after Full GC 30,485 MiB (14 Full GCs, 5 concurrent-mode failures); worst 60-s stopped time 73.7 s; min `MemAvailable` 89.7 GiB; no Get returned; probe **3/302** (service lost to the other user from the latch on) |
| td-2 | **T-D** | default | k = 30 | **heap OOM, exit +118.0 s** | 8 done reading (40.4–102.6 s); handlers 30, queue ≤ 8; cache 11,943 MiB; live 30,481 MiB (14 Full GCs, 7 CMF); stopped 86.4 s / 60 s window; probe 2/304 |
| td-3 | **T-D** | default | k = 30 | **heap OOM, exit +130.3 s** | 8 done reading (11.0–70.9 s); handlers 30, queue ≤ 9; cache 12,077 MiB; old gen 28,388 MiB; probe 2/306 |
| cd-1..3 | **C-D** | default | `full-00` … `full-07` (k = 8) | **none** 3/3 | 8 handlers active; every Get finished reading (3.5–36 s), but **no row reached the client in 900 s** (H6), and the stock client's retries made **24 full-row Get executions** per run (16 after +5 s); cache 8,175 MiB; old gen peak 21,078 / 23,795 / 21,093 MiB, live after the one Full GC **8,197.6–8,197.7 MiB** (the 8 rows' blocks); Netty direct **8,199.5–8,203.5 MiB** (8 responses copied for the write, D4); RSS ≤ 33.6 GiB; min `MemAvailable` 86.0 GiB; probe 5,102/5,103, 5,104/5,104, 5,105/5,106 |
| id-1..3 | **I-D** | default, cap 256 MiB | k = 30 full rows, then `qtr-00` | **none** 3/3 | **30/30 Gets rejected** per run (`RowTooBigException`, 3.0–3.6 s), `qtr-00` served (26 cells, 6.8–6.9 s); old gen peak 8,418 / 8,292 / 8,321 MiB (cache 7,984 MiB: 30 × 27 blocks read before the rejection, 7.8 GiB); live after Full GC 8,006 MiB; probe 671/671, 670/671, 670/671 |
| kd-12 | K-D | default | `full-00` … `full-11` (k = 12) | **none** | RS alive 120 s after the deadline; 12 handlers; every Get finished reading, no row delivered in 900 s (H6), **24 executions** (each Get re-sent once); cache 11,762 MiB; old gen peak 27,939 MiB, one Full GC → live 11,603 MiB; Netty direct 12,281 MiB; RSS 41.3 GiB; min `MemAvailable` 77.4 GiB; probe 5,105/5,106 |
| kd-16 | K-D | default | k = 16 | **none** | RS alive; 16 handlers; 32 executions (H6), no row delivered; cache 11,896 MiB; old gen peak 28,176 MiB, 5 Full GCs (no CMF), live after Full GC up to **27,846 MiB** (96 % of the 28,993 MiB GC-log capacity); worst 60-s stopped time 34.3 s; Netty direct 16,367 MiB; min `MemAvailable` 72.0 GiB; probe 4,748/4,753 |
| kd-20 | K-D | default | k = 20 | **heap OOM, exit +94.7 s** | 20 Gets done reading (no re-sends before the exit); 9 Full GCs (4 CMF), live 30,485 MiB; stopped 79.4 s / 60 s; probe 68/364 |
| kd-24 | K-D | default | k = 24 | **heap OOM, exit +62.1 s** | 17 done reading; 7 Full GCs (3 CMF), live 30,480 MiB; probe 65/358 |
| diag-d | DIAG-D (A1) | default, `HeapDumpOnOutOfMemoryError` | k = 30 | **heap OOM, exit +209.7 s** (includes writing the dump) | `jmap -histo` (non-live) at +10 s: **12,778 `byte[]` = 24,640,321,704 B** (24.6 GB of the 30 GiB heap); dump 31,990,398,214 B (sha256 `408c7140…`, stacks only per A1, deleted): **throwing thread** an RPC handler in the **read phase**, the same stack as DIAG-S (`ByteBuffAllocator.allocateOnHeap(:297)` ← `HFileBlock$FSReaderImpl.allocate(:1700)` ← `readBlockDataInternal(:1805)` ← … ← `RSRpcServices.get(:2682)` ← `CallRunner.run(:124)`); at the OOM **15 handlers were building response cell blocks** (`ByteBufferListOutputStream.write` ← `KeyValueCodec$KeyValueEncoder.write` ← `CellBlockBuilder.buildCellBlockStream(:223)` ← `ServerCall.setResponse(:308)` ← `CallRunner.run(:160)`: copy 2, on the heap) and **15 were still reading** (`RSRpcServices.get`); 15 `responseTooLarge`; probe 1/318 |

**U versus K.** K, the cap's own counter, is per Get: the `ResponseSize` of every full-row Get that finished reading was
1,070,003,858 B ≤ C = 1,073,741,824 (it equals Σ `estimatedSerializedSizeOf`, the quantity `totalBytesRead` compares
with the cap), and the 108-cell row (108 × 10,000,036 = 1,080,003,888 B > C) was rejected at its 108th cell (cal). U was measured independently of K: per
full row the RS reads **107 heap blocks = 1,070.3 MB** (the HFile is 1,070,277,506 B; the DIAG-S dump counts 204
block-size arrays averaging 10,002,543 B for two rows read 204/214 of the way), and after reading it builds a cell block of
≈ K more (in C-D: 8 Gets → live 8.2 GiB of cached blocks after GC plus 8.2 GiB of direct write copies; in B1 a single
Get, 3 s after the latch and before any retry, left 1,845–1,855 MiB live after a Full GC of the 2 GiB heap). So in each domain U ≤ C (D1 ≈ K per Get, D2 ≈ K
per Get, D5 at its 0.4 × heap limit), and the OOM comes from their sum over concurrent Gets: two Gets' blocks alone are
2.04 GB > the 1,969.6 MiB usable 2 GiB heap (T-S, read phase, before either Get could build), and thirty Gets' blocks are
30 × 1,020.7 MiB = 29.9 GiB against ≈ 28.3 GiB usable at the default heap (T-D, with 8–10 Gets past their reads). This is
the convergence row of the protocol table (U ≤ C in every domain, ΣU + B₀ > budget).

### 3.2 Deviations from the design and notes

1. **H1 golden copy** (`amendments.md`): one load, every run restored from the same read-only copy; the "35 user
   regions" of §2.5 are 34 (33 + 1).
2. **Order and aborted attempts.** After is-1, the S re-runs ts-2 … b1-3 were aborted at the pre-start check because
   is-1's master wrapper had started `HMaster clear` (H3b): no daemon was started by those attempts and none counts. The
   chain then ran H and the first six D runs before the S re-runs (each run is a clean start; order does not matter).
3. **Probe client settings** (H4) and **OOM thread from the dump** (H5).
4. **B₀ was 28.7 MB, below the 80–300 MiB predicted.** It lowers every demand by ≈ 50–270 MiB and is why the B1 single
   Get did not fail at 2 GiB (§2.4: OOM iff B₀ ≳ 57 MiB).
5. **T-S failed in the read phase with 204 of 214 blocks read** (predicted 165–190: the smaller B₀ again); no Get ever
   started building a cell block in the 2 GiB test runs. So at 2 GiB copy 1 alone (two rows' blocks) exceeds the heap;
   copy 2 is shown by B1 (1536m fails after the read, in the build), C-D (Netty write copies) and DIAG-D (15 of 30
   handlers building heap cell blocks at the OOM), not by T-S.
6. **H6 — the stock client cannot receive a ≈ 1 GiB Get response within its 60-s RPC timeout here.** In b1-* and cd-*
   every full-row Get finished on the server, but no row reached `C7Get`: the client's single Netty event loop spends
   minutes growing the frame accumulation buffer for a 1 GiB response (`ByteToMessageDecoder.cumulate` →
   `PoolArena.reallocate`, `logs/cd-1/client-jstack-excerpt.txt`; a 248 MB quarter row takes 7–8 s), the call times out
   (`hbase.rpc.timeout` 60 s), the stock client relocates the region and re-sends the Get, and the server executes it
   again (B1: every ≈ 90 s; C-D: 24 executions for 8 rows). The responses keep being written to the connection whose
   calls are gone (C-D: 8.2 GiB of Netty direct memory). This did not touch the T arms' endpoint (T-S failed at 7–9 s and
   T-D's done-reading Gets all started at the latch), but it means the C-D and B1 "rows returned" predictions failed: the
   controls survived **with three times the designed number of full-row Gets** on the server. It is a property of the
   stock 2.6.7 client, not a harness choice.
7. **C-D peak heap above the prediction** (≤ 17 GiB): old-gen peaks 21.1–23.8 GiB before the one Full GC, live after it
   8.2 GiB. The 24 Get executions of H6 explain it; the RS survived with ≥ 6 GiB of headroom after GC.
8. **T-D exits came 88–130 s after the latch** (predicted within 5 min); the K-D boundary is **17 ≤ k\* ≤ 20** (kd-16 survived with 96 % of the old gen live after GC; kd-20 and kd-24 failed), inside the predicted 15–24.
9. **B1 at 1536m** (§2.6 rule: a 2g B1 run survived): 3/3 heap OOM after the single Get finished reading, i.e. one legal
   full-row Get alone exits a 1.5 GiB RegionServer. Reported only (not the headline, not counted in V1).
10. **K-D and C-D retries.** In every surviving default-heap run the stock client re-sent each Get after its 60-s timeout
   (H6), so kd-12 and kd-16 survived 24 and 32 full-row executions; the failing k = 20 and 24 runs failed before any
   re-send. The boundary is therefore that of k concurrent first executions.

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment` — convergence, concurrency/surge (U ≤ C per Get in every
  domain, ΣU + B₀ > budget); RS heap OOM ended by `kill -9` at 2 GiB (3/3, k = 2) and at the shipped default heap 30 GiB
  (3/3, k = 30); boundary at the default heap 17 ≤ k\* ≤ 20.

| | Requirement | Met | Evidence (runs) |
|---|---|---|---|
| V1 | Endpoint in ≥ 3 clean-start runs | **yes** | T-S 3/3 (ts-1/2/3, exit +7.6/+8.1/+7.1 s) + DIAG-S (+9.1 s); T-D 3/3 (td-1/2/3, +88.2/+118.0/+130.3 s) + DIAG-D; H 1/1 at 4, 8, 16 GiB (k = 5/9/18); K-D k = 20, 24 |
| V2 | Matched control ≥ 3, no endpoint | **yes** | C-S 3/3 (quarter rows, same k, heap, path; live ≤ 525 MiB after GC, both rows returned); C-D 3/3 (k = 8 at 30 GiB; RS up with ≥ 6 GiB headroom after GC, although the stock client received no row and re-sent each Get, H6); probe ≈ 100 % in all six |
| V3 | U measured apart from K | **yes** | K: `responseTooLarge` `ResponseSize` 1,070,003,858 ≤ C per Get, `RowTooBigException` WARN at the cap (cal, I arms); U: GC logs (live heap = capacity after Full GC in every T run), DIAG-S dump (204 block-size `byte[]` = 2.04 GB, 95 % of the heap), DIAG-D `jmap -histo` (24.6 GB of `byte[]` at +10 s) and dump stacks (15 handlers building heap cell blocks), `/jmx` cache and Netty direct, B1 live heap after one Get (1,845–1,855 MiB) |
| V4 | Intervention removes the endpoint ≥ 3 | **yes** | the constraint lowered to 256 MiB in the I arms only, unmodified build: I-S 3/3 and I-D 3/3 survive; rejection **2/2 and 30/30 full-row Gets per run** (100 %, by design: they are above the lowered cap), the quarter row `qtr-00` served in all six; the same Gets kill the RS at the shipped cap (T-S, T-D) |
| V5 | First error with thread/stack + dump/histogram | **yes** | DIAG-S and DIAG-D dumps: throwing thread an `RpcServer.default.FPBQ.Fifo.handler` in `ByteBuffAllocator.allocateOnHeap` ← `HFileBlock$FSReaderImpl.allocate(:1700)` ← `readBlockDataInternal(:1805)` ← … ← `RSRpcServices.get(:2682)` ← `CallRunner.run(:124)`; every exit: VM log `Java heap space` + `kill -9` (H5), no kernel OOM line |
| V6 | Default constraints | **yes** | `rs-conf.xml` of every run: test and control arms only bring-up keys (`conf-diff.txt`); `hbase.table.max.rowsize` 1073741824, 30 handlers, LRU 0.4, cell limit 10 MiB, no quota; the cap lowered only in the I arms (the V6 exception for the intervention) |
| V7 | Acceptable budget | **yes** | 2 GiB (ideal) 3/3 and the shipped default 30 GiB (no `HBASE_HEAPSIZE`) 3/3; 4/8/16 GiB 1/1 each: no boundary up to the default heap |

- **Result:** two concurrent stock-client Gets of two legal ≈ 1 GiB rows (107 × 10 MB cells, 1,070,003,858 B each, under
  the 1 GiB `hbase.table.max.rowsize`) kill a 2 GiB RegionServer in 7–8 s (heap OOM while reading the rows' HFile blocks,
  `kill -9`, 3/3 + DIAG); thirty such Gets kill the shipped default 30 GiB heap in 88–130 s (3/3 + DIAG; boundary
  17–20 Gets). Quarter-size rows at 2 GiB, 8 rows at 30 GiB, and the cap lowered to 256 MiB survive (0/12).
- **Reason:** the only size bound on a Get is `hbase.table.max.rowsize`, checked per column family and per call against the
  row's serialized size (`StoreScanner.java:667-689`). Under the shipped on-heap LRU block cache the Get reads every 10 MB
  HFile block of the row into a heap `ByteBuffer` (`HFileBlock.java:1700`, `:1805`), the result cells point into those
  blocks, and the handler then encodes the whole row a second time into a heap response cell block
  (`CellBlockBuilder.java:223`, `ServerCall.java:308`) while the blocks are still referenced; the Netty write adds a third,
  direct copy. So one legal Get holds ≈ 2 × the row (B1: 1.85 GiB live after one Get; one Get alone exits a 1.5 GiB RS),
  and nothing sums concurrent Gets: the call queue charges request bytes (≈ 100 B per Get), the block cache evicts only
  unreferenced blocks, and only the 30 handlers bound the concurrency. At 2 GiB two Gets' blocks alone (2.04 GB, the DIAG-S
  dump) exceed the heap before either Get can build; at the default heap 30 Gets need ≈ 30 GiB of blocks plus the cell
  blocks of those done reading (DIAG-D: 15 building, 15 reading). The controls differ only in row size or in k and the
  intervention only in the cap; all survive, so the sum of legal per-call rows is the cause. Interpretation: a sizing gap
  of a fixed default (1 GiB, not derived from the heap, HBASE-10925 "fine for first cut") that counts the row once while a
  Get holds it at least twice, multiplied by the handler count — not a bypass.
- **For retry:** not applicable.
- **Owner notes:** (a) **Client type unchanged** (careless, as run: the stock 2.6.7 client with shipped settings, ordinary
  Puts and whole-row Gets, ≤ 30 concurrent readers). (b) **H6, the stock client and ≈ 1 GiB responses** (possible new
  holder): the client's Netty event loop cannot assemble a 1 GiB response within the 60-s RPC timeout here, so the stock
  client re-sends the Get and the server reads and encodes the row again (B1: 4 executions in 300 s; C-D 24, kd-16 32);
  the server keeps writing each response to the connection whose call is gone, holding a full-size Netty direct copy per
  response (C-D 8.2 GiB, kd-16 16.4 GiB of direct memory, the default direct limit = heap). This did not drive any
  endpoint here (the test arms failed before any re-send), but it multiplies the server's work for a careless client and
  is the same holder as `hbase:B6`'s D3 note and U5's outbound buffer. Proposal: an owner decision whether to record it as
  a lead for U5 (large responses to a slow reader); recommendation: add it to U5's design as a lead, not a separate case.
  (c) **B1** (single Get): survives at 2 GiB (B₀ 28.7 MB, below the predicted 80–300 MiB), fails 3/3 at 1536m in the build
  phase; reported only. (d) The K-D boundary 17–20 sits inside the predicted 15–24; kd-16 survived with 96 % of the old gen
  live after GC.
- **Node state:** pc75 after the last run (2026-12-09 05:07 MST): no process of this case (no HBase/ZooKeeper JVM, no
  client JVM, no jhat, no batch driver), no listener on 2181/16000–16030, no RS scope; both heap dumps deleted after
  analysis (`logs/deleted-dumps.txt`); `data/`, `golden/` (≈ 32 GB, hard-linked) and the 406 MB distribution copy deleted
  (recreate with `harness/load.sh`, ≈ 25 min). `/mydata/jingsong-oom-hbase/C7/` holds **103 MB**: `runs/` (34 run
  folders plus `load`, logs only), `harness/`, `conf/`, `conf-int/`, spec files, `batch.log`, `deleted-dumps.txt`.
  `B1/` next to it untouched. Node lock `/mydata/s4/NODE-LOCK` released at 05:07 MST (owner line was this case's).
