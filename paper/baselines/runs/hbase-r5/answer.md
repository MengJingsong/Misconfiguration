This source tree is Apache HBase. I found 13 settings that cap how much memory a process can use; set them wrong and it can run out of memory. Each row below shows the default, the file:line where the code reads or enforces it, and how it leads to OOM. I checked every file:line listed against the code.

### 1. How the RegionServer heap is divided (checked at startup)

| Constraint | Where it's used | Why it matters |
|---|---|---|
| **Memstore % + block cache % ≤ 100% − required free heap.** The keys are `hbase.regionserver.global.memstore.size` (or `.memory.size`), `hfile.block.cache.size` (or `.memory.size`) and `hbase.regionserver.free.heap.min.memory.size`. If no free-heap size is set, 20% of the heap must stay free (`HConstants.java:1095`). | Check at `hbase-server/.../io/util/MemorySizeUtil.java:95-121`. Called from `HRegionServer.java:637` and `HeapMemoryManager.java:135`. | If memstore and block cache together claim nearly the whole heap, nothing is left for RPC, compaction and other work. The RegionServer refuses to start in that case. |
| **Global memstore fraction must be in (0, 0.8].** `hbase.regionserver.global.memstore.size`, default 0.4. | `MemorySizeUtil.java:183-192`, plus the explicit-bytes form at `:164-172` | Out-of-range values silently fall back to 0.4. This sets the global upper limit at which writes are blocked and memstores are flushed. |
| **`hbase.regionserver.global.memstore.size.lower.limit` ≤ 1.0** (default 0.95) | `MemorySizeUtil.java:200-211` | If the lower watermark is set too close to the upper limit, flushes start late. |
| **`hfile.block.cache.size` ≤ 1.0** | `MemorySizeUtil.java:309-311` | A value above 1.0 is rejected outright. |
| **`hbase.regionserver.offheap.global.memstore.size`** (in MB, off-heap) | `MemorySizeUtil.java:233-242` | Memory outside the Java heap. If it's bigger than `-XX:MaxDirectMemorySize`, you get a direct-memory OOM. |
| **`hbase.bucketcache.size`** (must be ≥ 1 MB) | `MemorySizeUtil.java:352-357` | Same as above when the bucket cache is off-heap. |

### 2. RPC server limits

| Constraint | Where it's used | Why it matters |
|---|---|---|
| **`hbase.ipc.server.max.callqueue.size`** (default 1 GB) | Read at `RpcServer.java:285-286`, enforced at `ServerRpcConnection.java:581-591` | Caps the total bytes of queued requests. The comment there notes the check runs only after the request has already been read in. |
| **`hbase.ipc.max.request.size`** (default 256 MB) | Read at `RpcServer.java:294`. Enforced at `NettyRpcFrameDecoder.java:78` and `SimpleServerRpcConnection.java:300`. Also reused for replication at `HBaseInterClusterReplicationEndpoint.java:189`. | Caps the size of a single request. Raising it lets one request allocate a huge buffer. |

### 3. Per-region and per-row limits

| Constraint | Where it's used | Why it matters |
|---|---|---|
| **`hbase.hregion.memstore.flush.size` × `hbase.hregion.memstore.block.multiplier`** (both must be > 0, `HConstants.java:474, 483`; multiplier defaults to 4) | Computed at `HRegion.java:936-942`, enforced at `HRegion.java:5113` | Above this size, writes to the region are blocked. Large values let one region's memstore grow very large. |
| **`hbase.server.keyvalue.maxsize`** (default 10 MB) | Read at `HRegion.java:908`, enforced at `HRegion.java:4107-4111` and `RSRpcServices.java:968-974` | Caps the size of a single cell. Setting it to 0 turns the check off. |
| **`hbase.table.max.rowsize`** (default 1 GB, `HConstants.java:454`) | Read at `ScanInfo.java:92`, enforced at `StoreScanner.java:428` and `:682` | Caps how many bytes a user scan reads for one row. Very wide rows above the limit fail instead of exhausting the heap. |

### 4. Scans and compaction

| Constraint | Where it's used |
|---|---|
| **`hbase.server.scanner.max.result.size`** (default 100 MB) | `RSRpcServices.java:4241`, applied at `:3437-3444` |
| **`hbase.client.scanner.max.result.size`** (default 2 MB) | `hbase-client/.../ConnectionConfiguration.java:136` |
| **`hbase.hstore.compaction.kv.max`** (default 10) and **`hbase.hstore.compaction.scanner.size.limit`** (default 10 MB) | `Compactor.java:111-112`, `StoreFlusher.java:117`, `MemStoreCompactor.java:72` |

### 5. Replication buffers

| Constraint | Where it's used |
|---|---|
| **`replication.total.buffer.quota`** (default 256 MB) | Read at `ReplicationSourceManager.java:224`, checked at `:995` and `:1027` |
| **`replication.source.size.capacity`** (default 64 MB per batch) | Read at `ReplicationSourceWALReader.java:100-101`, checked at `:226` |

### 6. Client side

| Constraint | Where it's used |
|---|---|
| **`hbase.client.write.buffer`** | Read at `ConnectionConfiguration.java:119`, enforced at `BufferedMutatorImpl.java:293` and `AsyncBufferedMutatorImpl.java:207` |
| **`hbase.client.keyvalue.maxsize`** | `ConnectionConfiguration.java:155`, `HTable.java:210` |

Group 1 is the only one checked at startup, and it covers only memstore, block cache and free heap. The other settings are not checked against heap size, so they can add up to more memory than the heap has. For example, a 1 GB call-queue limit on a small heap, or many replication peers each filling their batches.