This is an Apache HBase source tree. I searched the non-test code for OOM-related comments and for the main heap, buffer and queue settings, then read each place they're used. These are the settings that either guard against OOM or cause it when set badly. The list covers the main ones, not every memory-related key in the ~6,000 files.

### RegionServer heap split (memstore + block cache + free heap)

| Constraint | Where it's used |
|---|---|
| **Memstore % + block cache % must not exceed 100% minus the free-heap minimum.** The keys are `hbase.regionserver.global.memstore.size` (or its byte-size version), `hfile.block.cache.size` (or `hfile.block.cache.memory.size`) and `hbase.regionserver.free.heap.min.memory.size`. The free-heap minimum defaults to `HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD = 0.2` (`HConstants.java:1095`). If the total is too high, startup fails with a RuntimeException. | Check: `hbase-server/.../io/util/MemorySizeUtil.java:106-121`. Called from `HRegionServer.java:637` and `HeapMemoryManager.java:135` |
| **Global memstore fraction must be in (0.0, 0.8].** Out-of-range values silently fall back to the default. | `MemorySizeUtil.java:56-57`, `:168-171`, `:183-192` |
| **`hfile.block.cache.size` must be ≤ 1.0** (throws IllegalArgumentException). `hbase.blockcache.minimum.fixed.size` is used only when it's smaller than that percentage. | `MemorySizeUtil.java:309-311`, `:319-327` |
| **Heap tuner ranges** (memstore and block cache min/max range keys) are clamped to the initial sizes. A tuning step is skipped if it would break the free-heap minimum. | `HeapMemoryManager.java:137-194`, `:381-388` |
| **`hbase.regionserver.offheap.global.memstore.size`** only applies if MSLAB (memstore chunk allocator) is on. Otherwise the on-heap percentage is used. | `MemorySizeUtil.java:233-251` |
| **`hbase.bucketcache.size` must be ≥ 1 MB** | `MemorySizeUtil.java:352-357` |

### RPC server
| Constraint | Where it's used |
|---|---|
| **`hbase.ipc.server.max.callqueue.size`** (default 1 GB): total bytes of queued and running calls. Calls over the limit get `CallQueueTooBigException`. | Read at `RpcServer.java:285-286`; enforced at `ServerRpcConnection.java:581-591` |
| **`hbase.ipc.max.request.size`** (default 256 MB): largest single request frame. | Read at `RpcServer.java:294`; enforced at `NettyRpcFrameDecoder.java:78` (via `NettyServerRpcConnection.java:75`) and `SimpleServerRpcConnection.java:300`. Replication batches are capped at 95% of it: `HBaseInterClusterReplicationEndpoint.java:189` |

### Scans and buffers
| Constraint | Where it's used |
|---|---|
| **`hbase.server.scanner.max.result.size`**: bytes per scan `next()` on the server. | `RSRpcServices.java:4241`, applied at `:812` and `:3701`; also `RegionCoprocessorHost.java:217` |
| **`hbase.client.scanner.max.result.size`** (default 2 MB, `HConstants.java:788`): client-side result size. It also sets the prefetch cache size. A single row bigger than this is still returned whole. | `ConnectionConfiguration.java:136`; `ClientScanner.java:131-133`, `:440`; `ClientAsyncPrefetchScanner.java:88` |
| **`hbase.client.write.buffer`**: client mutation buffer size. | `ConnectionConfiguration.java:119` |
| **`hbase.hstore.compaction.kv.max`** (default 10): cells per batch during flush and compaction. The MOB compactor's comment at `DefaultMobStoreCompactor.java:353` says the limit is there to avoid OOM. | `Compactor.java:110-111`, `:439`; `StoreFlusher.java:116-120`; `MemStoreCompactor.java:71-72`; `DefaultMobStoreFlusher.java:178-194`; `DefaultMobStoreCompactor.java:373` |

### Replication
| Constraint | Where it's used |
|---|---|
| **`replication.total.buffer.quota`** (default 256 MB): total buffered WAL edits across all peers. The comment at `HConstants.java:1024` says it exists to prevent OOM. | Read at `ReplicationSourceManager.java:224`; enforced at `:995` and `:1027-1030` |

### Gateways and MapReduce
| Constraint | Where it's used |
|---|---|
| **`hbase.rest.threads.max`** (default 100) / **`hbase.rest.task.queue.size`** (default -1, meaning an unbounded Jetty queue). The comment says the thread cap is "so that REST server doesn't OOM easily". The unbounded default queue is itself an OOM risk. | `RESTServer.java:261-271` |
| **Thrift HTTP max threads** (`HTTP_MAX_THREADS_KEY`, which falls back to `hbase.thrift.maxWorkerThreads`), with the same "doesn't OOM" comment. | `ThriftServer.java:382-386` |
| **MapReduce snapshot jobs force an on-heap block cache** and turn off the bucket cache (`hbase.bucketcache.size=0`), because a direct-memory cache "will likely cause the map tasks to OOM". | `TableMapReduceUtil.java:266-269` |
| **`import.bulk.hasLargeResult`**: Import's usage text says to set it when the reducer's in-memory sort would OOM. | `Import.java:95`, used at `:831` |

The biggest risks are the memstore/block-cache/free-heap check, the two RPC size limits, and the REST server's unbounded task queue (`hbase.rest.task.queue.size=-1`).