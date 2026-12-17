This is an HBase source tree. I found 10 config settings where a bad value can lead to an OOM. Most are size or count limits that keep the RegionServer heap bounded; set too high (or the guard turned off), the heap fills up. This list covers the settings that are clearly tied to memory in the code or its comments. It isn't complete: in a tree with about 6,000 files, other buffer and cache sizes can also matter.

### 1. Main constraint: memstore + block cache + reserved free heap must fit in 100% of the heap
**Constraint:** `memstore% + blockcache% ≤ 100% − minFreeHeap%`. The default for `minFreeHeap%` is 20% (`HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD`).

Settings involved:
- `hbase.regionserver.global.memstore.size` (default 0.4) or `hbase.regionserver.global.memstore.memory.size`
- `hfile.block.cache.size` or `hfile.block.cache.memory.size`
- `hbase.regionserver.free.heap.min.memory.size`

Where it's checked:
- `hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:109`: the check, in `validateRegionServerHeapMemoryAllocation`
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java:637`: called when the RegionServer starts
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java:135`: called again by the heap tuner
- `HeapMemoryManager.java:193-196` and `:242`: the same limit applied to the tuner ranges (`hbase.regionserver.global.memstore.size.max.range/min.range`, `hfile.block.cache.size.max.range/min.range`). This stops auto-tuning from pushing the heap past the limit.

### 2. Memstore size must be in (0, 0.8] of the heap
- `MemorySizeUtil.java:57` sets the 0.8 cap. It's enforced at `:168-170` (absolute byte size) and `:185` (fraction). Out-of-range values silently fall back to 0.4.
- `hfile.block.cache.size` must be ≤ 1.0: `MemorySizeUtil.java:309`

### 3. Global memstore flush limits (high/low watermarks)
- `hbase.regionserver.global.memstore.size.lower.limit` (default 0.95, capped at 1.0): `MemorySizeUtil.java:205`
- Used to force flushes: `RegionServerAccounting.java:163` (high mark) and `:195` (low mark)
- Off-heap case: `hbase.regionserver.offheap.global.memstore.size` is checked against **both** the off-heap limit and the on-heap limit. The comment says this is "to avoid OOME" from on-heap references to off-heap cells: `RegionServerAccounting.java:172-181`. That setting only takes effect when MSLAB is enabled (`MemorySizeUtil.java:239`).

### 4. Per-region memstore blocking size
**Constraint:** `blockingMemStoreSize = hbase.hregion.memstore.flush.size × hbase.hregion.memstore.block.multiplier` (default 4; must be > 0, `HConstants.java:474`)
- Calculated at `HRegion.java:940-942`
- Enforced at `HRegion.java:5113`: writes are rejected with `RegionTooBusyException` so a memstore can't grow without limit.

### 5. RPC call queue size
**Constraint:** `hbase.ipc.server.max.callqueue.size` (default 1 GB). Total bytes of queued and running calls must stay under it.
- Read at `RpcServer.java:286`
- Enforced at `ServerRpcConnection.java:582-583`. The check runs only after the request has been read in full, so a value close to heap size can still cause an OOM.

### 6. Max single RPC request size
**Constraint:** `hbase.ipc.max.request.size` (default 256 MB, `RpcServer.java:196`)
- Read at `RpcServer.java:294`
- Enforced at `SimpleServerRpcConnection.java:300` and through `NettyRpcFrameDecoder` (`NettyServerRpcConnection.java:75`)

### 7. Max row size for Get/Scan
**Constraint:** `hbase.table.max.rowsize` (default 1 GB, `HConstants.java:454`)
- Read at `ScanInfo.java:92`
- Enforced at `StoreScanner.java:428` and `:682`. Related: filters with `hasFilterRow()` must load a whole row at once, and the code warns this can run out of memory on very large rows (`RegionScannerImpl.java:453-457`).

### 8. Server-side scanner result size
**Constraint:** `hbase.server.scanner.max.result.size`
- `RSRpcServices.java:4241` and `RegionCoprocessorHost.java:217`

### 9. Flush/compaction batch size
**Constraint:** `hbase.hstore.compaction.kv.max` (default 10, `HConstants.java:371`). The code comment says the limit exists "to avoid OOME" (`DefaultMobStoreCompactor.java:353`).
- Used at `Compactor.java:111`, `StoreFlusher.java:117`, `MemStoreCompactor.java:72` and `DefaultMobStoreFlusher.java:179`

### 10. MapReduce Import: sorting in reducer memory
**Constraint:** `import.bulk.hasLargeResult` (default false). If it's left false when bulk output has very wide rows, the reducer sorts cells in memory, which can run out of memory (the usage text at `Import.java:891-893` says so).
- Checked at `Import.java:831`: when true, the job switches to `CellSortImporter`/`CellReducer`, which sorts with the MapReduce framework instead.

**Bottom line:** constraint #1 (`MemorySizeUtil.java:109`) is the only one the RegionServer checks at startup and refuses to start on. The rest are runtime limits that each bound one part of heap use.