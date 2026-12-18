This is the Apache Hadoop tree, which has about 15.5k files. I didn't read every config key. I searched for code and docs that mention OOM, then followed each setting that limits memory to the line where it's read or enforced. All the file:line references below were checked against the source. Treat the list as the main cases, not a complete one.

## HDFS / RPC: size limits that guard against bad or oversized input

| # | Constraint | Where it's used | Why it matters |
|---|---|---|---|
| 1 | `dfs.namenode.max.op.size`: an edit-log op must be ≤ this size | Read at `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSImage.java:724`; enforced at `.../namenode/FSEditLogOp.java:5248` (`if (opLength > maxOpSize)`) | A comment in the code says the check stops an OOM that would "bring down the NameNode or JournalNode when reading garbage data". It also sets the buffer size for `in.mark(maxOpSize)` (`FSEditLogOp.java:5199, 5230, 5258`), so setting it too high costs memory too. |
| 2 | `ipc.maximum.data.length`: RPC request length must be ≤ this | Read at `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java:3323`; enforced at `Server.java:2452` | The server allocates a buffer the size of each incoming request. Raising the limit lets clients make the server allocate huge buffers. |
| 3 | `ipc.maximum.response.length`: the client-side limit on response size | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Client.java:410` | Same risk on the client side. |
| 4 | `dfs.datanode.max.transfer.threads`: number of active xceivers must be ≤ this | Read at `.../hdfs/server/datanode/DataXceiverServer.java:189`; enforced at `DataXceiverServer.java:246` | Each transfer is a thread with its own buffers. The code catches `OutOfMemoryError` at `DataXceiverServer.java:266` with the comment "DataNode can run out of memory if there is too many transfers." |

## NameNode / JobHistory: memory set aside as a share of the heap

| # | Constraint | Where it's used |
|---|---|---|
| 5 | `dfs.namenode.retrycache.heap.percent` (default 0.03 of heap) | `.../hdfs/server/namenode/FSNamesystem.java:1161` |
| 6 | `dfs.namenode.path.based.cache.block.map.allocation.percent` (default 0.25 of heap) | `.../hdfs/server/namenode/CacheManager.java:237` |
| 7 | `mapreduce.jobhistory.loadedtasks.cache.size` / `loadedjobs.cache.size`. The docs say to give the JHS about 1.2 GB of heap per 100k cached tasks. | `hadoop-mapreduce-project/.../hadoop-mapreduce-client-hs/.../hs/CachedHistoryStorage.java:81, 88` |

## MapReduce task memory

| # | Constraint | Where it's used |
|---|---|---|
| 8 | `mapreduce.task.io.sort.mb`: `byte[sortmb << 20]` is allocated up front and must fit in the map task's `-Xmx` | `.../mapred/MapTask.java:986` (read), `MapTask.java:1011` (`kvbuffer = new byte[maxMemUsage]`) |
| 9 | `mapreduce.reduce.shuffle.input.buffer.percent` (0–1 × max heap) | `.../mapreduce/task/reduce/MergeManagerImpl.java:166`, which sets `memoryLimit` at line 175 |
| 10 | `mapreduce.reduce.shuffle.memory.limit.percent`: the largest single in-memory shuffle segment | `MergeManagerImpl.java:183` |
| 11 | `mapreduce.reduce.shuffle.merge.percent`: when an in-memory merge starts | `MergeManagerImpl.java:205` |
| 12 | `mapreduce.reduce.input.buffer.percent`: map outputs kept in memory during the reduce | `MergeManagerImpl.java:686` |
| 13 | `mapreduce.{map,reduce}.memory.mb`, `mapreduce.job.heap.memory-mb.ratio`, `*.java.opts`: heap size compared with container size | Documented in `mapred-default.xml:306–380, 2076`. A heap that is too small causes JVM OOM. A heap close to the container size gets the container killed by YARN or the kernel. |

## Object-store upload buffers (total memory ≈ block size × active blocks × open streams)

| # | Constraint | Where it's used |
|---|---|---|
| 14 | S3A: `fs.s3a.fast.upload.buffer` (`array` = on-heap, `bytebuffer` = off-heap) together with `fs.s3a.fast.upload.active.blocks` and `fs.s3a.multipart.size` | `hadoop-tools/hadoop-aws/.../s3a/S3AFileSystem.java:756, 760, 669` |
| 15 | ABFS: `fs.azure.data.blocks.buffer` together with `fs.azure.block.upload.active.blocks` | `hadoop-tools/hadoop-azure/.../azurebfs/AzureBlobFileSystem.java:188, 195`. The comments in the shared `DataBlocks` (`hadoop-common/.../fs/store/DataBlocks.java:59–68`) say `array` can "run OutOfMemory fairly easily". |
| 16 | OBS: `fs.obs.fast.upload.buffer` together with `fs.obs.fast.upload.active.blocks` | `hadoop-cloud-storage-project/hadoop-huaweicloud/.../obs/OBSFileSystem.java:331, 338` |
| 17 | CosN: `fs.cosn.upload.buffer.size` together with `fs.cosn.block.size` | `hadoop-cloud-storage-project/hadoop-cos/.../cosn/BufferPool.java:118, 106` |

## Other related points
- **YARN elastic memory control** (`yarn.nodemanager.elastic-memory-control.*`, `YarnConfiguration.java:1695–1708`) turns off the cgroup OOM killer and depends on the configured OOM handler and timeout to recover. If those are set wrong, a node can stay under memory pressure.
- **Hardcoded limits, not config:** the 64 KB vectored-IO temporary buffer in `S3AInputStream.java:116`, the reducer event-fetch cap in `Shuffle.java:98`, and the OIV `maxSize/step` interval check in `FileDistributionCalculator.java:89`, which is a CLI argument.
- **OS limit:** `Shell.java:1047` points out that a low `ulimit -u` (max user processes) shows up as `OutOfMemoryError: unable to create native thread`.