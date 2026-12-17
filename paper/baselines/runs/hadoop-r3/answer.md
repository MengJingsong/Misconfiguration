I found 14 settings in this Hadoop tree that control how much memory a process holds. Setting any of them too high relative to the JVM heap (or direct-memory limit) can cause an OOM. Every file:line below was confirmed by reading or searching the code. Hadoop has hundreds of tunables, so this covers the main ones, not every one.

### MapReduce tasks
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `mapreduce.task.io.sort.mb` | `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java:986` (allocated at `:1011`, `new byte[sortmb << 20]`) | The whole sort buffer is allocated up front on the map task's heap. The only check (`:1001`) caps it at 2047 MB, not at the heap size. So `io.sort.mb` ≥ map heap means an immediate OOM. |
| `mapreduce.reduce.shuffle.input.buffer.percent` | `.../mapreduce/task/reduce/MergeManagerImpl.java:166` | The fraction of `Runtime.maxMemory()` the shuffle may use for in-memory map outputs (`:175-177`). Setting it close to 1.0 leaves no heap for anything else. |
| `mapreduce.reduce.shuffle.memory.limit.percent` | `.../MergeManagerImpl.java:183` | The largest single in-memory segment (`:194-201`). High values, combined with many parallel fetchers, can go over the shuffle budget. |
| `mapreduce.reduce.memory.totalbytes` | `.../MergeManagerImpl.java:176` | Replaces the real heap size in the calculation above. If it's set larger than `-Xmx`, the shuffle budget goes beyond the heap. |

### IPC/RPC servers (NameNode, ResourceManager, DataNode, …)
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `ipc.maximum.data.length` | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java:3323`; also `NameNodeRpcServer.java:298`, `DNConf.java:175`, `QuorumJournalManager.java:454`, `BlockPoolSlice.java:178`, `FsDatasetImpl.java:387` | The largest RPC request the server will buffer. Raising it lets each connection allocate very large request buffers. |
| `ipc.server.handler.queue.size` | `Server.java:3329` (and `:907`) | The call-queue length is `handlerCount × this value`. Every queued call keeps its request in memory, so a large queue under load fills the heap. |
| `ipc.server.max.response.size` | `Server.java:3333` | Controls how much response buffer is kept between calls. Large values let each handler hold on to big buffers. |
| `ipc.server.read.connection-queue.size` | `Server.java:3342`; `hadoop-hdfs-project/hadoop-hdfs-rbf/.../RouterRpcServer.java:289` | The number of pending connections each reader thread holds. |

### HDFS NameNode
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `dfs.namenode.max.op.size` | `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSImage.java:724` | The largest edit-log operation the NameNode will read into memory while loading edits. |

### YARN / JobHistory daemons
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `yarn.resourcemanager.max-completed-applications` | `hadoop-yarn-project/.../resourcemanager/RMAppManager.java:133` | Completed apps are kept on the ResourceManager heap. Large values with high job churn make the RM run out of heap. |
| `mapreduce.jobhistory.loadedjobs.cache.size` | `hadoop-mapreduce-project/.../hs/CachedHistoryStorage.java:80` | Fully loaded jobs are cached in the JobHistoryServer. Big jobs × a large cache size means OOM. |

### Object-store clients (memory held per open output/input stream)
| Constraint | Where it's used | Why it can cause OOM |
|---|---|---|
| `fs.s3a.fast.upload.buffer` (`array`/`bytebuffer`) + `fs.s3a.fast.upload.active.blocks` | `hadoop-tools/hadoop-aws/src/main/java/org/apache/hadoop/fs/s3a/S3AFileSystem.java:756`, `:759` | With memory buffering, each stream holds up to `active.blocks × multipart.size`. Multiplied across concurrent streams, this exhausts heap or direct memory. |
| `fs.obs.fast.upload.buffer` + `fs.obs.fast.upload.active.blocks` | `hadoop-cloud-storage-project/hadoop-huaweicloud/src/main/java/org/apache/hadoop/fs/obs/OBSFileSystem.java:330`, `:336` | Same as S3A. |
| `fs.azure.block.upload.active.blocks` | `hadoop-tools/hadoop-azure/src/main/java/org/apache/hadoop/fs/azurebfs/AzureBlobFileSystem.java:195` | Same pattern for ABFS. |
| `fs.azure.write.max.requests.to.queue` | `hadoop-tools/hadoop-azure/.../AbfsConfiguration.java:1456` | Each queued write keeps a buffer. If it's unset, it defaults to `2 × 4 × CPU count` (`:1451`, `:1458`), which grows with core count. |
| `fs.azure.readaheadqueue.depth` | `.../AzureBlobFileSystemStore.java:960` → `AbfsInputStream.java:148` | The number of read-ahead buffers per input stream. |
| `fs.cosn.buffer.size` (with `fs.cosn.block.size`) | `hadoop-cloud-storage-project/hadoop-cos/src/main/java/org/apache/hadoop/fs/cosn/BufferPool.java:118` (block size at `:106`) | Calls `ByteBuffer.allocateDirect` up front for `buffer.size / block.size` buffers (`:135-138`). If this is larger than `-XX:MaxDirectMemorySize`, you get a direct-memory OOM. |
| `fs.cosn.read.ahead.block.size` × `fs.cosn.read.ahead.queue.size` | `.../cosn/CosNInputStream.java:132`, `:135` | The read-ahead memory per open input stream. |

The first five rows (MapReduce and IPC) are the most common real-world OOM causes. `io.sort.mb` stands out because it allocates its whole buffer as soon as the task starts, not gradually under load.

I didn't cover others such as `io.file.buffer.size`, DataNode transfer-thread counts, the YARN timeline-service LevelDB caches, and short-circuit stream caches. I can trace those, or any single module in more depth, if you want.