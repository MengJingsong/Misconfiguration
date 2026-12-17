This tree is Apache Hadoop. I found 18 settings where the value directly controls how much memory or how many memory-holding threads a process uses, and I checked each `file:line` against the code. The list is not complete: Hadoop has thousands of keys. I left out settings that only limit memory indirectly, such as list or page sizes.

Paths are shortened: `mr-core/` = `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop`, `hdfs/` = `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs`, `common/` = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop`.

### MapReduce tasks (JVM heap)
| # | Constraint | Used at | How it causes OOM |
|---|---|---|---|
| 1 | `mapreduce.task.io.sort.mb` (100) must fit in the map task heap (`-Xmx`, from `mapreduce.map.java.opts` / `mapreduce.map.memory.mb × mapreduce.job.heap.memory-mb.ratio`) | `mr-core/mapred/MapTask.java:986` (allocated as `new byte[sortmb << 20]` at `:1011`) | The value is only checked to be under 2048. A sort buffer bigger than the heap fails at once with an OOM. |
| 2 | `mapreduce.reduce.shuffle.input.buffer.percent` (0.70) × heap | `mr-core/mapreduce/task/reduce/MergeManagerImpl.java:166` (`memoryLimit` at `:175`) | Sets how much of the heap holds shuffled map outputs. A high value leaves too little room for the reducer itself. |
| 3 | `mapreduce.reduce.shuffle.memory.limit.percent` (0.25) | `MergeManagerImpl.java:183` | Largest single map output kept in memory. Too high, with several fetchers running, holds too much at once. |
| 4 | `mapreduce.reduce.shuffle.merge.percent` (0.66); must be greater than #3 | `MergeManagerImpl.java:206` | Threshold for merging in-memory outputs to disk. Too high means data stays in memory longer before it is spilled. |
| 5 | `mapreduce.reduce.memory.totalbytes` (defaults to the heap max) | `MergeManagerImpl.java:176` | Overrides the heap size used for #2. Setting it above the real `-Xmx` makes the shuffle use more memory than exists. |
| 6 | `mapreduce.reduce.input.buffer.percent` (0.0) | `MergeManagerImpl.java:686` | Map outputs kept in memory during the reduce phase, competing with the reducer's own data. |
| 7 | `mapreduce.reduce.markreset.buffer.percent` (0.0) or `…markreset.buffer.size` | `mr-core/mapred/BackupStore.java:95`, `:106` | In-memory buffer for mark/reset in reducers. |

### HDFS NameNode, JournalNode and DataNode
| # | Constraint | Used at | How it causes OOM |
|---|---|---|---|
| 8 | `dfs.datanode.max.transfer.threads` (4096) | `hdfs/server/datanode/DataXceiverServer.java:190` (enforced at `:246`; OOM is caught at `:266`) | One thread per transfer. The source comment says the limit exists "to avoid data-node running out of memory" (`:66-69`). |
| 9 | `dfs.namenode.max.op.size` (50 MB) | `hdfs/server/namenode/FSImage.java:724` (checked in `FSEditLogOp.java:5248`) | Upper limit on one edit-log op before it is buffered. Raising it lets a corrupt op allocate a huge buffer and take down the NameNode or JournalNode (comment at `:5242-5246`). |
| 10 | `dfs.namenode.retrycache.heap.percent` (0.03) | `hdfs/server/namenode/FSNamesystem.java:1160` | Share of the NameNode heap taken by the retry cache. |
| 11 | `dfs.namenode.path.based.cache.block.map.allocation.percent` (0.25) | `hdfs/server/namenode/CacheManager.java:236` (GSet sized at `:244`) | Share of the heap set aside for the cached-blocks map when caching is enabled. |

### Hadoop IPC (every RPC server and client)
| # | Constraint | Used at | How it causes OOM |
|---|---|---|---|
| 12 | `ipc.maximum.data.length` (128 MB) | `common/ipc/Server.java:3323` (checked at `:2452`) | Largest request the server will buffer. Many concurrent large requests multiply this. |
| 13 | `ipc.server.handler.queue.size` × handler count | `Server.java:3328` | Queued calls stay on the heap. A deep queue with large requests uses a lot of memory. |
| 14 | `ipc.server.max.connections` (0 = unlimited) | `Server.java:4020` | No limit on connections by default. The server already catches OOM in accept and select (`:1573`, `:1784`). |
| 15 | `ipc.maximum.response.length` (client side) | `common/ipc/Client.java:409` (checked at `:1937`) | Largest response a client will buffer. `0` turns the check off. |

### Cloud object-store upload and read buffers
| # | Constraint | Used at | How it causes OOM |
|---|---|---|---|
| 16 | `fs.s3a.fast.upload.buffer` = `array`/`bytebuffer` × `fs.s3a.fast.upload.active.blocks` × `fs.s3a.multipart.size` | `hadoop-tools/hadoop-aws/.../s3a/S3AFileSystem.java:756`, `:759` | Memory (on-heap or direct) per output stream is about active blocks × part size. The `DataBlocks` docs warn this can run out of memory "fairly easily". |
| 17 | `fs.azure.data.blocks.buffer` × `fs.azure.block.upload.active.blocks` | `hadoop-tools/hadoop-azure/.../azurebfs/AzureBlobFileSystem.java:188`, `:195` | Same pattern for ABFS. |
| 18 | `fs.obs.fast.upload.buffer` × `fs.obs.fast.upload.active.blocks` | `hadoop-cloud-storage-project/hadoop-huaweicloud/.../obs/OBSFileSystem.java:331`, `:338` | Same pattern for OBS. |
| 19 | `fs.cosn.upload.buffer.size` ÷ block size | `hadoop-cloud-storage-project/hadoop-cos/.../cosn/BufferPool.java:118` (`allocateDirect` loop at `:136`) | The whole pool is allocated up front as direct memory, which can exceed `-XX:MaxDirectMemorySize`. |
| 20 | `fs.cosn.read.ahead.block.size` × `fs.cosn.read.ahead.queue.size` | `.../cosn/CosNInputStream.java:133`, `:136` | Read-ahead buffers for each open stream. |

### JobHistory Server
| # | Constraint | Used at | How it causes OOM |
|---|---|---|---|
| 21 | `mapreduce.jobhistory.loadedjobs.cache.size` / `mapreduce.jobhistory.loadedtasks.cache.size` | `hadoop-mapreduce-project/.../hs/CachedHistoryStorage.java:80`, `:88` | Number of fully loaded jobs or tasks kept in memory. `mapred-default.xml` advises about 1.2 GB of heap per 100k tasks. |

### Not included
- **Container-level OOM in YARN** (`yarn.nodemanager.elastic-memory-control.*`, `YarnConfiguration.java:1698-1706`): these settings handle OOM events; they don't cause them.
- **Shuffle event-fetch scaling** (`Shuffle.java:98`): it guards against OOM, but it is driven by the reducer count, not a memory setting.