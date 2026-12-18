I found 12 config constraints that size memory allocations, or decide whether data is held in memory, in ways that can cause an OOM. I read each call site listed below. Hadoop has hundreds of keys, so this covers the most dangerous ones but isn't complete.

## Allocated in full as soon as the code runs

| # | Constraint (default) | Where it's used | Why it can OOM |
|---|---|---|---|
| 1 | `mapreduce.task.io.sort.mb` (100) | `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapred/MapTask.java:986` (read), `:1011` (`kvbuffer = new byte[sortmb << 20]`) | One heap array of exactly that size is allocated when the map output buffer is set up. The check at `:1001` only caps it at 2047 MB, not against the heap size. If it's close to or larger than the map JVM's `-Xmx`, the task fails immediately with an OOM. |
| 2 | `fs.cosn.buffer.size` (32 MB) ÷ `fs.cosn.block.size` (8 MB) | `hadoop-cloud-storage-project/hadoop-cos/src/main/java/org/apache/hadoop/fs/cosn/BufferPool.java:106`, `:118`, `:126`, `:137` | The whole pool (`buffer.size / block.size` direct buffers) is allocated with `allocateDirect` up front. Total direct memory equals `fs.cosn.buffer.size`, so a large value causes `OutOfMemoryError: Direct buffer memory`. |
| 3 | `fs.azure.read.readahead.blocksize` (4 MB) | `hadoop-tools/hadoop-azure/src/main/java/org/apache/hadoop/fs/azurebfs/services/AbfsInputStream.java:178` → `ReadBufferManager.java:82`, `:89` | A singleton allocates 16 heap arrays (`NUM_BUFFERS`, `:46`) of this size each, so 16 × block size, and they are never released (comment at `:89`). |

## Limits on how big one allocation can get

| # | Constraint (default) | Where it's used | Why it can OOM |
|---|---|---|---|
| 4 | `ipc.maximum.data.length` (128 MB) | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java:3323` (read), `:2452` (check), `:2544` (`ByteBuffer.allocate(dataLength)`) | The RPC server allocates whatever length the client sends, up to this cap, once per connection. Raising it lets many concurrent large RPCs exhaust the NameNode/RM heap. |
| 5 | `ipc.maximum.response.length` (128 MB) | `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Client.java:409`, `:1937`, `:1941` | Same pattern on the client side. A value ≤ 0 turns the check off (`maxResponseLength > 0 && …`), so the client allocates whatever length the server sends. |
| 6 | `fs.s3a.prefetch.block.size` (8 MB) | `hadoop-tools/hadoop-aws/src/main/java/org/apache/hadoop/fs/s3a/prefetch/PrefetchingInputStreamFactory.java:71`, `S3APrefetchingInputStream.java:111`, `S3AInMemoryInputStream.java:70` | Any file no larger than the block size is read whole into `ByteBuffer.allocate(fileSize)`. A large block size means whole files are loaded into memory, once per open stream. |
| 7 | `yarn.nodemanager.container.stderr.tail.bytes` (`NM_CONTAINER_STDERR_BYTES`) | `hadoop-yarn-project/hadoop-yarn/hadoop-yarn-server/hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/containermanager/launcher/ContainerLaunch.java:724`, `:808` | Inside the NodeManager process, `new byte[min(fileSize, tailBytes)]` is allocated for each failed container. Many simultaneous failures with a large setting put pressure on the NodeManager heap. |

## Fractions of the heap, or (block size × count)

| # | Constraint (default) | Where it's used | Why it can OOM |
|---|---|---|---|
| 8 | `mapreduce.reduce.shuffle.input.buffer.percent` (0.70) | `hadoop-mapreduce-project/hadoop-mapreduce-client/hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/mapreduce/task/reduce/MergeManagerImpl.java:166`, `:177` | Sets `memoryLimit = maxHeap × percent`, which is the total heap the shuffle may hold in memory. Values near 1.0 leave no heap for the reducer itself. |
| 9 | `mapreduce.reduce.shuffle.memory.limit.percent` (0.25) | `MergeManagerImpl.java:183`, `:195`; used by `:292`/`:313` | Caps the size of a single in-memory map output. The check at `:292` is `usedMemory > memoryLimit`, so one more output can still be reserved even when usage is just under the limit (see the comment at `:287`). Real usage can therefore exceed `memoryLimit` by up to this size. Combined with #8 this is the classic reduce-side shuffle OOM. |
| 10 | `mapreduce.reduce.memory.totalbytes` (defaults to `Runtime.maxMemory()`) | `MergeManagerImpl.java:175` | Replaces the heap size used in #8's calculation. Setting it larger than the real `-Xmx` makes the shuffle think it has memory that doesn't exist. |
| 11 | `fs.s3a.fast.upload.buffer` (`disk`) + `fs.s3a.multipart.size` (64 MB) × `fs.s3a.fast.upload.active.blocks` (4) | `hadoop-tools/hadoop-aws/src/main/java/org/apache/hadoop/fs/s3a/S3AFileSystem.java:668`, `:756`, `:759`, `:2249`; blocks are allocated in `S3ADataBlocks.java:436` (array) / `:565` (bytebuffer) | With `array` or `bytebuffer`, each output stream can hold about (active.blocks + 1) × multipart.size in heap or direct memory. Many concurrent writers multiply that. |
| 12 | OBS: `fs.obs.fast.upload.buffer` + `fs.obs.multipart.size` × `fs.obs.fast.upload.active.blocks` | `hadoop-cloud-storage-project/hadoop-huaweicloud/src/main/java/org/apache/hadoop/fs/obs/OBSFileSystem.java:296`, `:330`, `:337` | Same model as S3A, with blocks in `OBSDataBlocks`. The default is `disk` (`:332`), so the risk only applies if it's switched to a memory buffer. |

## Smaller cases I found but didn't trace fully
- **ABFS write path:** `fs.azure.write.request.size` × `fs.azure.write.max.requests.to.queue` (`AbfsOutputStream.java:168`, `:183`) multiplies per-stream buffer memory. Separately, `fs.azure.read.request.size` sets the per-stream buffer in `AbfsInputStream.java:146` → `:332`/`:404`.
- **HDFS client:** `dfs.client.write.max-packets-in-flight` bounds the packet queue in `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DataStreamer.java:1011` (× `dfs.client-write-packet-size`).
- **Gridmix:** `gridmix.read.buffer.size` is allocated directly at `hadoop-tools/hadoop-gridmix/src/main/java/org/apache/hadoop/mapred/gridmix/ReadRecordFactory.java:60`.
- **Byte arrays sized by `bufferSize` arguments:** `CryptoInputStream.java:236`, `CryptoOutputStream.java:233`, `CompressorStream.java:46`, `DecompressorStream.java:64`, `LineReader.java:82`, `FSOperations.java:708` (HttpFS), `RetriableFileCopyCommand.java:282` (DistCp), and the log-aggregation blocks. Their sizes usually come from `io.file.buffer.size` or a similar key, but I didn't trace each caller back to its config key.

The worst cases are #1 and #2, where the whole amount is allocated up front. Next are #4 and #5, where a remote peer controls the allocation size up to the configured cap.