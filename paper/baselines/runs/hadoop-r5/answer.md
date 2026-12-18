I found 12 configuration settings that control how much memory a process allocates, so a large value can exhaust the Java heap or off-heap memory. They're grouped below by component. This isn't a full audit: the tree has about 15.5k files, and I worked from Java code that handles `OutOfMemoryError` and from the default config files' descriptions. For items 1–6 I read the code that allocates the memory; for items 7–12 I only confirmed where the setting is read.

### RPC server (affects every Hadoop daemon)
1. **`ipc.maximum.data.length`**: the largest RPC request the server accepts. The server allocates a buffer of the length the client claims, up to this limit, for each incoming request. A high limit plus many connections can exhaust the heap.
   - Read at `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java:3323`
   - Checked at `Server.java:2452`, then allocated with `ByteBuffer.allocate(dataLength)` at `Server.java:2544`
2. **`ipc.server.handler.queue.size`**: the queue holds this value × the number of handler threads, and each queued call keeps its request data in memory.
   - `Server.java:906` and `Server.java:3328`; the queue is built at `Server.java:3348`
3. **`ipc.server.max.response.size`**: the size above which response buffers are reallocated instead of kept for reuse. Set high, each connection can keep a large buffer.
   - `Server.java:3332`, used at `Server.java:3557` and `Server.java:3576`

### HDFS DataNode / NameNode
4. **`dfs.datanode.max.transfer.threads`**: one thread with its own buffers per data transfer. The code itself notes that too many transfers cause OOM.
   - `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/datanode/DataXceiverServer.java:189`, enforced at `:246`, OOM handler at `:266`
5. **`dfs.namenode.retrycache.heap.percent`**: the share of NameNode heap given to the retry cache.
   - `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java:1161`
6. **`dfs.namenode.path.based.cache.block.map.allocation.percent`**: the share of heap given to the cached-blocks map.
   - `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/CacheManager.java:237`
7. **`dfs.namenode.decommission.max.concurrent.tracked.nodes`**: the docs say each tracked node uses extra NameNode memory.
   - `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/blockmanagement/DatanodeAdminMonitorBase.java:113`
8. **Offline image viewer `maxSize` / `step` arguments** (command-line options, not config keys): the tool allocates an array of maxSize/step entries. A check (`MAX_INTERVALS`) was added to prevent OOM.
   - `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/tools/offlineImageViewer/FileDistributionCalculator.java:88-93`

### MapReduce
9. **`mapreduce.task.io.sort.mb`**: the map task allocates the whole sort buffer up front with `new byte[sortmb << 20]`. If it's larger than the task's `-Xmx` (heap size), the task fails with OOM.
   - Read at `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java:986`, allocated at `MapTask.java:1011`
10. **`mapreduce.reduce.shuffle.input.buffer.percent`**, **`mapreduce.reduce.shuffle.memory.limit.percent`** and **`mapreduce.reduce.memory.totalbytes`**: these set how much of the reducer's heap holds map outputs during the shuffle. They are a classic cause of reducer OOM.
    - `.../mapreduce/task/reduce/MergeManagerImpl.java:165-177` and `:182-201`

### Cloud storage connectors (in-memory upload buffers)
11. **S3A: `fs.s3a.fast.upload.buffer` = `array` or `bytebuffer`, together with `fs.s3a.multipart.size` and `fs.s3a.fast.upload.active.blocks`**: each open output stream can hold up to (active blocks × part size) in memory. With `array` that's the heap; with `bytebuffer` it's off-heap memory.
    - `hadoop-tools/hadoop-aws/src/main/java/org/apache/hadoop/fs/s3a/S3AFileSystem.java:668`, `:756`, `:759`; buffers created at `S3ADataBlocks.java:436`/`:485` (array) and `:565`/`:571` (bytebuffer)
12. **The same pattern in two other connectors:**
    - **OBS** (`fs.obs.fast.upload.buffer`, `fs.obs.multipart.size`, `fs.obs.fast.upload.active.blocks`): `hadoop-cloud-storage-project/hadoop-huaweicloud/src/main/java/org/apache/hadoop/fs/obs/OBSFileSystem.java:296`, `:330`, `:336`
    - **COS**: the upload buffer size (`COSN_UPLOAD_BUFFER_SIZE_KEY`) divided by the block size (`COSN_BLOCK_SIZE_KEY`) decides how many off-heap buffers are allocated up front, at `hadoop-cloud-storage-project/hadoop-cos/src/main/java/org/apache/hadoop/fs/cosn/BufferPool.java:106-138`. Read-ahead buffering is set by the read-ahead block size and queue size at `CosNInputStream.java:132-137`.

### Process-level settings
- **`mapreduce.map.memory.mb` / `mapreduce.reduce.memory.mb`, the matching `*.java.opts`, and `mapreduce.job.heap.memory-mb.ratio`**: if the heap (`-Xmx`) is too small for the buffers above, Java runs out of memory. If it's bigger than the container size, YARN kills the container for using too much memory. These are defined in `mapred-default.xml:306-380`.
- **The OS limit on user processes (`ulimit -u`)**: hitting it makes thread creation fail with `OutOfMemoryError`. The code says so at `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/util/Shell.java:1047`.

The places that handle OOM once it happens (`ExitUtil.java:409`, `HadoopUncaughtExceptionHandler.java:99`, `YarnUncaughtExceptionHandler.java:61`) halt the process; none of them is a setting that causes OOM. If you want, I can go deeper on one component, for example YARN NodeManager/ResourceManager or the ABFS/WASB connectors, which this pass didn't cover.