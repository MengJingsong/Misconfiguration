# Stage 4 — notes from the closed HBase cases (Jingsong's share)

Read after the protocol, [`../../../stage4-runtime-verification/README.md`](../../../stage4-runtime-verification/README.md), and the node setup ([`environment.md`](environment.md)). One row per closed case (added by [`file-stage4.py`](file-stage4.py)); lessons below the table.

| Order | Case (stem) | Node | Unit | Cluster | Outcome class | Results |
|---|---|---|---|---|---|---|
| 2 | `hbase.client.write.buffer-mutate-writeBufferSize--autonomous` | `pc99` | Confirmed — does not cap | Confirmed — does not cap | true negative | [results](results/hbase.client.write.buffer-mutate-writeBufferSize--autonomous.md) |
| 1 | `hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous` | `pc75` | Confirmed — caps | Not confirmed | weak true positive | [results](results/hbase.client.write.buffer-mutate-writeBufferSize-2--autonomous.md) |
| 3 | `hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous` | `pc99` | Partial — caps (frozen batch-size lower bound missed by the first scan response; every cap band met) | Confirmed — caps | undetermined | [results](results/hbase.client.scanner.max.result.size-onNext-maxCacheSize--autonomous.md) |
| 4 | `hbase.client.write.buffer-doFlush-writeBufferSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.client.write.buffer-doFlush-writeBufferSize--autonomous.md) |
| 5 | `hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.client.write.buffer-doFlush-writeBufferSize-2--autonomous.md) |
| 6 | `hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.client.scanner.max.result.size-prefetchCondition-maxCacheSize--autonomous.md) |
| 8 | `perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/perRegionServerBufferQueueSize-FlushWorker-perRegionServerBufferQueueSize--autonomous.md) |
| 7 | `perRegionServerBufferQueueSize-put-capacity--autonomous` | `pc99` | Confirmed — caps only on some paths (bypass) | Confirmed — caps | true positive | [results](results/perRegionServerBufferQueueSize-put-capacity--autonomous.md) |
| 10 | `hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps only on some paths (bypass) | true positive | [results](results/hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous.md) |
| 9 | `Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous` | `pc75` | Confirmed — caps only on some paths (bypass) | Confirmed — caps only on some paths (bypass) | true positive | [results](results/Scan_maxResultSize-checkSizeLimit-limits.getHeapSize()--autonomous.md) |
| 11 | `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous.md) |
| 12 | `hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous` | `pc75` | Confirmed — caps only on some paths (bypass) | Confirmed — caps only on some paths (bypass) | true positive | [results](results/hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous.md) |
| 13 | `hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous` | `pc99` | Confirmed — caps only on some paths (bypass) | Confirmed — caps only on some paths (bypass) | true positive | [results](results/hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous.md) |
| 14 | `hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous` | `pc75` | Confirmed — does not cap | Not confirmed | weak true negative | [results](results/hbase.ipc.client.write.queueSize-sendCall-maxQueueSize--autonomous.md) |
| 16 | `MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous` | `pc75` | Not confirmed | Not confirmed | undetermined | [results](results/MAX_CHALLENGE_SIZE-tryDecodeChallenge-MAX_CHALLENGE_SIZE--autonomous.md) |
| 15 | `sizeLimit-getTargetState-sizeLimitInBytes--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md) |
| 17 | `FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md) |
| 18 | `FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md) |
| 19 | `FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md) |
| 20 | `hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.server.allocator.max.buffer.count-getBuffer-this.maxBufCount--autonomous.md) |
| 21 | `hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.io.compress.dictionary.max.size-loadFromResource-maxSize--autonomous.md) |
| 23 | `hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous` | `pc75` | Confirmed — does not cap | Confirmed — does not cap | true negative | [results](results/hbase.master.procedure.threads-releaseSlot-slotsCache--autonomous.md) |
| 22 | `hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize--autonomous.md) |
| 24 | `hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.lru.max.block.size-cacheBlock-maxBlockSize--autonomous.md) |
| 25 | `hfile.block.cache.size-setMaxSize-acceptableSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hfile.block.cache.size-setMaxSize-acceptableSize--autonomous.md) |
| 27 | `hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.lru.blockcache.hard.capacity.limit.factor-cacheBlock-hardLimitSize--autonomous.md) |
| 26 | `hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous` | `pc75` | Partial — caps | Confirmed — caps | undetermined | [results](results/hbase.lru.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md) |
| 29 | `hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.lru.max.block.size-cacheBlock-maxBlockSize-3--autonomous.md) |
| 28 | `hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hfile.block.cache.size-cacheBlock-currentAcceptableSize--autonomous.md) |
| 30 | `hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous` | `pc75` | Confirmed — caps | Partial — caps | weak true positive | [results](results/hfile.block.cache.size-setMaxSize-acceptableSize-2--autonomous.md) |
| 32 | `hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hfile.block.cache.size-TinyLfuBlockCache-maximumSizeInBytes--autonomous.md) |
| 31 | `hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hfile.block.cache.size-cacheBlock-currentAcceptableSize-2--autonomous.md) |
| 33 | `hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous` | `pc99` | Confirmed — caps | Partial — caps (does not settle: frozen failed-insert clause vs blockCacheDataMissCount missed in C2/C4) | weak true positive | [results](results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize--autonomous.md) |
| 34 | `hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.tinylfu.max.block.size-cacheBlock-maxBlockSize-2--autonomous.md) |
| 37 | `hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq--autonomous.md) |
| 35 | `hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.bucketcache.size-hasFreeSpace-freeCount--autonomous.md) |
| 36 | `hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.bucketcache.writer.queuelength-BucketCache-writerQLen--autonomous.md) |
| 38 | `hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.bucketcache.writer.queuelength-cacheBlockWithWaitInternal-bq-2--autonomous.md) |
| 39 | `hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.bucketcache.acceptfactor-doDrain-acceptableSize()--autonomous.md) |
| 40 | `hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.bucketcache.size-blockFitsIntoTheCache-acceptableSize--autonomous.md) |
| 41 | `hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-AdaptiveLifoCoDelCallQueue-capacity--autonomous.md) |
| 43 | `hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-dispatch-queueHardLimit--autonomous.md) |
| 44 | `hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps (attempt 2 under freeze 2 with A8; owner call — frozen Total reading gives Partial on attempt 1, Not confirmed on attempt 2) | true positive | [results](results/hbase.ipc.server.max.callqueue.length-executeRpcCall-maxQueueLength--autonomous.md) |
| 42 | `hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous` | `pc75` | Confirmed — caps | Partial — caps (does not settle; frozen control PC2 looked for the byte-cap message in the RS log — analyze-v2: Confirmed — caps) | weak true positive | [results](results/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous.md) |
| 45 | `hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous` | `pc99` | Not confirmed | Not confirmed | undetermined | [results](results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous.md) |
| 47 | `hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-start-rsRsreportMaxQueueLength--autonomous.md) |
| 48 | `hbase.ipc.max.request.size-decode-maxFrameLength--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.max.request.size-decode-maxFrameLength--autonomous.md) |
| 46 | `hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps (attempt 3 under freeze 3 with A9/A10, owner call; frozen analyze.py on attempt 1: Partial — caps, attempt 2: Not confirmed (invalid setup)) | true positive | [results](results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength-2--autonomous.md) |
| 49 | `hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold--autonomous.md) |
| 51 | `DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/DEFAULT_CALL_QUEUE_SIZE_HARD_LIMIT-resizeQueues-queueHardLimit--autonomous.md) |
| 50 | `hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.server.netty.writable.watermark.fatal-handleFatalThreshold-fatalThreshold-2--autonomous.md) |
| 53 | `hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-RpcExecutor-maxQueueLength--autonomous.md) |
| 52 | `hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit--autonomous.md) |
| 54 | `hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-dispatch-currentQueueLimit-2--autonomous.md) |
| 55 | `hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous` | `pc89` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.size-processRequest-maxQueueSizeInBytes--autonomous.md) |
| 45 (attempt 2) | `hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous` | `pc85` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-start-maxQueueLength--autonomous--attempt-2.md) |
| 57 | `hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous` | `pc91` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous.md) |
| 60 | `hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous` | `pc85` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous.md) |
| 42 (attempt 2) | `hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous` | `pc82` | carried from attempt 1: Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.server.max.callqueue.length-offer-capacity--autonomous--attempt-2.md) |
| 61 | `hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous` | `pc91` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous.md) |
| 56 | `hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.ipc.max.request.size-decode-maxFrameLength-2--autonomous.md) |
| 58 | `hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous.md) |
| 59 | `hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous` | `pc89` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous.md) |
| 64 | `hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous` | `pc91` | Confirmed — does not cap | Confirmed — does not cap | true negative | [results](results/hbase.hregion.memstore.mslab.chunksize-alloc-data.capacity()--autonomous.md) |
| 65 | `hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.hregion.memstore.chunkpool.maxsize-getChunk-this.maxCount--autonomous.md) |
| 63 | `SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous` | `pc82` | Confirmed — caps | Confirmed — caps | true positive | [results](results/SpaceQuota_soft_limit-getTargetState-sizeLimitInBytes--autonomous.md) |
| 62 | `SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous` | `pc85` | Confirmed — caps | Confirmed — caps | true positive | [results](results/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous.md) |
| 101 | `hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous` | `pc72` | Confirmed — caps (lazy explicit-column control bypasses the seek check) | Confirmed — caps (parallel-seek control bypasses the seek check) | true positive | [results](results/hbase.table.max.rowsize-seekScanners-maxRowSize--autonomous.md) |
| 82 | `hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.server.scanner.max.result.size-doNonAtomicRegionMutation-maxQuotaResultSize--autonomous.md) |
| 76 | `hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.server.keyvalue.maxsize-reckonDeltasByStore-region.maxCellSize--autonomous.md) |
| 66 | `hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous` | `pc82` | Confirmed — caps | Not confirmed | true positive | [results](results/hbase.hregion.memstore.chunkpool.maxsize-getChunk-maxCount--autonomous.md) |
| 68 | `hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-this.maxCount--autonomous.md) |
| 67 | `hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.hregion.memstore.chunkpool.maxsize-putbackChunks-toAdd--autonomous.md) |
| 69 | `hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous` | `pc75` | Confirmed — does not cap | Confirmed — does not cap | true negative | [results](results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount--autonomous.md) |
| 71 | `hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous` | `pc99` | Confirmed — caps | Not confirmed | true positive | [results](results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize--autonomous.md) |
| 72 | `hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.memstore.inmemoryflush.threshold.factor-checkAndAddToActiveSize-inmemoryFlushSize-2--autonomous.md) |
| 70 | `hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous` | `pc82` | Confirmed — does not cap | Confirmed — does not cap | true negative | [results](results/hbase.hregion.memstore.chunkpool.maxsize-onHeapMemoryTune-newMaxCount-2--autonomous.md) |
| 74 | `hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous` | `pc75` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.server.keyvalue.maxsize-checkCellSizeLimit-r.maxCellSize--autonomous.md) |
| 77 | `hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.hregion.memstore.flush.size-isFlushSize-getMemStoreFlushSize--autonomous.md) |
| 75 | `hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.hregion.memstore.block.multiplier-checkResources-blockingMemStoreSize--autonomous.md) |
| 83 | `hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous` | `pc72` | Confirmed — caps only on some paths (bypass) | Confirmed — caps | true positive | [results](results/hbase.server.scanner.max.result.size-checkSizeLimit-limits.getHeapSize()--autonomous.md) |
| 80 | `hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous` | `pc75` | Confirmed — does not cap | Confirmed — does not cap | true negative | [results](results/hbase.hregion.memstore.mslab.max.allocation-copyBBECellInto-maxAlloc--autonomous.md) |
| 79 | `hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous` | `pc82` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.md) |
| 85 | `hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.regionserver.global.memstore.size-isAboveHighWaterMark-globalMemStoreLimit--autonomous.md) |
| 102 | `StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous.md) |
| 105 | `replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous` | `pc82` | Confirmed — caps | Confirmed — caps | true positive | [results](results/replication.source.nb.batches-ReplicationSourceWALReader-batchCount--autonomous.md) |
| 103 | `replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous` | `pc75` | Not confirmed (strict: frozen band 'WARN lines > 0' for L16M missed, 0 lines in 3/3 repetitions; every other band held) | lenient: Confirmed — caps | Confirmed — caps | true positive | [results](results/replication.total.buffer.quota-checkBufferQuota-totalBufferLimit--autonomous.md) |
| 110 | `hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous` | `pc72` | Confirmed — caps | Confirmed — caps | true positive | [results](results/hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous.md) |
| 107 | `replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous` | `pc99` | Confirmed — caps | Confirmed — caps | true positive | [results](results/replication.source.size.capacity-addEntryToBatch-replicationBatchSizeCapacity--autonomous.md) |


## Pairs: one check, opposite stage-3 estimates

- **Orders 1 and 2** (`hbase.client.write.buffer`, both reach `AsyncBufferedMutatorImpl.mutate`, `AsyncBufferedMutatorImpl.java:207`):
  order 1 (`hbase.client.write.buffer-mutate-writeBufferSize-2`, from the capacity-set unit `AsyncBufferedMutatorImpl.java:90`)
  was estimated **positive**, order 2 (`hbase.client.write.buffer-mutate-writeBufferSize`, from the check itself) **negative**
  (portability log, stage-3 batch 1). Each file is run independently on its own design (protocol: no cross-file scoring);
  stage 4's effect on the constraint, taken as the truth, says which estimate was right. Result so far: order 2 **true negative**
  (unit and cluster Confirmed — does not cap: with the RegionServer stalled the async mutator holds N·h of mutations
  whatever the write buffer, 64 KiB to 64 MiB; the sync `BufferedMutator` positive control blocks at floor(X/h)+1 Puts).
  Order 2's results §8 raises the owner call: per check site the async check does not cap; read per key, the async path
  is a bypass of a cap the sync path enforces (`caps only on some paths (bypass)`, false negative). Order 1 **weak true positive** (unit
  Confirmed — caps: buffer, batch and request sizes exact; cluster Not confirmed only because one start-up client-heap
  sample at W = 8 MiB was 5.4% over the frozen 2(W+h) band; retry row 1).
  **What stage 4 settles:** the two runs agree on the facts. The check at `:207` caps what it measures — the unsent
  buffer and every size-triggered request (max request 0.80 W at 1, 8 and 64 MiB) — but it does not cap the memory the
  async client holds: there is no back-pressure, so with a slow or stalled RegionServer the client keeps every outstanding
  batch (order 1 unpaced: 12 W; order 2 stalled: N·h at every W). The estimates differ because the files claim different
  quantities: order 1 the buffer/request size (positive, held), order 2 the client's held memory (negative, held). For the
  resource question (does `hbase.client.write.buffer` cap client heap on the async path?) order 2's negative is the right
  estimate; order 1's positive is right only for the per-request size. **Owner call:** which quantity counts for the class
  of a write-buffer case (per-request bytes, or bytes the client holds), and order 2's per-site vs per-key reading.

## Groups: several units on one check

- **Orders 17, 18, 19** (`FSReplicationPeerStorage.MAX_FILE_SIZE`, `RotateFile.write:163` and `read:76`): all true
  positive, and all three reproduce stage 3's predicted 12-byte gap. A peer config of 16,777,205–16,777,216 B passes
  the write check but fails the read check: it is stored and can never be read back. The RegionServer refresh then
  loops with no back-off (583 and 816 failures in 1.5–2 min), the add never completes, and the next master start
  aborts with `Cannot get the list of peers` (the aborted master JVM stays alive). Upstream candidate; check JIRA. The
  master's procedure store is not capped by the constant (it grew 8–9.5 × L per accepted add, to 271 MB).
- **Orders 10–13** (`hbase.client.max.submit.heapsize`, `…perrequest.heapsize`): all true positive. `Table.put(List)` /
  `Table.batch` bypass both checks (no checker is created), and on one RegionServer the equal 4 MiB defaults mask
  each other.
- **Orders 33, 34** (`hbase.tinylfu.max.block.size`, `TinyLfuBlockCache.cacheBlock`): both cap at both tiers; order 33
  is weak true positive only because a frozen clause compared failed inserts with `blockCacheDataMissCount`, which skips
  untyped next-block lookups (owner call). Both found that the rejection WARN prints the 16 MiB default, not the
  configured limit (`TinyLfuBlockCache.java:190-192`), and the key is missing from `hbase-default.xml`: upstream candidates.
- **Orders 36, 37, 38** (`hbase.bucketcache.writer.queuelength`, `BucketCache` writer queues): all true positive at both
  tiers. The key caps a block COUNT: T·Q staged blocks plus each writer's batch, up to ~T·(2Q+1) (0.8–1.6 GB of
  RegionServer heap at Q = 4096 with 64 KiB blocks); refused blocks are dropped silently (DEBUG line and the
  failed-insertion metric only); the key is not dynamic and is missing from `hbase-default.xml` (doc candidate).
  Order 38 used order 37's Byteman writer hold instead of the filed jdb suspension (pre-freeze A4; owner call).

## Lessons (HBase, 2026-12-07/08; also fed into the worker prompt)

Environment:
1. HBase 2.6.7 unit tests are JUnit 5. A MediumTests-tagged class runs only in surefire's second part. Surefire JVM
   options come from `hbase-surefire.argLine` (-Xmx${surefire.Xmx}, -Xms1000m, no GC flag → Parallel GC on JDK 8).
   `mvn -B -pl hbase-client test -Dtest=… -Dhadoop.profile=3.0` (online) from a `copy-source.sh` copy takes about 30 s.
2. RegionServer `/jmx` IPC attributes are capitalised (`RequestSize_max`), and their values are cached for 10 s: wait
   before reading after a run (order 10).
3. `hbase classpath` leaves out log4j: prepend `lib/client-facing-thirdparty/log4j*.jar` for a standalone client's
   logging (orders 1, 3). `jcmd` on PATH is JDK 11, so use the JDK 8 one for HBase JVMs.
4. Non-default ports (22181, 26000–26030) work. SIGSTOP of a RegionServer for under ~30 s is safe (ZK session 90 s).
5. A single region splits at 256 MiB under `SteppingSplitPolicy`: use `DisabledRegionSplitPolicy` when a design needs
   one region (order 6).
6. Teardown: wait for the JVM pid, not the pid file (`stop-hbase.sh` deletes it first; order 5). Stop helper
   processes too (a `tail -f` was left on pc99 by order 10).
7. A stem with `()` (order 9) needs a shell-safe run-folder name.

Method:
1. A fresh client JVM's first heap baseline carries 8–18 MB that a later GC frees (orders 2, 7). Build a discarded
   warm-up into the harness before the freeze; run finalization + GC before every histogram (order 3: +7.2 MB).
2. Mockito mocks keep every invocation's arguments reachable: use a Proxy stub for retention tests (order 2).
3. Scans: the first RPC ignores maxResultSize and ends at `hbase.storescanner.pread.max.bytes` (order 9; caused order
   3's band miss). A parked scanner keeps the last response's cell block, so held heap ≈ buffer + one response
   (orders 3, 6, 9).
4. Client write paths: the async `AsyncBufferedMutator` has no back-pressure, so its held memory is not bounded by
   `hbase.client.write.buffer` (orders 1, 2); the sync `BufferedMutator` is (orders 4, 5). A single
   `mutate(list)`/`put(List)` is never split before the check (orders 1, 4, 10).

