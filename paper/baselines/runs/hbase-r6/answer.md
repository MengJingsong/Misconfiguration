This is the Apache HBase source tree. I found these settings by searching for OOM/OOME/OutOfMemory notes in `hbase-default.xml` and the main Java sources, then following each setting to the line that reads or enforces it. Each one is either documented as protecting against OOM or directly limits how much memory a process can hold.

### RegionServer heap budget (memstore + block cache)
| Constraint (default) | Where the code uses it |
|---|---|
| `hbase.regionserver.global.memstore.size` (0.4 of heap) / `hbase.regionserver.global.memstore.memory.size` | `hbase-server/.../io/util/MemorySizeUtil.java:99` (startup heap check), `MemorySizeUtil.java:232` → `regionserver/RegionServerAccounting.java:56`, `HRegionServer.java:1809` |
| `hfile.block.cache.size` (0.4) / `hfile.block.cache.memory.size` | `MemorySizeUtil.java:280` (and the check at `:311`), `regionserver/HeapMemoryManager.java:173,182` |
| `hbase.regionserver.free.heap.min.memory.size` (20% of heap if unset) | `MemorySizeUtil.java:131-154`. The check at `MemorySizeUtil.java:109` refuses to start if memstore + block cache + this value add up to more than the heap. It is called from `HRegionServer.java:637` and `HeapMemoryManager.java:135` |
| `hbase.hregion.memstore.block.multiplier` (4) | `regionserver/HRegion.java:940-942`. Writes are blocked once a region's memstore reaches flush.size × multiplier. The docs say "or worse, we OOME" without it (`hbase-default.xml:767`) |

### RPC / request size
| Constraint (default) | Where the code uses it |
|---|---|
| `hbase.ipc.server.max.callqueue.size` (1 GB) | Read at `ipc/RpcServer.java:285-286`, enforced at `ipc/ServerRpcConnection.java:581-590` (rejects with CallQueueTooBig) |
| `hbase.ipc.max.request.size` (256 MB) | Read at `ipc/RpcServer.java:294`, enforced at `ipc/SimpleServerRpcConnection.java:300` and `ipc/NettyServerRpcConnection.java:75` (frame decoder) |
| `hbase.server.keyvalue.maxsize` (10 MB, "protect the server from OOM") | Read at `regionserver/HRegion.java:908`, enforced at `HRegion.java:4107-4111` and `regionserver/RSRpcServices.java:968-974` |
| `hbase.server.scanner.max.result.size` (100 MB, "protect the server from OOM") | `regionserver/RSRpcServices.java:4241`, `regionserver/RegionCoprocessorHost.java:217` |

### Flush / compaction batching
| Constraint (default) | Where the code uses it |
|---|---|
| `hbase.hstore.compaction.kv.max` (10; docs say lower it if big KeyValues cause OOM) | `regionserver/compactions/Compactor.java:110-111` (used at `:439`), `regionserver/StoreFlusher.java:116-120`, `regionserver/MemStoreCompactor.java:71-72`, `mob/DefaultMobStoreFlusher.java:178-179`, `mob/DefaultMobStoreCompactor.java:353-373` |

### Replication
| Constraint (default) | Where the code uses it |
|---|---|
| `replication.total.buffer.quota` (256 MB, "prevent server getting OOM if there are many peers") | Read at `replication/regionserver/ReplicationSourceManager.java:224`, enforced at `:995` and `:1027` |

### Direct (off-heap) memory
| Constraint (default) | Where the code uses it |
|---|---|
| `hbase.dfs.client.read.shortcircuit.buffer.size` (128 KB; 1 MB per open block "threaten[s] OOME because of a shortage of direct memory") | `hbase-server/.../util/FSUtils.java:1736-1742`, `hbase-common/.../util/CommonFSUtils.java:750-758` |

### REST / Thrift gateways
| Constraint (default) | Where the code uses it |
|---|---|
| `hbase.rest.threads.max` (100; "avoid OOM issues") | `hbase-rest/.../rest/RESTServer.java:261` |
| `hbase.thrift.http_threads.max` (100) | `hbase-thrift/.../thrift/ThriftServer.java:384-385` (the comment at `:378` says it's there so the server "doesn't OOM easily") |

### Client side
| Constraint (default) | Where the code uses it |
|---|---|
| `hbase.client.write.buffer` (2 MB). Server-side memory is roughly this × handler.count | `hbase-client/.../client/ConnectionConfiguration.java:119` |
| `hbase.client.scanner.max.result.size` (2 MB) together with `hbase.client.scanner.caching` (Integer.MAX_VALUE) | `ConnectionConfiguration.java:136`. Caching is also forced at `mapreduce/TableMapReduceUtil.java:754` and `mapred/TableMapReduceUtil.java:348` |

### MapReduce jobs
| Constraint (default) | Where the code uses it |
|---|---|
| `import.bulk.hasLargeResult` (false). With bulk output, the reducer sorts cells in memory unless this is true | `hbase-mapreduce/.../mapreduce/Import.java:831` (OOME warning at `:891-893`) |
| Block cache / bucket cache for snapshot-reading map tasks (a direct-memory BlockCache "will likely cause the map tasks to OOM") | `mapreduce/TableMapReduceUtil.java:266-269` resets these settings |

All paths are relative to each module's `src/main/java/org/apache/hadoop/hbase/` unless written out. Most of these are guards, so the OOM risk comes from raising or disabling them: setting a size limit to 0 or below, or a very large value. The memstore and block-cache fractions are the exception, because they directly decide how much heap is used. I didn't look at test code or every possible memory setting (for example bucket cache sizing or the off-heap memstore size). I limited the list to settings the source itself ties to OOM or memory limits.