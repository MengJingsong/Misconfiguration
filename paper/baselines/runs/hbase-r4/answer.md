I found 11 configuration constraints in this HBase tree that limit memory use; setting any of them too high or turning them off can cause an OOM. For each, the first location is where the value is read and the second is where the limit is enforced. I read through the code but didn't test any of these by changing configs.

**Heap split between memstore and block cache (RegionServer)**

1. **`hbase.regionserver.global.memstore.size`** (default 0.4 of heap; `hbase.regionserver.global.memstore.memory.size` sets an absolute size instead). This caps total memstore memory across all regions.
   - Size check: `hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:183-191`. Values outside (0, 0.8] fall back to 0.4 with only a warning.
   - Enforced: `RegionServerAccounting.java:163`, `:174`. Writes are blocked above this mark in `MemStoreFlusher.java:713-724` (`reclaimMemStoreMemory`).
2. **`hbase.regionserver.global.memstore.size.lower.limit`** (default 0.95 of the above). This is where forced flushing stops.
   - Read: `MemorySizeUtil.java:202-211`. Values above 1.0 are clamped to 1.0.
   - Used: `RegionServerAccounting.java:71`, `:191`. `MemStoreFlusher.java:324`, `:780`.
3. **`hfile.block.cache.size` / `hfile.block.cache.memory.size`**, the on-heap block cache.
   - `MemorySizeUtil.java:272-282`, `:304-328`. Only a value above 1.0 is rejected (`:309`).
4. **`hbase.regionserver.free.heap.min.memory.size`** (default is `HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD`). This checks that memstore + block cache + required free heap stays at or under 100%.
   - Check: `MemorySizeUtil.java:95-122`.
   - Called at startup in `HRegionServer.java:637` and on heap tuning in `HeapMemoryManager.java:135`.
   - Each fraction is cut down to a whole percent before the check (`:103-105`), so the actual total can go up to about 2% of heap past the limit.
5. **`hbase.regionserver.offheap.global.memstore.size`** (MB, default 0 = off). This is the off-heap memstore limit, and it only applies when MSLAB is on.
   - `MemorySizeUtil.java:233-242`. It's checked against the off-heap limit at `RegionServerAccounting.java:174`.
   - It isn't checked against `-XX:MaxDirectMemorySize`, so a large value can exhaust direct memory.

**Per-region write limits**

6. **`hbase.hregion.memstore.flush.size` × `hbase.hregion.memstore.block.multiplier`** (default flush size from `TableDescriptorBuilder.DEFAULT_MEMSTORE_FLUSH_SIZE`; multiplier default 4, must be > 0). This is the per-region blocking memstore size.
   - Calculated: `hbase-server/.../regionserver/HRegion.java:936-942`.
   - Enforced: `HRegion.java:5113` (`checkResources`, which throws `RegionTooBusyException`).
7. **`hbase.server.keyvalue.maxsize`** (default 10 MB). This caps the size of a single cell on the server.
   - Read: `HRegion.java:908` (default at `:247`).
   - Enforced: `HRegion.java:4107-4111`, `RSRpcServices.java:968-974`. A value of 0 or less turns the check off.

**RPC server limits**

8. **`hbase.ipc.server.max.callqueue.size`** (default 1 GB). This caps the total bytes of queued and running calls.
   - Read: `hbase-server/.../ipc/RpcServer.java:285-286` (default `:153`).
   - Enforced: `ServerRpcConnection.java:581-590`. The code comments that this runs only after the whole request has been read into memory.
9. **`hbase.ipc.max.request.size`** (default 256 MB). This caps the size of a single RPC frame.
   - Read: `RpcServer.java:294` (default `:196`).
   - Enforced: `NettyRpcFrameDecoder.java:82`, `SimpleServerRpcConnection.java:300`.

**Read path limits**

10. **`hbase.server.scanner.max.result.size`** (default 100 MB). This caps the bytes returned per scanner `next` call.
    - Read: `RSRpcServices.java:4241-4242` (default `HConstants.java:796`).
    - Enforced: `RSRpcServices.java:812`, `:3701`.
    - A single row bigger than this limit is still returned in full (`HConstants.java:785-786`).
11. **`hbase.table.max.rowsize`** (default 1 GB). This caps the size of a single row read by a Get or Scan that doesn't use partial-row scanning.
    - Read: `ScanInfo.java:92` (default `HConstants.java:454`).
    - Enforced: `StoreScanner.java:428`, `:682`.

**Batch size guard (off by default)**

- **`hbase.rpc.rows.size.threshold`** + **`hbase.rpc.rows.size.threshold.reject`** (reject defaults to `false`). With the default, an oversized multi-request is only logged and still processed.
  - Read: `RSRpcServices.java:4237-4240`.
  - Check: `RSRpcServices.java:2725-2735`.

**Client side**

- **`hbase.client.write.buffer`** (default 2 MB) and **`hbase.client.keyvalue.maxsize`** (default 10 MB): `hbase-client/.../client/ConnectionConfiguration.java:119`, `:155`. The cell-size check is also read at `HTable.java:210`. I didn't trace where the write buffer is used.

**Possibly relevant**

- `hbase.bucketcache.writer.queuelength` (default 64, `BlockCacheFactory.java:231`) sets how many blocks can wait to be written into the bucket cache. Its effect on memory depends on block size.
- `hbase.regionserver.handler.count` and `hbase.ipc.server.max.callqueue.length` control concurrency and queue length in number of calls, not bytes. I didn't trace them further.