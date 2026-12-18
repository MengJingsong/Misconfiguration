# OOM-related configuration constraints in Hadoop 3.4.2 (`/srv/src`)

I audited the whole tree in 17 non-overlapping parts: hadoop-common, the HDFS client, NameNode/JournalNode, DataNode and tools, RBF/HttpFS/NFS, all native C/C++, the YARN ResourceManager, NodeManager, core libraries, federation/router/shared-cache/apps, timeline services, MapReduce task side, MapReduce AppMaster/JobHistoryServer/shuffle/nativetask, S3A, the other object stores, the remaining tools, and launch scripts plus build settings.

The result is roughly 300 settings. Each one, through a code path the auditors followed, sizes a buffer, cache, queue or thread pool, or decides how much a child JVM or container gets.

**How much is verified.** Every file:line comes from an auditor reading the actual file; none are from memory. I re-read 22 of the most important ones myself and all matched. That second pass caught one wrong claim, which I've corrected: the S3A "unbounded" pool is not thread-unbounded. It also turned up one setting that is a silent no-op (`dfs.datanode.fsdatasetcache.max.threads.per.volume`) and one key no auditor had reported (`mapreduce.job.max.map`). This is a static code audit; nothing was built or run.

**Memory kinds:** **H** = Java heap · **D** = direct/off-heap buffers · **N** = native memory, mmap, mlock or kernel memory · **T** = native threads ("unable to create new native thread") · **C** = child-JVM or container limit (-Xmx versus container size, NodeManager kill).

## Highest risk: defaults that are unbounded or weakly guarded

- `mapreduce.task.io.sort.mb` (100). Allocates `byte[sortmb<<20]` up front. The code only checks that it is below 2048; nothing compares it with the map -Xmx. `MapTask.java:1001-1011`
- `mapreduce.input.linerecordreader.line.maxlength` (Integer.MAX_VALUE). One line with no newline can grow a `Text` to about 2 GB. `lib/input/LineRecordReader.java:85,147-208`
- `ipc.maximum.data.length` (128 MB). Each RPC request gets `ByteBuffer.allocate(declaredLength)`. With `ipc.server.max.connections=0` (no limit), the worst case is connections × this value. `ipc/Server.java:2542-2544`
- `yarn.timeline-service.entity-group-fs-store.cache-store-class`. Defaults to `MemoryTimelineStore`, so a full per-app store sits on the heap, times the app cache size. `EntityCacheItem.java:100-104`
- `dfs.journalnode.edit-cache-size.fraction` (0.5). Half the JournalNode heap; the bytes override only logs a warning above 0.9 × heap. `JournaledEditsCache.java:125-138`
- `dfs.datanode.network.counts.cache.max.size` (Integer.MAX_VALUE). A per-peer cache that is effectively unbounded. `DataNode.java:597-602`
- `fs.azure.data.blocks.buffer` defaults to direct `bytebuffer`, with 20 active blocks × 8 MB, i.e. about 160 MB of direct memory per open ABFS output stream. `AzureBlobFileSystem.java:188-198`
- `nfs.wtmax` is advertised to clients but not enforced. The NFS RPC frame decoder also has no maximum, so client-chosen WRITE sizes allocate freely. `RpcUtil.java:84-92`, `WRITE3Request.java:41`
- `nfs.file.dump=false`. Out-of-order writes then pile up in memory with no limit. `OpenFileCtx.java:251,272-299`
- `mapreduce.jobhistory.loadedjob.tasks.max` (-1). The JobHistoryServer fully loads every job, however many tasks it has. `HistoryFileManager.java:481,531`
- Code fallback for `yarn.resourcemanager.store.class` is `MemoryRMStateStore`. `RMStateStoreFactory.java:31-33`
- `fs.<scheme>.impl.disable.cache=true`. Every `FileSystem.get` creates a new instance with its own threads and pools, which leaks unless closed. HttpFS forces this on. `FileSystem.java:551-554`

---

## 1. hadoop-common: IPC, HTTP, security, metrics, KMS
Paths are under `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`. KMS paths are under `hadoop-kms`.

**IPC**
- `ipc.maximum.data.length` (128 MB) **H**
  - Constraint: the declared request length is allocated once it passes the check, so keep the value well below heap ÷ concurrent connections.
  - Location: `ipc/Server.java:2542-2544` (read at `:3323`; SASL path `:2752`)
- `ipc.maximum.response.length` (128 MB; ≤0 disables the cap) **H**
  - Constraint: the client allocates a buffer of the declared response size.
  - Location: `ipc/Client.java:1937-1941`
- `ipc.server.handler.queue.size` (100) **H**
  - Constraint: the call queue holds handlers × this value, and each queued call holds a request up to the maximum data length.
  - Location: `ipc/Server.java:3328,3352`
- `ipc.callqueue.impl`, `ipc.<port>.scheduler.priority.levels`, `ipc.<port>.callqueue.capacity.weights` **H**
  - Constraint: FairCallQueue splits capacity into one queue per priority level; the weights must match the level count.
  - Location: `ipc/Server.java:799-824`, `ipc/FairCallQueue.java:133-145`
- `ipc.<port>.decay-scheduler.period-ms` (5000), `.decay-factor` (0.5) **H**
  - Constraint: the per-identity cost map is unbounded between decays; a long period or a factor near 1 retains more callers.
  - Location: `ipc/DecayRpcScheduler.java:154,341-366,495-497`
- `ipc.server.read.threadpool.size` (1) **T**
  - Location: `ipc/Server.java:1441`
- `ipc.server.read.connection-queue.size` (100) **H**
  - Location: `ipc/Server.java:1468`
- `ipc.server.max.connections` (0 = unlimited) **H/N**
  - Constraint: at 0 there is no cap on connections or their buffers.
  - Location: `ipc/Server.java:4020,4090`
- `ipc.server.max.response.size` (1 MB) **H**
  - Constraint: a handler's response buffer is shrunk only when it exceeds this, so a large value pins a large buffer per handler.
  - Location: `ipc/Server.java:3557,3576`
- `ipc.server.purge.interval` (15 min) **H**
  - Constraint: responses stuck behind slow clients are kept until purged at this interval.
  - Location: `ipc/Server.java:3382`
- `ipc.client.async.calls.max` (100) **H**
  - Location: `ipc/Client.java:1432`
- `ipc.client.connection.maxidletime` (10 s) **T**
  - Constraint: each connection is a thread, so a long idle time keeps more threads alive.
  - Location: `ipc/Client.java:1688`

**HTTP**
- `hadoop.http.max.threads` (Jetty default; 1000 for KMS and HttpFS) **T**
  - Location: `http/HttpServer2.java:746,753`
- `hadoop.http.acceptor.count`, `hadoop.http.selector.count` **T**
  - Location: `HttpServer2.java:576-577`
- `hadoop.http.max.request.header.size`, `hadoop.http.max.response.header.size` (64 KB) **H**
  - Constraint: per-connection buffers, multiplied by concurrent connections.
  - Location: `HttpServer2.java:526-537`

**Security and tokens**
- `hadoop.security.groups.cache.secs` (300) **H**
  - Constraint: the group cache has no size cap; entries expire only after 10 × this value.
  - Location: `security/Groups.java:135-139`
- `hadoop.security.groups.negative-cache.secs` (30) **H**
  - Constraint: unbounded negative-lookup cache.
  - Location: `Groups.java:141-146`
- `hadoop.security.groups.cache.background.reload.threads` (3) **T**
  - Constraint: the reload queue is unbounded.
  - Location: `Groups.java:315-321`
- `hadoop.security.group.mapping.ldap.search.group.hierarchy.levels` (0) **H**
  - Location: `LdapGroupsMapping.java:810`
- SQL delegation-token secret manager `token.loading.cache.max.size` (100000) and the cache expiration **H**
  - Location: `SQLDelegationTokenSecretManager.java:96-98`, `DelegationTokenLoadingCache.java:42-43`
- Delegation-token `max-lifetime`, `renew-interval`, `removal-scan-interval` **H**
  - Constraint: tokens stay in memory until they expire.
  - Location: `DelegationTokenManager.java:72-76`, `ZKDelegationTokenSecretManager.java:160-170`

**Metrics**
- `*.sink.<name>.queue.capacity` (1) **H**
  - Constraint: each slot holds a full snapshot of all metric sources, per sink.
  - Location: `MetricsSinkAdapter.java:80-81`, `SinkQueue.java:45` (read at `MetricsSystemImpl.java:527`)
- `*.period` with `retry.count`, `retry.delay`, `retry.backoff` **H**
  - Constraint: a slow or failing sink lets snapshots back up.
  - Location: `MetricsSystemImpl.java:496-530`

**Network topology**
- `net.topology.script.number.args` (100) **H**
  - Location: `ScriptBasedMapping.java:238-241`

**KMS**
- `hadoop.security.kms.encrypted.key.cache.size` (100), `.low.watermark`, `.num.fill.threads` (2) **H/T**
  - Constraint: pre-generated encrypted keys are queued per key name.
  - Location: `EagerKeyGeneratorKeyProviderCryptoExtension.java:94-100`
- `hadoop.kms.audit.aggregation.window.ms` (10 s) **H**
  - Constraint: audit aggregation cache with no size cap.
  - Location: `KMSAudit.java:83-86`
- `hadoop.kms.cache.enable`, `hadoop.kms.cache.timeout.ms`, `hadoop.kms.current.key.cache.timeout.ms` **H**
  - Constraint: the key caches have time expiry only, no size cap.
  - Location: `KMSWebApp.java:138-147`, `crypto/key/CachingKeyProvider.java:46-75`

## 2. hadoop-common: I/O, file formats, codecs, FileSystem, crypto
Same base path as section 1.

**Stream buffers and sorting**
- `io.file.buffer.size` (4096) **H**
  - Constraint: allocated per stream with no validation; multiplied by open streams and by merge fan-in.
  - Location: `io/SequenceFile.java:1118-1119,1739`, `io/compress/DecompressorStream.java:64`, `CompressorStream.java:46`, `io/IOUtils.java:94`, `util/LineReader.java:82`, `fs/FileSystem.java:949`. HDFS, MapReduce and tools sites are listed in their sections.
- `io.sort.mb` / `seq.io.sort.mb` (100) **H**
  - Constraint: the SequenceFile sorter computes value × 1024 × 1024 as an int, which overflows at 2048 or more; the heap must hold that much.
  - Location: `io/SequenceFile.java:2957-2962,3079`
- `io.sort.factor` / `seq.io.sort.factor` (100) **H**
  - Constraint: merge fan-in × per-reader buffers.
  - Location: `SequenceFile.java:2964-2970,3335`
- `io.seqfile.compress.blocksize` (1,000,000) **H**
  - Constraint: buffered per block-compressed writer.
  - Location: `SequenceFile.java:1612-1615`

**MapFile and TFile**
- `io.mapfile.bloom.size` (1,048,576), `io.mapfile.bloom.error.rate` (0.005) **H**
  - Constraint: they size the bloom bit vector; the int vector size overflows at very large key counts.
  - Location: `io/BloomMapFile.java:167-179`
- `io.map.index.interval` (128), `io.map.index.skip` (0) **H**
  - Constraint: the MapFile reader loads the whole index into memory.
  - Location: `io/MapFile.java:325,496-497,582-614`
- `tfile.io.chunk.size` (1 MB), `tfile.fs.input.buffer.size` and `tfile.fs.output.buffer.size` (256 KB) **H**
  - Constraint: buffers per open writer, scanner and block.
  - Location: `io/file/tfile/TFile.java:143-152,565`, `BCFile.java:125,505-508`, `Compression.java:135-206`

**Compression codecs and erasure coding**
- `io.compression.codec.snappy.buffersize`, `io.compression.codec.lz4.buffersize` (256 KB) **D**
  - Constraint: two direct buffers per compressor or decompressor; `CodecPool` is unbounded.
  - Location: `SnappyCompressor.java:59-60`, `SnappyDecompressor.java:56-57`, `Lz4Compressor.java:79-86`, `Lz4Decompressor.java:68-69`, `CodecPool.java:50-58`
- `io.compression.codec.zstd.buffersize` (0 = library default), `io.compression.codec.zstd.level` (3) **D/N**
  - Constraint: higher levels use a larger native window per stream.
  - Location: `ZStandardCompressor.java:99-100`, `ZStandardDecompressor.java:80-81`, native `ZStandardCompressor.c:153`
- `bzip2.compress.blocksize` (9) **N**
  - Constraint: about 7.6 MB of native state per compressor at level 9.
  - Location: `Bzip2Factory.java:131`, `Bzip2Compressor.java:116-118`
- `io.erasurecode.codec.*` coder selection and `io.erasurecode.codec.native.enabled` **D/N**
  - Constraint: buffers are sized by the caller's EC cell size.
  - Location: `io/erasurecode/CodecUtil.java:178-278`

**FileSystem**
- `fs.<scheme>.impl.disable.cache` (false; HAR defaults to true) **H/T**
  - Location: `fs/FileSystem.java:551-554`, `fs/viewfs/ViewFileSystem.java:1973`
- `fs.creation.parallel.count` (64) **T**
  - Location: `FileSystem.java:3658-3662`
- `fs.viewfs.enable.inner.cache` **H**
  - Location: `ViewFileSystem.java:316`
- `fs.har.metadatacache.entries` (10) **H**
  - Constraint: each entry is a fully parsed archive `_index`.
  - Location: `fs/HarFileSystem.java:110-111,1246`
- `file.stream-buffer-size` (4096), `file.bytes-per-checksum` (512; must be >0) **H**
  - Location: `fs/ChecksumFileSystem.java:90-94,168-195`, `FSOutputSummer.java:55-56`, `FSInputChecker.java:493-496`
- `fs.sftp.connection.max` (5) **N/T**
  - Location: `fs/sftp/SFTPFileSystem.java:133-134`
- `hadoop fs -put` / `-cp` options `-t` (threads, default 1, no cap) and `-q` (queue, 1024) **T/H**
  - Location: `fs/shell/CopyCommandWithMultiThread.java:49-124`
- `hadoop.shell.safely.delete.limit.num.files` (100) **H**
  - Location: `fs/shell/Delete.java:133-137`

**Crypto**
- `hadoop.security.crypto.buffer.size` (8192) **D**
  - Constraint: two direct buffers plus a temp buffer per encrypted stream, freed only on close.
  - Location: `crypto/CryptoStreamUtils.java:66`, `CryptoInputStream.java:136-137`, `CryptoOutputStream.java:108-109`
- `hadoop.security.kms.client.encrypted.key.cache.size` (500), `.low-watermark` (0.3), `.num.refill.threads` (2), `.expiry` (12 h) **H/T**
  - Constraint: a key queue per key name, kept for every key used within the expiry.
  - Location: `crypto/key/kms/KMSClientProvider.java:404-422`, `ValueQueue.java:222-256`

## 3. HDFS client
Paths are under `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/`.

**Write path**
- `dfs.client-write-packet-size` (64 KB) **H**
  - Constraint: per stream ≈ packet size × (max-packets-in-flight + 1), times open streams; erasure-coded files multiply again by k+m. The only cap is the 16 MB maximum packet size.
  - Location: `DFSOutputStream.java:140-143,250-267`
- `dfs.client.write.max-packets-in-flight` (80) **H**
  - Location: `DataStreamer.java:1010-1011`
- `dfs.client.write.byte-array-manager.enabled` (false), `.count-limit` (2048), `.count-threshold` (128), `.count-reset-time-period-ms` **H**
  - Constraint: pooled arrays are retained per size class.
  - Location: `util/ByteArrayManager.java:166-363` (read at `DfsClientConf.java:328-340`)
- `dfs.data.transfer.max.packet.size` (16 MB; static, JVM-wide) **H/D**
  - Constraint: this is the guard against corrupt length fields; raising it removes that protection.
  - Location: `protocol/datatransfer/PacketReceiver.java:82-84,166-173,282`
- Erasure-coding policy cell size × (k+m) **H/D/T**
  - Constraint: each open EC output stream holds cell buffers plus a fixed pool of k+m threads.
  - Location: `DFSStripedOutputStream.java:208-223,297-316`

**Read path and short-circuit reads**
- `dfs.client.read.prefetch.size` (10 × `dfs.blocksize`) **H**
  - Constraint: block locations retained per open stream.
  - Location: `DFSClient.java:909`
- `io.file.buffer.size` **H**
  - Location: `DFSClient.java:1049,1165`, `DFSUtilClient.java:846-853`, `web/WebHdfsFileSystem.java:1025,2649`
- `dfs.client.block.reader.remote.buffer.size` (512) **H**
  - Location: `client/impl/BlockReaderRemote.java:405-409`
- `dfs.client.read.shortcircuit.buffer.size` (1 MB) **D**
  - Constraint: one direct buffer per local reader, times concurrent short-circuit readers; must fit MaxDirectMemorySize.
  - Location: `client/impl/BlockReaderLocal.java:253-305`, `BlockReaderLocalLegacy.java:344`
- `dfs.client.read.shortcircuit.streams.cache.size` (256), `.expiry.ms` **N**
  - Location: `shortcircuit/ShortCircuitCache.java:371-394,572`
- `dfs.client.mmap.enabled`, `dfs.client.mmap.cache.size` (256), `dfs.client.mmap.cache.timeout.ms` **N**
  - Constraint: only evictable mappings are bounded; mappings in use are not.
  - Location: `DFSInputStream.java:1828`, `ShortCircuitCache.java:373-394,542-543`
- `dfs.client.short.circuit.num` (1, range 1–5) **N**
  - Location: `DfsClientConf.java:306-314`
- `dfs.client.socketcache.capacity` (16), `dfs.client.socketcache.expiryMsec` **N**
  - Location: `ClientContext.java:174-175`, `PeerCache.java:99-106`
- `dfs.client.key.provider.cache.expiry` (10 days) **H/T**
  - Constraint: access-based expiry only, no size cap.
  - Location: `KeyProviderCache.java:52-54`

**Thread pools**
- `dfs.client.hedged.read.threadpool.size` (0), `dfs.client.read.striped.threadpool.size` (18) **T**
  - Constraint: both pools are static and JVM-wide.
  - Location: `DFSClient.java:405-411,3115,3154`
- `dfs.client.deadnode.detection.enabled` with `.probe.deadnode.threads` (10), `.probe.suspectnode.threads` (10), `.rpc.threads` (20) **T**
  - Location: `DeadNodeDetector.java:229-242`
- `dfs.client.refresh.read-block-locations.threads` (5) **T**
  - Location: `LocatedBlocksRefresher.java:75-85`

## 4. NameNode and JournalNode
Paths are under `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/`.

**Heap-sized structures and caches**
- `dfs.namenode.retrycache.heap.percent` (0.03) **H**
  - Constraint: the retry cache is pre-sized as a percentage of max heap (must be ≤100); `.expirytime.millis` governs eviction.
  - Location: `server/namenode/FSNamesystem.java:1160-1170` → common `ipc/RetryCache.java:197`
- `dfs.namenode.path.based.cache.block.map.allocation.percent` (0.25) **H**
  - Location: `server/namenode/CacheManager.java:236-246`
- BlocksMap (fixed 2% of heap) and INodeMap (fixed 1%) **H**
  - Constraint: not configurable, but the heap must hold them.
  - Location: `BlockManager.java:526`, `INodeMap.java:39`
- `dfs.namenode.max.objects` (0 = unlimited) **H**
  - Location: `FSNamesystem.java:964,5395-5396`
- `dfs.namenode.name.cache.threshold` (10) **H**
  - Location: `FSDirectory.java:411-416`

**Edit log and fsimage**
- `dfs.namenode.max.op.size` (50 MB) **H**
  - Constraint: the per-op buffer and parse limit when reading edits.
  - Location: `server/namenode/FSEditLogOp.java:5199-5352` (read at `FSImage.java:724-727`)
- `dfs.namenode.edits.asynclogging.pending.queue.size` (4096) **H**
  - Location: `FSEditLogAsync.java:64-69`
- `dfs.image.parallel.threads` (4) **T**
  - Location: `FSImageFormatProtobuf.java:343-352`
- `dfs.image.transfer.chunksize` (64 KB) **H**
  - Constraint: ≤0 disables chunked streaming, so the HTTP client buffers the whole image.
  - Location: `TransferFsImage.java:297-305`

**Per-RPC response limits** (each value is how many entries one RPC materializes) **H**
- `dfs.ls.limit` (1000): `FSDirectory.java:368-371`
- `dfs.batched.ls.limit` (100): `FSNamesystem.java:972-978`
- `dfs.namenode.list.openfiles.num.responses` (1000): `FSNamesystem.java:1058-1062`
- `dfs.namenode.list.cache.pools.num.responses` and `.list.cache.directives.num.responses` (100): `CacheManager.java:227-232`
- `dfs.namenode.list.encryption.zones.num.responses` and `.list.reencryption.status.num.responses` (100): `EncryptionZoneManager.java:242,256`
- `dfs.namenode.snapshotdiff.listing.limit` (1000): `snapshot/SnapshotDiffListingInfo.java:82`
- `dfs.namenode.max-corrupt-file-blocks-returned` (100): `FSNamesystem.java:983`
- `dfs.corruptfilesreturned.max` (500): `BlockManager.java:542`
- `dfs.namenode.inotify.max.events.per.rpc` (1000): `NameNodeRpcServer.java:2406`
- `hadoop.caller.context.max.size` (128) and `hadoop.caller.context.signature.max.size`: `FSNamesystem.java:8870-8874`

**Namespace limits** **H**
- `dfs.namenode.fs-limits.max-directory-items` (1,048,576; capped at 6.4M), `max-component-length` (255; 0 = off), `max-xattr-size` (16 KB; ≤32 KB), `max-xattrs-per-inode`: `FSDirectory.java:348-409`
- `dfs.namenode.fs-limits.max-blocks-per-file` (10000): `FSNamesystem.java:970`
- `dfs.namenode.snapshot.max.limit` (65536), `.filesystem.limit`, `.skiplist.max.levels`, `.skiplist.interval`: `SnapshotManager.java:155-192`

**RPC threads**
- `dfs.namenode.handler.count` (10), `.service.handler.count` (10), `.lifeline.handler.ratio` / `.lifeline.handler.count` **T/H**
  - Location: `NameNodeRpcServer.java:285,359-368,415-429`
- `dfs.namenode.quota.init-threads` (12) **T**
  - Location: `FSDirectory.java:421,856-860`
- `ipc.maximum.data.length` on the NameNode **H**
  - Constraint: also bounds block-report decoding.
  - Location: `NameNodeRpcServer.java:298`, `protocolPB/DatanodeProtocolServerSideTranslatorPB.java:174-176`

**Re-encryption, storage policy satisfier, top users**
- `dfs.namenode.reencrypt.batch.size` (1000), `.reencrypt.edek.threads` (10, unbounded queue), `.reencrypt.throttle.limit.*.ratio` (1.0 = no throttling) **H/T**
  - Location: `ReencryptionHandler.java:201-225,752-790`
- `dfs.storage.policy.satisfier.max.outstanding.paths` (10000), `.work.multiplier.per.iteration`, `.queue.limit` (1000) **H**
  - Location: `sps/StoragePolicySatisfyManager.java:76-80`, `sps/StoragePolicySatisfier.java:1215-1224`, `server/sps/ExternalSPSFilePathCollector.java:55`
- `dfs.namenode.top.window.num.buckets`, `.top.windows.minutes`, `.top.num.users` **H**
  - Location: `top/window/RollingWindowManager.java:225,235`

**BlockManager**
- `dfs.namenode.blockreport.queue.size` (1024) **H**
  - Constraint: each entry is a decoded full or incremental block report.
  - Location: `BlockManager.java:597-600,5607`
- `dfs.namenode.max.full.block.report.leases` (6) **H**
  - Location: `BlockReportLeaseManager.java:161-166`
- Decommissioning: `.backoff.monitor.pending.limit` (10000), `.blocks.per.interval` (500000), `.max.concurrent.tracked.nodes` (100; 0 = unlimited), `.monitor.class` **H**
  - Location: `DatanodeAdminBackoffMonitor.java:104-132`, `DatanodeAdminDefaultMonitor.java:107-114`, `DatanodeAdminMonitorBase.java:113-124`
- Per-iteration work limits **H**
  - `dfs.block.misreplication.processing.limit` (10000) and `dfs.namenode.replication.max-streams` / `max-streams-hard-limit` (2/4): `BlockManager.java:552-577`
  - `dfs.namenode.blocks.per.postponedblocks.rescan` (10000) and `dfs.block.invalidate.limit` (1000): `DatanodeManager.java:311,358`

**QJM client and JournalNode**
- `dfs.qjournal.queued-edits.limit.mb` (10) **H**
  - Constraint: per JournalNode channel.
  - Location: `qjournal/client/IPCLoggerChannel.java:171-173,451-455`
- `dfs.qjournal.parallel-read.num-threads` (5) **T**
  - Constraint: a pool per JournalNode with an unbounded queue.
  - Location: `IPCLoggerChannel.java:258-262`
- `dfs.ha.tail-edits.qjm.rpc.max-txns` (5000) **H**
  - Location: `QuorumJournalManager.java:149-152,548`
- QJM output buffer **H**
  - Constraint: must stay below `ipc.maximum.data.length`.
  - Location: `QuorumJournalManager.java:453-461`
- `dfs.journalnode.edit-cache-size.fraction` (0.5; must be 0–1) and `dfs.journalnode.edit-cache-size.bytes` (an int, so at most 2 GB) **H**
  - Constraint: active when `dfs.ha.tail-edits.in-progress` is on; above 0.9 × heap it only warns.
  - Location: `qjournal/server/JournaledEditsCache.java:125-138`
- `dfs.journalnode.handler.count` (5) **T**
  - Location: `JournalNodeRpcServer.java:95-102`

## 5. DataNode, balancer, mover, HDFS tools
Same base path as section 4.

**Transfer threads and buffers**
- `dfs.datanode.max.transfer.threads` (4096) **T/H**
  - Constraint: one thread plus packet and I/O buffers per transfer; the only guard is ≥1.
  - Location: `server/datanode/DataXceiverServer.java:189-192,246`
- `dfs.datanode.balance.max.concurrent.moves` (100) **T**
  - Location: `DataXceiverServer.java:91,203`
- `dfs.datanode.handler.count` (10) **T**
  - Location: `DataNode.java:1546`
- `dfs.data.transfer.max.packet.size` (16 MB) **H**
  - Constraint: one receive buffer per concurrent writer.
  - Location: `BlockReceiver.java:96`
- `io.file.buffer.size` **H**
  - Constraint: per concurrent transfer.
  - Location: `BlockSender.java:117-120,810-815`, `DataXceiver.java:147,833,1228-1231`
- `dfs.datanode.transfer.socket.send.buffer.size` and `.recv.buffer.size` **N**
  - Constraint: kernel memory, times concurrent transfers.
  - Location: `DNConf.java:156-161`

**Cache and disk work pools**
- `dfs.datanode.max.locked.memory` (0) **N**
  - Constraint: mlocked memory counts toward RSS and the cgroup limit; must be ≤ RLIMIT_MEMLOCK.
  - Location: `DNConf.java:265`, `DataNode.java:1892-1911`, `fsdataset/impl/MemoryMappableBlockLoader.java:48,79-80`
- `dfs.datanode.pmem.cache.dirs` **N**
  - Location: `PmemVolumeManager.java:77,137,342`
- `dfs.datanode.fsdatasetcache.max.threads.per.volume` (4) **T**
  - Constraint: no effect. The pool has core size 1 with an unbounded queue, so it never grows past one thread and the queue grows instead.
  - Location: `fsdataset/impl/FsVolumeImpl.java:221-235`
- `dfs.datanode.fsdatasetasyncdisk.max.threads.per.volume` (4) **T**
  - Constraint: per volume, with an unbounded queue.
  - Location: `FsDatasetAsyncDiskService.java:94-122`
- `dfs.datanode.volumes.replica-add.threadpool.size` **T**
  - Location: `BlockPoolSlice.java:283-289`
- `dfs.datanode.parallel.volumes.load.threads.num`, `dfs.datanode.block.id.layout.upgrade.threads` (6) **T**
  - Location: `DataStorage.java:351-387,1133-1136`
- `dfs.datanode.directoryscan.threads` (1), `dfs.datanode.reconcile.blocks.batch.size` (1000) **T/H**
  - Location: `DirectoryScanner.java:312-326`

**Reports and metrics**
- `dfs.datanode.network.counts.cache.max.size` (Integer.MAX_VALUE) **H**
  - Location: `DataNode.java:597-602`
- `ipc.maximum.data.length` on the DataNode **H**
  - Constraint: bounds block-report building and the replica-cache file read.
  - Location: `DNConf.java:175`, `BlockPoolSlice.java:177,982`
- `dfs.blockreport.split.threshold` (1,000,000) **H**
  - Constraint: below the threshold the whole report goes in one message.
  - Location: `DNConf.java:209`, `BPServiceActor.java:421-448`
- `dfs.datanode.peer.stats.enabled`, `dfs.datanode.fileio.profiling.sampling.percentage`, `dfs.metrics.percentiles.intervals` **H**
  - Location: `DNConf.java:195-201`, `metrics/DataNodePeerMetrics.java:91`, `DataNodeMetrics.java:283-284`

**WebHDFS on the DataNode**
- `dfs.webhdfs.ugi.expire.after.access` **H**
  - Constraint: time-to-live only, no size cap.
  - Location: `web/webhdfs/DataNodeUGIProvider.java:54-60`
- `dfs.webhdfs.netty.high.watermark` / `low.watermark` **D**
  - Location: `web/DatanodeHttpServer.java:171-178`

**Erasure-coding reconstruction**
- `dfs.datanode.ec.reconstruction.stripedread.buffer.size` (64 KB) **H/D**
  - Constraint: a buffer per source and target per task, times threads; the static pool never shrinks.
  - Location: `erasurecode/StripedReader.java:93-95,175-199`, `StripedReconstructor.java:195-201`, `StripedWriter.java:115-118`
- `dfs.datanode.ec.reconstruction.threads` (8, unbounded queue), `.xmits.weight` (0.5) **T/H**
  - Location: `ErasureCodingWorker.java:60-72,109-111`

**Balancer and mover**
- `dfs.balancer.moverThreads` (1000), `dfs.balancer.dispatcherThreads` (200), `dfs.balancer.getBlocks.size` (2 GB), `dfs.balancer.getBlocks.min-block-size` (10 MB), `dfs.balancer.movedWinWidth` **T/H**
  - Location: `balancer/Balancer.java:301-315`, `Dispatcher.java:838-853,1087-1098,1246-1259`
- `dfs.mover.moverThreads` (1000), `dfs.mover.movedWinWidth` **T/H**
  - Location: `mover/Mover.java:130-135`, `sps/ExternalSPSBlockMoveTaskHandler.java:87-125`
- `dfs.provided.aliasmap.inmemory.batch-size` (500) **H**
  - Location: `aliasmap/InMemoryAliasMap.java:133-143`

**Offline image viewer and debug tools**
- `-t` / `--temp` (empty = in-memory) **H**
  - Constraint: without a temp dir the heap scales with the whole namespace.
  - Location: `tools/offlineImageViewer/PBImageTextWriter.java:526-530`
- `-m` (threads) **T**
  - Location: `PBImageTextWriter.java:718-723`
- `-maxSize` / `-step` **H**
  - Constraint: allocates `int[1+maxSize/step]`, guarded at 2^27 entries (512 MB).
  - Location: `FileDistributionCalculator.java:63-93`
- `-p Web` **H**
  - Constraint: loads all inodes.
  - Location: `FSImageLoader.java:240-247`
- `hdfs debug verifyEC` **H**
  - Constraint: sized by the striped-read buffer setting.
  - Location: `tools/DebugAdmin.java:475-493,565-574`

## 6. Router-based federation, HttpFS, NFS gateway

**Router (RBF)** — paths under `hadoop-hdfs-rbf/src/main/java/org/apache/hadoop/hdfs/server/federation/`
- `dfs.federation.router.handler.count` (10), `.reader.count` (1), `.handler.queue.size` (100), `.reader.queue.size` (100) **T/H**
  - Location: `router/RouterRpcServer.java:276-290,335-337`
- `dfs.federation.router.admin.handler.count` (1) **T**
  - Location: `RouterAdminServer.java:148,178`
- `dfs.federation.router.client.thread-size` (32), `.client.reject.overload` **T/H**
  - Constraint: with reject-overload false (the default) the queue is unbounded.
  - Location: `RouterRpcClient.java:188-202`
- `dfs.federation.router.connection.pool-size` (64) **T/H**
  - Constraint: each connection is an IPC client with its own thread; total is pool size × users × NameNodes.
  - Location: `ConnectionManager.java:106-108,215,476`
- `.connection.creator.queue-size` (100), `.connection.min-active-ratio` (0.5), `.max.concurrency.per.connection`, `.connection.pool.clean.ms`, `.connection.clean.ms` **T/H**
  - Location: `ConnectionManager.java:109-133`, `ConnectionPool.java:159,199`, `ConnectionContext.java:62-110`
- `dfs.federation.router.mount-table.max-cache-size` (10000), `.cache.enable` **H**
  - Location: `resolver/MountTableResolver.java:142-153`
- `dfs.federation.router.dn-report.cache-expire` (10 s) **H**
  - Constraint: each cached report holds the full DataNode list.
  - Location: `RouterRpcServer.java:402-404`
- `.mount-table.cache.update.client.max.time` **H/N**
  - Constraint: cache of clients to other routers with no size cap.
  - Location: `MountTableRefresherService.java:111-116`
- `.store.driver.zk.async.max.threads`, `.store.driver.file.async.threads`, `.store.driver.fs.async.threads` **T**
  - Constraint: unbounded queues.
  - Location: `StateStoreZooKeeperImpl.java:93-102`, `StateStoreFileBaseImpl.java:187-191`
- `dfs.federation.router.fairness.handler.count.<ns>` **T**
  - Constraint: the sum must be ≤ handler count.
  - Location: `StaticRouterRpcFairnessPolicyController.java:71-123`

**HttpFS** — paths under `hadoop-hdfs-httpfs/src/main/java/org/apache/hadoop/`
- `httpfs.buffer.size` (4096) **H**
  - Constraint: per request, times up to 1000 Jetty threads.
  - Location: `fs/http/server/FSOperations.java:95-96,477,679,708,1032`
- `hadoop.http.max.threads` (1000) and header sizes; env `HTTPFS_MAX_THREADS` **T/H**
  - Location: `HttpFSServerWebServer.java:91-96`
- `httpfs.hadoop.filesystem.cache.purge.timeout` (60; ≤0 = never purge), `.purge.frequency` **H/T**
  - Constraint: per-user FileSystem instances with the FS cache disabled; with purging off, idle DFSClients are never closed.
  - Location: `lib/service/hadoop/FileSystemAccessService.java:246-302`
- `httpfs.scheduler.threads` (5) **T**
  - Location: `SchedulerService.java:57-58`

**NFS gateway** — paths under `hadoop-hdfs-nfs/.../hdfs/nfs/nfs3/`
- `nfs.rtmax` (1 MB) **H**
  - Constraint: one array per READ, times concurrent reads.
  - Location: `RpcProgramNfs3.java:779-782`
- `nfs.wtmax` (1 MB) **H**
  - Constraint: advertised only, not enforced; WRITE buffers come from the client's length.
  - Location: `RpcProgramNfs3.java:1989-2007`, `WRITE3Request.java:41`, `OpenFileCtx.java:697`
- `nfs.max.open.files` (256) **H/T**
  - Location: `OpenFileCtxCache.java:53-54,121-124`
- `nfs.file.dump` (true) **H**
  - Constraint: false, or a failed dump-dir setup, means pending writes are unbounded.
  - Location: `OpenFileCtx.java:251,272-299,321,340`
- `nfs.stream.timeout` (10 min) **H**
  - Location: `WriteManager.java:90-96`
- `nfs.exports.cache.size` (512), `.expirytime.millis` **H**
  - Location: hadoop-nfs `NfsExports.java:52-56,155-158`

## 7. Native code
- `LIBHDFS_OPTS` (environment) **C**
  - Constraint: raw JVM options for the embedded JVM in libhdfs and fuse-dfs (-Xmx, MaxDirectMemorySize); no default cap.
  - Location: `hadoop-hdfs-native-client/src/main/native/libhdfs/jni_helper.c:697-735`
- libhdfs `bufferSize` argument (0 = `io.file.buffer.size`) and per-call length **H**
  - Constraint: a Java array of the requested length per read or write call.
  - Location: `libhdfs/hdfs.c:939-1000,1992,2128,2259,2375`
- fuse-dfs `-ordbuffer` (10 MB) **N**
  - Constraint: allocated per open file handle with no upper bound.
  - Location: `fuse-dfs/fuse_dfs.c:81`, `fuse_options.c:91`, `fuse_impls_open.c:144-145`
- `hadoop.fuse.connection.timeout` (300 s) **N/H**
  - Constraint: each cached connection is a JVM FileSystem per user.
  - Location: `fuse-dfs/fuse_connect.c:37,149-150,576`
- libhdfs++ `Options::io_threads_` (-1 = one per CPU) **T**
  - Location: `libhdfspp/lib/common/ioservice_impl.cc:44-89`
- Pipes `mapreduce.task.io.sort.mb` **H**
  - Constraint: the C++ task buffers combiner input up to this size.
  - Location: `hadoop-tools/hadoop-pipes/src/main/native/pipes/impl/HadoopPipes.cc:696-698,818-822`
- container-executor: no config-sized memory; the config parser just grows with the file.
  - Location: `container-executor/impl/configuration.c:171-176`

## 8. YARN ResourceManager
Paths are under `hadoop-yarn-server-resourcemanager/src/main/java/org/apache/hadoop/yarn/server/resourcemanager/`.

**Application retention and diagnostics** **H**
- `yarn.resourcemanager.max-completed-applications` (1000): `RMAppManager.java:133,360`
- `yarn.resourcemanager.state-store.max-completed-applications`: `RMAppManager.java:136-140,346`
- `yarn.app.attempt.diagnostics.limit.kc` (64): diagnostics capped at value × 1024 characters per attempt, and the multiplication can overflow an int. `rmapp/attempt/RMAppAttemptImpl.java:550,556`
- `yarn.resourcemanager.am.max-attempts` (2): `rmapp/RMAppImpl.java:473-477`
- `yarn.resourcemanager.max-log-aggregation-diagnostics-in-memory` (10): `rmapp/RMAppLogAggregation.java:88,272,288`
- `yarn.resourcemanager.application.max-tags` (10) and `.max-tag.length` (100): `ClientRMService.java:753-764`
- `yarn.resourcemanager.delegation-token.max-conf-size-bytes` (12800): `ClientRMService.java:644-649`

**State stores**
- `yarn.resourcemanager.zk-max-znode-size.bytes` (1 MB) **H**
  - Constraint: must be ≤ the ZooKeeper server's `jute.maxbuffer`.
  - Location: `recovery/ZKRMStateStore.java:324,853`
- `yarn.resourcemanager.store.class` (code fallback: MemoryRMStateStore) **H**
  - Location: `recovery/RMStateStoreFactory.java:31-33`
- `yarn.scheduler.configuration.store.class`, `yarn.scheduler.configuration.store.max-logs` (1000; ≤0 = never pruned) **H**
  - Location: `YarnConfigurationStoreFactory.java:41-54`, `LeveldbConfigurationStore.java:87,194-197`, `ZKConfigurationStore.java:86,165-172`

**Thread pools and dispatchers**
- RPC handler counts **T**
  - `yarn.resourcemanager.client.thread-count`: `ClientRMService.java:285`
  - `.scheduler.client.thread-count`: `ApplicationMasterService.java:229`
  - `.resource-tracker.client.thread-count`: `ResourceTrackerService.java:321`
  - `.admin.client.thread-count`: `AdminService.java:203`
- `yarn.resourcemanager.amlauncher.thread-count` (50) **T**
  - Location: `ApplicationMasterLauncher.java:58-65`
- `yarn.resourcemanager.delegation-token-renewer.thread-count` (50) **T/H**
  - Constraint: the pending-event queue is unbounded.
  - Location: `security/DelegationTokenRenewer.java:170-185`
- `yarn.resourcemanager.system-metrics-publisher.dispatcher.pool-size` (10), `.timeline-server-v1.batch-size` (1000) **T/H**
  - Location: `metrics/AbstractSystemMetricsPublisher.java:53-57`, `TimelineServiceV1Publisher.java:93-111`
- `yarn.resourcemanager.history-writer.multi-threaded-dispatcher.pool-size` (10) **T/H**
  - Location: `ahs/RMApplicationHistoryWriter.java:115`
- `yarn.resourcemanager.placement-constraints.algorithm.pool-size`, `.scheduler.pool-size`, `.retry-attempts` **T/H**
  - Location: `PlacementConstraintProcessor.java:133-152`

**Capacity Scheduler**
- `yarn.scheduler.capacity.schedule-asynchronously.maximum-threads` (1), `.maximum-pending-backlogs` (100) **T/H**
  - Location: `scheduler/capacity/CapacityScheduler.java:653-654,3494-3507`
- `yarn.scheduler.capacity.maximum-applications` (10000), `<queue>.maximum-applications`, `global-queue-max-application` **H**
  - Location: `CapacitySchedulerConfiguration.java:506,525,2079`, `AbstractLeafQueue.java:2440-2446`
- `…auto-create-child-queue.max-queues` (1000), `…auto-queue-creation-v2.maximum-queue-depth` **H**
  - Location: `ManagedParentQueue.java:298-301`, `AutoCreatedQueueTemplate.java:172`
- `yarn.resourcemanager.activities-manager.app-activities.max-queue-length` (100, grows with cluster size), `.*-activities.ttl-ms`, `.cleanup-interval-ms` **H**
  - Location: `scheduler/activities/ActivitiesManager.java:112-124,270-348`

**Other**
- `yarn.resourcemanager.opportunistic.max.container-allocation.per.am.heartbeat` (-1 = unbounded), `.opportunistic-container-allocation.nodes-used` **H**
  - Location: `OpportunisticContainerAllocatorAMService.java:231-252`
- `yarn.apps.cache.enable`, `yarn.apps.cache.size` (1000), `yarn.apps.cache.expire` **H**
  - Constraint: each entry is a whole getApps response.
  - Location: `webapp/RMWebServices.java:289-296`
- `yarn.resourcemanager.node-ip-cache.expiry-interval-secs` **H**
  - Location: `NodesListManager.java:104-112`
- Delegation-token max lifetime and renew interval **H**
  - Location: `security/RMSecretManagerService.java:132-139`

## 9. YARN NodeManager
Paths are under `hadoop-yarn-server-nodemanager/src/main/java/org/apache/hadoop/yarn/server/nodemanager/`.

**Container memory limits and enforcement** **C**
- `yarn.nodemanager.resource.memory-mb` (8192; -1 = auto)
  - Constraint: must be ≤ RAM minus the NodeManager, DataNode and OS memory; the code only warns.
  - Location: `util/NodeManagerHardwareUtils.java:250-336`, `ContainersMonitorImpl.java:177-179`
- `.resource.detect-hardware-capabilities`, `.resource.system-reserved-memory-mb`
  - Constraint: auto-detection gives 0.8 × (RAM − 2 × NodeManager heap).
  - Location: `NodeManagerHardwareUtils.java:46-49,314-336`
- `.pmem-check-enabled`, `.vmem-check-enabled`, `.vmem-pmem-ratio` (2.1; ≥1)
  - Constraint: turning the checks off removes the kill-on-overuse.
  - Location: `ContainersMonitorImpl.java:186-202,247,1038-1039`
- `.container-monitor.enabled`, `.container-monitor.interval-ms`
  - Constraint: ≤0 disables enforcement; a long interval lets containers overshoot between checks.
  - Location: `ContainersMonitorImpl.java:143-146,235-277`
- `.resource.memory.enabled`, `.memory.enforced`, `.memory.cgroups.soft-limit-percentage` (90), `.memory.cgroups.swappiness`
  - Location: `CGroupsMemoryResourceHandlerImpl.java:69-137`
- `.elastic-memory-control.enabled`, `.oom-handler`, `.timeout-sec`, `.oom-listener.path`
  - Location: `ContainersMonitorImpl.java:203-231`, `CGroupElasticMemoryController.java:116-144`

**NodeManager heap**
- `yarn.nodemanager.container.stderr.tail.bytes` (4096) **H**
  - Constraint: two arrays plus string copies per failed container.
  - Location: `launcher/ContainerLaunch.java:724-808`
- `yarn.nodemanager.container-diagnostics-maximum-size` (10000) **H**
  - Location: `container/ContainerImpl.java:235-237,1101-1102`
- `yarn.nodemanager.opportunistic-containers-max-queue-length` **H**
  - Location: `scheduler/ContainerScheduler.java:122-125,513-517`
- `yarn.nodemanager.duration-to-track-stopped-containers` (10 min) **H**
  - Location: `NodeStatusUpdaterImpl.java:237-239,693-697`
- `yarn.nodemanager.container-metrics.unregister-delay-ms` **H**
  - Location: `ContainersMonitorImpl.java:173-175`
- `yarn.nodemanager.log.retain-seconds` **H**
  - Location: `NonAggregatingLogHandler.java:93-94`
- `yarn.nodemanager.localizer.cache.cleanup.interval-ms` **H**
  - Location: `ResourceLocalizationService.java:271-274`

**Thread counts** **T**
- `container-manager.thread-count` (20): `ContainerManagerImpl.java:691`
- `localizer.client.thread-count` (5) and `localizer.fetch.thread-count` (4): `ResourceLocalizationService.java:410,849-855`
- `logaggregation.threadpool-size-max` (100): `LogAggregationService.java:153,443`
- `log.deletion-threads-count` (4): `NonAggregatingLogHandler.java:232`
- `delete.thread-count` (4): `DeletionService.java:173`
- `amrmproxy.client.thread-count` (3): `AMRMProxyService.java:172-182`
- `collector-service.thread-count` (5): `NMCollectorService.java:85`
- `yarn.sharedcache.nm.uploader.thread-count` (20): `SharedCacheUploadService.java:72-74`

**Container localizer JVM**
- `yarn.nodemanager.container-localizer.java.opts` (-Xmx256m), `.admin.java.opts` **C**
  - Constraint: the heap of each localizer JVM, one per localizing container.
  - Location: `localizer/ContainerLocalizer.java:411-429` (default at `YarnConfiguration.java:2233`)

**runC image caches**
- `…runc.image-tag-to-manifest-plugin.num-manifests-to-cache` (10), HDFS manifest stat-cache-size (500) **H**
  - Location: `ImageTagToManifestPlugin.java:280-328`, `HdfsManifestToResourcesPlugin.java:102-106`

## 10. YARN common, client, web-proxy
Paths are under `hadoop-yarn-project/hadoop-yarn/`.

**Container logging**
- `yarn.app.container.log.filesize` **C**
  - Set from `mapreduce.task.userlog.limit.kb` × 1024 or `yarn.app.mapreduce.am.container.log.limit.kb`.
  - Constraint: `ContainerLogAppender` keeps the last (limit ÷ 100) log events in an in-heap deque, so large limits can retain millions of events inside the task JVM.
  - Location: `hadoop-yarn-common/…/yarn/ContainerLogAppender.java:47-64,126`; set at MR `TaskLog.java:468-469`, `MRApps.java:620-668`

**Log aggregation**
- `indexedFile.fs.output.buffer.size` / `indexedFile.fs.input.buffer.size` (256 KB) **H**
  - Location: `logaggregation/filecontroller/ifile/LogAggregationIndexedFileController.java:594,1172-1177,1241-1246`
- `indexedFile.log.roll-over.max-file-size-gb` (10) **H**
  - Constraint: the whole log metadata block is read into one array.
  - Location: `LogAggregationIndexedFileController.java:962-972,1264,1348`
- `yarn.nodemanager.log-aggregation.compression-type` **N**
  - Location: `AggregatedLogFormat.java:492-494`

**Dispatcher**
- `yarn.dispatcher.print-thread-pool.core-pool-size`, `.maximum-pool-size`, `yarn.dispatcher.print-events-info.threshold` **T/H**
  - Constraint: the event queue itself is unbounded and not configurable.
  - Location: `event/AsyncDispatcher.java:108,184-209,320-348`

**Timeline client**
- `yarn.timeline-service.timeline-client.number-of-async-entities-to-merge` (10) **H**
  - Constraint: the async queue is unbounded.
  - Location: `TimelineV2ClientImpl.java:437-439,529-537`
- `yarn.timeline-service.client.fd-retain-secs`, `.fd-clean-interval-secs`, `.internal-timers-ttl-secs`, `.internal-attempt-dir-cache-size` **H/N**
  - Location: `FileSystemTimelineWriter.java:130-164,445-455,949-957`
- `yarn.timeline-service.flowname.max-size` (0 = unbounded) **H**
  - Location: `util/timeline/TimelineUtils.java:201`

**NodeManager client and accounting**
- `yarn.client.nodemanager-client-async.thread-pool-max-size` (500) **T**
  - Location: `NMClientAsyncImpl.java:133-187`
- `yarn.client.max-cached-nodemanagers-proxies` (0) **T/N**
  - Location: `ContainerManagementProtocolProxy.java:75-96`
- `…procfs-tree.smaps-based-rss.enabled` **C**
  - Constraint: changes the memory figure that the NodeManager kill compares against the limit.
  - Location: `util/ProcfsBasedProcessTree.java:142-144,270,354`

## 11. YARN federation, router, shared cache, applications

**Federation state store**
- `yarn.federation.cache-entity.nums` (1000), `yarn.federation.cache-ttl.secs`, `yarn.federation.cache.class` **H**
  - Location: `FederationGuavaCache.java:58-73`, `FederationJCache.java:64-82`
- `yarn.federation.state-store.max-applications` (1000) **H**
  - Location: `MemoryFederationStateStore.java:143-145,346`, `SQLFederationStateStore.java:309-311,848-861`, `ZookeeperFederationStateStore.java:261-263,541`
- `yarn.federation.state-store.client.class` **H**
  - Constraint: the Memory store keeps everything on the heap.
  - Location: `FederationStateStoreFacade.java:130-131`
- `yarn.federation.state-store.sql.max-connections` **N/T**
  - Location: `SQLFederationStateStore.java:256-294`
- `yarn.federation.amrmproxy.allocation.history.max.entry` (100) **H**
  - Location: `ContainerAllocationHistory.java:44-65`

**Router**
- `yarn.router.pipeline.cache-max-size` (25) **H/T**
  - Constraint: each cached per-user pipeline owns a thread pool and RM proxies.
  - Location: `RouterClientRMService.java:171,647-649`, `RouterRMAdminService.java:130`, `RouterWebServices.java:133`
- `yarn.router.interceptor.user-thread-pool.minimum-pool-size` / `.maximum-pool-size` (5), `.keep-alive-time`, `.allow-core-thread-timeout`, deprecated `yarn.router.interceptor.user.threadpool-size` **T/H**
  - Constraint: the queue is unbounded, so the effective thread count is the minimum size, times the cached pipelines.
  - Location: `FederationClientInterceptor.java:220-241,2318-2352`, `FederationRMAdminInterceptor.java:146-161`
- `yarn.router.webapp.appsinfo-cached-count` (100) **H**
  - Location: `FederationInterceptorREST.java:268-271`
- `yarn.router.asc-interceptor-max-size` (1 MB) **H**
  - Constraint: guard on submission-context size.
  - Location: `RouterServerUtil.java:689-694`
- `yarn.router.scheduled.executor.threads`, `yarn.federation.gpg.scheduled.executor.threads` (10) **T**
  - Location: `Router.java:162-164`, `GlobalPolicyGenerator.java:140-142`

**Shared cache manager**
- `yarn.sharedcache.store.class` (InMemorySCMStore), `.store.in-memory.staleness-period-mins`, `.check-period-mins` **H**
  - Location: `SharedCacheManager.java:98-106`, `InMemorySCMStore.java:80-81,440-467`
- `yarn.sharedcache.client-server.thread-count` (50), `.uploader.server.thread-count` (50), `.admin.thread-count` **T**
  - Location: `ClientProtocolService.java:105`, `SharedCacheUploaderService.java:81`, `SCMAdminProtocolService.java:89`

**YARN services and distributed shell**
- `yarn.service.am-resource.memory` (1024) vs `yarn.service.am.java.opts` (" -Xmx768m" appended when no -Xmx is given) **C**
  - Location: `ServiceClient.java:1034-1037,1228-1232`, `YarnServiceConf.java:118-119`
- distributedshell `-master_memory` **C**
  - Constraint: -Xmx is set equal to the container size, leaving no headroom.
  - Location: `Client.java:954,1322-1326`
- distributedshell `-container_memory` (10 MB) and `-num_containers` (one thread each) **C/T**
  - Location: `ApplicationMaster.java:261,685,703-704,838`

## 12. YARN timeline and application history
Paths are under `hadoop-yarn-server/`.

**Timeline v1 and LevelDB stores**
- `yarn.timeline-service.store-class` **H**
  - Constraint: `MemoryTimelineStore` is unbounded on the heap.
  - Location: `ApplicationHistoryServer.java:221`, `MemoryTimelineStore.java:41`
- `…leveldb-timeline-store.read-cache-size` (100 MB) **N**
  - Constraint: multiplied by the number of open rolling databases.
  - Location: `LeveldbTimelineStore.java:203-220`, `RollingLevelDB.java:250`, `RollingLevelDBTimelineStore.java:267-295`
- `…write-buffer-size` (16 MB), `…max-open-files` (1000) **N**
  - Constraint: per rolling database.
  - Location: `RollingLevelDB.java:253-256`, `RollingLevelDBTimelineStore.java:282-291,336-339`
- `…start-time-read-cache-size` / `…start-time-write-cache-size` (10000) **H**
  - Location: `LeveldbTimelineStore.java:246-249,1323-1331`, `RollingLevelDBTimelineStore.java:351-353`
- `…write-batch-size` (10000) **H**
  - Location: `RollingLevelDBTimelineStore.java:356,1531`
- `yarn.timeline-service.ttl-enable` / `ttl-ms` **N**
  - Constraint: more rolling databases are retained, each with its own cache.
  - Location: `RollingLevelDB.java:194-197`
- `yarn.timeline-service.handler-thread-count` (10) **T**
  - Location: `ApplicationHistoryClientService.java:95-97`
- `yarn.timeline-service.generic-application-history.max-applications` (10000) and `.store-class` (the Memory store is unbounded) **H**
  - Location: `ApplicationHistoryManagerOnTimelineStore.java:100-120`, `ApplicationHistoryManagerImpl.java:85`

**Entity-group FS store (plugin storage)**
- `…entity-group-fs-store.app-cache-size` (10) **H**
  - Location: `EntityGroupFSTimelineStore.java:181-192`
- `…entity-group-fs-store.cache-store-class` (MemoryTimelineStore) **H**
  - Location: `EntityCacheItem.java:100-104`
- `…leveldb-cache-read-cache-size` (10 MB) **N**
  - Location: `LevelDBCacheTimelineStore.java:92-95`
- `…entity-group-fs-store.threads` (16) **T**
  - Location: `EntityGroupFSTimelineStore.java:340-347`

**Timeline v2 (ATSv2)**
- `yarn.timeline-service.writer.async.queue.capacity` (100) **H**
  - Constraint: per application collector.
  - Location: `collector/TimelineCollector.java:85-92`
- `yarn.timeline-service.app-collector.linger-period.ms` **H**
  - Location: `PerNodeTimelineCollectorsAuxService.java:91-93,212`
- `yarn.timeline-service.writer.flush-interval-seconds` **H**
  - Location: `TimelineCollectorManager.java:66-70`
- `yarn.timeline-service.entity.table.metrics.max-versions` (10000), also for the application and sub-application tables **H**
  - Location: `EntityTableRW.java:56-114`, `ApplicationTableRW.java:56-115`, `SubApplicationTableRW.java:56-115`
- `yarn.timeline-service.document-buffer.size` (1024) **H**
  - Location: `documentstore/writer/TimelineCollectionWriter.java:72-98`

## 13. MapReduce task side
Paths are under `hadoop-mapreduce-client-core/src/main/java/org/apache/hadoop/`.

**Map-side sort and spill**
- `mapreduce.task.io.sort.mb` (100) **H**
  - Constraint: must be <2048 (checked) and must fit inside the map -Xmx together with user objects (not checked).
  - Location: `mapred/MapTask.java:1001-1011`
- `mapreduce.map.sort.spill.percent` (0.8; range 0–1) **H**
  - Location: `MapTask.java:985,992,1021`
- `mapreduce.task.index.cache.limit.bytes` (1 MB) **H**
  - Location: `MapTask.java:988,1698,1775`
- `mapreduce.task.spill.files.count.limit` (-1 = unbounded) **H**
  - Location: `MapTask.java:990,2051-2054`
- `mapreduce.job.reduces` **H**
  - Location: `MapTask.java:980`, `SpillRecord.java:51-52`
- `mapreduce.task.io.sort.factor` (10) **H**
  - Constraint: merge fan-in × per-segment buffers.
  - Location: `MapTask.java:1967-1975`, `task/reduce/MergeManagerImpl.java:179-180`
- `io.file.buffer.size` (IFile defaults to 128 KB) **H**
  - Location: `mapred/IFile.java:296,355`
- `mapreduce.ifile.readahead`, `mapreduce.ifile.readahead.bytes` (4 MB) **N**
  - Location: `IFileInputStream.java:82-85`

**Reduce-side shuffle and merge** **H**
- `mapreduce.reduce.shuffle.input.buffer.percent` (0.70; range 0–1)
  - Constraint: the shuffle memory limit is heap × this value.
  - Location: `MergeManagerImpl.java:166-177`
- `mapreduce.reduce.memory.totalbytes`
  - Constraint: setting it above the real -Xmx lets shuffle exceed the heap.
  - Location: `MergeManagerImpl.java:175-177`
- `mapreduce.reduce.shuffle.memory.limit.percent` (0.25)
  - Constraint: limit for one in-memory map output; must be below the merge threshold (enforced). Concurrent fetchers can overshoot by about parallel copies × this limit.
  - Location: `MergeManagerImpl.java:182-219,268-312`
- `mapreduce.reduce.shuffle.merge.percent` (0.66; not range-checked)
  - Location: `MergeManagerImpl.java:204-207`
- `mapreduce.reduce.merge.memtomem.enabled`, `.memtomem.threshold`
  - Location: `MergeManagerImpl.java:202-203,221-227`
- `mapreduce.reduce.input.buffer.percent` (0.0)
  - Location: `MergeManagerImpl.java:684-702`
- `mapreduce.reduce.shuffle.parallelcopies` (5) **T/H**
  - Location: `task/reduce/Shuffle.java:113-123`, `InMemoryMapOutput.java:60`
- `mapreduce.reduce.markreset.buffer.percent` and `.markreset.buffer.size` (absolute size, no heap check)
  - Location: `mapred/BackupStore.java:94-111`
- `mapreduce.reduce.shuffle.indexcache.mb` (10; int overflow at 2048 or more)
  - Location: `mapred/IndexCache.java:45-46`

**Task container and heap sizing** **C**
- `mapreduce.{map,reduce}.memory.mb`, `mapreduce.{map,reduce}.java.opts`, `mapred.child.java.opts`, `mapreduce.admin.*.child.java.opts`, `mapreduce.job.heap.memory-mb.ratio` (0.8)
  - Constraint: if one side is missing it is derived from the other. If both are set, nothing checks that -Xmx plus non-heap memory fits the container, and a ratio near 1 gets containers killed.
  - Location: `mapred/JobConf.java:2169-2209,2261-2287`

**Input formats and splits**
- `mapreduce.input.linerecordreader.line.maxlength` (Integer.MAX_VALUE) **H**
  - Location: `lib/input/LineRecordReader.java:85,147-208`, `mapred/LineRecordReader.java:104-105,190`
- `fixedlengthinputformat.record.length` **H**
  - Constraint: allocates one array of that length with no upper bound.
  - Location: `lib/input/FixedLengthRecordReader.java:140`, `mapred/FixedLengthRecordReader.java:58`
- `mapreduce.input.fileinputformat.list-status.num-threads` (1) **T**
  - Location: `LocatedFileStatusFetcher.java:120-125`, `lib/input/FileInputFormat.java:277`
- `mapreduce.input.fileinputformat.split.maxsize` / `.minsize` / `.per.node` / `.per.rack` **H**
  - Constraint: very small splits mean huge split lists in the client and the AM.
  - Location: `CombineFileInputFormat.java:186-196`, `lib/input/FileInputFormat.java:203,222`
- `mapreduce.job.max.map` (-1 = no limit) **H**
  - Constraint: the only cap on map count; AM bookkeeping grows with it.
  - Location: `mapreduce/JobSubmitter.java:205-208`
- `mapreduce.job.max.split.locations` (15) **H**
  - Location: `split/JobSplitWriter.java:117,152`
- `mapreduce.job.split.metainfo.maxsize` (10 MB; ≤0 disables) **H**
  - Location: `split/SplitMetaInfoReader.java:47-70`

**Library classes**
- `mapreduce.mapper.multithreadedmapper.threads` (10) **T/H**
  - Location: `MultithreadedMapRunner.java:72-92`, `MultithreadedMapper.java:79`
- `mapreduce.multiple-outputs-close-threads` (10) **T**
  - Location: `lib/output/MultipleOutputs.java:588-596`
- `mapreduce.partition.totalorderpartitioner.trie.maxdepth` (200) **H**
  - Location: `TotalOrderPartitioner.java:110,195,372-377`
- `mapreduce.aggregate.max.num.unique.values` (Long.MAX_VALUE) **H**
  - Location: `ValueAggregatorBaseDescriptor.java:111-112`
- Manifest committer `…io.threads` (32) and `…writer.queue.capacity` (32) **T/H**
  - Location: `ManifestCommitterConfig.java:210-212,380-409`, `EntryFileIO.java:290`

**Counters, status and local runner**
- `mapreduce.job.counters.max` (120), `.groups.max` (50), `.counter.name.max`, `.group.name.max` **H**
  - Location: `counters/Limits.java:45-112`
- `mapreduce.task.max.status.length` (512) **H**
  - Location: `mapred/Task.java:636-643`
- `mapreduce.local.{map,reduce}.tasks.maximum` (1) **H/T**
  - Constraint: N tasks run in one JVM, so memory is about N × sort buffer.
  - Location: client-common `LocalJobRunner.java:415-459`

## 14. MapReduce AppMaster, JobHistoryServer, shuffle service, nativetask
Paths are under `hadoop-mapreduce-client/`.

**AppMaster**
- `yarn.app.mapreduce.am.resource.mb` (1536) vs `yarn.app.mapreduce.am.command-opts` (-Xmx1024m) and `.admin-command-opts` **C**
  - Constraint: not cross-checked by the code.
  - Location: jobclient `YARNRunner.java:475-482,735`
- `mapreduce.job.ubertask.enable`, `.maxmaps` (9), `.maxreduces` (1), `.maxbytes` **H**
  - Constraint: tasks run inside the AM heap; the memory check compares only the task's container size with the AM's (skipped if -1).
  - Location: app `JobImpl.java:1221-1272`
- `yarn.app.mapreduce.am.job.task.listener.thread-count` (30) **T**
  - Location: `TaskAttemptListenerImpl.java:150-162`
- `.containerlauncher.thread-count-limit` (500), `.threadpool-initial-size` (10) **T**
  - Location: `ContainerLauncherImpl.java:264-324`
- `yarn.app.mapreduce.am.job.client.thread-count` **T**
  - Location: `MRClientService.java:124`
- `.history.max-unflushed-events` (200) × `.job-complete-unflushed-multiplier` (30), `.use-batched-flush.queue-size.threshold` **H**
  - Constraint: the event queue is unbounded.
  - Location: `JobHistoryEventHandler.java:122,249-263,606-607,1683`
- `.num-progress-splits` (12) **H**
  - Location: `TaskAttemptImpl.java:1761`
- `mapreduce.job.running.{map,reduce}.limit` (0 = no limit) **H/T**
  - Location: `RMContainerAllocator.java:228-230`

**JobHistoryServer**
- `mapreduce.jobhistory.loadedjobs.cache.size` (5) **H**
  - Constraint: each entry is a fully loaded job.
  - Location: hs `CachedHistoryStorage.java:80,110`
- `mapreduce.jobhistory.loadedtasks.cache.size` **H**
  - Constraint: weighs jobs by task count, but one huge job is always kept.
  - Location: `CachedHistoryStorage.java:88-91,128-138`
- `mapreduce.jobhistory.loadedjob.tasks.max` (-1) **H**
  - Location: `HistoryFileManager.java:481,531,600`
- `.joblist.cache.size` (20000), `.datestring.cache.size` (200000), `.max-age-ms` **H**
  - Location: `HistoryFileManager.java:109-117,209-304,606-611,747-794`
- `.move.thread-count` (3), `.client.thread-count` (10) **T**
  - Location: `HistoryFileManager.java:615-626`, `HistoryClientService.java:134`
- `HADOOP_JOB_HISTORYSERVER_HEAPSIZE` (environment) **C**
  - Location: `hadoop-mapreduce-project/bin/mapred:77-78`

**Shuffle service** (`hadoop-mapreduce-client-shuffle/…/mapred/`)
- `mapreduce.shuffle.max.threads` (0 = 2 × cores) **T**
  - Location: `ShuffleHandler.java:335-354`
- `mapreduce.shuffle.max.connections` (0 = unlimited) **H/D**
  - Location: `ShuffleChannelHandlerContext.java:123`, `ShuffleChannelHandler.java:153`
- `mapreduce.shuffle.transfer.buffer.size` (128 KB) **H**
  - Constraint: used when `mapreduce.shuffle.transferTo.allowed` is off.
  - Location: `ShuffleChannelHandler.java:510`, `FadvisedFileRegion.java:122-125`
- `mapreduce.shuffle.ssl.file.buffer.size` (64 KB) **H**
  - Location: `ShuffleChannelHandler.java:522`
- `mapreduce.shuffle.mapoutput-info.meta.cache.size` (1000) **H**
  - Location: `ShuffleChannelHandler.java:382`
- `mapreduce.shuffle.pathcache.max-weight` (10M characters), `.expire-after-access-minutes` **H**
  - Location: `ShuffleHandler.java:362-377`
- `mapreduce.shuffle.readahead.bytes` (4 MB) **N**
  - Location: `ShuffleChannelHandler.java:508,524`

**Native task** (`hadoop-mapreduce-client-nativetask/src/main/`)
- `mapreduce.task.io.sort.mb` (native fallback 300) **N**
  - Constraint: allocated outside the Java heap, so the container must exceed -Xmx + sort buffer + overhead. The size is computed as int × 1024 × 1024 into a uint32: it overflows from 2048 and becomes 0 at 4096.
  - Location: `native/src/lib/MapOutputCollector.cc:117,158,175`
- `native.sort.blocksize.max` (4 MB) **N**
  - Location: `MapOutputCollector.cc:157-160`
- `native.processor.buffer.kb` **D**
  - Constraint: two direct buffers per batch processor, outside -Xmx.
  - Location: `java/…/nativetask/NativeBatchProcessor.java:68-85`

**Examples**
- `mapreduce.terasort.partitions.sample` (100000), `mapreduce.terasort.num.partitions`, `mapreduce.randomwriter.maxkey` / `maxvalue`, `mapreduce.randomtextwriter.maxwords*` **H/T**
  - Location: `TeraInputFormat.java:130-162`, `RandomWriter.java:193-225`, `RandomTextWriter.java:118-135`

## 15. S3A (hadoop-aws)
Paths are under `hadoop-tools/hadoop-aws/src/main/java/org/apache/hadoop/fs/s3a/`.

**Upload buffering**
- `fs.s3a.fast.upload.buffer` (disk; `array` = heap, `bytebuffer` = direct) **H/D**
  - Constraint: (active.blocks + 1) × multipart.size × open streams must fit the heap (array) or MaxDirectMemorySize (bytebuffer).
  - Location: `S3AFileSystem.java:756-759,2234-2251`, `S3ADataBlocks.java:89-94,485,568-571`
- `fs.s3a.multipart.size` (64 MB; at least 5 MB, no upper cap) **H/D**
  - Location: `S3AFileSystem.java:668,2240`, `S3ABlockOutputStream.java:273-275,314`
- `fs.s3a.fast.upload.active.blocks` (4) **H/D**
  - Location: `S3AFileSystem.java:759,2247-2251`
- `fs.s3a.multipart.uploads.enabled` (true) **mode**
  - Constraint: false allows only the disk buffer.
  - Location: `S3AFileSystem.java:695`

**Thread pools and connections**
- `fs.s3a.threads.max` (96) **T**
  - Constraint: threads are capped at this value. The second "unbounded" pool has core = this value with an unbounded queue, so its queue grows on the heap instead.
  - Location: `S3AFileSystem.java:985-1016`
- `fs.s3a.max.total.tasks` (32), `fs.s3a.executor.capacity` (16) **H/T**
  - Location: `S3AFileSystem.java:990,1004-1009,1017`, `impl/StoreContext.java:316-322`
- `fs.s3a.connection.maximum` (500) **N/D**
  - Location: `impl/AWSClientConfig.java:155,181,599`

**Input streams**
- `fs.s3a.vectored.read.max.merged.size` (2 MB), `.vectored.read.min.seek.size`, `fs.s3a.vectored.active.ranged.reads` (4) **H/D**
  - Location: `S3AInputStream.java:877-889,952,969`, `impl/streams/StreamIntegration.java:199-205`, `S3AFileSystem.java:1914-1922`
- `fs.s3a.input.stream.type` / `fs.s3a.prefetch.enabled` **mode**
  - Location: `StreamIntegration.java:140-178`
- `fs.s3a.prefetch.block.size` (8 MB), `fs.s3a.prefetch.block.count` (8) **H**
  - Constraint: (count + 1) × size per stream; files no larger than one block are loaded whole.
  - Location: `prefetch/PrefetchingInputStreamFactory.java:70-76`, `S3ACachingInputStream.java:84-90`, `S3AInMemoryInputStream.java:69-70`
- `fs.s3a.input.async.drain.threshold` **T**
  - Location: `S3AInputStream.java:666`
- `fs.s3a.analytics.accelerator.*` **H**
  - Constraint: delegated to an external library.
  - Location: `AnalyticsStreamFactory.java:59-62`

**Listing, delete, committers**
- `fs.s3a.paging.maximum` (5000) **H**
  - Location: `S3AFileSystem.java:667,1468,3773`, `Listing.java:453`
- `fs.s3a.bulk.delete.page.size` (250; ≤1000) **H**
  - Location: `S3AFileSystem.java:795-798`, `impl/DeleteOperation.java:145-148`
- `fs.s3a.committer.threads` (32; negative = × cores; two pools per commit context; unbounded queue) **T**
  - Location: `commit/impl/CommitContext.java:211-244`
- `fs.s3a.committer.magic.track.commits.in.memory.enabled` **H**
  - Constraint: pending commits are kept in static JVM-wide maps.
  - Location: `commit/magic/InMemoryMagicCommitTracker.java:52-113`

## 16. Azure, ADLS Gen1, Aliyun OSS, Tencent COS, Huawei OBS

**ABFS** — paths under `hadoop-azure/…/fs/azurebfs/`
- `fs.azure.read.request.size` (4 MB; 16 KB–100 MB) **H**
  - Constraint: one array per open stream.
  - Location: `services/AbfsInputStream.java:146,332,404`
- `fs.azure.read.readahead.blocksize` (4 MB) **H**
  - Constraint: a JVM-wide singleton holds 16 × this size, never freed; the first FileSystem to open a stream sets the size.
  - Location: `services/ReadBufferManager.java:46-50,82-89`
- `fs.azure.readaheadqueue.depth`, `fs.azure.enable.readahead`, `.read.alwaysReadBufferSize`, `.read.smallfilescompletely`, `.read.optimizefooterread`, `.footer.read.request.size`, `.buffered.pread.disable` **H**
  - Location: `AbfsInputStream.java:147-153,302-344,494-513`
- `fs.azure.write.request.size` (8 MB) × `fs.azure.block.upload.active.blocks` (20) **H/D**
  - Location: `AzureBlobFileSystemStore.java:282,793-816`, `AzureBlobFileSystem.java:194-198`
- `fs.azure.data.blocks.buffer` (bytebuffer = direct) **D**
  - Location: `AzureBlobFileSystem.java:188-193`, `services/AbfsBlock.java:45`
- `fs.azure.write.max.concurrent.requests` (4 × cores), `.write.max.requests.to.queue` **T/H**
  - Constraint: each queued request pins a block.
  - Location: `AbfsConfiguration.java:1449-1460`, `AzureBlobFileSystemStore.java:283-285`
- `fs.azure.blob.dir.rename.max.thread` / `.delete.max.thread` (a new pool per operation), `fs.azure.lease.threads` **T**
  - Location: `ListActionTaker.java:81-82`, `AbfsClient.java:265`
- `fs.azure.list.max.results` (5000), `.blob.dir.list.producer.queue.max.size` (10000), `.consumer.max.lag` (must be < queue size) **H**
  - Location: `AzureBlobFileSystemStore.java:1279`, `ListBlobQueue.java:79-87,186`
- `fs.azure.apache.http.client.max.cache.connection.size`, `.idle.connection.ttl` **N**
  - Location: `KeepAliveCache.java:141-163`

**WASB** — paths under `…/fs/azure/`
- `fs.azure.read.request.size` (4 MB) **H**
  - Location: `AzureNativeFileSystemStore.java:773,2031`, `BlockBlobInputStream.java:226`
- `fs.azure.write.request.size` (4 MB) **H**
  - Constraint: the buffer pool is never trimmed.
  - Location: `BlockBlobAppendStream.java:346-351,1080`
- `fs.azure.rename.threads`, `fs.azure.delete.threads` **T/H**
  - Constraint: unbounded queues.
  - Location: `NativeAzureFileSystem.java:1435-1436`, `AzureFileSystemThreadPoolExecutor.java:98-100`
- `fs.azure.concurrentRequestCount.out` **T**
  - Location: `AzureNativeFileSystemStore.java:802-804,1474`
- `fs.azure.authorization.caching.maxentries` (512) **H**
  - Location: `CachingAuthorizer.java:65-77`
- `fs.azure.metrics.rolling.window.size` **H**
  - Location: `AzureFileSystemInstrumentation.java:165-185`

**ADLS Gen1**
- `adl.feature.client.cache.readahead` (4 MB read buffer) and `adl.feature.client.cache.drop.behind.writes` (despite the name, the 4 MB write buffer) **H**
  - Constraint: per stream.
  - Location: `AdlConfKeys.java:69-73,90-91`, `AdlFsInputStream.java:52-53`, `AdlFsOutputStream.java:55`

**Aliyun OSS**
- `fs.oss.fast.upload.buffer` (disk) and `fs.oss.fast.upload.memory.limit` (1 GB; applies only to the `*_disk` modes) **H/D**
  - Constraint: the plain array and bytebuffer modes have no limit.
  - Location: `AliyunOSSFileSystem.java:359-363`, `OSSDataBlocks.java:84-98,444-454,1078-1081`
- `fs.oss.multipart.upload.size` (100 MB) × `fs.oss.upload.active.blocks` (4) **H/D**
  - Location: `AliyunOSSUtils.java:253-262`, `AliyunOSSFileSystem.java:143-147,354-357`
- `fs.oss.multipart.download.size` (512 KB) × `fs.oss.multipart.download.ahead.part.max.number` (4) **H**
  - Location: `AliyunOSSInputStream.java:70-71,134-146`, `ReadBuffer.java:42`
- `fs.oss.multipart.download.threads`, `fs.oss.max.total.tasks`, `fs.oss.max.copy.threads`, `fs.oss.max.copy.tasks` (about 10.5M, effectively unbounded), `fs.oss.max.copy.tasks.per.dir` **T/H**
  - Location: `AliyunOSSFileSystem.java:371-400,726`

**Tencent COS**
- `fs.cosn.buffer.size` (32 MB) **D**
  - Constraint: a JVM-wide pool of direct buffers is allocated up front.
  - Location: `BufferPool.java:118-139`
- `fs.cosn.block.size` (8 MB; 1 MB–2 GB) **D/N**
  - Constraint: extra buffers beyond the pool are mmapped temp files.
  - Location: `BufferPool.java:106-116,202-211`, `CosNOutputStream.java:76-97`
- `fs.cosn.read.ahead.block.size` (512 KB) × `fs.cosn.read.ahead.queue.size` (5) **H**
  - Location: `CosNInputStream.java:64,132-140,187-199`
- `fs.cosn.upload_thread_pool`, `fs.cosn.copy_thread_pool`, `fs.cosn.max.connection.num` (2048) **T/N**
  - Location: `CosNFileSystem.java:115-139`, `CosNativeFileSystemStore.java:133`

**Huawei OBS**
- `fs.obs.fast.upload.buffer` (disk), `fs.obs.fast.upload.array.first.buffer` **H/D**
  - Location: `OBSFileSystem.java:330-335`, `OBSDataBlocks.java:91-95,336-340,494-515`
- `fs.obs.multipart.size` (100 MB) × `fs.obs.fast.upload.active.blocks` (4) **H/D**
  - Location: `OBSFileSystem.java:296-298,336-339`, `OBSBlockOutputStream.java:172,205`
- `fs.obs.threads.max`, `fs.obs.max.total.tasks`, `fs.obs.delete.threads.max`, `fs.obs.copy.threads.max`, `fs.obs.copypart.threads.max` (unbounded queues), `fs.obs.list.threads.*`, `fs.obs.list.workqueue.capacity`, `fs.obs.list.parallel.factor` **T/H**
  - Location: `OBSFileSystem.java:385-503`
- `fs.obs.paging.maximum`, `fs.obs.multiobjectdelete.maximum` **H**
  - Location: `OBSCommonUtils.java:549-562,659-662`
- `fs.obs.read.buffer.size` / `.write.buffer.size`, `fs.obs.socket.send.buffer` / `.recv.buffer`, `fs.obs.upload.stream.retry.buffer.size`, `fs.obs.connection.maximum` (1000) **H/N**
  - Constraint: per-connection buffers, times connections.
  - Location: `DefaultOBSClientFactory.java:61-114`

## 17. Other hadoop-tools
- DistCp `distcp.liststatus.threads` (the command line caps it at 40) **T**
  - Location: `SimpleCopyListing.java:94-96,736-738`, `util/ProducerConsumer.java:52`
- DistCp `distcp.simplelisting.file.status.size` (1000) **H**
  - Location: `SimpleCopyListing.java:97-99,440`
- DistCp `distcp.copy.buffer.size` (8192) **H**
  - Location: `RetriableFileCopyCommand.java:203-205,282`
- DistCp `distcp.blocks.per.chunk` and the dynamic-strategy chunk keys **H**
  - Location: `CopyCommitter.java:90`, `DynamicInputFormat.java:255-301`
- Streaming `stream.recordreader.maxrec` (50000), `.lookahead` **H**
  - Location: `StreamXmlRecordReader.java:56-57,130-132`
- Streaming `stream.jobconf.truncate.limit` (-1) **N**
  - Constraint: the environment passed to the child can exceed OS limits (E2BIG).
  - Location: `PipeMapRed.java:241-250`
- archive-logs `-memory` (1024) **C**
  - Constraint: used as both -Xmx and the container size, leaving no headroom.
  - Location: `HadoopArchiveLogs.java:88,532-534,565-566`
- datajoin `datajoin.maxNumOfValuesPerGroup` (100) **H**
  - Location: `DataJoinReducerBase.java:70,103`
- federation-balance `hdfs.fedbalance.procedure.work.thread.num` (10) **T**
  - Location: `BalanceProcedureScheduler.java:109-111`
- fs2img `hdfs.image.writer.cache.entries` (100) **H**
  - Location: `ImageWriter.java:167,551`
- Gridmix submit, queue and monitor threads; `gendata.val.bytes`; `gridmix.read.buffer.size`; random-text list and word sizes **H/T**
  - Location: `Gridmix.java:301-341`, `JobSubmitter.java:67-69`, `JobMonitor.java:77-78`, `GenerateData.java:219`, `ReadRecordFactory.java:60`, `RandomTextDataGenerator.java:85-118`
- Gridmix heap emulator `gridmix.emulators.resource-usage.heap.*` **H/C**
  - Constraint: deliberately fills the heap; the target is checked only against physical memory.
  - Location: `TotalHeapUsageEmulatorPlugin.java:144-275`
- Gridmix `gridmix.task.jvm-options.enable` / `gridmix.highram-emulation.enable` **H/C**
  - Constraint: copies the original job's -Xmx, which may not fit the new container.
  - Location: `GridmixJob.java:141-288`
- SLS `yarn.sls.runner.pool.size` (10), `yarn.sls.metrics.timer.window.size` **T/H**
  - Location: `SLSRunner.java:128-130`, `TaskRunner.java:147-159`, `SchedulerMetrics.java:416-429`
- Dynamometer `-namenode_memory_mb` / `-datanode_memory_mb` **C**
  - Constraint: set only the container size; there is no matching -Xmx.
  - Location: `AMOptions.java:112-124,295-306`, `ApplicationMaster.java:309,357`
- Dynamometer `-master_memory_mb` **C**
  - Constraint: the AM's -Xmx is 0.85 × this value.
  - Location: `Client.java:717-718`
- Dynamometer `auditreplay.num-threads` **T**
  - Location: `AuditReplayMapper.java:212,237`
- resourceestimator `resourceestimator.timeInterval` **H**
  - Location: `LpSolver.java:86-87,202-203`

## 18. Launch scripts and build settings
- `HADOOP_HEAPSIZE_MAX` / `HADOOP_HEAPSIZE` / `HADOOP_HEAPSIZE_MIN` (unset = JVM default)
  - Constraint: become -Xmx/-Xms unless a `*_OPTS` variable already contains -Xmx, in which case that wins.
  - Location: `hadoop-common/src/main/bin/hadoop-functions.sh:1141,1494-1514`
- Per-daemon `YARN_*_HEAPSIZE` and `HADOOP_JOB_HISTORYSERVER_HEAPSIZE`
  - Constraint: copied into `HADOOP_HEAPSIZE_MAX`.
  - Location: `hadoop-yarn/bin/yarn:115,141,149,168,190,221`, `bin/mapred:77-78`
- HDFS daemons have no dedicated heap variable; only `HDFS_PORTMAP_OPTS=-Xmx512m` is set.
  - Location: `hdfs-config.sh:66-67`
- `HADOOP_CLIENT_OPTS` (applies to client JVMs only)
  - Location: `hadoop-functions.sh:1544-1550`
- Windows default -Xmx1000m
  - Location: `hadoop-config.cmd:124-131`
- `MALLOC_ARENA_MAX` (4)
  - Location: `hadoop-functions.sh:1420`
- KMS and HttpFS thread and header environment variables
  - Location: `KMSWebServer.java:69-74`, `HttpFSServerWebServer.java:91-96`
- Build and test JVMs
  - Surefire runs `-Xmx2048m` per fork, with 2 forks by default: `hadoop-project/pom.xml:187,2469`
  - Some modules override this to 1 GB: distcp `pom.xml:140`, fedbalance `pom.xml:150`, registry `pom.xml:236`
  - `MAVEN_OPTS=-Xmx3072m`: `dev-support/docker/Dockerfile:77`
  - Windows build `-Xmx2048M -Xss128M`: `Dockerfile_windows_10:123`
  - Benchmark JMH forks at `-Xmx2g`: `VectoredReadBenchmark.java:240`

## Related unbounded allocations with no configuration knob
These are not configuration constraints, but they are places where no setting can protect you:
- NFS RPC frames have no maximum length: `hadoop-nfs/…/oncrpc/RpcUtil.java:84-92`.
- Lengths read from the wire or a file go straight into `new byte[len]`: `SaslInputStream.java:101`, `WritableUtils.java:39`, `SequenceFile.java:641,685`, `BlockDecompressorStream.java:119-123`, libhdfs++ `rpc_connection_impl.h:429-430`, pipes `SerialUtils.cc:281-284`.
- Unbounded queues and strings: YARN `AsyncDispatcher` event queue (`AsyncDispatcher.java:108`) and per-app diagnostics (`RMAppImpl.java:143`).
- Thread pools with no upper bound (`newCachedThreadPool`): `DataNode.java:520,568`, `ContainersLauncher.java:72-76`, `FederationInterceptor.java:283`, `RegistryDNS.java:171`.

## What is not fully covered
The auditors flagged these as only partly traced:
- **Not traced to the final allocation:** some BlockManager work multipliers, the YARN reservation system, and the timeline v2 reader paths.
- **Third-party SDK internals:** AWS, Azure, ADLS, OSS, OBS and the analytics accelerator.
- **Swept but not read in full:** the hadoop-common `util` package, the HttpFS keyword search (its output was truncated), MapReduce job-history parsing, and the libhdfs++ config parser.
- **Skipped:** Windows-only `winutils`.

A few defaults above came from the constant definitions rather than `*-default.xml`. If you want, I can have one of these gaps traced fully, or turn this into a per-daemon sizing checklist.