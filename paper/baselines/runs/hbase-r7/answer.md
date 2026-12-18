This is the Apache HBase tree. The most important constraint is a RegionServer heap budget check. The rest are byte limits that keep buffers from growing until the JVM runs out of memory.

## 1. RegionServer heap budget (the main one)

**Constraint:** `memstore% + blockcache% ≤ 100% − minFreeHeap%`

- **Memstore share:** `hbase.regionserver.global.memstore.size` (default 0.4), or the absolute `hbase.regionserver.global.memstore.memory.size`.
- **Block cache share:** `hfile.block.cache.size` (default 0.4), or the absolute `hfile.block.cache.memory.size`.
- **Free heap that must remain:** `hbase.regionserver.free.heap.min.memory.size`. If it isn't set, the default is 20% (`HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD = 0.2f`, `hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java:1095`).

With the defaults, 40 + 40 + 20 = 100%, so there is no headroom at all.

Where it's used:
- The check itself: `hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java:95-122`. It throws a `RuntimeException` when `usedPercent > maxAllowedUsed` (line 109). The 20% fallback is applied at line 154.
- It runs when the RegionServer starts: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java:637`.
- It runs again when the heap tuner starts: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java:135`.
- The tuner also checks its own range keys (`hbase.regionserver.global.memstore.size.max.range`/`.min.range` and `hfile.block.cache.size.max.range`/`.min.range`) with the same rule. It checks max memstore with min block cache, and min memstore with max block cache: `HeapMemoryManager.java:193-196`, using the rule at lines 233-243 and the error at line 248.
- At runtime, the tuner skips any resize that would break the rule: `HeapMemoryManager.java:381`.

## 2. Related range limits on the same settings

- **Memstore fraction must be in (0.0, 0.8]** (`MEMSTORE_HEAP_MAX_FRACTION`). A value outside that range quietly falls back to 0.4: `MemorySizeUtil.java:168-172` (absolute size) and `MemorySizeUtil.java:185` (fraction).
- **Block cache fraction must be ≤ 1.0:** `MemorySizeUtil.java:309`.
- **Low-water mark** (`hbase.regionserver.global.memstore.size.lower.limit`) is capped at 1.0: `MemorySizeUtil.java:205`.
- **Off-heap memstore** (`hbase.regionserver.offheap.global.memstore.size`):
  - It only takes effect when MSLAB is on: `MemorySizeUtil.java:239`.
  - Flushes are triggered by either the off-heap limit or the on-heap limit. This stops on-heap references to cells from causing an OOM: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RegionServerAccounting.java:172-181`.

## 3. Per-region memstore blocking

**Constraint:** `blockingMemStoreSize = hbase.hregion.memstore.flush.size × hbase.hregion.memstore.block.multiplier`

Writes to a region are blocked once its memstore reaches this size. Where it's computed: `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegion.java:940-942`.

## 4. RPC server memory limits

- **`hbase.ipc.server.max.callqueue.size`** (default 1 GB): if the request size plus the bytes already queued would exceed it, the call is rejected.
  - Read at `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/RpcServer.java:285-286`.
  - Enforced at `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/ServerRpcConnection.java:581-583`.
- **`hbase.ipc.max.request.size`** (default 256 MB): any single request larger than this is rejected.
  - Read at `RpcServer.java:294`.
  - Enforced for Netty at `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/NettyRpcFrameDecoder.java:78`, with the decoder set up at `NettyServerRpcConnection.java:75`.
  - Enforced for the simple RPC server at `hbase-server/src/main/java/org/apache/hadoop/hbase/ipc/SimpleServerRpcConnection.java:300`.
- **`hbase.server.scanner.max.result.size`**: the most bytes one scan response can return.
  - Read at `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/RSRpcServices.java:4241`.
  - Also read at `RegionCoprocessorHost.java:217`.

## 5. Replication buffer quota

**Constraint:** `replication.total.buffer.quota` (default 256 MB). This caps the total buffered edits across all replication peers; the code comments say it is there to prevent OOM.
- Defined at `HConstants.java:1028-1030`.
- Read at `hbase-server/src/main/java/org/apache/hadoop/hbase/replication/regionserver/ReplicationSourceManager.java:224`.
- Enforced at `ReplicationSourceManager.java:995` and `:1027`.
- Checked by the WAL reader at `ReplicationSourceWALReader.java:149`.

## 6. Flush and compaction batch size

**Constraint:** `hbase.hstore.compaction.kv.max` (default 10) limits how many cells are buffered per `next()` call during flushes and compactions.
- `hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/compactions/Compactor.java:111`
- `regionserver/StoreFlusher.java:117`
- `regionserver/MemStoreCompactor.java:72`
- `mob/DefaultMobStoreFlusher.java:179`
- `mob/DefaultMobStoreCompactor.java:353`

## 7. Gateway thread pools

The code comments say these defaults (100 threads) are lowered so the server "doesn't OOM easily".
- **REST:** `hbase.rest.threads.max` (default 100) and `hbase.rest.task.queue.size` (default −1, meaning the queue is unbounded). Used at `hbase-rest/src/main/java/org/apache/hadoop/hbase/rest/RESTServer.java:261-265`.
- **Thrift HTTP:** `hbase.thrift.http_threads.max`, which falls back to the Thrift max worker threads setting. Used at `hbase-thrift/src/main/java/org/apache/hadoop/hbase/thrift/ThriftServer.java:384-386`.

## 8. MapReduce snapshot jobs

Map tasks that open regions with a direct-memory (bucket) cache will likely run out of memory. So `resetCacheConfig` puts `hfile.block.cache.size` back to its default, sets `hbase.bucketcache.size` to 0 and unsets `hbase.bucketcache.ioengine`: `hbase-mapreduce/src/main/java/org/apache/hadoop/hbase/mapreduce/TableMapReduceUtil.java:266-270`.

If you only need one answer, it's section 1. It is the only check that stops the RegionServer from starting, and with the default values all of the heap is already allocated.