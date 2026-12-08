# Capacity checks in `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3` — condition (b), step b1

| Field | Value |
|---|---|
| Scope | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | discovery agent, 2026-12-07 |
| Files in scope read | 13 of 13 (`AsyncDataService`, `DFSClientCache`, `Nfs3`, `Nfs3HttpServer`, `Nfs3Metrics`, `Nfs3Utils`, `OffsetRange`, `OpenFileCtx`, `OpenFileCtxCache`, `PrivilegedNfsGatewayStarter`, `RpcProgramNfs3`, `WriteCtx`, `WriteManager`) |

All paths below are relative to the source root; `nfs3/` abbreviates
`hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/` in prose only.
The process is the HDFS NFS gateway daemon (`Nfs3` / `PrivilegedNfsGatewayStarter`), which reads
`NfsConfiguration` (hdfs-site.xml plus the deprecations in `NfsConfiguration.java:35-70`).

## Index

| # | Place (`file:line`) | Class.method | Constraint (exact key, property or constant) | Kind (`enforcement` / `capacity-set only`) | Estimate |
|---|---|---|---|---|---|
| 1 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java:124` | `OpenFileCtxCache.put` | `nfs.max.open.files` (`NfsConfigKeys.DFS_NFS_MAX_OPEN_FILES_KEY`, default 256) | enforcement | positive |
| 2 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java:278` | `OpenFileCtx.waitForDump` | `OpenFileCtx.DUMP_WRITE_WATER_MARK` (constant, 1 MiB) | enforcement | positive |
| 3 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java:379` | `OpenFileCtx.Dumper.run` | `OpenFileCtx.DUMP_WRITE_WATER_MARK` (constant, 1 MiB) | enforcement | positive |
| 4 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java:781` | `RpcProgramNfs3.read` | `nfs.rtmax` (`DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY`, default 1048576) | enforcement | positive |
| 5 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java:684` | `RpcProgramNfs3.readlink` | `nfs.rtmax` | enforcement | negative |
| 6 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java:1989` | `RpcProgramNfs3.fsinfo` | `nfs.wtmax` (`DFS_NFS_MAX_WRITE_TRANSFER_SIZE_KEY`, default 1048576) | capacity-set only | undetermined |
| 7 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java:1992` | `RpcProgramNfs3.fsinfo` | `nfs.dtmax` (`DFS_NFS_MAX_READDIR_TRANSFER_SIZE_KEY`, default 65536) | capacity-set only | negative |
| 8 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java:147` | `DFSClientCache.<init>` | `DFSClientCache.DEFAULT_DFS_CLIENT_CACHE_SIZE` (constant, 256) | capacity-set only | positive |
| 9 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java:152` | `DFSClientCache.<init>` | `DFSClientCache.DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE` (constant, 1024) | capacity-set only | positive |
| 10 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java:217` | `RpcProgramNfs3.<init>` | literal `256` passed as `RpcCallCache` `maxEntries` | capacity-set only | positive |
| 11 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java:149` | `WriteManager.handleWrite` | `io.file.buffer.size` (`CommonConfigurationKeysPublic.IO_FILE_BUFFER_SIZE_KEY`, default 4096) | capacity-set only | negative |
| 12 | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java:995` | `RpcProgramNfs3.create` | `io.file.buffer.size` | capacity-set only | negative |

## Entries

### 1. `nfs.max.open.files` — `OpenFileCtxCache.put`

| Field | Value |
|---|---|
| Place | [`OpenFileCtxCache.java:124`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L124); also [`:121`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L121) (precondition `size() <= maxStreams`); capacity set at [`:53-54`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L53); eviction choice in `getEntryToEvict` [`:69-115`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L69) |
| Estimate | `positive`: the number of `OpenFileCtx` entries (each holding an open HDFS output stream with its client-side packet buffers, plus that file's buffered pending writes and dump file) is held at `nfs.max.open.files`; a new stream either evicts an idle one or is refused. |
| Ground | — |

**A1. The constraint.** `nfs.max.open.files`; configuration key, declared as
`NfsConfigKeys.DFS_NFS_MAX_OPEN_FILES_KEY` with default `DFS_NFS_MAX_OPEN_FILES_DEFAULT = 256`
(`hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java:41-42`).
Not present in `hdfs-default.xml`, so the Java default 256 applies unless set in hdfs-site.xml.
Deprecated old name `dfs.nfs3.max.open.files` maps to it (`NfsConfiguration.java:54`). Unit: count of
open files (write streams). Read by the NFS gateway at `OpenFileCtxCache.<init>` (`OpenFileCtxCache.java:53-54`);
also read in `WriteManager.<init>` (`WriteManager.java:98-100`) but that field is only logged, never used.

**A2. What it caps.** `openFileMap.size()` (`OpenFileCtxCache.java:190-192`), the number of cached
`OpenFileCtx` write contexts. Each holds an `HdfsDataOutputStream` (`OpenFileCtx.java:117`), a
`pendingWrites` map of buffered `WriteCtx` data (`OpenFileCtx.java:123`), and possibly a dump file in
`nfs.dump.dir` plus its `RandomAccessFile` (`OpenFileCtx.java:176-182`). So the key bounds gateway heap
and local dump-file disk indirectly, per open file.

**A3. Mechanism.**
1. Every new write context is added through `put` — from `WriteManager.handleWrite` via
   `addOpenFileStream` (`WriteManager.java:81-83, 187`) for the first write to a file with no context,
   and from `RpcProgramNfs3.create` (`RpcProgramNfs3.java:1017`).
2. `put` asserts `size() <= maxStreams` (`OpenFileCtxCache.java:121`) and, when `size() == maxStreams`
   (`:124`), calls `getEntryToEvict` (`:125`). That returns the first inactive context (`:81-86`), else the
   idlest context without pending work (`:87-98`), but only if it has been idle at least
   `NfsConfigKeys.DFS_NFS_STREAM_TIMEOUT_MIN_DEFAULT` = 10 s (`:104-114`; `NfsConfigKeys.java:46`).
3. If no candidate (`:126-127`) `put` returns false: `handleWrite` closes the new stream and replies
   `NFS3ERR_JUKEBOX` so the client retries (`WriteManager.java:187-202`); `create` closes the stream and
   the next write re-opens via append (`RpcProgramNfs3.java:1017-1021`).
4. Otherwise the evicted entry is removed (`:132`) and cleaned up outside the lock (`:141-143`;
   `OpenFileCtx.cleanup` closes the stream and deletes the dump file, `OpenFileCtx.java:1218-1282`).
5. Bypass/overshoot: `openFileMap.put(h, context)` (`:137`) for a handle already in the map replaces the
   old context without counting or cleaning it (the old stream is left open until GC). Contexts with
   pending work are never evicted, so the cap is enforced by refusing new files, not by freeing memory.
   The memory per context is not itself bounded by this key (see entries 2-3).

### 2. `DUMP_WRITE_WATER_MARK` — `OpenFileCtx.waitForDump`

| Field | Value |
|---|---|
| Place | [`OpenFileCtx.java:278`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L278); also [`:284`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L284), [`:294`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L294) |
| Estimate | `positive`: per open file, out-of-order (non-sequential) write data held in heap is kept around 1 MiB — once the counter reaches the mark, the writing RPC thread starts the dumper and blocks until the data has been spilled to the local dump file. |
| Ground | — |

**A1. The constraint.** `DUMP_WRITE_WATER_MARK`; Java constant `private static long DUMP_WRITE_WATER_MARK = 1024 * 1024`
(`OpenFileCtx.java:72-73`), bytes. Not configurable (no key; non-final static, only changeable by reflection).
`hdfs-default.xml` describes it in `nfs.dump.dir` ("dumped after they are accumulated to exceed certain
threshold (e.g., 1MB) in memory", `hdfs-default.xml:2281-2288`). Active only when dumping is enabled:
`nfs.file.dump` (`NfsConfigKeys.java:29-30`, default true) and `nfs.dump.dir` (default `/tmp/.hdfs-nfs`,
`NfsConfigKeys.java:31-32`; `RpcProgramNfs3.java:200-215`; `OpenFileCtx.java:250-251`). NFS gateway.

**A2. What it caps.** `nonSequentialWriteInMemory` (`OpenFileCtx.java:179`), the bytes of `WriteCtx`
data in state `ALLOW_DUMP` still in heap for this file. Incremented when a write with offset >
`nextOffset` is buffered (`OpenFileCtx.java:562-573`), decremented when dumped (`:358-361`) or written to
HDFS (`:1152-1156`).

**A3. Mechanism.**
1. `receivedNewWriteInternal` buffers the write (`OpenFileCtx.java:649`), and if it is not the next
   sequential write (`checkAndStartWrite` false, `:656-657`) calls `waitForDump` (`:659`).
2. `waitForDump` returns at once if dumping is disabled (`:273-276`) or the counter is below the mark (`:278-280`).
3. Otherwise, under the context lock, if still `>=` mark (`:284`) it starts the `Dumper` daemon thread or
   notifies it (`:286-291`), then waits while the counter stays `>=` the mark (`:294-299`). The RPC reply
   for this write is sent only after the wait (`:665-681`), so the client is throttled.
4. Overshoot/bypass: the counter is raised by the whole request before the check (`:572`), so one request
   (size not bounded by the gateway, see entry 6) can overshoot. Sequential (`NO_DUMP`) writes waiting
   in `pendingWrites` are not counted at all (`:562-563`), so if write-back to HDFS lags they accumulate
   without limit. The mark is per file, so total heap is up to mark × `nfs.max.open.files`. With
   `nfs.file.dump=false`, or after any dump failure sets `enabledDump=false` (`:321, 340, 366`), there is
   no cap. Disk: nothing caps the dump file size in `nfs.dump.dir`. If the dumper exits after a failure
   while a writer is in `wait()` (`:296`), nothing in the dumper's normal path notifies it (`:382-393`).

### 3. `DUMP_WRITE_WATER_MARK` — `OpenFileCtx.Dumper.run`

| Field | Value |
|---|---|
| Place | [`OpenFileCtx.java:379`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L379); also [`:383`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L383); the spill loop it triggers, `Dumper.dump` [`:348-369`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L348) |
| Estimate | `positive`: the dumper spills buffered non-sequential write data from heap to the local dump file whenever the per-file counter is at or above 1 MiB, which brings heap usage for that data back down (it dumps everything dumpable, not just the excess). |
| Ground | — |

**A1. The constraint.** Same constant as entry 2 (`OpenFileCtx.java:73`), bytes, NFS gateway; only
effective when `nfs.file.dump` is true and `nfs.dump.dir` is usable.

**A2. What it caps.** `nonSequentialWriteInMemory` of one `OpenFileCtx`; the action moves `WriteCtx.data`
byte arrays out of the heap (`WriteCtx.dumpData` sets `data = null`, `WriteCtx.java:150-183`) into the dump
file `<nfs.dump.dir>/<fileId>` (`WriteManager.java:182-185`, `RpcProgramNfs3.java:1013-1015`).

**A3. Mechanism.**
1. `run` loops while the context is active and dumping enabled (`OpenFileCtx.java:377`).
2. If the counter is `>=` the mark (`:379`) it calls `dump()` (`:380`): creates the dump file on first
   use (`:308-331`), opens a reader (`:334-343`), then walks `pendingWrites` from the highest offset down
   (comparator `OffsetRange.java:201-212`, `OpenFileCtx.java:237-238`) dumping every `ALLOW_DUMP` entry
   while the counter is `> 0` (`:348-369`), decrementing the counter by each dumped size (`:358-361`).
3. Then, under the context lock, if the counter is `<` the mark (`:383`) it wakes the waiting writers
   (`:384`) and sleeps (`:386`).
4. Failure paths: an `IOException` creating/writing the dump disables dumping (`:318-329, 337-341,
   362-367`) and the loop ends, leaving data in heap with no further cap; a `Throwable` marks the context
   inactive after notifying (`:396-404`). The dump file grows with no size limit; it is deleted on
   `cleanup` (`:1262-1274`). Data is read back into heap one write at a time when written to HDFS
   (`WriteCtx.getData/loadData`, `WriteCtx.java:215-242`).

### 4. `nfs.rtmax` — `RpcProgramNfs3.read`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:781`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L781); key read at [`:779-780`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L779); buffer allocated at [`:782`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L782); the same key is advertised to clients in `fsinfo` [`:1986-1988, 2006`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1986) |
| Estimate | `positive`: the per-READ heap buffer is sized `min(nfs.rtmax, count)`, so a READ never allocates more than `nfs.rtmax` bytes for data however large the client's count. |
| Ground | — |

**A1. The constraint.** `nfs.rtmax`; configuration key `NfsConfigKeys.DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY`,
default `1024 * 1024` (`NfsConfigKeys.java:34-35`); `hdfs-default.xml:2291-2299` value 1048576 (same, no
conflict); deprecated alias `dfs.nfs.rtmax` (`NfsConfiguration.java:66`). Bytes. Read on every READ by
the NFS gateway (`RpcProgramNfs3.java:779-780`).

**A2. What it caps.** The size of `readbuffer`, the byte array allocated for one READ's data, which is
then wrapped into the reply (`RpcProgramNfs3.java:782, 823-824`).

**A3. Mechanism.**
1. `count` comes from the client request (`READ3Request.deserialize`, hadoop-nfs `READ3Request.java`).
2. `buffSize = Math.min(rtmax, count)` (`RpcProgramNfs3.java:781`); `new byte[buffSize]` (`:782`).
3. The positioned read is then called with length `count`, not `buffSize` (`:797`). If `count > rtmax`,
   `FSInputStream.validatePositionedReadArgs` throws `IndexOutOfBoundsException`
   (`hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSInputStream.java:109-115`,
   called from `DFSInputStream.read` at `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java:1456-1458`),
   which is a `RuntimeException` and is not caught by the `catch (IOException)` at `:799, 826`; so an
   over-limit READ fails rather than returning a short read, but the allocation is still capped.
4. `fsinfo` advertises `rtmax` as rtmax/rtpref (`:2006`) so a compliant client sizes READs to it.
5. Not capped by this check: the request is copied whole into `byte[]` in `handleInternal` (`:2165-2167`)
   and the reply serialization copies the buffer again; both are per-request transient.

### 5. `nfs.rtmax` — `RpcProgramNfs3.readlink`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:684`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L684); key read at [`:682-683`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L682) |
| Estimate | `negative`: the comparison only decides whether an already-fetched symlink target is put in the reply; gateway memory does not follow `nfs.rtmax` here. |
| Ground | The target string is fully loaded from the NameNode (`:665`) and encoded to bytes inside the comparison itself (`:684`) before the limit is tested, so nothing is avoided by the check except a reply payload of at most one HDFS path (bounded by HDFS path-length limits, not by `nfs.rtmax`). |

**A1. The constraint.** Same key as entry 4 (`nfs.rtmax`, default 1048576 bytes, `NfsConfigKeys.java:34-35`;
`hdfs-default.xml:2291-2299`). NFS gateway, read per READLINK.

**A2. What it caps.** The UTF-8 length of the symlink target returned in a READLINK reply.

**A3. Mechanism.** `dfsClient.getLinkTarget` (`RpcProgramNfs3.java:665`) → if
`rtmax < target.getBytes(UTF_8).length` (`:684`) return `NFS3ERR_IO` with an empty body (`:685-688`);
else return the bytes (`:691-692`). No allocation is prevented.

### 6. `nfs.wtmax` — `RpcProgramNfs3.fsinfo`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:1989`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1989) (read), [`:2007`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L2007) (advertised as wtmax and wtpref) |
| Estimate | `undetermined`: the gateway never compares a WRITE's size with `nfs.wtmax`; it only tells the client the maximum in the FSINFO reply. Per-WRITE heap usage follows the key only if the client honours FSINFO; a client that sends larger WRITEs is accepted and buffered in full. |
| Ground | — (if the later run uses a raw or non-compliant client, expect negative: no server-side check exists) |

**A1. The constraint.** `nfs.wtmax`; configuration key `NfsConfigKeys.DFS_NFS_MAX_WRITE_TRANSFER_SIZE_KEY`,
default `1024 * 1024` (`NfsConfigKeys.java:36-37`); `hdfs-default.xml:2301-2309` value 1048576 (same);
deprecated alias `dfs.nfs.wtmax` (`NfsConfiguration.java:68`). Bytes. Read by the gateway only in
`fsinfo`. Documentation says it is "the maximum size in bytes of a WRITE request supported by the NFS
gateway" (`hdfs-default.xml:2304-2307`; `HdfsNfsGateway.md:282`).

**A2. What it caps.** Intended: the data size of one WRITE request, hence the size of each `WriteCtx.data`
buffer held in `pendingWrites` (`OpenFileCtx.java:564-567`) and the bytes that count towards entry 2's mark.

**A3. Mechanism.**
1. `fsinfo` reads the key (`:1989-1991`) and puts it in the reply (`:2006-2007`). That is the only use in
   the module (search of `hadoop-hdfs-nfs/src`).
2. `RpcProgramNfs3.write` checks only `data.length < count` (`:860-864`); `WriteManager.handleWrite` the same
   (`WriteManager.java:124-131`). No comparison with `wtmax`.
3. Below the scope, the RPC frame decoder accepts any fragment length (`hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java:69-98`)
   and `WRITE3Request.deserialize` allocates `xdr.readFixedOpaque(xdr.readInt())` of the client-given size
   (`hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/WRITE3Request.java`, `deserialize`).
4. So enforcement, if any, is entirely on the client side.

### 7. `nfs.dtmax` — `RpcProgramNfs3.fsinfo`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:1992`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1992) (read), [`:2007`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L2007) (advertised as dtpref) |
| Estimate | `negative`: only advertised to clients; READDIR/READDIRPLUS never read it, and the directory listing held in gateway memory is fetched in full before any client-count trimming. |
| Ground | `readdir`/`readdirplus` fetch a whole `DirectoryListing` batch from the NameNode (`:1634, 1806`; its size is set by the NameNode, not the gateway) and only then trim the entry array with the client-supplied `count`/`dirCount` treated as an entry count (`:1662, 1820`); `nfs.dtmax` appears in neither method. |

**A1. The constraint.** `nfs.dtmax`; configuration key `NfsConfigKeys.DFS_NFS_MAX_READDIR_TRANSFER_SIZE_KEY`,
default `64 * 1024` (`NfsConfigKeys.java:38-39`); not in `hdfs-default.xml` (Java default applies);
deprecated alias `dfs.nfs.dtmax` (`NfsConfiguration.java:70`). Bytes. Read only by `fsinfo`.

**A2. What it caps.** Intended: the preferred size of a READDIR reply. In the code it caps nothing.

**A3. Mechanism.** Read at `:1992-1994` and passed as `dtpref` at `:2007`. No other use in the module.
`readdir` uses `count` from the request (`:1554-1558, 1662-1683`); `readdirplus` uses `dirCount` and
ignores `maxCount` beyond a positivity check (`:1719-1730, 1820-1864`).

### 8. `DEFAULT_DFS_CLIENT_CACHE_SIZE` — `DFSClientCache.<init>`

| Field | Value |
|---|---|
| Place | [`DFSClientCache.java:147`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L147); also [`:64`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L64), [`:137-141`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L137) |
| Estimate | `positive`: the Guava cache of per-user `DFSClient` objects (each with its own connections, threads and buffers) is built with `maximumSize(256)`; Guava evicts beyond that and the removal listener closes the evicted client. |
| Ground | — |

**A1. The constraint.** `DEFAULT_DFS_CLIENT_CACHE_SIZE = 256`, Java constant (`DFSClientCache.java:64`).
No configuration key; production code uses the one-argument constructor (`RpcProgramNfs3.java:191` →
`DFSClientCache.java:137-139`); only tests pass another size (`TestDFSClientCache.java:50`). Unit: number
of cached `DFSClient` instances (key = user name + NameNode id, `DFSClientCache.java:112-135`). NFS gateway.

**A2. What it caps.** Entries of `clientCache` (`DFSClientCache.java:62`), i.e. live `DFSClient` objects
created per proxied user (`:232-253`).

**A3. Mechanism.**
1. `CacheBuilder.newBuilder().maximumSize(clientCache)` (`:146-149`) sets the capacity; enforcement is
   inside Guava (outside the scope): it evicts entries as the size approaches the maximum.
2. Eviction runs `clientRemovalListener` which closes the `DFSClient` (`:276-291`).
3. Every RPC handler gets its client via `getDfsClient` (`:324-332`), so the cache size is the only bound
   on the number of clients.
4. Overshoot: an evicted and closed `DFSClient` can still be referenced by an `OpenFileCtx`
   (`OpenFileCtx.java:103, 256`) whose output stream it created, so memory held through such references
   is outside the count until those contexts are cleaned up.

### 9. `DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE` — `DFSClientCache.<init>`

| Field | Value |
|---|---|
| Place | [`DFSClientCache.java:152`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L152); also [`:76`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L76) |
| Estimate | `positive`: cached open `FSDataInputStream`s (each holding block locations and block-reader buffers) are capped at 1024 entries by Guava `maximumSize`; evicted streams are closed. |
| Ground | — |

**A1. The constraint.** `DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE = 1024`, Java constant (`DFSClientCache.java:76`),
not configurable. Unit: number of cached input streams (key = user, inode path, NameNode id, `:82-110`).
NFS gateway. A separate time constant, `DEFAULT_DFS_INPUTSTREAM_CACHE_TTL = 600` s (`:77`), expires idle
entries (`:153`); that is a time limit (see "not reported").

**A2. What it caps.** Entries of `inputstreamCache` (`:70-71`), opened in `inputStreamLoader` (`:310-322`)
and used by every READ (`RpcProgramNfs3.java:789-790`).

**A3. Mechanism.** `CacheBuilder.newBuilder().maximumSize(1024).expireAfterAccess(600 s)` (`:151-155`);
Guava evicts beyond the size and `inputStreamRemovalListener` closes the stream (`:293-308`). Streams that
fail with "Stream closed" are invalidated explicitly (`RpcProgramNfs3.java:802-805`, `DFSClientCache.java:347-352`).

### 10. `RpcCallCache` max entries `256` — `RpcProgramNfs3.<init>`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:217`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L217); used at [`:2193-2209, 2300-2302`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L2193) |
| Estimate | `positive`: the duplicate-request cache, which keeps the serialized reply of each non-idempotent call, is held at 256 entries by `removeEldestEntry`; each entry is small, so the bound is small in absolute terms. |
| Ground | — |

**A1. The constraint.** Literal `256` passed as `maxEntries` to `new RpcCallCache("NFS3", 256)`
(`RpcProgramNfs3.java:217`); a hard-coded constant, not configurable. Unit: number of (client IP, xid)
entries. NFS gateway.

**A2. What it caps.** `RpcCallCache.map` size; each entry holds a `CacheEntry` with the `RpcResponse`
(reply `ByteBuf`) once completed (`hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java:139-147`).

**A3. Mechanism.** `RpcCallCache` (outside the scope) is a `LinkedHashMap` whose `removeEldestEntry`
returns `size() > maxEntries` (`RpcCallCache.java:108-122`). `handleInternal` adds an in-progress entry
for every non-idempotent call (CREATE, MKDIR, SYMLINK, MKNOD, REMOVE, RMDIR, RENAME, LINK —
`hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Constant.java:45-52`) at
`RpcProgramNfs3.java:2193-2195` and stores the reply at `:2300-2302`. WRITE/COMMIT are idempotent per that
enum and not cached.

### 11. `io.file.buffer.size` — `WriteManager.handleWrite`

| Field | Value |
|---|---|
| Place | [`WriteManager.java:149`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java#L149) (read, `:149-151`), passed at [`:153`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java#L153) |
| Estimate | `negative`: the value is passed as `buffersize` to `DFSClient.append`, which ignores it. |
| Ground | `DFSClient.append(String,int,EnumSet,Progressable,Statistics)` → private `append(src, buffersize, ...)` calls `callAppend(src, flag, progress, favoredNodes)` without `buffersize` (`hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java:1469-1474, 1498-1506`); the output stream's buffers come from `dfs.client-write-packet-size`, not from this argument. |

**A1. The constraint.** `io.file.buffer.size`; key `CommonConfigurationKeysPublic.IO_FILE_BUFFER_SIZE_KEY`,
default `IO_FILE_BUFFER_SIZE_DEFAULT` (4096) and `core-default.xml:866-874` value 4096. Bytes. Read by the
NFS gateway on the first write to a file without an open context.

**A2. What it caps.** Nominally the buffer of the appended HDFS output stream.

**A3. Mechanism.** Read (`WriteManager.java:149-151`) and passed to `dfsClient.append(fileIdPath, bufferSize, ...)`
(`:153-154`); dropped inside `DFSClient` as above. No effect on memory.

### 12. `io.file.buffer.size` — `RpcProgramNfs3.create`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:995`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L995); value read once in the constructor at [`:196-198`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L196) |
| Estimate | `negative`: passed as `buffersize` to `DFSClient.create`, which does not use it. |
| Ground | The 9-argument `create` delegates through the overloads (`DFSClient.java:1226-1231 → 1257-1263 → 1274-1280`) to `DFSClient.java:1291-1306`, which calls `DFSOutputStream.newStreamForCreate` without `buffersize`. |

**A1. The constraint.** Same key as entry 11 (`io.file.buffer.size`, 4096 bytes in both Java and
`core-default.xml:866-874`). Read once at gateway start (`RpcProgramNfs3.java:196-198`).

**A2. What it caps.** Nominally the buffer of the newly created HDFS output stream.

**A3. Mechanism.** `dfsClient.create(fileIdPath, permission, flag, false, replication, blockSize, null, bufferSize, null)`
(`RpcProgramNfs3.java:993-996`); argument discarded in `DFSClient` as above.

## Places looked at and not reported

- `nfs3/WriteManager.java:90-97` — `nfs.stream.timeout` and its 10 s floor: a time limit on idle write streams, not a memory/disk comparison.
- `nfs3/OpenFileCtx.java:190-192, 939-957`; `nfs3/OpenFileCtxCache.java:148-184` — stream idle-timeout check and scan (time).
- `nfs3/OpenFileCtxCache.java:240, 255-261` — `StreamMonitor` 5 s rotation (time).
- `nfs3/DFSClientCache.java:77, 153` — input-stream TTL 600 s (time; expires idle entries).
- `nfs3/AsyncDataService.java:37-41, 54-56` — thread-pool core/max threads and keep-alive (threads/time); the task queue is an unbounded `LinkedBlockingQueue` with at most one task per file.
- `nfs3/RpcProgramNfs3.java:1921-1930` — `dfs.max.objects` only echoed in the FSSTAT reply; nothing compared.
- `nfs3/RpcProgramNfs3.java:192-195, 994` — `dfs.replication`, `dfs.blocksize` passed as attributes of new files; not limits.
- `nfs3/RpcProgramNfs3.java:1554-1558, 1662; 1719-1730, 1820` — client-supplied READDIR count/dirCount and maxCount; not a configured constraint (see entry 7).
- `nfs3/RpcProgramNfs3.java:861-864`; `nfs3/WriteManager.java:126-131` — `data.length < count` request-consistency check.
- `nfs3/RpcProgramNfs3.java:2062` — `HdfsServerConstants.MAX_PATH_LENGTH` advertised in PATHCONF only.
- `nfs3/RpcProgramNfs3.java:2165-2167` — whole RPC body copied to `byte[]`; no constraint involved.
- `nfs3/OpenFileCtx.java:697` — perfect-overwrite read-back buffer `new byte[count]`; size from the request, no constraint.
- `nfs3/OpenFileCtx.java:258-259, 875-893` — `nfs.large.file.upload` changes COMMIT semantics, not usage.
- `nfs3/RpcProgramNfs3.java:200-215, 232-245` — `nfs.file.dump` / `nfs.dump.dir` enable and place the dump directory (cleared at start); no disk cap (discussed in entries 2-3).
- `nfs3/PrivilegedNfsGatewayStarter.java:52` — registration port range check.
- `nfs3/Nfs3Metrics.java:105-107` — metrics percentile intervals.

## Sources read

hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3HttpServer.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Metrics.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OffsetRange.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/PrivilegedNfsGatewayStarter.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteCtx.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java (deprecation list)
hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/ (grep for constant/key uses only)
hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml (nfs.* entries)
hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md (grep)
hadoop-common-project/hadoop-common/src/main/resources/core-default.xml (io.file.buffer.size)
hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSInputStream.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java (readFixedOpaque)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Constant.java (NFSPROC3)
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/WRITE3Request.java
hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/READ3Request.java
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java (create/append overloads)
hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java (positioned read)
No external URLs were fetched; Guava `CacheBuilder.maximumSize` behaviour (entries 8-9) is stated from the library's documented contract, not from a source read in this session.
