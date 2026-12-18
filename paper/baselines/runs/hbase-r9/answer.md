I found 20 configuration settings in this HBase tree that can drive a process out of memory. Many sit in `hbase-default.xml`, but the list below points to where the Java code reads each one.

I picked them by searching for code that explicitly mentions OOM and for the memory-related settings HBase is known for. Then I checked where each setting is read. It covers the main ones, but I didn't check every config key, so it isn't exhaustive.

### RegionServer heap: memstore and block cache
| # | Constraint (default) | Where it's used | Why it matters |
|---|---|---|---|
| 1 | `hbase.regionserver.global.memstore.size` (0.4 of heap; old name `...upperLimit`) and `hbase.regionserver.global.memstore.memory.size` (absolute size) | `hbase-server/.../io/util/MemorySizeUtil.java:184` and `:163`; consumed at `regionserver/RegionServerAccounting.java:56` | The total memstore share of the heap. Memstore plus block cache must leave room for everything else; that check is at `MemorySizeUtil.java:109`. |
| 2 | `hfile.block.cache.size` (fraction) and `hfile.block.cache.memory.size` (absolute size) | `MemorySizeUtil.java:280`, `:293`; consumed at `io/hfile/BlockCacheFactory.java:139` | The on-heap block cache share of the heap. |
| 3 | `hbase.regionserver.free.heap.min.memory.size` | `MemorySizeUtil.java:134`, `:149` | Heap that must stay free. Setting it too low lets memstore plus block cache take nearly the whole heap. |
| 4 | `hbase.regionserver.offheap.global.memstore.size` (MB) | `MemorySizeUtil.java:233`; `regionserver/HRegionServer.java:1809` | Off-heap memstore pool. If it's larger than `-XX:MaxDirectMemorySize`, the process runs out of direct memory. |
| 5 | `hbase.hregion.memstore.chunkpool.maxsize` | `regionserver/HRegionServer.java:1815` | Size of the MSLAB chunk pool, allocated as a fraction of the global memstore. |
| 6 | `hbase.hregion.memstore.flush.size` × `hbase.hregion.memstore.block.multiplier` | `regionserver/HRegion.java:936`, `:940` | How large one region's memstore can grow before writes are blocked. |
| 7 | `hbase.bucketcache.size` (with `hbase.bucketcache.ioengine=offheap`) | `MemorySizeUtil.java:352`; `io/hfile/BlockCacheFactory.java:220` | Off-heap L2 cache that must fit inside direct memory. |
| 8 | Block cache settings inside MapReduce jobs | `hbase-mapreduce/.../mapreduce/TableMapReduceUtil.java:267-269` | The code resets these on purpose. Its comment says a direct-memory block cache "will likely cause the map tasks to OOM". |

### RPC server
| # | Constraint (default) | Where it's used | Why it matters |
|---|---|---|---|
| 9 | `hbase.ipc.server.max.callqueue.size` (1 GB) | `hbase-server/.../ipc/RpcServer.java:286` | Total bytes of calls that can be queued or running at once. |
| 10 | `hbase.ipc.max.request.size` (256 MB) | `ipc/RpcServer.java:294`; also `replication/regionserver/HBaseInterClusterReplicationEndpoint.java:189` | The largest single request the server will accept. |

### Scans and row size
| # | Constraint (default) | Where it's used | Why it matters |
|---|---|---|---|
| 11 | `hbase.server.scanner.max.result.size` | `regionserver/RSRpcServices.java:4241`; `regionserver/RegionCoprocessorHost.java:217` | Server-side cap on bytes returned per scanner `next()`. |
| 12 | `hbase.client.scanner.max.result.size` (2 MB) | `hbase-client/.../client/ConnectionConfiguration.java:136` | Client-side cap on bytes per `next()`. A single row larger than this is still returned whole. |
| 13 | `hbase.client.scanner.caching` | `ConnectionConfiguration.java:133`; `mapreduce/CopyTable.java:123` (100); `mob/mapreduce/MobRefReporter.java:459` (10000); `hbase-endpoint/.../AggregateImplementation.java:575` (1000) | Number of rows buffered per scanner `next()`. |
| 14 | `hbase.table.max.rowsize` (1 GB) | `regionserver/ScanInfo.java:92` | Largest row a Get or Scan will load into memory without in-row scanning. |

### Flushes and compactions
| # | Constraint (default) | Where it's used | Why it matters |
|---|---|---|---|
| 15 | `hbase.hstore.compaction.kv.max` (10) | `regionserver/compactions/Compactor.java:111`, `regionserver/StoreFlusher.java:117`, `regionserver/MemStoreCompactor.java:72`, `mob/DefaultMobStoreFlusher.java:179` | Number of cells handled per batch. A comment at `mob/DefaultMobStoreCompactor.java:353` says it is limited "to avoid OOME". |

### Replication
| # | Constraint (default) | Where it's used | Why it matters |
|---|---|---|---|
| 16 | `replication.total.buffer.quota` (256 MB) | `replication/regionserver/ReplicationSourceManager.java:224` | Total buffer across all peers. A comment at `HConstants.java:1024` says it "will prevent server getting OOM". |
| 17 | `replication.source.size.capacity` (64 MB) | `replication/regionserver/ReplicationSourceWALReader.java:101` | Size of each WAL-reader batch. |

### Gateway servers (REST and Thrift)
| # | Constraint (default) | Where it's used | Why it matters |
|---|---|---|---|
| 18 | `hbase.rest.threads.max` (100) | `hbase-rest/.../rest/RESTServer.java:261` | Limits concurrent requests. The comment at `:257` explains it's there so the REST server "doesn't OOM easily". |
| 19 | `hbase.thrift.http_threads.max`, `hbase.thrift.maxWorkerThreads` (1000) and `hbase.thrift.maxQueuedRequests` (1000) | `hbase-thrift/.../thrift/ThriftServer.java:384` (comment at `:378`), `:593`, `:610`; `thrift/TBoundedThreadPoolServer.java:109-110` | Thread and queue limits for the Thrift server. |
| 20 | Thrift max frame size, `Constants.MAX_FRAME_SIZE_CONF_KEY` (2 MB) | `thrift/ThriftServer.java:484` | Size of each framed-transport buffer. |

### MapReduce
| # | Constraint (default) | Where it's used | Why it matters |
|---|---|---|---|
| 21 | `import.bulk.hasLargeResult` (false) | `hbase-mapreduce/.../mapreduce/Import.java:831` | If this is left false, the reducer sorts all cells in memory. The help text at `:891-893` warns this can cause an OOM on large inputs. |