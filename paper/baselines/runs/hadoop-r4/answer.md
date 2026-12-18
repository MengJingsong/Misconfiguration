I found 15 settings in this Hadoop tree that control how much memory a process allocates or holds; set too high, each one can push a process past its heap, direct-memory or container limit. I opened every file:line below and confirmed that line reads the setting or allocates based on it. This is a targeted search of the main suspects, not an exhaustive audit of all ~15k files.

### MapReduce tasks
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `mapreduce.task.io.sort.mb` (default 100) | `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java:986`, allocated at `:1011` (`kvbuffer = new byte[sortmb << 20]`) | The whole sort buffer is allocated up front on the heap, and the code only checks it is ≤ 2047 MB (`:1001`). It must fit inside `mapreduce.map.java.opts` `-Xmx`, or the map task fails with OOM as soon as it starts. |
| `mapreduce.task.index.cache.limit.bytes` | `MapTask.java:988` | Spill index records are cached on the heap up to this size. |
| `mapreduce.reduce.shuffle.input.buffer.percent` (default 0.70) | `.../mapreduce/task/reduce/MergeManagerImpl.java:166`, sets `memoryLimit` at `:175-177` | The share of the reducer heap used to hold map outputs in memory. |
| `mapreduce.reduce.memory.totalbytes` | `MergeManagerImpl.java:176` | Replaces `Runtime.maxMemory()` as the starting point for that share. If it is set larger than the real heap, the shuffle over-commits memory. |
| `mapreduce.reduce.shuffle.memory.limit.percent` | `MergeManagerImpl.java:183`, `:194-201` | The largest single map output kept in memory (capped at `Integer.MAX_VALUE`). |
| `mapreduce.reduce.shuffle.merge.percent` (default 0.66) | `MergeManagerImpl.java:204-207` | How full memory gets before an in-memory merge starts. |
| `mapreduce.reduce.shuffle.parallelcopies` (default 5) | `.../task/reduce/Shuffle.java:114` | The number of fetchers copying into shuffle memory at the same time. |
| `mapreduce.reduce.input.buffer.percent` | `MergeManagerImpl.java:686` | How many map outputs stay in memory during the reduce phase. |
| `io.sort.mb` / `seq.io.sort.mb` | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/SequenceFile.java:2957-2962` | The sort memory for SequenceFile.Sorter. |

### RPC (all Hadoop daemons and clients)
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `ipc.maximum.data.length` | `hadoop-common/.../ipc/Server.java:3323`, checked at `:2452`, allocated at `:2544` (`ByteBuffer.allocate(dataLength)`) | Each incoming request gets a heap buffer as large as the length the client declares. A large limit plus many connections can OOM a NameNode or ResourceManager. |
| `ipc.maximum.response.length` | `ipc/Client.java:409`, checked at `:1937`, allocated at `:1941` | The same risk on the client side. A value of 0 disables the check, so the client will allocate whatever length the server sends. |
| `ipc.server.handler.queue.size` × handler count | `Server.java:3328-3330` | Requests waiting in the call queue are held on the heap. |
| `ipc.server.max.response.size` | `Server.java:3332` | Controls how large a response buffer the server keeps. |

### HDFS
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `dfs.datanode.max.transfer.threads` | `hadoop-hdfs/.../datanode/DataXceiverServer.java:190` | Each transfer is a thread with its own stack and buffers, so a high value can exhaust native memory or the thread limit. |
| `dfs.datanode.max.locked.memory` | `datanode/DataNode.java:1892-1911` | Off-heap mlocked memory for block caching. The DataNode refuses to start if this exceeds `RLIMIT_MEMLOCK`, but it still adds to the process's total memory. |
| `dfs.namenode.max.op.size` | `namenode/FSImage.java:724` | The largest single edit-log operation the NameNode will buffer. |
| `dfs.ls.limit`, `dfs.content-summary.limit` | `namenode/FSDirectory.java:369-373` | The number of listing entries built per RPC response. |
| `dfs.namenode.inotify.max.events.per.rpc` | `namenode/NameNodeRpcServer.java:2407` | The number of events batched per inotify response. |
| `dfs.image.transfer.chunksize` | `namenode/TransferFsImage.java:298` | The buffer size used when transferring the fsimage. |

### Object-store connectors (upload buffers multiply)
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| S3A `fs.s3a.fast.upload.buffer` (`array` / `bytebuffer`) + `fs.s3a.multipart.size` + `fs.s3a.fast.upload.active.blocks` | `hadoop-tools/hadoop-aws/.../s3a/S3AFileSystem.java:668`, `:756`, `:759`; allocated at `S3ADataBlocks.java:436` | With the memory buffer types, each output stream can hold part size × active blocks. That is then multiplied by the number of concurrent streams, so it can exhaust heap or direct memory. |
| S3A in-memory prefetch stream | `s3a/prefetch/S3AInMemoryInputStream.java:70` (`ByteBuffer.allocate(fileSize)`) | Buffers the entire object in memory. |
| ABFS `fs.azure.data.blocks.buffer` + `fs.azure.block.upload.active.blocks` | `hadoop-azure/.../azurebfs/AzureBlobFileSystem.java:188-196` | Same pattern as S3A: buffer type × active blocks per stream. |
| ABFS `fs.azure.write.request.size` / `fs.azure.read.request.size` / `fs.azure.readaheadqueue.depth` | `AbfsConfiguration.java:115`, `:149`, `:282`; read-ahead at `services/AbfsInputStream.java:148`, `:178` | Request buffer size × queue depth. |
| COSN `fs.cosn.upload.buffer.size` ÷ `fs.cosn.block.size` | `hadoop-cloud-storage-project/hadoop-cos/.../cosn/BufferPool.java:106`, `:118`, allocated at `:137` (`allocateDirect`) | Allocates the whole buffer pool as direct memory up front. It needs `-XX:MaxDirectMemorySize` large enough to hold it. |
| COSN `fs.cosn.read.ahead.block.size` × `fs.cosn.read.ahead.queue.size` | `cosn/CosNInputStream.java:132-137` | Read-ahead buffers held per open stream. |
| OBS `fs.obs.fast.upload.buffer` + `fs.obs.multipart.size` + `fs.obs.fast.upload.active.blocks` | `hadoop-huaweicloud/.../obs/OBSFileSystem.java:296`, `:330-339`; array first block at `OBSDataBlocks.java:337` | Same multiplier pattern as S3A. |
| Aliyun OSS `fs.oss.fast.upload.buffer` | `hadoop-tools/hadoop-aliyun/.../AliyunOSSFileSystem.java:359` | Same multiplier pattern. |

**Highest risk:** `mapreduce.task.io.sort.mb` against the task `-Xmx`, the reduce shuffle percentages, `ipc.maximum.data.length` on busy daemons, and the memory-backed upload buffers in S3A, ABFS, COSN and OBS.

**Not covered:** YARN retention caches (e.g. `yarn.resourcemanager.max-completed-applications`), JobHistory caches, and compression codec buffer sizes. I can go through those next if you want.