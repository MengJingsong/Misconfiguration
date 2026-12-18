This tree is Apache Hadoop. I found 13 configuration settings that can lead to an OOM, either because they cap a memory allocation (raise or disable the cap and you risk OOM) or because they directly set how much memory gets allocated. Most were found by searching for comments that mention OOM, plus the warnings in the `*-default.xml` files, so the list covers the documented risks but isn't exhaustive. Many other settings indirectly affect memory (heap sizes, cache sizes, thread counts) and aren't listed.

### Caps that prevent OOM (raising them makes OOM more likely)

| # | Config key (default) | What it limits | Where the code uses it |
|---|---|---|---|
| 1 | `ipc.maximum.data.length` (128 MB) | Largest RPC request the IPC server will accept before allocating a buffer for it. | Read at `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java:3323`; checked at `Server.java:2452` |
| 2 | `ipc.maximum.response.length` (128 MB; 0 turns the check off) | Largest RPC response the IPC client will accept. | Read at `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Client.java:409`; checked at `Client.java:1937` |
| 3 | `dfs.datanode.max.transfer.threads` (4096) | Number of DataNode transfer threads running at once. The code comments say this limit is "required in order to avoid data-node running out of memory". | Read at `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiverServer.java:189`; checked at `DataXceiverServer.java:246`; can be changed while running at `DataXceiverServer.java:540` |
| 4 | `dfs.data.transfer.max.packet.size` (16 MB) | Largest single data-transfer packet. Stops bad data from triggering a huge allocation. | Read at `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/protocol/datatransfer/PacketReceiver.java:82`; checked at `PacketReceiver.java:166` |
| 5 | `dfs.namenode.max.op.size` (50 MB) | Largest edit-log entry the NameNode or JournalNode will read. Stops a corrupt length field from causing an OOM. | Read at `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSImage.java:724`; checked at `FSEditLogOp.java:5248` (also used at `:5229`, `:5294`, `:5352`) |
| 6 | `dfs.qjournal.queued-edits.limit.mb` (10 MB) | Edits waiting to be sent to one JournalNode. Keeps the NameNode from hitting OOM when a JournalNode responds slowly. | Read at `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/qjournal/client/IPCLoggerChannel.java:171`; checked at `IPCLoggerChannel.java:451` |

### Settings that directly size memory use

| # | Config key (default) | Why it can cause OOM | Where the code uses it |
|---|---|---|---|
| 7 | `fs.s3a.fast.upload.buffer` (`disk`) with `fs.s3a.fast.upload.active.blocks` (4) and `fs.s3a.multipart.size` (64 MB) | With `array` (on-heap) or `bytebuffer` (off-heap), each output stream can hold up to multipart.size × active.blocks in memory. The code comments say `array` "will run of heap rapidly". | `hadoop-tools/hadoop-aws/src/main/java/org/apache/hadoop/fs/s3a/S3AFileSystem.java:756`, `:759`, `:668` |
| 8 | `fs.azure.data.blocks.buffer` (`bytebuffer`) with `fs.azure.block.upload.active.blocks` | Same pattern for ABFS, but the default is the in-memory `bytebuffer`. The shared `DataBlocks.java:59-68` says `array` and `bytebuffer` both risk OOM. | `hadoop-tools/hadoop-azure/src/main/java/org/apache/hadoop/fs/azurebfs/AzureBlobFileSystem.java:188`, `:195` |
| 9 | `fs.obs.fast.upload.buffer` with `fs.obs.fast.upload.active.blocks` (4) and `fs.obs.multipart.size` (100 MB) | Same pattern for Huawei OBS. | `hadoop-cloud-storage-project/hadoop-huaweicloud/src/main/java/org/apache/hadoop/fs/obs/OBSFileSystem.java:330`, `:337`, `:297` |
| 10 | `fs.oss.fast.upload.buffer` (Aliyun OSS) | Same buffer choice. | `hadoop-tools/hadoop-aliyun/src/main/java/org/apache/hadoop/fs/aliyun/oss/AliyunOSSFileSystem.java:359` |
| 11 | `fs.cosn.buffer.size` (32 MB) and `fs.cosn.block.size` (8 MB) | The whole pool (buffer.size ÷ block.size buffers) is allocated off-heap in one go at startup. A large buffer.size can exhaust direct memory. | `hadoop-cloud-storage-project/hadoop-cos/src/main/java/org/apache/hadoop/fs/cosn/BufferPool.java:118`; allocated at `BufferPool.java:136-138` |
| 12 | `io.mapfile.bloom.size` (1,048,576) and `io.mapfile.bloom.error.rate` (0.005) | Sets the bloom filter size. core-default.xml warns that as the error rate decreases, the filter size "increases exponentially". | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/BloomMapFile.java:168`, `:175`; size computed at `:176` |
| 13 | `mapreduce.reduce.shuffle.input.buffer.percent` (0.70), `mapreduce.reduce.shuffle.memory.limit.percent`, `mapreduce.reduce.input.buffer.percent` | Share of reducer heap used to hold shuffle data in memory. Values set too high are a classic cause of reducer OOM. | `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/MergeManagerImpl.java:166`, `:183`, `:686` |

I left these out because they are fixed in code, not configurable:
- **Shuffle event fetching:** `Shuffle.java:101-103` limits events per fetch with constants. Only the job's reduce-task count affects it.
- **Image-viewer intervals:** `FileDistributionCalculator.java:65/90` caps intervals at `MAX_INTERVALS`, which comes from command-line arguments.
- **S3A read buffer:** `S3AInputStream.java:116` sets a temporary buffer size.
- **YARN `elastic-memory-control.*` keys:** these control how the NodeManager handles container OOM events; they don't cause OOM.