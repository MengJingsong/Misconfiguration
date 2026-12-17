This is the Apache HBase source tree. I traced the main memory-related settings from where each key is defined to where the code enforces it. Each item below gives the limit, where the setting is read, and the line that enforces it. It covers the main guards, not every setting that affects memory.

### RegionServer heap budget (startup check)
1. **Memstore plus block cache must leave a minimum of heap free.** The settings are `hbase.regionserver.global.memstore.size` (default 0.4), or `…global.memstore.memory.size`, plus `hfile.block.cache.size`, or `hfile.block.cache.memory.size`. Together they must leave the space set by `hbase.regionserver.free.heap.min.memory.size`, otherwise 20% of the heap. If they don't, startup fails.
   - Check: `hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:95-121` (throws at :109)
   - Called from: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java:637` and `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java:135`
2. **Global memstore fraction must be in (0, 0.8].** If it isn't, it silently falls back to 0.4.
   - `MemorySizeUtil.java:183-192`
3. **On-heap block cache size (`hfile.block.cache.size` must be ≤ 1.0).** This sets the size of the L1 cache.
   - Check: `MemorySizeUtil.java:304-328` (throws at :309)
   - Used at: `hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java:139`

### Memstore limits (writes are blocked or flushed before the heap fills)
4. **Global memstore high and low watermarks.** These are `hbase.regionserver.global.memstore.size` and `.size.lower.limit` (default 0.95, capped at 1.0), or `hbase.regionserver.offheap.global.memstore.size` for off-heap.
   - Settings read: `MemorySizeUtil.java:200-252`
   - Enforced: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java:56-74`, checked at `:159-164`
5. **Per-region blocking size** = `hbase.hregion.memstore.flush.size` × `hbase.hregion.memstore.block.multiplier` (default 4).
   - Calculated: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java:936-942`
   - Enforced (`RegionTooBusyException`): `HRegion.java:5113`

### RPC server (incoming requests)
6. **`hbase.ipc.server.max.callqueue.size`** (default 1 GB). This caps the total bytes of queued and running calls.
   - Read: `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java:285-286`
   - Enforced: `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java:581-590`
   - The code's own comment says the check runs late, after the whole request has already been read into memory.
7. **`hbase.ipc.max.request.size`** (default 256 MB). This caps the size of a single RPC.
   - Read: `RpcServer.java:294`
   - Enforced: `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:300` and `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java:78`
8. **`hbase.server.allocator.max.buffer.count` and `.buffer.size`.** These size the ByteBuff pool. The count defaults to a value based on `hbase.regionserver.handler.count`.
   - `hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java:163-186`, cap checked at `:386`

### Scans and reads
9. **`hbase.server.scanner.max.result.size`.** This caps the bytes returned per scan RPC.
   - Read: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java:4241`
   - Applied: `RSRpcServices.java:812` and `:3701`
10. **`hbase.table.max.rowsize`.** This caps the bytes read for one row (`RowTooBigException`).
    - Read: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScanInfo.java:92`
    - Enforced: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java:428` and `:682`
11. **`hbase.client.scanner.max.result.size`** (client side). The async prefetch scanner buffers up to twice this value.
    - Read: `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java:136`
    - Used: `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientScanner.java:131-133` and `:440`; `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ClientAsyncPrefetchScanner.java:88`

### Cell and mutation size
12. **`hbase.server.keyvalue.maxsize`** (server side).
    - Key: `HRegion.java:246`
    - Read: `HRegion.java:908`
    - Enforced: `HRegion.java:4107-4111` and `RSRpcServices.java:968-974`
13. **`hbase.client.keyvalue.maxsize`** (client side).
    - Read: `ConnectionConfiguration.java:155`
    - Enforced: `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionUtils.java:528-531`
14. **`hbase.client.write.buffer`.** This is the buffered mutator's flush threshold.
    - Read: `ConnectionConfiguration.java:119`
    - Enforced: `hbase-client/src/main/java/org/apache/hadoop/hbase/client/BufferedMutatorImpl.java:293` and `hbase-client/src/main/java/org/apache/hadoop/hbase/client/AsyncBufferedMutatorImpl.java:207`

### Caches and replication
15. **`hbase.bucketcache.size`** (in MB, must be ≥ 1) and **`hbase.bucketcache.writer.queuelength`.**
    - `MemorySizeUtil.java:350-358`
    - `BlockCacheFactory.java:220-231`
    - Off-heap engines use direct memory, so this has to fit within `-XX:MaxDirectMemorySize`.
16. **`hbase.replication.source.total.buffer`.** This caps the WAL entries buffered for replication across all sources.
    - Read: `hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java:224`
    - Enforced: `ReplicationSourceManager.java:995` and `:1027`

Two risks stand out:
- **Callqueue check runs too late (#6):** the request is already in memory when the check runs.
- **Invalid memstore fraction (#2):** a value outside the allowed range is replaced by 0.4 with only a log warning.

Also, the heap check (#1) truncates each fraction to a whole percent before comparing (`MemorySizeUtil.java:103-105`). The memstore and block cache can therefore add up to slightly more than the allowed limit and still pass.