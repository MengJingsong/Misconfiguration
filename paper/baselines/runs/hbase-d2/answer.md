I found about 300 configuration constraints across the whole tree that can drive a process out of heap, direct memory, mmap'd memory, native threads or metaspace. Nine parallel auditors covered all `src/main` code in every module, plus `hbase-default.xml`, `conf/`, `bin/`, the poms and dev-support. Test code was excluded. Each auditor checked the lines it cites. I re-checked the 9 most surprising claims and every one matched. The rest come from the auditors' reports.

**Path prefixes:**
- `srv/` = `hbase-server/src/main/java/org/apache/hadoop/hbase/`
- `rs/` = `srv/regionserver/`
- `cli/` = `hbase-client/src/main/java/org/apache/hadoop/hbase/`
- `cmn/` = `hbase-common/src/main/java/org/apache/hadoop/hbase/`
- `proc/` = `hbase-procedure/src/main/java/org/apache/hadoop/hbase/procedure2/`
- `thr/` = `hbase-thrift/.../hbase/thrift/`
- `rest/` = `hbase-rest/.../hbase/rest/`
- `mr/` = `hbase-mapreduce/.../hbase/mapreduce/`
- `afs/` = `hbase-asyncfs/.../io/asyncfs/`

## The worst ones (✔ = I re-checked it)

- **`hbase.replication.bulkload.copy.hfiles.perthread=0`**: the loop at `srv/replication/regionserver/HFileReplicator.java:283-288` never advances, so it queues copy tasks forever. ✔
- **`dfs.bytes-per-checksum` above 12 MiB**: `afs/FanOutOneBlockAsyncDFSOutput.java:384` computes `maxDataLen` as 0, and the WAL flush loop never ends. ✔
- **SASL frame decoders use `Integer.MAX_VALUE`**: this skips `hbase.ipc.max.request.size`, and one of them runs before authentication (`srv/ipc/NettyRpcServerPreambleHandler.java:84`, `NettyHBaseSaslRpcServerHandler.java:73`). ✔
- **Config values used directly as allocation sizes, with no check:**
  - `hbase.client.ipc.pool.size` → `cli/util/PoolMap.java:200` ✔
  - `hbase.procedure.cleaner.evict.batch.size` → `proc/CompletedProcedureCleaner.java:95` ✔
  - `hbase.canary.write.value.size` → `srv/tool/CanaryTool.java:659` ✔
- **Thrift frame size overflows**: `thr/ThriftServer.java:484` multiplies MB × 1024 × 1024 as an `int`, so values of 2048 or more wrap around. ✔
- **No heap or direct-memory cap by default**: `bin/hbase:184-190` only sets `-Xmx` / `-XX:MaxDirectMemorySize` when `HBASE_HEAPSIZE` / `HBASE_OFFHEAPSIZE` are set, and both are commented out in `conf/hbase-env.sh:34,40`.
- **Windows launcher bug**: `bin/hbase.cmd:109` emits `-XX:MaxDirectMemory=`, which is not a valid JVM flag. ✔
- **Nothing checks direct memory against `MaxDirectMemorySize`**: not BucketCache, not the off-heap memstore, not the RPC buffer pool, not Netty. The only heap check, `srv/io/util/MemorySizeUtil.java:95-122`, rounds fractions down to whole percents (:103-104 ✔) and ignores off-heap memory.
- **Validators only run on the master**: they check table descriptors at create/alter time (`srv/util/TableDescriptorChecker.java:89,92`). Values in `hbase-site.xml` are never validated. `hbase.table.sanity.checks=false` (:71) turns every check into a warning.

## RegionServer heap budget and memstore

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.regionserver.global.memstore.size` (0.4) | `srv/io/util/MemorySizeUtil.java:184`; `rs/RegionServerAccounting.java:56-57` | Main heap budget. Unused MSLAB chunk space is not counted. Clamped to (0, 0.8] at :185-192 |
| `…global.memstore.size.lower.limit` (0.95) | `MemorySizeUtil.java:202-211` | Capped at 1.0; no lower bound |
| `hbase.regionserver.offheap.global.memstore.size` (0) | `MemorySizeUtil.java:233`; `rs/OffheapChunk.java:43`; `rs/ChunkCreator.java:241-246` | Not checked against direct memory. Overflow chunks land on heap but are counted as off-heap (`rs/MemStoreLABImpl.java:387-393`) |
| `hbase.regionserver.free.heap.min.memory.size` (20%) | `MemorySizeUtil.java:131-155` | Setting "0" lets memstore plus block cache take 100% of heap |
| `hfile.block.cache.size` (0.4) / `.memory.size` | `MemorySizeUtil.java:274-281`; check :309-312 | Share of heap; only the summed check limits it |
| `hfile.onheap.block.cache.fixed.size` (0) | `MemorySizeUtil.java:319-324` | Left out of the summed check |
| Tuner `…memstore.size.{max,min}.range`, `hfile.block.cache.size.{max,min}.range` | `rs/HeapMemoryManager.java:137-140,166-167`; checks :141-158, :245-256 | Resizes memory pools at runtime |
| `hbase.regionserver.heapmemory.autotuner.lookup.periods` (60) | `rs/DefaultHeapMemoryTuner.java:408` → `srv/util/RollingStatCalculator.java:96` | Becomes `new long[n]` four times; no check |
| `hbase.hregion.memstore.mslab.enabled` (true) | `rs/MemStoreLAB.java:123`; `rs/HRegionServer.java:1805` | At least one chunk per store segment; setting false silently ignores the off-heap memstore |
| `hbase.hregion.memstore.mslab.chunksize` (2 MB) | `rs/HRegionServer.java:1818`; `rs/OnheapChunk.java:41` | Size of every chunk; no range check |
| `hbase.hregion.memstore.mslab.max.allocation` (256 KB) | `rs/MemStoreLABImpl.java:102`; `rs/ChunkCreator.java:217-228` | Bigger cells are copied onto heap as "jumbo" chunks |
| `hbase.hregion.memstore.chunkpool.maxsize` (1.0) | `rs/HRegionServer.java:1815`; `rs/ChunkCreator.java:390-399` | Pooled chunks are never freed. Values > 1 throw (:471-481) |
| `hbase.hregion.memstore.chunkpool.initialsize` (0) | `rs/HRegionServer.java:1816`; `rs/ChunkCreator.java:338-342,487` | Allocates the pool up front at startup |
| `…mslab.indexchunksize.percent` (0.1) | `rs/HRegionServer.java:1819`; `rs/ChunkCreator.java:95-104` | No range check |
| `hbase.hregion.memstore.flush.size` (128 MB) × `…block.multiplier` (4) | `rs/HRegion.java:933-942,5113` | Each region holds up to 512 MB. Only a ≥ 1 MB check, on the master (`TableDescriptorChecker.java:115-123`) |
| `hbase.regionserver.flush.per.changes` (30M) | `rs/HRegion.java:805`; check :806-809 | Number of memstore entries |
| `hbase.server.keyvalue.maxsize` (10 MB) | `rs/HRegion.java:908,4107-4115`; `rs/RSRpcServices.java:967-977` | Values ≤ 0 disable the only per-cell cap |
| `hbase.regionserver.minibatch.size` (20000) | `rs/HRegion.java:909,3549` | State held per batch |
| `hbase.table.max.rowsize` (1 GB) | `rs/ScanInfo.java:92`; `rs/StoreScanner.java:428-430,682-690` | Up to 1 GB row buffered per handler |
| In-memory compaction: `…compacting.memstore.type`, `hbase.memstore.inmemoryflush.threshold.factor`, `…pipeline.segments.limit` (2), `…inmemory.compaction.pool.size` (10) | `rs/HStore.java:366-391`; `rs/CompactingMemStore.java:141`; `rs/MemStoreCompactionStrategy.java:65`; `rs/RegionServicesForStores.java:50-52` | Extra segments and a thread pool |
| `hbase.hstore.blockingStoreFiles` (16) | `rs/HStore.java:294` | More open store-file readers |
| `hbase.regionserver.nonces.enabled` (true) + `hbase.server.hashNonce.gracePeriod` (30 min) | `rs/HRegionServer.java:653`; `rs/ServerNonceManager.java:122,128` | Unbounded map; the code's own comment estimates about 1 GB |
| `hbase.hregion.row.processor.timeout` | `rs/HRegion.java:422,867` | Unbounded cached thread pool; tasks that time out keep running |
| `hbase.hstore.open.and.close.threads.max` (1) | `rs/HRegion.java:2020-2043` | Fixed pool with an unbounded queue |
| `hbase.regionserver.optionalcacheflushinterval` (1 h) | `rs/HRegion.java:804` | 0 disables periodic flushing |
| `hbase.regionserver.user.metrics.enabled` + `hbase.util.default.lossycounting.errorrate` (0.02) | `rs/MetricsUserAggregateFactory.java:33`; `srv/util/LossyCounting.java:63-66,81`; also `srv/coprocessor/MetaTableMetrics.java:279` | A rate of 0 passes validation, and then the maps are never swept |
| `hbase.regionserver.enable.table.{latencies,query.meter}` (true) | `rs/metrics/MetricsTableRequests.java:130-133` | About 17 histograms per table |
| `hbase.snapshot-manifest.cache.max.size` (10) | `rs/RSSnapshotVerifier.java:62-66` | Full snapshot manifests kept in memory |

## Compaction, flush, scan, WAL on the RegionServer

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.hstore.compaction.kv.max` (10) | `rs/compactions/Compactor.java:110-111,439`; `rs/StoreFlusher.java:116`; `rs/MemStoreCompactor.java:71`; `srv/mob/DefaultMobStoreFlusher.java:178` | Values ≤ 0 make the batch unbounded |
| `hbase.hstore.compaction.scanner.size.limit` (10 MB) | `Compactor.java:112` | Values ≤ 0 mean unlimited |
| `hbase.hstore.compaction.max` (10) | `rs/compactions/CompactionConfiguration.java:158`; bypassed at `SortedCompactionPolicy.java:213-215` | User-requested major compactions open every file |
| `hbase.regionserver.thread.compaction.{large,small}`, `…thread.split` (1) | `rs/CompactSplit.java:129,138-159` | Unbounded queues |
| `hbase.hstore.flusher.count` (2) | `rs/MemStoreFlusher.java:951` | Each flush holds a snapshot |
| Date-tiered window keys; `hbase.store.stripe.initialStripeCount` | `rs/compactions/ExponentialCompactionWindowFactory.java:129-132`; `rs/DateTieredMultiFileWriter.java:63-85`; `rs/StripeStoreConfig.java:113-118` | One open writer per window or stripe |
| `hbase.server.scanner.max.result.size` (100 MB) | `rs/RSRpcServices.java:4241,3377-3381` | Values ≤ 0 mean no cap; multiplied by concurrent scan handlers |
| `hbase.client.scanner.timeout.period` (60 s) | `rs/RSRpcServices.java:1301,1317-1318` | Abandoned scanners keep pinned blocks; the closed-scanner cache has no max size |
| `hbase.rpc.rows.warning.threshold` (5000) / `…rows.size.threshold.reject` (false) | `rs/RSRpcServices.java:4237-4240,2716-2737` | Only logs by default |
| `hbase.regionserver.handler.count` (30), plus priority (20), replication (3) and meta handler counts | `rs/SimpleRpcSchedulerFactory.java:48-56` | Multiplies every per-request buffer |
| `hbase.regionserver.wal.disruptor.event.count` (16384) | `rs/wal/AbstractFSWAL.java:397-407`; `rs/wal/AsyncFSWAL.java:247-250` | Preallocated ring buffer; the async WAL path does not validate it |
| `hbase.wal.batch.size` (64 KB) | `rs/wal/AsyncFSWAL.java:258,183-185` | Pending-append queues have no byte cap |
| `hbase.regionserver.wal.sync.batch.count`; `hbase.regionserver.hlog.syncer.count` (5) | `rs/wal/FSHLog.java:263-265,983-986` | Arrays and threads per WAL |
| `hbase.regionserver.waltrailer.warn.size` (1 MB) | `rs/wal/AbstractProtobufWALReader.java:139,421` | Only a warning; a trailer length read from the file is allocated |
| `hbase.regionserver.wal.enablecompression` | `rs/wal/AbstractProtobufLogWriter.java:132`; `cmn/io/util/LRUDictionary.java:86-99` | Dictionaries per WAL reader/writer |
| RS executor pools: `hbase.regionserver.executor.{openregion,openmeta,openpriorityregion,closeregion,closemeta}.threads`, `hbase.storescanner.parallel.seek.threads`, `hbase.regionserver.wal.max.splitters`, discharger, flush/snapshot/quota/peer thread keys | `rs/HRegionServer.java:2217-2286`; `srv/executor/ExecutorService.java:239,248` | Fixed pools with unbounded queues |

## Block cache, BucketCache, HFile, MOB

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.blockcache.minblocksize` (64 KB) | `srv/io/hfile/BlockCacheFactory.java:144,219`; `LruBlockCache.java:317`; `bucket/BucketCache.java:339,370`; `bucket/CachedEntryQueue.java:55` | Pre-sizes maps and queues. A value of 0 asks for a 2^30-slot map. Only BucketCache checks it (:331-343) |
| `hbase.blockcache.stats.periods` (12) | `bucket/BucketCache.java:347`; `CacheStats.java:153-161` | Arrays allocated up front |
| `hbase.lru.blockcache.hard.capacity.limit.factor` (1.2) | `LruBlockCache.java:265-276,412-427` | Not validated; lets the cache overshoot its heap share |
| `hbase.lru.blockcache.{min,acceptable,single,multi,memory}.factor` | `LruBlockCache.java:265-276`; check :301-313 | Size of eviction queues |
| `hbase.lru.max.block.size` / `hbase.tinylfu.max.block.size` (16 MB) | `LruBlockCache.java:396-406`; `TinyLfuBlockCache.java:80,187` | No upper bound |
| `hbase.bucketcache.size` | `MemorySizeUtil.java:350-358`; `bucket/ByteBufferIOEngine.java:72`; `cmn/util/ByteBufferArray.java:70-103` | Whole size allocated at startup. Its on-heap index is not counted in `heapSize()` (`BucketCache.java:1967-1969`) |
| `hbase.bucketcache.ioengine` | `BlockCacheFactory.java:214`; `BucketCache.java:496-521` | Chooses direct memory vs mmap |
| `hbase.bucketcache.writer.threads` (3) / `.writer.queuelength` (64) | `BlockCacheFactory.java:229-231`; `BucketCache.java:363-365` | Threads plus queues |
| `hbase.bucketcache.bucket.sizes` | `BlockCacheFactory.java:233-250`; `bucket/BucketAllocator.java:327-340` | 0 passes the multiple-of-256 check; can produce a huge `Bucket[]` |
| `hbase.bucketcache.extrafreefactor` (0.1), `minfactor`, `acceptfactor` | `BucketCache.java:954-964`; check :426-447 | Size of eviction queues; the extra-free factor has no upper bound |
| `hbase.bucketcache.persistence.chunksize` (10M entries); `…persistent.path`; `…persist.intervalinmillis` (1000) | `BucketCache.java:954-964`; `bucket/BucketProtoUtils.java:72-99`; `bucket/BucketCachePersister.java:45-50` | Temporary heap on every persist, possibly GBs |
| `hbase.writer.unified.encoded.blocksize.ratio` (0); `hbase.block.max.size.uncompressed` (block size × 10) | `HFileWriterImpl.java:224,343-345` | Blocks much larger than BLOCKSIZE |
| `hfile.index.block.max.size` (128 KB) / `.min.entries` (16) | `HFileBlockIndex.java:1570-1576`; check :1016-1028 | Index blocks held in memory |
| Column-family `BLOCKSIZE` (64 KB) | `srv/util/TableDescriptorChecker.java:176-180` | Allowed 1 KB to 16 MB, enforced only on the master |
| `hbase.hfile.thread.prefetch` (4), `hbase.rs.prefetchblocksonopen` | `PrefetchExecutor.java:65-80`; `CacheConfig.java:86` | Unbounded queue |
| `hbase.ui.blockcache.by.file.max` (1M) | `BlockCacheUtil.java:328`; `hbase-webapps/regionserver/blockCacheView.jsp:48` | Built for every UI request |
| `io.storefile.bloom.block.size` (128 KB) / `.max.fold` (7) | `srv/util/BloomFilterFactory.java:123,128`; `BloomFilterUtil.java:125-138` | Large bloom chunks; a fold of 30 means 1 GB chunks |
| `hbase.dfs.client.read.shortcircuit.buffer.size` (128 KB) | `srv/util/FSUtils.java:1736-1742` | Direct buffer per open reader |
| `io.file.buffer.size` (4096) | `cmn/util/CommonFSUtils.java:169`; `srv/io/FileLink.java:97` | Buffer per stream |
| `hbase.cache.memcached.servers` / `.optimeout` | `hbase-external-blockcache/.../MemcachedBlockCache.java:101-126` | Buffers per connection plus queued copies |
| `hbase.mob.file.cache.size` (1000); `hbase.mob.cache.evict.{period,remain.ratio}` | `srv/mob/MobFileCache.java:104-121` | Open readers; value is also the initial map capacity |
| `hbase.mob.major.compaction.region.batch.size` (0) | `srv/mob/MobFileCompactionChore.java:66` | 0 means every region at once |
| `hbase.mob.compaction.type` / `hbase.mob.compactions.max.file.size`; MOB cleaner thread count | `srv/mob/DefaultMobStoreCompactor.java:171-175`; `MobFileCleanerChore.java:79-89` | In-memory reference sets |

## RPC server and RPC buffer pool

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.ipc.max.request.size` (256 MB) | `srv/ipc/RpcServer.java:294`; `SimpleServerRpcConnection.java:377-379`; `NettyRpcFrameDecoder.java:72-103` | Per connection, with no connection cap. The simple server allocates the full declared length |
| `hbase.ipc.server.max.callqueue.size` (1 GB) | `RpcServer.java:285`; `ServerRpcConnection.java:581-584` | Soft limit, checked after the request is read; counts requests only |
| `hbase.rpc.protection` | `RpcServer.java:306`; `SimpleServerRpcConnection.java:179,186` | Unwrapped SASL length is not checked |
| `hbase.server.netty.writable.watermark.{low,high,fatal}` (0 = off) | `NettyRpcServer.java:211-217`; `NettyRpcServerChannelWritabilityHandler.java:88-95` | Outbound bytes to slow readers are unbounded |
| `hbase.netty.rpcserver.allocator` (pooled) | `NettyRpcServer.java:291-317` | Direct-memory arenas |
| `hbase.ipc.client.call.purge.timeout` (120 s) | `SimpleRpcServer.java:377`; `SimpleServerRpcConnection.java:78` | Unbounded response queue (simple server only) |
| `hbase.ipc.server.{,priority.,replication.,bulkload.}max.callqueue.length`, `…callqueue.type` | `SimpleRpcScheduler.java:70-78`; `RpcExecutor.java:164-201`; `srv/util/BoundedPriorityBlockingQueue.java:51` | The deadline queue type preallocates |
| FIFO scheduler queue length | `FifoRpcScheduler.java:62-66`; `MasterFifoRpcScheduler.java:73-82` | Array allocated up front |
| `…callqueue.handler.factor` (0.1); `…read.ratio` / `.scan.ratio` | `RpcExecutor.java:494` (clamp :139-156); `RWQueueRpcExecutor.java:82-84,263,267` | The scan ratio is not clamped |
| `hbase.ipc.warn.response.{time,size}` + `hbase.regionserver.slowlog.buffer.enabled` | `RpcServer.java:288-291,356`; `srv/namequeues/RpcLogDetails.java:75` | Requests are deep-copied and retained |
| `hbase.ipc.server.read.threadpool.size` (10), `…handler.queue.size` (100) | `SimpleRpcServer.java:376,557-565` | `int` product can overflow |
| `hbase.netty.worker.count` (2 × cores) | `srv/util/NettyEventLoopGroupConfig.java:65-80` | Threads plus per-thread caches |
| `hbase.server.netty.tls.wrapSize` (1 MB); `hbase.rpc.tls.useOpenSsl` | `NettyRpcServer.java:443`; `cmn/io/crypto/tls/X509Util.java:311` | Direct or native memory per connection |
| `hbase.server.allocator.max.buffer.count` (≈1860 buffers, ≈118 MB) | `cmn/io/ByteBuffAllocator.java:183-185,386-398` | Pool never shrinks; not checked against direct memory; `int` overflow possible |
| `hbase.server.allocator.buffer.size` (65 KB), `.minimal.allocate.size`, `.pool.enabled`, `hbase.bytebuff.allocator.class` | `ByteBuffAllocator.java:163-195`; `rs/RSRpcServices.java:1325`; `srv/master/MasterRpcServices.java:444` | The minimum size is only warned about |
| `hbase.regionserver.handler.abort.on.error.percent` (0.5) | `RpcExecutor.java:290` | Setting -1 leaves a RegionServer running after handlers die of OOM |

## WAL split, replication, asyncfs

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.regionserver.hlog.splitlog.buffersize` (128 MB) × `hbase.regionserver.wal.max.splitters` (2) | `srv/wal/WALSplitter.java:161-165`; `EntryBuffers.java:67-90`; `srv/coordination/ZkSplitLogWorkerCoordination.java:136` | Soft limit, multiplied by concurrent splits |
| `hbase.split.writer.creation.bounded` (false); `…splitlog.writer.threads` (3) | `WALSplitter.java:259-274`; `RecoveredEditsOutputSink.java:75-87`; `OutputSink.java:99-105` | One writer per region |
| `hbase.wal.split.to.hfile` (false) | `BoundedRecoveredHFilesOutputSink.java:77-125` | In-memory sets per column family |
| `hbase.wal.regiongrouping.numgroups` (2) / `identity` strategy | `BoundedGroupingStrategy.java:64`; `RegionGroupingProvider.java:258-266` | `identity` creates one WAL per region |
| `replication.source.size.capacity` (64 MB) / `.nb.capacity` (25000) / `.nb.batches` (1) | `srv/replication/regionserver/ReplicationSourceWALReader.java:100-110`; `WALEntryBatch.java:64-65` | Each batch preallocates 25k slots; per WAL group × peers |
| `replication.total.buffer.quota` (256 MB) | `ReplicationSourceManager.java:224,965-1033` | Soft limit |
| `hbase.replication.source.maxthreads` (10) | `HBaseInterClusterReplicationEndpoint.java:180-183` | Parallel batches held in memory |
| Per-peer CONFIG overrides | `ReplicationSourceManager.java:321-331`; `hbase-replication/.../ReplicationUtils.java:42-58` | Any of these knobs can be raised per peer, with no validation |
| `hbase.replication.bulkload.copy.{hfiles.perthread,maxthreads}` (10/10) | `HFileReplicator.java:115-121,283-288` | perthread = 0 is an infinite loop ✔ |
| `hbase.region.replica.replication.{buffersize,writer.threads,threads.max}` (128 MB / 3 / 256) | `RegionReplicaReplicationEndpoint.java:129-132,188-204` | Up to about 25k queued tasks |
| `replication.executor.workers` (1) | `ReplicationSourceManager.java:212-216` | Unbounded queue |
| `dfs.bytes-per-checksum` | `afs/FanOutOneBlockAsyncDFSOutput.java:118,384,525-539` | Above 12 MiB the flush loop never ends ✔ |
| `dfs.data.transfer.protection`; `io.file.buffer.size` | `FanOutOneBlockAsyncDFSOutputSaslHelper.java:585-588,670-674`; `WrapperAsyncFSOutput.java:43` | Heap copies; `Integer.MAX_VALUE` frame decoder |

## Master and procedure framework

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.master.procedure.threads` (max(cpus/4, 16)) | `srv/master/HMaster.java:1826`; `proc/ProcedureExecutor.java:631-632` | Can burst to 10× this many threads |
| `hbase.procedure.worker.{add.stuck.percentage,stuck.threshold.msec,monitor.interval.msec,keep.alive.time.msec}` | `ProcedureExecutor.java:737,2242-2256` | How readily extra burst threads are added and kept |
| `hbase.procedure.cleaner.evict.ttl` (15 min) / `.acked.evict.ttl` (5 min) / `.interval` (30 s) | `ProcedureExecutor.java:296`; `proc/CompletedProcedureCleaner.java:72,89-92` | No limit on how many finished procedures are kept |
| `hbase.procedure.cleaner.evict.batch.size` (32) | `CompletedProcedureCleaner.java:93-95` | Becomes `new long[n]` ✔ |
| `hbase.procedure.remote.dispatcher.threadpool.size` (128); `.max.queue.size` (32) | `proc/RemoteProcedureDispatcher.java:85-104,399-404` | Queue size is not actually a bound |
| `hbase.procedure.store.wal.sync.stats.count` (10) | `proc/store/wal/WALProcedureStore.java:281-302` | Array allocated up front; slots of up to 64 MB are retained |
| `hbase.master.store.region.{flush.size,flush.per.changes,maxwals}`, `hbase.master.store.ringbuffer.slot.count` | `srv/master/region/MasterRegionFactory.java:120-131`; `MasterRegion.java:456,463` | Master-local memstore not checked against heap |
| Master executor pools (`openregion`, `closeregion`, `serverops`, `meta.serverops`, `logreplayops`, `merge.dispatch`; `hbase.snapshot.master.threads`) | `HMaster.java:1603-1632`; `SnapshotManager.java:1375` | Unbounded queues |
| `hbase.cleaner.scan.dir.concurrent.size`, `hbase.log.cleaner.scan.dir.concurrent.size`, `hbase.cleaner.custom.hfiles.pool.size` | `srv/master/cleaner/DirScanPool.java:60,90`; `CleanerChore.java:495` | Unbounded directory backlog |
| `hbase.regionserver.hfilecleaner.{large,small}.{queue.size,thread.count}` (10240/1) | `HFileCleaner.java:156-171,246-278` | Queue size becomes the initial array capacity |
| `hbase.oldwals.cleaner.thread.size` (2) | `LogCleaner.java:79-80` | Unbounded pending-delete queue |
| `hbase.master.balancer.stochastic.numRegionLoadsToRemember` (15) | `StochasticLoadBalancer.java:280-286,876` | Regions × N entries |
| `…stochastic.tableSkewCost` (35) + `hbase.master.loadbalance.bytable` (false) | `TableSkewCostFunction.java:42-45`; `BalancerClusterState.java:216-239` | Arrays of tables × servers |
| `hbase.master.balancer.uselocality` (true) | `BaseLoadBalancer.java:566`; `RegionLocationFinder.java:111` | Cache has no maximum size |
| `hbase.master.balancer.{decision,rejection}.buffer.enabled` + `.queue.size` (250) | `StochasticLoadBalancer.java:301-305`; `srv/namequeues/impl/BalancerDecisionQueueService.java:63-73` | Plan strings retained |
| `hbase.master.buffer.for.rs.fatals` (1 MB); `hbase.master.preload.tabledescriptors` (true) | `HMaster.java:499,518` | Retained buffer; all descriptors loaded |
| `hbase.assignment.dispatch.wait.queue.max.size` (100) | `AssignmentManager.java:255,2391-2408` | Not actually a bound |
| `hbase.regionserver.region.split.threads.max`; `hbase.reopen.table.regions.progressive.batch.size.max` (-1 = unlimited) | `SplitTableRegionProcedure.java:742-748`; `ReopenTableRegionsProcedure.java:96-131` | Threads and readers; a child procedure for every region |
| `REGION_REPLICATION` | `CreateTableProcedure.java:289-294`; `ModifyTableProcedure.java:544-556` | Capped on create only |
| `hbase.balancer.tablesOnMaster`; `hbase.masters` / `hbase.regionservers` (local mode) | `srv/master/LoadBalancer.java:71`; `HMasterCommandLine.java:235-242` | Many daemons share one JVM |
| RegionPlacementMaintainer CLI | `srv/master/RegionPlacementMaintainer.java:199-212` | Matrices of O(regions²) |

## Other server code (namequeues, monitoring, quotas, snapshots, tools, HTTP, ZK)

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.namedqueue.ringbuffer.size` (1024); `hbase.namedqueue.provider.classes` | `srv/namequeues/NamedQueueRecorder.java:60-66,92-101`; `LogEventHandler.java:53` | Preallocated; slots hold request copies |
| `hbase.regionserver.slowlog.ringbuffer.size` (256); `hbase.slowlog.scan.payload.enabled`; `…slowlog.systable.{enabled,queue.size}` | `impl/SlowLogQueueService.java:77-95`; `SlowLogPersistentService.java:56-60` | Queues allocated up front |
| `hbase.regionserver.wal.event.tracker.{enabled,ringbuffer.size}` | `WALEventTrackerQueueService.java:57-64` | Allocated up front |
| `hbase.taskmonitor.max.tasks` (1000) / `.expiration.time` | `srv/monitoring/TaskMonitor.java:67-70` | Each task's status journal is unbounded |
| `hbase.hfilearchiver.{,per.region.}thread.pool.max` (8/16); `hbase.snapshot.thread.pool.max` (8); `hbase.acl.sync.to.hdfs.thread.number` (10); flush-procedure pools | `srv/backup/HFileArchiver.java:225,501`; `srv/snapshot/SnapshotManifest.java:604`; `SnapshotScannerHDFSAclHelper.java:106`; `RegionServerFlushTableProcedureManager.java:217,327` | Unbounded queues |
| `snapshot.manifest.size.limit` (64 MB) | `SnapshotManifest.java:113,590` | Whole manifest held in heap |
| `hbase.quota.user.override.key`; `hbase.quota.refresh.period` (12 h) | `srv/quotas/QuotaCache.java:90-101` | Clients can grow the user map |
| `hbase.mapreduce.bulkload.max.hfiles.perRegion.perFamily` (32); `hbase.loadincremental.threads.max` | `srv/tool/LoadIncrementalHFiles.java:202-206` | Backup sets the file limit to MAX (`hbase-backup/.../util/BackupUtils.java:687`) |
| `hbase.canary.write.value.size` (10); `hbase.canary.threads.num` (16); `hfilevalidator.numthreads` | `CanaryTool.java:655-659,2038`; `HFileContentValidator.java:108` | Becomes `new byte[n]` ✔ |
| Coprocessor classes / `hbase.coprocessor.user.enabled`; `hbase.use.dynamic.jars` / `hbase.dynamic.jars.dir` | `srv/coprocessor/CoprocessorHost.java:145`; `cmn/util/DynamicClassLoader.java:60-118` | Metaspace: one class loader per jar |
| `hbasefsck.numthreads` (50); RegionSplitter `-c`; RegionMover `-m`; MajorCompactor `-servers`; `hbase.hregion.open.and.init.threads.max` (16); `hbase.client.localityCheck.threadPoolSize` | `srv/util/HBaseFsck.java:338`; `RegionSplitter.java:890`; `RegionMover.java:370`; `compaction/MajorCompactor.java:95`; `ModifyRegionUtils.java:239`; `FSUtils.java:1584` | Threads and whole-cluster maps |
| `hbase.http.max.threads` (16); `ASYNC_PROFILER_HOME` + `bufsize` request parameter | `hbase-http/.../HttpServer.java:636-642`; `ProfileServlet.java:225,357` | `bufsize` is passed through unchecked |
| `zookeeper.multi.max.size` (1 MB); `hbase.zookeeper.property.maxClientCnxns` (300) | `hbase-zookeeper/.../RecoverableZooKeeper.java:122`; `cmn/zookeeper/ZKConfig.java:88` | Builds ZK packets in memory |

## Client (`hbase-client`)

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.client.ipc.pool.size` (1) / `.pool.type` | `cli/ipc/AbstractRpcClient.java:297-309`; `cli/util/PoolMap.java:200` | `Integer.MAX_VALUE` throws OOME immediately ✔; ThreadLocal type means a connection per thread |
| `hbase.client.perserver.requests.threshold` (MAX) | `AbstractRpcClient.java:186,447-451` | Pending calls per server are unbounded |
| `hbase.ipc.client.write.queueSize` (1000); `hbase.rpc.client.impl` | `cli/ipc/BlockingRpcConnection.java:145`; `RpcClientFactory.java:67-74` | Array allocated up front; blocking client uses threads per connection |
| `hbase.rpc.client.event-loop.config` / `hbase.netty.eventloop.rpcclient.thread.count` | `NettyRpcClientConfigHelper.java:98-116` | Event-loop threads per client |
| `hbase.ipc.cellblock.building.initial.buffersize` (16 KB) / `.decompression.buffersize.multiplier` (3) | `cli/ipc/CellBlockBuilder.java:73-79,274-298` | `int` overflow possible |
| `hbase.ipc.client.connection.minIdleTimeBeforeClose` (120 s) | `AbstractRpcClient.java:174` | Idle connections kept |
| `hbase.htable.threads.max` (MAX) | `cli/client/HTable.java:136-151` | Unbounded threads (SynchronousQueue) |
| `hbase.hconnection.threads.max` (256) / `.meta.lookup.threads.max` (128) | `ConnectionImplementation.java:602-646` | Queue capacity = threads × total tasks, an `int` that can overflow |
| HTableMultiplexer keys | `HTableMultiplexer.java:112-115,439` | Retried puts kept in memory |
| `hbase.client.scanner.caching` (MAX) / `.max.result.size` (2 MB) / `.async.prefetch` | `ConnectionConfiguration.java:133-153`; `ClientAsyncPrefetchScanner.java:92`; `AsyncTableResultScanner.java:66` | Only the byte limit bounds a scan |
| `hbase.meta.scanner.caching` (100) | `HRegionLocator.java:123-134` | Used as an ArrayList capacity |
| `hbase.client.locate.prefetch.limit` / `hbase.client.meta.max.concurrent.locate.per.table` | `AsyncNonMetaRegionLocator.java:217-220` | Location cache is unbounded |
| `hbase.client.write.buffer` (2 MB) / `.maxmutations` (-1) / `.periodicflush.timeout.ms` | `ConnectionConfiguration.java:119-158`; `BufferedMutatorImpl.java:309,376` | Async mutator has unbounded in-flight data; a Timer thread per mutator |
| `hbase.client.keyvalue.maxsize` (10 MB) | `ConnectionUtils.java:528` | Values ≤ 0 disable it |
| `hbase.client.max.{total,perserver,perregion}.tasks`, `.perrequest.{heapsize,rows}`, `.submit.heapsize` | `SimpleRequestController.java:125-159` | No upper bounds |
| `hbase.client.metrics.{enable,scope}`, `hbase.client.table.metrics.enable`, `hbase.client.backpressure.enabled`, `hbase.status.published` | `MetricsConnection.java:121-124,234-245,391,687-691`; `ServerStatisticTracker.java:47`; `ClusterStatusListener.java:133-145` | Maps that are never pruned |
| Descriptor attributes: VERSIONS, BLOCKSIZE, MEMSTORE_FLUSHSIZE, REGION_REPLICATION, per-CF config | `ColumnFamilyDescriptorBuilder.java:766-801,1286`; merged at `rs/StoreUtils.java:173-178` | Any server memory knob can be overridden per table |

## Common, compression, crypto

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.io.compress.dictionary.max.size` (10 MB) | `cmn/io/compress/DictionaryCache.java:71` | 100 entries, so about 1 GB |
| `hbase.io.compress.{zstd,lz4,snappy,brotli}.buffersize`, zstd level/dictionary, brotli level/window, aircompressor buffer sizes | `ZstdCodec.java:153-191`; `Lz4Codec.java:115`; `SnappyCodec.java:138`; `BrotliCodec.java:124-134`; aircompressor `*Codec.java:154-166` | Not validated; can be set per column family via reinit (`HFileBlockDefaultEncodingContext.java:89-93`); pooled codecs never shrink |
| Codec class keys | `cmn/io/compress/Compression.java:620` | Process-wide choice of direct vs native vs heap |
| `hbase.crypto.commons.cryptoStream.bufferSize` | `cmn/io/crypto/aes/CommonsCryptoAES.java:65,82-91` | Buffers per stream |
| `hbase.choreservice.initial.pool.size` (1); `hadoop.security.groups.cache.secs` | `cmn/ChoreService.java:65-67,124`; `cmn/security/UserProvider.java:75-81` | Group cache has no size limit |

## Gateways, MapReduce, backup, shell

| Constraint (default) | Used at | How it can OOM |
|---|---|---|
| `hbase.thrift.{max,min}WorkerThreads` (1000/16); `.maxQueuedRequests` (1000) | `thr/TBoundedThreadPoolServer.java:108-140`; `thr/ThriftServer.java:593-617` | About 1 GB of thread stacks; queued 2 MB frames |
| `hbase.regionserver.thrift.framed.max_frame_size_in_mb` (2); `.framed` / `.compact` (false) | `ThriftServer.java:478-487,644-649` | `int` overflow ✔; the unframed default has no HBase-level bound |
| `hbase.thrift.http_threads.max` (100) | `ThriftServer.java:382-386` | Falls back to `maxWorkerThreads`, which `hbase-default.xml` sets to 1000 |
| Thrift scanner cache (`hbase.client.scanner.timeout.period`); `hbase.thrift.connection.max-idletime`; `hbase.regionserver.thrift.coalesceIncrement`; selector threads; `hbase.thrift.client.scanner.caching` | `thr/HBaseServiceHandler.java:81-93`; `IncrementCoalescer.java:140-178`; `HThreadedSelectorServerArgs.java:68-78`; `thrift2/client/ThriftTable.java:94` | Unbounded caches |
| `hbase.rest.task.queue.size` (-1) + `hbase.rest.threads.max` (100) | `rest/RESTServer.java:261-271` | Unbounded Jetty queue |
| `hbase.rest.scannercache.{size,expire.time}` (10000 / 1 h); `hbase.rest.scan.fetchsize`; `hbase.rest.http.header.cache.size`; `hbase.rest.connection.max-idletime` | `rest/ScannerResource.java:64-73`; `TableResource.java:204`; `RESTServer.java:282-289`; `RESTServlet.java:100-102` | Up to about 10000 × 2 MB |
| `hbase.rest.filter.classes` (GzipFilter) | `RESTServer.java:376`; `filter/GZIPRequestStream.java:32`; `ProtobufMessageHandler.java:85-88` | Gzip bomb; protobuf size limit is MAX |
| `putsortreducer.row.threshold` / `putcombiner.row.threshold` / `reducer.row.threshold` (1 GB each) | `mr/PutSortReducer.java:68`; `PutCombiner.java:49`; `TextSortReducer.java:134` | 1 GB is more than a typical task heap |
| `hbase.mapreduce.hfileoutputformat.disk.based.sorting.enabled` (false); `import.bulk.hasLargeResult` | `HFileOutputFormat2.java:649`; `CellSortReducer.java:41-44`; `Import.java:831`; backup restore/merge leave it off (`MapReduceRestoreJob.java:57`, `MapReduceBackupMergeJob.java:135`) | Whole row held in a TreeSet |
| `hbase.mapreduce.hfileoutputformat.blocksize`; `hbase.mapreduce.scan.{cachedrows,batchsize,maxversions}`; CopyTable `--batch`; `hbase.export.scanner.{batch,caching}`; HashTable `--scanbatch`; VerifyReplication `verifyrep.batch`; CellCounter | `HFileOutputFormat2.java:915`; `TableInputFormat.java:169-179`; `CopyTable.java:117-124`; `ExportUtils.java:150-166`; `HashTable.java:724`; `VerifyReplication.java:178`; `CellCounter.java:230` | Whole rows, or unlimited versions |
| `hbase.mapreduce.tableinput.mappers.per.region`; `hbase.mapreduce.splits.per.region` | `TableInputFormatBase.java:252,375`; `TableSnapshotInputFormatImpl.java:332` | Array allocated per region |
| `snapshot.export.buffer.size` (output block size) | `hbase-mapreduce/.../snapshot/ExportSnapshot.java:306,517` | 128 MB+ `byte[]` per copy |
| `hbase.mapreduce.multithreadedmapper.threads` (10); MultiTableOutputFormat; MobRefReporter; `hbase.import.version` | `MultithreadedTableMapper.java:73`; `MultiTableOutputFormat.java:94-105`; `MobRefReporter.java:459`; `ResultSerialization.java:87-91` | One mutator per table; `new byte[readInt()]` from input data |
| `hbase.backup.system.ttl` (FOREVER) | `hbase-backup/.../impl/BackupSystemTable.java:973,1012` | Whole history loaded into memory |
| Export endpoint compression keys | `hbase-endpoint/.../coprocessor/Export.java:216-224,273-318` | Whole rows held in RegionServer heap |
| hbtop `-b` / `-n`; shell scan `CACHE` / `BATCH` / `MAX_RESULT_SIZE` / `VERSIONS` / `LIMIT` | `hbase-hbtop/.../HBTop.java:133`; `hbase-shell/src/main/ruby/hbase/table.rb:519-587` | No upper bounds |

## Scripts, conf, build

- **Heap and direct-memory sizing:**
  - `HBASE_HEAPSIZE` / `HBASE_OFFHEAPSIZE`: `bin/hbase:173-190`. They are commented out in `conf/hbase-env.sh:34,40`, so every daemon runs with JVM defaults.
  - `bin/hbase.cmd:104-110` always appends `m` to the value and emits an invalid flag. `conf/hbase-env.cmd:43` actively forces CMS.
- **OOM handling:**
  - `-XX:OnOutOfMemoryError="kill -9 %p"` at `bin/hbase:894,897`. There is no heap dump, even though the comment at :849-852 says there is.
  - `hbase-daemon.sh:48-49` restarts the process forever.
- **Commands that pick up unexpected heap settings:**
  - `hbck` inherits RegionServer options (`bin/hbase:440-452`).
  - `chaos-daemon.sh:90-92` hard-codes `-Xmx4096m`.
  - `local-regionservers.sh:49` and `local-master-backup.sh:41` drop the per-daemon heap flags.
  - `conf/hbase-site.xml:43-44` (`hbase.cluster.distributed=false`) puts every daemon in one JVM.
- **Native memory:**
  - The mlockall agent is added at `bin/hbase-config.sh:146-159`.
  - `MALLOC_ARENA_MAX=4` at `bin/hbase-config.sh:163` is protective.
- **Build/test only:**
  - `pom.xml:716-743`: surefire Xmx 2200m / Xms 1000m with 0.25C forks.
  - `hbase-it/pom.xml:39` sets 4g; javadoc uses `-J-Xmx2G`.
  - `hbase-server/pom.xml:418` sets spotbugs maxHeap to 2048.
  - CI workflows run 1.0C forks × 4 build threads.
  - `dev-support/jenkinsEnv.sh:33` sets `MAVEN_OPTS -Xmx3100M`.
- **Dead config:** `hbase-default.xml` defines `hbase.column.max.version`, and `thr/Constants.java:119` defines `hbase.thrift.queue.size`. Neither is read anywhere, so setting them bounds nothing.

## Validation that does exist

- **Heap and memstore:**
  - `MemorySizeUtil.java:95-122,185-192,309-312`
  - `rs/HeapMemoryManager.java:141-185,245-256`
  - `rs/ChunkCreator.java:471-487`
  - `rs/MemStoreLABImpl.java:105-106`
  - `rs/HRegion.java:806-809`
- **WAL and block cache:**
  - `rs/wal/AbstractFSWAL.java:398-407`
  - `bucket/BucketCache.java:331-343,426-447`
  - `LruBlockCache.java:301-313`
  - `HFileBlockIndex.java:1016-1028`
  - `BloomFilterUtil.java:133-136`
- **RPC:**
  - `NettyRpcServer.java:223-262`
  - `RpcExecutor.java:139-169,462-469`
- **Other:**
  - `NamedQueueRecorder.java:92-101`
  - `LoadIncrementalHFiles.java:609-620`
  - `CreateTableProcedure.java:289-294`
- **Hard-coded 16 MB caps:** `rs/storefiletracker/StoreFileListFile.java:89-117` and `hbase-replication/.../FSReplicationPeerStorage.java:220-226`.
- **Never used for checking:** `DirectMemoryUtils.getDirectMemorySize()` is not called by any startup code.

## What wasn't covered

- Generated Thrift code was not reviewed line by line.
- JSPs were only partly read; most of the ~400 shell command files were covered by grep only.
- `HBaseFsck`, `HFileReaderImpl` and `HFileBlock` were reviewed only at their config sites.
- Third-party defaults (Netty, libthrift TConfiguration, Jetty, spymemcached, zstd-jni) can't be verified from this tree.

The auditors also flagged two non-OOM bugs that I did not re-check:
- `DictionaryCache.java:77-80` loads the first requested dictionary for every key.
- `AsyncConnectionConfiguration.java:113` stores a millisecond value in a nanosecond field.