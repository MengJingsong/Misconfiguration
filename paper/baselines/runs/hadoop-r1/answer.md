I found 12 config settings that control how much memory Hadoop allocates or keeps; set too high, each can cause an out-of-memory error. I opened the code at every location below. **This is not a complete list.** The tree has about 15,500 files, so I searched for the main memory-related settings rather than reading everything. Settings such as ABFS read-ahead buffers, the IPC call queue and the HDFS caches would need a further pass.

### Cloud storage connectors (`hadoop-cloud-storage-project`)

| # | Setting | Where it's used | How it can cause OOM |
|---|---|---|---|
| 1 | `fs.cosn.upload.buffer.size` (default 32 MB) ÷ `fs.cosn.block.size` (default 8 MB, allowed range 1 MB–2 GB) | `hadoop-cos/.../cosn/BufferPool.java:118-120`, `:106`; allocated at `:136-138` | At startup it allocates `upload.buffer.size / block.size` buffers, each `block.size` bytes, outside the Java heap (`ByteBuffer.allocateDirect`). The total is never compared with `-XX:MaxDirectMemorySize`, so a large value fails with "Direct buffer memory". |
| 2 | `fs.cosn.read.ahead.block.size` (default 512 KB) × `fs.cosn.read.ahead.queue.size` (default 5) | `hadoop-cos/.../cosn/CosNInputStream.java:132-137`; filled at `:152-155`, `:187`; allocated at `:64` | Each open input stream holds up to `queue.size` heap buffers of `block.size` bytes. There's no upper bound on either value, so many concurrent streams multiply the total. |
| 3 | `fs.obs.fast.upload.buffer` = `array` or `bytebuffer`, × `fs.obs.fast.upload.active.blocks` (default 4) × `fs.obs.multipart.size` (default 100 MB) | `hadoop-huaweicloud/.../obs/OBSFileSystem.java:330-339`, `:296-298`; block size taken at `OBSBlockOutputStream.java:172` | In memory mode, each output stream can buffer `active.blocks × multipart.size` bytes, which is 400 MB per stream with the defaults. The default `disk` mode avoids this. |
| 4 | `fs.obs.readahead.range` (default 1 MB, no upper bound) | `hadoop-huaweicloud/.../obs/OBSFileSystem.java:313-315`; allocated at `OBSInputStream.java:561` | Allocates a heap array sized by the read length. A very large read-ahead range means a large single allocation per read. |

### S3A (`hadoop-tools/hadoop-aws`)

| # | Setting | Where it's used | How it can cause OOM |
|---|---|---|---|
| 5 | `fs.s3a.fast.upload.buffer` = `array` or `bytebuffer`, × `fs.s3a.fast.upload.active.blocks` × `fs.s3a.multipart.size` | `S3AFileSystem.java:756-760`; passed to streams at `:2249` | Same pattern as OBS: in memory mode, each stream buffers `active.blocks × part size`. |

### RPC (`hadoop-common`)

| # | Setting | Where it's used | How it can cause OOM |
|---|---|---|---|
| 6 | `ipc.maximum.data.length` | read at `ipc/Server.java:3323`; checked at `:2452` | This is the only limit on the size of an incoming RPC message, and the server allocates a buffer of the size the client claims. Raising it lets one request (or many at once) use a large amount of heap. |
| 7 | `ipc.maximum.response.length` | read at `ipc/Client.java:409`; checked at `:1937` (a value of `0` turns the check off) | The same problem on the client side, for responses. |
| 8 | `ipc.server.handler.queue.size` × handler count | `ipc/Server.java:3328-3330` | Sets how many requests can wait in the call queue, each holding its request data in memory. |

### MapReduce

| # | Setting | Where it's used | How it can cause OOM |
|---|---|---|---|
| 9 | `mapreduce.task.io.sort.mb` (default 100, max 2047) | `mapred/MapTask.java:986`; allocated at `:1009-1011` | Allocates the whole sort buffer at once (`new byte[sortmb << 20]`). It's only checked against 2047 MB, not against the task's heap size (`-Xmx`), so a value close to or above the heap fails as soon as the task starts. |
| 10 | `io.sort.mb` / `seq.io.sort.mb` | `io/SequenceFile.java:2957-2962` | Sets the in-memory sort buffer for SequenceFile's sorter; same risk as #9. |
| 11 | `mapreduce.reduce.shuffle.input.buffer.percent` (default 0.70) and `mapreduce.reduce.shuffle.memory.limit.percent` | `task/reduce/MergeManagerImpl.java:165-177`, `:182-195` | Sets what share of the reducer's heap holds map outputs during the shuffle. Values up to 1.0 are accepted, which leaves no heap for the rest of the reducer. This is a classic cause of reduce-side OOM. |

### Long-running services

| # | Setting | Where it's used | How it can cause OOM |
|---|---|---|---|
| 12 | `mapreduce.jobhistory.loadedjobs.cache.size` / `loadedtasks.cache.size` | `hs/CachedHistoryStorage.java:80-90` | The cache size is a count of jobs (or tasks), not bytes. A few very large jobs can fill the JobHistoryServer's heap. |
| 13 | `yarn.resourcemanager.max-completed-applications` (default 1000) | `resourcemanager/RMAppManager.java:133-135`; enforced at `:360` | Sets how many finished apps the ResourceManager keeps in memory. A high value on a busy cluster makes the RM heap grow steadily. |

The memory risk is largest where settings multiply together: #1, #3 and #5 (size × count × number of open streams), and #11 (share of the heap).