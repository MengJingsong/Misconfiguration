# Capacity-Enforcement Cases (HBase, Jingsong's share) — Master Index

Case files written from Jingsong's band A/B/C queue ([`queue.csv`](queue.csv)), one fresh autonomous agent per unit
([`../../PROCEDURE.md`](../../PROCEDURE.md)), with the HBase [`../playbook-autonomous.md`](../playbook-autonomous.md) and
[`../_TEMPLATE-autonomous.md`](../_TEMPLATE-autonomous.md). Format as the Hadoop index; outcome classes per
[`../../../stage4-runtime-verification/README.md`](../../../stage4-runtime-verification/README.md#outcome-class).

**Source:** apache/hbase @ tag `rel/2.6.7` (commit `a1fad67`)

## 1. Master Index

| Constraint (→ case file) | Agent | Queue order | Band | Estimate | Stage 4 | Outcome class |
|---|---|---|---|---|---|---|
| [`hbase.client.write.buffer` (capacity-set `AsyncBufferedMutatorImpl.java:90`; check `AsyncBufferedMutatorImpl.mutate`, `:207`)](cases/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md) | A | 1 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.write.buffer` (`AsyncBufferedMutatorImpl.mutate`, `AsyncBufferedMutatorImpl.java:207`)](cases/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md) | A | 2 | A | negative | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.scanner.max.result.size` (capacity-set `AsyncTableResultScanner.java:68`; check `onNext`, `:106`)](cases/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md) | A | 3 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.write.buffer` (capacity-set `BufferedMutatorImpl.java:114`; check `BufferedMutatorImpl.doFlush`, `:292`)](cases/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md) | A | 4 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.write.buffer` (`BufferedMutatorImpl.doFlush`, `BufferedMutatorImpl.java:292`)](cases/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md) | A | 5 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.scanner.max.result.size` (capacity-set `ClientAsyncPrefetchScanner.java:88`; check `prefetchCondition`, `:159`)](cases/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md) | A | 6 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`perRegionServerBufferQueueSize` (`HTableMultiplexer.put` → `LinkedBlockingQueue.offer`, `HTableMultiplexer.java:196`)](cases/perRegionServerBufferQueueSize-put-capacity--autonomous.md) | A | 7 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`perRegionServerBufferQueueSize` (capacity-set `HTableMultiplexer$FlushWorker`, `HTableMultiplexer.java:425`)](cases/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md) | A | 8 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`Scan.maxResultSize` (capacity-set `Scan.setMaxResultSize`, `Scan.java:708`; check `ScannerContext.checkSizeLimit`)](cases/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md) | A | 9 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.max.submit.heapsize` (verdict `RowChecker.canTakeOperation()`, `SimpleRequestController.java:173`; check `SubmittedSizeChecker.canTakeOperation`, `:328`)](cases/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md) | A | 10 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.max.submit.heapsize` (capacity-set `SimpleRequestController.java:323`; check `SubmittedSizeChecker.canTakeOperation`, `:328`)](cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md) | A | 11 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.max.submit.heapsize` (`SubmittedSizeChecker.canTakeOperation`, `SimpleRequestController.java:328`)](cases/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous.md) | A | 12 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.client.max.perrequest.heapsize` (capacity-set `SimpleRequestController.java:499`; check `RequestHeapSizeChecker.canTakeOperation`, `:514`)](cases/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md) | A | 13 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.client.write.queueSize` (capacity-set `BlockingRpcConnection.java:147`; check `CallSender.sendCall`, `:153`)](cases/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md) | A | 14 | A | negative | waiting (no HBase stage-4 environment) | — |
| [space-quota `sizeLimit` (capacity-set `SpaceQuotaSnapshot.java:134`; check `TableQuotaSnapshotStore.getTargetState`, `TableQuotaSnapshotStore.java:105`)](cases/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md) | A | 15 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`SaslChallengeDecoder.MAX_CHALLENGE_SIZE` (capacity-set `SaslChallengeDecoder.java:36`; check `tryDecodeChallenge`, `:48`)](cases/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md) | A | 16 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`FSReplicationPeerStorage.MAX_FILE_SIZE` (capacity-set `RotateFile.java:66`; check `RotateFile.write`, `:163`)](cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md) | A | 17 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`FSReplicationPeerStorage.MAX_FILE_SIZE` (`RotateFile.read`, `RotateFile.java:76`)](cases/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md) | A | 18 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`FSReplicationPeerStorage.MAX_FILE_SIZE` (`RotateFile.write`, `RotateFile.java:163`)](cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md) | A | 19 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.server.allocator.max.buffer.count` (capacity-set `ByteBuffAllocator.java:211`; check `ByteBuffAllocator.getBuffer`, `:386`)](cases/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md) | A | 20 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.io.compress.dictionary.max.size` (`DictionaryCache.loadFromResource`, `DictionaryCache.java:118`)](cases/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.md) | A | 21 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.io.compress.dictionary.max.size` (`DictionaryCache.loadFromHadoopFs`, `DictionaryCache.java:144`)](cases/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md) | A | 22 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.master.procedure.threads` (enforcement `WALProcedureStore.releaseSlot` → `slotsCache.offer`, `WALProcedureStore.java:701`)](cases/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous.md) | A | 23 | A | negative | waiting (no HBase stage-4 environment) | — |
| [`hbase.lru.max.block.size` (capacity-set `LruAdaptiveBlockCache.java:380`; check `cacheBlock`, `:505`)](cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md) | A | 24 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hfile.block.cache.size` (`LruAdaptiveBlockCache.setMaxSize`, `LruAdaptiveBlockCache.java:443`)](cases/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md) | A | 25 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.lru.max.block.size` (`LruAdaptiveBlockCache.cacheBlock`, `LruAdaptiveBlockCache.java:505`)](cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md) | A | 26 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.lru.blockcache.hard.capacity.limit.factor` (`LruAdaptiveBlockCache.cacheBlock`, `LruAdaptiveBlockCache.java:524`)](cases/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous.md) | A | 27 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hfile.block.cache.size` (`LruAdaptiveBlockCache.cacheBlock`, `LruAdaptiveBlockCache.java:550`)](cases/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md) | A | 28 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.lru.max.block.size` (capacity-set `LruBlockCache.java:300`; check `LruBlockCache.cacheBlock`, `:396`)](cases/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous.md) | A | 29 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hfile.block.cache.size` (`LruBlockCache.setMaxSize`, `LruBlockCache.java:352`)](cases/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous.md) | A | 30 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hfile.block.cache.size` (`LruBlockCache.cacheBlock`, `LruBlockCache.java:445`)](cases/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous.md) | A | 31 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hfile.block.cache.size` (capacity-set `TinyLfuBlockCache` constructor, Caffeine `maximumWeight`, `TinyLfuBlockCache.java:93`)](cases/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous.md) | A | 32 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.tinylfu.max.block.size` (capacity-set `TinyLfuBlockCache.java:98`; check `cacheBlock`, `:187`)](cases/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md) | A | 33 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.tinylfu.max.block.size` (`TinyLfuBlockCache.cacheBlock`, `TinyLfuBlockCache.java:187`)](cases/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md) | A | 34 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.bucketcache.size` (helper `BucketAllocator$Bucket.hasFreeSpace`, `BucketAllocator.java:88`)](cases/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous.md) | A | 35 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.bucketcache.writer.queuelength` (capacity-set `BucketCache.java:364`; check `cacheBlockWithWaitInternal`, `:614-629`)](cases/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md) | A | 36 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.bucketcache.writer.queuelength` (enforcement `BucketCache.cacheBlockWithWaitInternal` → `bq.offer`, `BucketCache.java:617`)](cases/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md) | A | 37 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.bucketcache.writer.queuelength` (enforcement `BucketCache.cacheBlockWithWaitInternal` → `bq.offer`, `BucketCache.java:623`)](cases/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous.md) | A | 38 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.bucketcache.acceptfactor` (`BucketCache.doDrain`, `BucketCache.java:1551`)](cases/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md) | A | 39 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.bucketcache.size` (`BucketCache.blockFitsIntoTheCache`, `BucketCache.java:2562`)](cases/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md) | A | 40 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `AdaptiveLifoCoDelCallQueue.java:76`; soft check `BalancedQueueRpcExecutor.java:59`)](cases/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.md) | A | 41 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (enforcement `AdaptiveLifoCoDelCallQueue.offer` → `LinkedBlockingDeque.offer`, `AdaptiveLifoCoDelCallQueue.java:188`)](cases/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md) | A | 42 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (enforcement `BalancedQueueRpcExecutor.dispatch` → `queue.offer`, `BalancedQueueRpcExecutor.java:62`)](cases/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md) | A | 43 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `FifoRpcScheduler.java:49`; check `executeRpcCall`, `:103`)](cases/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.md) | A | 44 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `FifoRpcScheduler.start`, `FifoRpcScheduler.java:63`; check `executeRpcCall`, `:103`)](cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md) | A | 45 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `MasterFifoRpcScheduler.start`, `MasterFifoRpcScheduler.java:74`; check `FifoRpcScheduler.executeRpcCall`, `:103`)](cases/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.md) | A | 46 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `MasterFifoRpcScheduler.start`, RSReport queue, `MasterFifoRpcScheduler.java:79`)](cases/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md) | A | 47 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.max.request.size` (capacity-set `NettyRpcFrameDecoder.java:53`; check `decode`, `:78`)](cases/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md) | A | 48 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.server.netty.writable.watermark.fatal` (capacity-set `NettyRpcServer.java:262`; check `NettyRpcServerChannelWritabilityHandler.handleFatalThreshold`, `:95`)](cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md) | A | 49 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.server.netty.writable.watermark.fatal` (helper `NettyRpcServerChannelWritabilityHandler.handleFatalThreshold`, `:95`)](cases/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.md) | A | 50 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`RpcExecutor.DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT` (capacity-set `RpcExecutor.java:59`; check `resizeQueues`, `:463`)](cases/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.md) | A | 51 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `RpcExecutor.java:168`; check `BalancedQueueRpcExecutor.dispatch`, `:59`)](cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md) | A | 52 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `RpcExecutor.java:169`, hard limit; check `BalancedQueueRpcExecutor.dispatch`, `:59`)](cases/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.md) | A | 53 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.length` (capacity-set `RpcExecutor.resizeQueues`, `RpcExecutor.java:470`; check `BalancedQueueRpcExecutor.dispatch`, `:59`)](cases/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous.md) | A | 54 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.server.max.callqueue.size` (capacity-set `RpcServer.java:285`; check `ServerRpcConnection.processRequest`, `:581-584`)](cases/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md) | A | 55 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.ipc.max.request.size` (capacity-set `RpcServer.java:294`; check `NettyRpcFrameDecoder.decode`, `:78`)](cases/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md) | A | 56 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.master.store.region.flush.size` (enforcement `MasterRegionFlusherAndCompactor.shouldFlush`, `MasterRegionFlusherAndCompactor.java:245`)](cases/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.md) | A | 57 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.mob.file.cache.size` (capacity-set `MobFileCache.java:104`; check `openFile`, `:219`)](cases/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md) | A | 58 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.mob.file.cache.size` (`MobFileCache.openFile`, `MobFileCache.java:219`)](cases/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous.md) | A | 59 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.master.buffer.for.rs.fatals` (capacity-set `MemoryBoundedLogMessageBuffer.java:44`; check `add`, `:57`)](cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md) | A | 60 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.master.buffer.for.rs.fatals` (`MemoryBoundedLogMessageBuffer.add`, `MemoryBoundedLogMessageBuffer.java:57`)](cases/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md) | A | 61 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`SpaceQuota.soft_limit` (namespace space quota; enforcement `NamespaceQuotaSnapshotStore.getTargetState`, `NamespaceQuotaSnapshotStore.java:92`)](cases/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous.md) | A | 62 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`SpaceQuota.soft_limit` (table space quota; enforcement `TableQuotaSnapshotStore.getTargetState`, `TableQuotaSnapshotStore.java:105`)](cases/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous.md) | A | 63 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.hregion.memstore.mslab.chunksize` (`Chunk.alloc`, `Chunk.java:160`)](cases/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md) | A | 64 | A | negative | waiting (no HBase stage-4 environment) | — |
| [`hbase.hregion.memstore.chunkpool.maxsize` (capacity-set `ChunkCreator.java:335`; check `MemStoreChunkPool.getChunk`, `:369`)](cases/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous.md) | A | 65 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.hregion.memstore.chunkpool.maxsize` (`MemStoreChunkPool.getChunk`, `ChunkCreator.java:369`)](cases/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.md) | A | 66 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.hregion.memstore.chunkpool.maxsize` (enforcement `MemStoreChunkPool.putbackChunks`, `ChunkCreator.java:393`; check `:392`)](cases/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous.md) | A | 67 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.hregion.memstore.chunkpool.maxsize` (capacity-set `MemStoreChunkPool.onHeapMemoryTune`, `ChunkCreator.java:444`; check `getChunk`, `:369`)](cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md) | A | 68 | A | positive | waiting (no HBase stage-4 environment) | — |
| [`hbase.hregion.memstore.chunkpool.maxsize` (capacity-set `MemStoreChunkPool.onHeapMemoryTune`, `ChunkCreator.java:451`; check `:452`)](cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md) | A | 69 | A | negative | waiting (no HBase stage-4 environment) | — |
| [`hbase.hregion.memstore.chunkpool.maxsize` (enforcement `MemStoreChunkPool.onHeapMemoryTune` trim loop, `ChunkCreator.java:454`)](cases/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.md) | A | 70 | A | negative | waiting (no HBase stage-4 environment) | — |

## 2. Autonomous files — sha256 at filing

| File | sha256 | Filed |
|---|---|---|
| `hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md` | `d26e73e0e77dac8cb156b83f1156a75aa0b77fb540789570c2680eac2a4ee6d3` | 2026-12-07 |
| `hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md` | `ca072d9ae910e643f59dac75563b9f2c4f4e9a6ef59e36514c307d82156a5232` | 2026-12-07 |
| `hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md` | `d3fdac6c17d5a9062017d84cbba98fcc19f7820f65afdda8ef83cddb7f02f872` | 2026-12-07 |
| `hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md` | `cfe93fcd6f3340620767bf760b8a19d0cd9c694434d1a2cb83d8040e469e787e` | 2026-12-07 |
| `hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md` | `5fb940aa812946a69dd72c9229a1f9ae31692bdba12f05ac7a71f836ddd6083c` | 2026-12-07 |
| `hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md` | `9fca999d2f8bb95d39c762deeea1753d6ebfc9de9c28141c8fe24ba9d778f642` | 2026-12-07 |
| `perRegionServerBufferQueueSize-put-capacity--autonomous.md` | `c8ed41999a13b9ea730cb7bc22dc6cefebda87b7dcc9621403722b752d6cca8f` | 2026-12-07 |
| `perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md` | `f84ece56a0e22bda9d2c855ae6106a3fa42bf77dbb9db73d0ccf5ccfbc25984d` | 2026-12-07 |
| `Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md` | `2fd7419bb8822efbf4412a5d0892d37cf8fa103b77b0d72c5dc2d1e2bb7c6791` | 2026-12-07 |
| `hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md` | `63de84e40881ef1ac07741eef6d8a1bbeb91531137acae3a4ee4a277b93add61` | 2026-12-07 |
| `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md` | `34d9befd8ea4332714c2e8c36b2ee11ce6c984cd6e2044ea5c4c98b87d4e3a00` | 2026-12-07 |
| `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous.md` | `5be817e5e0669390ffdd5d872f44680256c59e79de806ebaeec888291dddbdc4` | 2026-12-07 |
| `hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md` | `d6ed38e826ee1069bf20887344674f461f9a33d899a9a17f0b6c6898a82abaee` | 2026-12-07 |
| `hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md` | `3bbc2feec74bf06e0cb8277afc3fdb15b8e9afdee6dfcb8605e06edd25f5ddac` | 2026-12-07 |
| `sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md` | `ef8239ec71559cddf853dcd000e7ca2854574956fd77a649ab108f8e31e6e71a` | 2026-12-07 |
| `MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md` | `e1d45b243b809feae1d75dfa2eae9ce3eb9a3bdc83d2b04daa13decaf4749e53` | 2026-12-07 |
| `FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md` | `731175c5d4297042bade83a09c04f2eff374af1d7c136a289bf00fd3137e715e` | 2026-12-07 |
| `FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md` | `da51ce0cc35b2c53a2d6659aa2005cd76ebfaf8b6d6631b2c5ba3c0d9f77269f` | 2026-12-07 |
| `FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md` | `46344d9be306404b17de9a5eb723f8a768f4ef96ec1bb4a3b3cd160b82641e42` | 2026-12-07 |
| `hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md` | `0abd9f4b522ad8b7fce99f9cf508fe3a8aeff6c75ea42ba2c98bd27e2f749e6a` | 2026-12-07 |
| `hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.md` | `759e7742b38e82c8b97dae56a249c424e0b5524e01cfcd75c8bc1e9546e1ad62` | 2026-12-07 |
| `hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md` | `9a3e0a599a684d493daf1ee60d08fdff52efecff8b7c6864c73845c1c62a4df4` | 2026-12-07 |
| `hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous.md` | `ea93074d16b4e5e6a704d60affe5fc095574d1ef73fa5e40f8eaa21c1da78268` | 2026-12-07 |
| `hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md` | `8cd8f4beb0f231cd45329f07fbe886af727f8ca15416e7585ea25e47532c984e` | 2026-12-07 |
| `hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md` | `9be9f8a2bd995f52cba59c63276ed05dfaef296f6f7cd10f197eaf66379486e7` | 2026-12-07 |
| `hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md` | `d4bbdcb28f8078476bfccb18423eb648269f0ee13a66fe9bdb86d1cd517a7f16` | 2026-12-07 |
| `hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous.md` | `5d3b6a591dcc58c6553bbc7b028c57d833203d394bc9d7ffa22886e53df291cd` | 2026-12-07 |
| `hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md` | `c9706e5e55f4d8c1c71753a89cae6029b1617d4d078bc23ecac51d5483c0c62c` | 2026-12-07 |
| `hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous.md` | `4fe166075ef1a8aba582218b63772a56fcf4a65df245c9e0c4332c9e55cc7ed5` | 2026-12-07 |
| `hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous.md` | `d9228684e595c8318020906b08cf078c4d94f0b8ba1653383fc4c2c4843d4854` | 2026-12-07 |
| `hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous.md` | `2720236f3d93331aece8b80e669ddd069f7859e50de9f37edf4b66ccfc5ec45b` | 2026-12-07 |
| `hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous.md` | `3da50783134f582df17b90d3b0de068677cf84bc247c2608203176376a8cb8b4` | 2026-12-07 |
| `hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md` | `931a6c618af48d89e0f06e96f69cb0d95f2d794b600e6767a8112ba3a19425f5` | 2026-12-07 |
| `hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md` | `3799fbc5bd15938a4e4320bb2928a32bee07a77ccc4cd9e0b57d8deb66ac7ea2` | 2026-12-07 |
| `hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous.md` | `9d9987054358bd72efd3880a9a216eea85c8d85c29e9a8a1eaaf6964a118ba90` | 2026-12-07 |
| `hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md` | `271d9ca35bb7f37db8c7a7545a85dcdf6f51f817cf8be196436f095474673313` | 2026-12-07 |
| `hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md` | `dfea1cd0480475a5a0a4f94608dfed82f6a301f16c5b4eb46e00f92180f1193d` | 2026-12-07 |
| `hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous.md` | `960835e3697f9f451d54fab78c00b0bf52f84b3607521128279f4c6514a41e11` | 2026-12-07 |
| `hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md` | `a63355361505e56ab2c088327cb2e02e6fd6b3daf48d941a4be3cac90d10a4de` | 2026-12-07 |
| `hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md` | `b6842d7e880507ee69bf05966da2c25ccc004bb832d4be1b221ef8c74b85ae03` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.md` | `f10d13b90525194617009efefa08503a7911c71ce483d9f9fd12aec3b2d0553a` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md` | `66aedde92e4b3d4338231f3981204f47429e12746b22a44f922e4404f7ab0017` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md` | `2910d331b312de45614f41bc996fae6d0e411d0aa7a44e3eb6e5a8155ee772b5` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.md` | `855d5cd42088b0a675a41aef6a9c3a5d181daba177b844d071df50ef03df4c46` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md` | `4d2cacec0cee18865382d5e5799f28811e9384d8e7ada2545cbd5e3e595f50da` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.md` | `6e70e05dd62db19fbf0eae3f1df6de2eaa857e6ab5ea1ff551561561014c4ea1` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md` | `950770313b7d81b765c01664c28699f0d9682ee4fc3dd0a61b40b9824de947b9` | 2026-12-07 |
| `hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md` | `c8594dd1d7a3f5233e380dcfa01c0de8880501560dc7a2f2340150b91608378c` | 2026-12-07 |
| `hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md` | `f17cb5f1b2296051805f0aaf92f9741a0c9f043345785cbba1fdfe20fc560d04` | 2026-12-07 |
| `hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.md` | `46fb98accb5831aef6bc147926e62496f11e8e8cb252e9dc21bd846aca19f1d7` | 2026-12-07 |
| `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.md` | `4681def8bea62386f85b0ada81d3f830830b9d5ae4514b3725483cf4566e1e00` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md` | `329c3d83d64fbdb415215c216638274e8dbb5f403f1a43d7695d1accd1a82cd8` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.md` | `71b3e1374a36b264735bdf33c5e408e4804c0c47626232bd753614b43266248d` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous.md` | `2249135e7ea2d0f558c5329db000d456bae0e27cd72c36715be3bba4776d0fc3` | 2026-12-07 |
| `hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md` | `1397a62f7bbb0cefe953474eb6e2d6daaf7a5958a9e67f9c3cf7cd7f37b10f10` | 2026-12-07 |
| `hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md` | `cd54f15710780818aa604b53ea519582e78cb6ad0fdff2f75a65e3dc7a17e4ca` | 2026-12-07 |
| `hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.md` | `e4920d4e320736bc75b11622d13805ef319684e03578dd2157eb926eaf98f277` | 2026-12-07 |
| `hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md` | `78bec2ee289996ef05e35fbbe4931ce5aa0d64a59a6ef010ec7cfbfd3e591a68` | 2026-12-07 |
| `hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous.md` | `fc9a88d27ba09908a62de541824200d068e4b1857ad2e8751439bb761c2b90c9` | 2026-12-07 |
| `hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md` | `c5faee29362106fa0a901b5ff7103210bfa514f5643c608aa8ef8e1ec7490a75` | 2026-12-07 |
| `hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md` | `fdb780e6989a94197d81b1b4d12d16096d9634ee3495768f1705aecf65d8c551` | 2026-12-07 |
| `SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous.md` | `bb31d23b05aa4f748d112fb4fe2fe46a47676f72cc493c7ef9e44b42aa3be1db` | 2026-12-07 |
| `SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous.md` | `29ac8a692b14497a545acc5f2d5c23439f91b9bc8ad528f2a4ac195c7775d8da` | 2026-12-07 |
| `hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md` | `62126e126bd8fc1bfbfe1051548bade019dd9b741ef8419da0927accd01545fa` | 2026-12-07 |
| `hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous.md` | `9c07725bfcd047819a389abfb9aceb282fe2ed84b1bd22ea8e22880b10180c5f` | 2026-12-07 |
| `hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.md` | `caabd6bc21fb55ded2ac6ff86b5e89c1bff92adf24408ed9beb3204791c49504` | 2026-12-07 |
| `hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous.md` | `8d49d5799b304e3fa7ecf02a3ceabab9b01eb53aa7468250c81da2b63bd8e0d7` | 2026-12-07 |
| `hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md` | `813a6cbced620a4b59c1930081d6eaa0b97986b8116699ce5e008cfd5df73af9` | 2026-12-07 |
| `hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md` | `550cdbe2b17b261fe52f2584a592451f4ce02dcbe4df08ad057fea5b0be289e6` | 2026-12-07 |
| `hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.md` | `663c4e95115897fd2c40b8f2cc691c2fc21f05ae6d4fd3345348aac435de6b62` | 2026-12-07 |
