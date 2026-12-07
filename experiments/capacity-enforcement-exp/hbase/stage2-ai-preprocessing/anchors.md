# Stage 2 — HBase calibration anchors

The fixed rows repeated in every HBase stage-2 batch (playbook, "Anchor every batch"). **All
18 must come back band A.** If any does not, re-run that batch.

Cassandra's anchors were rows that already had stage-3 verdicts. HBase has none yet, so, as for
Hadoop, these were picked on 2026-12-07 by reading the source at each row against Rules 1–3
(method README §3.4–§3.6). These are **anchor-level reads, not stage-3 case files**: each one
checks the limit, the gated allocation and the decision point, but none has a §9 test design,
and none is in a stage-3 `_INDEX.md`. When stage 3 reaches one of these rows it writes the case
file as usual and may refine what is noted here.

Source: `systems/hbase/source/` @ `rel/2.6.7`. `uid` is `path:line#n` exactly as
`make-stage2-batches.py` builds it (n = 1-based index among comparisons on that line, in CSV
order). All 18 are in `codeql-queries/results/hbase/NarrowedIfStatements.csv`, all magnitude
class. Defaults are from `hbase-common/src/main/resources/hbase-default.xml` where the key is
listed there, otherwise from the constant cited.

## Selection

- **Strong anchors only.** Every row below has a limit that bounds memory or disk bytes, an
  allocation it gates, and a disallow branch that visibly withholds, reroutes or stalls that
  allocation.
- **Spread.** 14 `hbase-server`: RPC server 4 (rows 1–4), RegionServer request handling 2
  (5, 6), memstore 2 (7, 8), scanner 1 (9), store-file tracking 1 (10), block cache 2 (11, 12),
  replication 1 (13), space quota (disk) 1 (14); 1 `hbase-common` (ByteBuffAllocator, 15);
  3 `hbase-client` (16–18). **WAL has none:** its only size-like rows are roll triggers
  (`AsyncFSWAL.java:389#1`, `FSHLog.java:716#1`, `logrollsize`) and `maxLogs` (rejected below).
  **Disk is thin:** HBase writes through HDFS and has no local free-space check that gates a
  write (the one free-space row, `FileIOEngine.java:84#1`, only logs), so the space-quota bulk
  load check (row 14) is the disk anchor.
- **Covering the row shapes stage 2 will see:** a usage side that renders as `... + ...`
  (rows 3, 7, 17); a method-call usage side (`getResponseCellSize()`,
  `getGlobalMemStoreHeapSize()`, `heapSize()`, `get()`, `getSerializedSize()`); a limit passed in
  as a parameter (row 16, `maxKeyValueSize`; row 2's `maxFrameLength` is a constructor
  parameter); a limit on another object (`this.rpcServer.maxRequestSize`, `r.maxCellSize`, rows
  1, 6); a limit computed into a local (row 12, `hardLimitSize`; row 14,
  `sizeAvailableForBulkLoads` = quota limit − usage); a hardcoded constant (row 10); a limit
  that is a runtime quota, not a config key (row 14); `>` (most), `>=` (rows 8, 12, 15, 18),
  `<` with the allow branch on true (row 4) and `<=` with the allow branch on true (row 17).
  **Not covered:** a limit on the left and a method-call limit. No HBase row of either shape
  passed: the candidates read (`FileIOEngine.java:84#1` `totalSpace < sizePerFile`,
  `LruBlockCache.java:352#1` `get() > acceptableSize()`, `BucketCache.java:1551#1`,
  `StoreFileTrackerBase.java:155#1`) are rejected below.
- **Neighbours on the same line are not anchors.** `SimpleRequestController.java:514#1`
  (`currentRequestSize == 0`, the "accept at least one row" half, equality class),
  `StoreFileListFile.java:113#1` (`length <= 0`), `AbstractFSWAL.java:699#1` (`logCount > 0`)
  and `HFileBlockIndex.java:1147#1` (`i >= minIndexNumEntries`) are the sanity/disable halves of
  the same conditions. `RSRpcServices.java:823#2` (`... + ... > maxQuotaResultSize`, block bytes
  scanned plus exception bytes against the same limit) is the other disjunct of row 5's
  condition; it is left out only so that the anchor's text is the cell-size half. Stage 2 bands
  them on their own merits.

### Rejected candidates

| uid (short) | Row | Why not an anchor |
|---|---|---|
| `StoreScanner.java:428#1` | `totalScannersSoughtBytes >= maxRowSize` | sums the first cell peeked from each store scanner during a seek; those bytes are not held, and what the throw withholds (the next `seek`) has no clear byte cost. Row 9 is the same key's clean check |
| `HRegion.java:4109#1` | `newCellSize > maxCellSize` | same key as row 6, on the Increment/Append path; the grown cell is already built (`:4097–4105`) before the check, which withholds only its WAL/memstore write. Sound, but a reader may split on "already allocated" |
| `LruBlockCache.java:352#1` | `get() > acceptableSize()` | `setMaxSize` only starts eviction; nothing is withheld (reclamation trigger) |
| `AbstractFSWAL.java:699#2` | `logCount > maxLogs` | `hbase.regionserver.maxlogs`: over it, `findRegionsToForceFlush` picks regions to flush so old WALs can be archived; new WALs are still rolled. A reclamation trigger, not a gate |
| `BalancedQueueRpcExecutor.java:59#1` | `size() >= currentQueueLimit` | `hbase.ipc.server.max.callqueue.length`: a count of queued calls whose size ranges up to `hbase.ipc.max.request.size`; per-item size is not fixed, so Rule 2 is arguable. The bytes are bounded by row 3 |
| `HFileBlockIndex.java:1147#2` | `getRootSize() >= maxChunkSize` | writes an intermediate index block when the chunk is full and carries on: writer rollover (Rule 2 edge case) |
| `AsyncBufferedMutatorImpl.java:207#1` | `bufferedSize >= writeBufferSize` | `hbase.client.write.buffer`: drains and sends the buffer; the drained batch goes in flight with no outstanding-bytes cap in this class, so the bytes move rather than being withheld (flush trigger) |
| `FileIOEngine.java:84#1` | `totalSpace < sizePerFile` | limit on the left (disk), but the branch only logs; `setLength(sizePerFile)` runs regardless (`:95`) |
| `MemStoreLABImpl.java:152#1`, `:187#1` | `size > maxAlloc` | `hbase.hregion.memstore.mslab.max.allocation` (a parameter): a large cell is not copied into an MSLAB chunk and stays on heap. Both sides are memory and the total is unchanged; a reroute readers may split on |
| `BoundedEntryBuffers.java:38#1` | `totalBuffered < maxHeapUsage` | decides when a WAL-split buffer is handed to a writer (flush trigger); the stall on `hbase.regionserver.hlog.splitlog.buffersize` is the `while` at `EntryBuffers.java:83`, which is not in the corpus |
| `StoreFileTrackerBase.java:155#1` | `totalCompactedFilesSize <= getCacheCompactedBlocksOnWriteThreshold()` | one conjunct of a feature that is off by default (threshold `Long.MAX_VALUE`); it gates cache-on-write into a block cache that has its own limit |
| `HStore.java:639#1` | `length() > getLong()` | bulk-load file larger than `hbase.hregion.max.filesize`: logs only |
| `BlockingRpcConnection.java:153#1` (client) | `size() >= maxQueueSize` | `hbase.ipc.client.write.queueSize`: a count of calls of unbounded size, as `BalancedQueueRpcExecutor` |

## The anchors

| # | uid (path under `<module>/src/main/java/org/apache/hadoop/hbase/`) | Row text | Limit (config key) | Gated allocation and disallow effect | Pattern |
|---|---|---|---|---|---|
| 1 | `hbase-server` :: `ipc/SimpleServerRpcConnection.java:300#1` | `dataLength > maxRequestSize` | `hbase.ipc.max.request.size`, default 256 MiB (`RpcServer.java:181`, `:196`, read at `:294`) | `SimpleRpcServer` (the non-default RPC server): logs, answers `RequestTooBigException` and returns −1 to close the connection (`:352`) before `initByteBuffToReadInto(dataLength)` (`:359` → `bbAllocator.allocate(length)` at `:378`, the request buffer) | (c) |
| 2 | `hbase-server` :: `ipc/NettyRpcFrameDecoder.java:78#1` | `frameLength > maxFrameLength` | same key, passed as the decoder's constructor parameter (`NettyServerRpcConnection.java:75`) | default `NettyRpcServer`: sets `requestTooBig` (`:79`), answers or closes the channel (`:91`) and from then on skips incoming bytes (`:60`), so the frame is never accumulated and sliced out (`:103`) | (a) |
| 3 | `hbase-server` :: `ipc/ServerRpcConnection.java:581#1` | `... + ... > maxQueueSizeInBytes` | `hbase.ipc.server.max.callqueue.size`, default 1 GiB (`RpcServer.java:286`, `:153`) | request size + bytes of all queued calls over the limit: error response and `return` (`:586–590`) before the call parameter is decoded, the `ServerCall` created (`:653`) and dispatched to the call queue (`:656`), where it holds its request buffer. The request bytes themselves are already read (comment `:578–579`) | (c) |
| 4 | `hbase-server` :: `ipc/NettyRpcServerChannelWritabilityHandler.java:95#1` | `outboundBytes < fatalThreshold` | `hbase.server.netty.writable.watermark.fatal` (`NettyRpcServer.java:127`), default 0 = off (`:89`) | the allow branch is the true side (`return false`). At or over the threshold `handleFatalThreshold` closes the channel (`:104`) and returns true; `write` (`:66`) then fails the promise and releases the response (`:72`) instead of adding it to the channel's outbound buffer (`:76`) | (b) |
| 5 | `hbase-server` :: `regionserver/RSRpcServices.java:823#1` | `getResponseCellSize() > maxQuotaResultSize` | `hbase.server.scanner.max.result.size`, default 100 MiB, capped by the user's read quota (`:812`, read at `:4241`) | in a multi request, once the response cells exceed the limit every remaining action gets a `MultiActionResultTooLarge` (`:831–853`) and `continue`s, so no further `Get` is run and its `Result` built (`:871–873`). Applies when the client supports immediate retry (`isRetryImmediatelySupported()`, the same condition) | (a) |
| 6 | `hbase-server` :: `regionserver/RSRpcServices.java:972#1` | `size > maxCellSize` | `hbase.server.keyvalue.maxsize`, default 10485760 (`HRegion.java:245–247`, read at `:908`); ≤ 0 disables (`:968`) | `checkCellSizeLimit` throws `DoNotRetryIOException`, so the mutation is never applied: e.g. `:3088` precedes `region.put` at `:3091`, and `:687` precedes `mutations.add(put)` at `:689` (no WAL entry, no memstore cell) | (c) |
| 7 | `hbase-server` :: `regionserver/HRegion.java:5113#1` | `... + ... > blockingMemStoreSize` | `hbase.hregion.memstore.flush.size` (128 MiB, or the table's) × `hbase.hregion.memstore.block.multiplier` (4) (`:929–942`) | `checkResources` requests a flush and throws `RegionTooBusyException` (`:5114–5129`), called at `:4592` before `doMiniBatchMutate` (`:4601`): the write is not added to the region's memstore; the client backs off and retries. Meta regions are exempt (`:5108`) | (c) |
| 8 | `hbase-server` :: `regionserver/RegionServerAccounting.java:163#1` | `getGlobalMemStoreHeapSize() >= globalMemStoreLimit` | `hbase.regionserver.global.memstore.size`, default 0.4 of heap (`MemorySizeUtil.java:39`, `:53`) | `isAboveHighWaterMark` returns `ABOVE_ONHEAP_HIGHER_MARK`; `MemStoreFlusher.reclaimMemStoreMemory` (`:709`) reads it and blocks the RPC handler (`blockSignal.wait`, `:753`) until it drops, before mutate adds to the memstore (called at `RSRpcServices.java:672`, `:3018`). On-heap memstore branch; `:174`/`:178` are the off-heap ones | (b) |
| 9 | `hbase-server` :: `regionserver/StoreScanner.java:682#1` | `totalBytesRead > maxRowSize` | `hbase.table.max.rowsize`, default 1 GiB (`HConstants.java:449`, `:454`; `ScanInfo.java:92`) | throws `RowTooBigException` (`:689`), ending the loop that adds the row's cells to `outResult` (`:667`): the result held for one row is capped at the limit plus one cell. User scans only (`matcher.isUserScan()`) | (c) |
| 10 | `hbase-server` :: `regionserver/storefiletracker/StoreFileListFile.java:113#2` | `length > MAX_FILE_SIZE` | hardcoded 16 MiB (`:90`) | `load` throws before `data = new byte[length]` (`:117`); the length is read from the track file. Used with the file-based store file tracker | (c) |
| 11 | `hbase-server` :: `io/hfile/LruBlockCache.java:396#1` | `heapSize() > maxBlockSize` | `hbase.lru.max.block.size`, default 16 MiB (`:147–148`, read at `:275`) | `cacheBlock` counts a failed insert and returns, so the block is not cloned on heap (`:429`) or put in the cache map (`:432`) | (a) |
| 12 | `hbase-server` :: `io/hfile/LruBlockCache.java:415#1` | `currentSize >= hardLimitSize` | `hfile.block.cache.size` (0.4 of heap) × `hbase.lru.blockcache.acceptable.factor` (0.99) × `hbase.lru.blockcache.hard.capacity.limit.factor` (1.2) (`:103–110`, `:134`, `:141`; computed at `:414`) | returns without caching (`stats.failInsert()`, `:416`) and starts eviction, so no `LruCachedBlock` is added (`:430–432`) | (a) |
| 13 | `hbase-server` :: `replication/regionserver/ReplicationSourceManager.java:1027#1` | `get() > totalBufferLimit` | `replication.total.buffer.quota`, default 256 MiB (`HConstants.java:1028`, `:1030`; read at `:224`) | `checkBufferQuota` returns false; `ReplicationSourceWALReader` (`:149`, `:277–281`) sleeps and `continue`s instead of reading the next batch of WAL entries into memory (`readWALEntries`, `:178`). One batch can overshoot | (b) |
| 14 | `hbase-server` :: `quotas/policies/DefaultViolationPolicyEnforcement.java:72#1` | `size > sizeAvailableForBulkLoads` | the table's or namespace's **space quota** limit (set with `set_quota TYPE => SPACE`) minus its usage (`:63`); needs `hbase.quota.enabled` (default false, `QuotaUtil.java:70`) | `computeBulkLoadSize` throws `SpaceLimitingException`, called at `RSRpcServices.java:2446` before `region.bulkLoadHFiles` (`:2459`): the HFiles are not moved into the region, so its on-disk bytes do not grow. **Disk** | (c) |
| 15 | `hbase-common` :: `io/ByteBuffAllocator.java:386#1` | `c >= maxBufCount` | `hbase.server.allocator.max.buffer.count` (`:71`), default `hbase.regionserver.handler.count` (30) × (2 MiB / `hbase.server.allocator.buffer.size` 65 KiB) × 2 (`:182–185`) | `getBuffer` returns null instead of `ByteBuffer.allocateDirect(bufSize)` (`:398`); `allocate` stops taking pool buffers (`:322`) and allocates the rest on heap (`:332`): direct memory is withheld and the allocation rerouted to heap | (b) |
| 16 | `hbase-client` :: `client/ConnectionUtils.java:531#1` | `getSerializedSize() > maxKeyValueSize` | parameter; callers pass `hbase.client.keyvalue.maxsize`, default 10485760 (`ConnectionConfiguration.java:48–49`, `:155`); ≤ 0 disables (`:528`) | `validateMutation` throws `IllegalArgumentException` before the mutation is buffered (`BufferedMutatorImpl.java:196` → `writeAsyncBuffer.addAll` at `:205`) or sent (`RawAsyncTableImpl.java:289`) | (c) |
| 17 | `hbase-client` :: `client/SimpleRequestController.java:514#2` | `... + ... <= maxHeapSizePerRequest` | `hbase.client.max.perrequest.heapsize`, default 4 MiB (`:60`, `:66`, read at `:133`) | the allow branch is the true side. Otherwise `RequestHeapSizeChecker` returns `SKIP` (`:517`); `AsyncProcess.submit` (`:283–297`) adds only `INCLUDE` rows to the per-server multi request, so the row is withheld from this request and left for a later submit | (b) |
| 18 | `hbase-client` :: `client/AsyncTableResultScanner.java:106#1` | `cacheSize >= maxCacheSize` | 2 × `hbase.client.scanner.max.result.size` (2 MiB) or the scan's own max result size (`RawAsyncTableImpl.java:657–668`) | `stopPrefetch` suspends the scan (`:84`); `AsyncScanSingleRegionRpcRetryingCaller` (`:561–570`) reads the suspended state and returns without the next scan RPC, so no more results are fetched into the cache until it drains to half (`:184`). The check follows the add, so one response can overshoot | (b) |
