I found 16 configuration settings that bound how much memory a Hadoop process uses. I grouped them by component.

How I picked them: I searched the main (non-test) Java code for `OutOfMemory`/`OOM`, then followed each hit back to the config key it reads. I also looked up the usual memory-heavy settings (MapReduce sort/shuffle buffers and cloud-storage upload buffers) and read the code that uses each one. A tree this big has more memory-related settings than these, so treat the list as the ones that matter most, not every one.

## Hadoop Common (IPC / IO)

| # | Constraint | Used at | How it leads to OOM |
|---|---|---|---|
| 1 | `ipc.maximum.data.length` (`IPC_MAXIMUM_DATA_LENGTH`) | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java:3323` | This is the largest RPC request the server will buffer. Raise it and one client, or many clients at once, can make the server allocate huge request buffers. |
| 2 | `ipc.server.handler.queue.size` × handler count | `.../ipc/Server.java:3328` | Sets the call queue length (`maxQueueSize`). A large queue holds many decoded calls on the heap at the same time. |
| 3 | `ipc.server.max.response.size` | `.../ipc/Server.java:3332` | Response buffers larger than this get shrunk back down. A high value lets large response buffers stay allocated per connection. |
| 4 | `ipc.maximum.response.length` (client side) | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Client.java:410` | Caps how big an RPC response the client will accept. Without it, a bad or very large length field makes the client allocate a huge buffer. |
| 5 | `io.mapfile.bloom.size` and `io.mapfile.bloom.error.rate` | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/BloomMapFile.java:167-177` | The bloom filter's bit-vector size is calculated from the key count and error rate. A large key count or a very small error rate gives a very large bit vector. |

## HDFS

| # | Constraint | Used at | How it leads to OOM |
|---|---|---|---|
| 6 | `dfs.data.transfer.max.packet.size` | `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/PacketReceiver.java:82`, checked at `:166` | The code comments say it "prevents OOMEs when invalid data is sent". Raising it allows very large packet buffers to be allocated. |
| 7 | `dfs.namenode.max.op.size` | Read at `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSImage.java:724`, enforced at `.../namenode/FSEditLogOp.java:5248` | The size of an edit-log op is checked before the op is built, to avoid an OOM that "could bring down the NameNode or JournalNode when reading garbage data" (from the code comment). |
| 8 | `dfs.qjournal.queued-edits.limit.mb` | `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/qjournal/client/IPCLoggerChannel.java:171`, enforced at `:451` | Caps how many edit bytes are queued for a slow JournalNode. Per the comments, a high value lets the NameNode writer hit an OOME. |
| 9 | `dfs.datanode.max.transfer.threads` (`DFS_DATANODE_MAX_RECEIVER_THREADS_KEY`) | `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiverServer.java:190` (the OOM is caught at `:266`) | Each transfer gets its own thread with a stack and buffers. The comment at `:268` says the "DataNode can run out of memory if there is too many transfers." |
| 10 | Offline Image Viewer FileDistribution `maxSize` / `step` (command-line options, not a `*-site.xml` key) | `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/tools/offlineImageViewer/FileDistributionCalculator.java:88-93` | The `int[]` array has `maxSize/step` entries. It is checked against `MAX_INTERVALS` "to avoid OutOfMemoryError". |

## MapReduce

| # | Constraint | Used at | How it leads to OOM |
|---|---|---|---|
| 11 | `mapreduce.task.io.sort.mb` | `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java:986`, allocated at `:1011` (`kvbuffer = new byte[maxMemUsage]`) | The sort buffer is a single on-heap array. If it's close to or larger than the map task's `-Xmx`, the task runs out of memory. |
| 12 | `mapreduce.reduce.shuffle.input.buffer.percent` | `.../mapreduce/task/reduce/MergeManagerImpl.java:166` | Share of the reducer heap used for in-memory shuffle. A value near 1.0 leaves too little heap for everything else. |
| 13 | `mapreduce.reduce.shuffle.memory.limit.percent` | `.../task/reduce/MergeManagerImpl.java:183` | Largest single map output kept in memory, combined with the number of parallel fetchers. Set too high, concurrent fetches go over the shuffle memory. |
| 14 | `mapreduce.reduce.shuffle.merge.percent` and `mapreduce.reduce.input.buffer.percent` | `.../task/reduce/MergeManagerImpl.java:206` and `:686` | These decide when in-memory merging starts and how much map output stays in memory during the reduce phase. |

Related: `Shuffle.java:103` limits fetched events to the hard-coded `MAX_EVENTS_TO_FETCH = 10000` (`:43`) "to mitigate OOM issues on the ApplicationMaster". That limit is a constant, not a config setting.

## Cloud object-store upload buffers

These are all the same pattern: the in-memory buffer type multiplied by the number of active blocks and the block size.

| # | Constraint | Used at | How it leads to OOM |
|---|---|---|---|
| 15 | S3A: `fs.s3a.fast.upload.buffer` (`array` or `bytebuffer`), `fs.s3a.fast.upload.active.blocks`, `fs.s3a.multipart.size` | `hadoop-tools/hadoop-aws/src/main/java/org/apache/hadoop/fs/s3a/S3AFileSystem.java:756`, `:759`, `:669` | With memory buffering, each output stream can hold up to active blocks × part size. The code says it `@throws OutOfMemoryError` (`S3ABlockOutputStream.java:304`). |
| 16 | OBS: `fs.obs.fast.upload.buffer`, `fs.obs.fast.upload.active.blocks`, `fs.obs.multipart.size` | `hadoop-cloud-storage-project/hadoop-huaweicloud/src/main/java/org/apache/hadoop/fs/obs/OBSFileSystem.java:331`, `:338`, `:297` | Same pattern as S3A. |
| 17 | ABFS: `fs.azure.data.blocks.buffer`, `fs.azure.block.upload.active.blocks` | `hadoop-tools/hadoop-azure/src/main/java/org/apache/hadoop/fs/azurebfs/AzureBlobFileSystem.java:~187-195` | Uses the common `DataBlocks` code. Its Javadoc (`fs/store/DataBlocks.java:59-68`) says `byteBuffer` carries "some risk" of OOM and `array` can run out "fairly easily". |
| 18 | COSN: `fs.cosn.upload.buffer.size` ÷ `fs.cosn.block.size` | `hadoop-cloud-storage-project/hadoop-cos/src/main/java/org/apache/hadoop/fs/cosn/BufferPool.java:106`, `:118`, allocated at `:126-138` | Unlike the others, this allocates the whole limit up front as direct `ByteBuffer`s when the filesystem starts. A large buffer size can exceed `-XX:MaxDirectMemorySize`. |

## YARN NodeManager (container OOM handling)

These don't shrink buffers. They control what happens when the containers on a node use up their memory:
- `yarn.nodemanager.elastic-memory-control.enabled`, `.oom-handler`, `.oom-listener.path`, `.timeout-sec`, defined at `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-api/src/main/java/org/apache/hadoop/yarn/conf/YarnConfiguration.java:1694-1710`.
- They are used in `CGroupElasticMemoryController.java` and `DefaultOOMHandler.java` under `hadoop-yarn-server-nodemanager/.../linux/resources/`.

I haven't opened the exact config-read lines in those two files. I can add them, or keep going through the YARN memory settings (`yarn.nodemanager.resource.memory-mb`, `pmem`/`vmem` checks), if that helps.