This is the Apache HBase source tree. I found 14 settings that bound memory use; set too high, or effectively disabled, each can make a JVM run out of memory. Items 1–9 are server-side (RegionServer heap, RPC and replication), 10–12 are the REST and Thrift servers and the HBase client, and 13–14 are MapReduce jobs. I found these by reading the code, not by running anything.

### The one hard startup check

**1. Memstore + block cache + required free heap ≤ 100% of heap**
- **Constraint:** memstore share (`hbase.regionserver.global.memstore.size`, default 0.4, or `...global.memstore.memory.size` in bytes) plus block cache share (`hfile.block.cache.size`, default 0.4, or `hfile.block.cache.memory.size`) must be no more than 100% minus the required free heap. The free heap is `hbase.regionserver.free.heap.min.memory.size`, or 20% if that isn't set. Breaking this throws a `RuntimeException`.
- **Check:** `hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:95-121`, with the 20% default at `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java:1095` and the free-heap value read at `MemorySizeUtil.java:143-155`.
- **Called from:** `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java:637` and `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java:135`.

### RegionServer memory limits

**2. Global memstore heap share, allowed range (0, 0.8]**
- **Constraint:** values outside the range are only logged, and the code falls back to 0.4.
- **Code:** `MemorySizeUtil.java:183-193` (fraction), `:164-172` (byte size), `:259-266` (on-heap limit).
- **Enforced:** `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java:163` (high-water mark) and `:195` (low-water mark).

**3. Memstore low-water mark (`hbase.regionserver.global.memstore.size.lower.limit`)**
- **Constraint:** capped at 1.0; default 0.95 of the global limit.
- **Code:** `MemorySizeUtil.java:200-229`.

**4. Off-heap memstore (`hbase.regionserver.offheap.global.memstore.size`, in MB)**
- **Constraint:** only takes effect when MSLAB is enabled. Even then, the on-heap limit (item 2) is still checked, because the cell references themselves live on the heap. The code comment at `RegionServerAccounting.java:172` says this is "to avoid OOME".
- **Code:** `MemorySizeUtil.java:232-252`; enforced at `RegionServerAccounting.java:174-181`.

**5. On-heap block cache**
- **Constraint:** `hfile.block.cache.size` must be ≤ 1.0. `hfile.onheap.block.cache.fixed.size` overrides it when smaller.
- **Code:** `MemorySizeUtil.java:304-329`.

**6. Per-region memstore blocking (`hbase.hregion.memstore.block.multiplier`)**
- **Constraint:** must be > 0, default 4. Writes block when a region's memstore reaches flush size × multiplier.
- **Code:** `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java:940-942`.

**7. Cells per batch during flush and compaction (`hbase.hstore.compaction.kv.max`)**
- **Constraint:** default 10. The MOB compactor's comment says this limit is there "to avoid OOME" (`DefaultMobStoreCompactor.java:353`).
- **Code:**
  - `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/compactions/Compactor.java:111`
  - `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreFlusher.java:117`
  - `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreCompactor.java:72`
  - `hbase-server/src/main/java/org/apache/hadoop/hbase/mob/DefaultMobStoreFlusher.java:179`

**8. Maximum row size for a Get or Scan (`hbase.table.max.rowsize`)**
- **Constraint:** default 1 GB; larger rows throw `RowTooBigException`.
- **Code:** read at `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/ScanInfo.java:92`; enforced at `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/StoreScanner.java:428` and `:682`.

**9. Server scan response size (`hbase.server.scanner.max.result.size`)**
- **Constraint:** default 100 MB.
- **Code:** `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java:4241` and `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionCoprocessorHost.java:217`.

### RPC server

**10. Total size of queued and running calls (`hbase.ipc.server.max.callqueue.size`)**
- **Constraint:** default 1 GB.
- **Code:** read at `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java:285`; enforced at `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java:581-591`.
- **Caveat:** the check runs only after the whole request has been read into memory (the comment at `:579` says so).

**11. Single request size (`hbase.ipc.max.request.size`)**
- **Constraint:** default 256 MB.
- **Code:** read at `RpcServer.java:294`; enforced at `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:300` and through `NettyServerRpcConnection.java:75` / `NettyRpcFrameDecoder.java:82`.

**12. RPC buffer pool size (`hbase.server.allocator.max.buffer.count` × `hbase.server.allocator.buffer.size`)**
- **Constraint:** if the count isn't set, it defaults to handler count × buffers per 2 MB × 2.
- **Code:** `hbase-common/src/main/java/org/apache/hadoop/hbase/io/ByteBuffAllocator.java:178-193`.

### Replication

**13. Total replication buffer across all peers (`replication.total.buffer.quota`)**
- **Constraint:** default 256 MB. The doc comment at `HConstants.java:1024` says it prevents OOM when there are many peers.
- **Code:** read at `hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java:224`; enforced at `:995` and `:1027`.

**14. Per-source batch size (`replication.source.size.capacity`)**
- **Constraint:** default 64 MB.
- **Code:** `hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceWALReader.java:101`.

### REST and Thrift servers, and the HBase client

**15. REST server thread pool**
- **Constraint:** maximum 100 threads by default, with the comment "so that REST server doesn't OOM easily". The task queue is unbounded unless `REST_THREAD_POOL_TASK_QUEUE_SIZE` is > 0.
- **Code:** `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/RESTServer.java:256-268`.

**16. Thrift HTTP server thread pool**
- **Constraint:** maximum threads capped for the same stated reason.
- **Code:** `hbase-thrift/src/main/java/org/apache/hadoop/hbase/thrift/ThriftServer.java:377-386`.

**17. Client write buffer and scan result size (`hbase.client.write.buffer`, `hbase.client.scanner.max.result.size`)**
- **Code:** `hbase-client/src/main/java/org/apache/hadoop/hbase/client/ConnectionConfiguration.java:119` and `:136`.

### MapReduce

**18. Snapshot-reading map tasks: block cache settings forced back to on-heap**
- **Constraint:** `resetCacheConfig` sets `hfile.block.cache.size` back to its default, sets `hbase.bucketcache.size` to 0 and clears the bucket cache IO engine. Its comment says a direct-memory cache "will likely cause the map tasks to OOM".
- **Code:** `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/TableMapReduceUtil.java:266-270`.

**19. Import with very large results (`HAS_LARGE_RESULT`)**
- **Constraint:** the tool's usage text warns that sorting a large result in memory in the reducer can cause OOME, and tells users to set this option to true.
- **Code:** `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/Import.java:891-893`.

**Gaps in the checks:**
- Only item 1 stops startup. An out-of-range memstore fraction is quietly replaced by 0.4.
- Most of the other limits only cap usage while running. If you raise them past what the heap can hold, nothing stops you.
- I didn't find any code that checks off-heap settings against `-XX:MaxDirectMemorySize`. That covers item 4, the bucket cache (`hbase.bucketcache.size`, `MemorySizeUtil.java:350-358`) and the buffer pool in item 12.