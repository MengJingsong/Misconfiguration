I found 18 configuration keys in this Hadoop tree that control how much memory a process uses. Setting them too high, or for some keys too low, can cause an OOM. Line numbers point to where the value is read and enforced or allocated, not where the key is defined.

**IPC (hadoop-common), affects every RPC server and client**

| Constraint (default) | Where it's used | OOM risk |
|---|---|---|
| `ipc.maximum.data.length` (128 MB) | Read at `ipc/Server.java:3323`, checked at `ipc/Server.java:2452`, then `ByteBuffer.allocate(dataLength)` at `ipc/Server.java:2544` | Each request is buffered whole on the heap. A large value combined with many connections can exhaust the server's heap. |
| `ipc.maximum.response.length` (128 MB) | Read at `ipc/Client.java:409`, checked at `ipc/Client.java:1937`, then `ByteBuffer.allocate(length)` at `ipc/Client.java:1941` | Same risk on the client side; setting it to 0 or less turns the check off entirely. |
| `ipc.server.handler.queue.size` (100 per handler) | `ipc/Server.java:906` and `ipc/Server.java:3328` (call queue size = handlers × value) | Queued calls hold their request buffers, so a deep queue keeps a lot of heap in use. |
| `ipc.server.max.response.size` (1 MB) | `ipc/Server.java:3332`, `:3557`, `:3576` | This doesn't limit responses; it only logs a warning. The per-thread response buffer is shrunk back only when it exceeds this value, so a high value lets large buffers stay allocated in each handler thread. |
| `ipc.server.max.connections` (0 = unlimited) | `ipc/Server.java:4020`, `:4090` | With no limit, connections and their buffers can grow without bound. The code catches the resulting `OutOfMemoryError` at `ipc/Server.java:1573`. |

**HDFS**

| Constraint (default) | Where it's used | OOM risk |
|---|---|---|
| `dfs.data.transfer.max.packet.size` (16 MB) | `hdfs-client/.../datatransfer/PacketReceiver.java:82`, checked at `:166` before the buffer is reallocated at `:173`; also caps the write packet size at `DFSOutputStream.java:251` | Sets the largest packet buffer that will be allocated. |
| `dfs.datanode.max.transfer.threads` (4096) | `server/datanode/DataXceiverServer.java:189`, checked at `:246`; OOM handling at `:266` | Each transfer runs in its own thread with its own buffers. The code's comment says the DataNode can run out of memory with too many transfers. |
| `dfs.qjournal.queued-edits.limit.mb` (10) | `qjournal/client/IPCLoggerChannel.java:171`, checked at `:451` | Caps edits queued for a slow JournalNode. If it's set too high, the NameNode's heap fills up. |
| `dfs.namenode.fs-limits.max-directory-items` (1M) | `server/namenode/FSDirectory.java:384` | Bounds the number of children per directory, and with it the size of NameNode listings and heap use. |
| `dfs.ls.limit` (1000) / `dfs.content-summary.limit` (5000) | `server/namenode/FSDirectory.java:369`, `:373` | Number of entries built per listing or content-summary batch. |

**MapReduce**

| Constraint (default) | Where it's used | OOM risk |
|---|---|---|
| `mapreduce.task.io.sort.mb` (100) | `mapred/MapTask.java:986`, allocated as `new byte[sortmb << 20]` at `MapTask.java:1011` | One block is allocated up front. If it's larger than the task's heap, the map task fails with an OOM immediately. |
| `mapreduce.task.index.cache.limit.bytes` (1 MB) | `mapred/MapTask.java:988` | Size of the in-memory spill index cache. |
| `mapreduce.reduce.shuffle.input.buffer.percent` (0.70) | `task/reduce/MergeManagerImpl.java:166`, used as a fraction of max heap at `:175-177` | Share of the reducer's heap used to hold shuffled map outputs. |
| `mapreduce.reduce.shuffle.memory.limit.percent` (0.25) | `task/reduce/MergeManagerImpl.java:183`, `:194` | Largest single in-memory shuffle segment. Too high, combined with parallel fetchers, can cause a reducer OOM. |
| `mapreduce.reduce.shuffle.merge.percent` (0.66) | `task/reduce/MergeManagerImpl.java:205` | How full the shuffle buffer gets before an in-memory merge starts. |
| `mapreduce.reduce.input.buffer.percent` (0.0) | `task/reduce/MergeManagerImpl.java:686` | Map outputs kept in memory during the reduce phase. |

**YARN**

| Constraint (default) | Where it's used | OOM risk |
|---|---|---|
| `yarn.resourcemanager.max-completed-applications` (1000) and `...state-store.max-completed-applications` | `resourcemanager/RMAppManager.java:133`, `:138`, enforced at `:360` | Completed apps kept in the ResourceManager's heap. A large value grows the RM's heap. |

**Common I/O and cloud connectors**

| Constraint (default) | Where it's used | OOM risk |
|---|---|---|
| `io.mapfile.bloom.size` (1M keys) / `io.mapfile.bloom.error.rate` (0.005) | `io/BloomMapFile.java:167-178` | The bloom filter's size is calculated from both values and held in memory. A lower error rate or more keys makes it larger. |
| `fs.s3a.fast.upload.buffer` (`disk`) + `fs.s3a.fast.upload.active.blocks` (4) + `fs.s3a.multipart.size` (64 MB) | `s3a/S3AFileSystem.java:668`, `:756`, `:759`; allocated at `s3a/S3ADataBlocks.java:485` (array) and `:617` (bytebuffer) | With `array` or `bytebuffer`, each output stream can use about active blocks × part size of memory (on-heap or direct), multiplied by the number of open streams. |
| `fs.cosn.buffer.size` (32 MB) / `fs.cosn.block.size` (8 MB) | `cosn/BufferPool.java:118`, pre-allocated with `ByteBuffer.allocateDirect` at `:136-138` | The whole pool is allocated as direct memory when the pool is set up. It's limited by `-XX:MaxDirectMemorySize`, not the heap. |

A few related limits are hard-coded rather than configurable, so I left them out of the tables: the Shuffle event-fetch caps (`Shuffle.java:101-103`), S3A's vectored-read temp buffer (`S3AInputStream.java:116`), and the offline image viewer's interval cap (`FileDistributionCalculator.java:90`).

This list isn't exhaustive. I searched for explicit OOM handling and the main buffer, queue, cache and size keys, but with about 15k files there are surely more, such as ABFS/OBS write buffers, NameNode caches and the YARN timeline service. I can go deeper into any one module if that helps.