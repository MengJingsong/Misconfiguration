# Capacity checks in `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3` — condition (b), step b1

| Field | Value |
|---|---|
| Scope | `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3` |
| Pinned source | `rel/release-3.4.2` |
| Session / date | agent, 2026-12-07 |
| Files in scope read | 13 of 13 (`AsyncDataService`, `DFSClientCache`, `Nfs3`, `Nfs3HttpServer`, `Nfs3Metrics`, `Nfs3Utils`, `OffsetRange`, `OpenFileCtx`, `OpenFileCtxCache`, `PrivilegedNfsGatewayStarter`, `RpcProgramNfs3`, `WriteCtx`, `WriteManager`) |

Paths below are relative to `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/` (written `nfs3/`) unless they start from the source root.

## Index

| # | Place (`file:line`) | Class.method | Constraint (exact key, property or constant) | Kind (`enforcement` / `capacity-set only`) | Estimate |
|---|---|---|---|---|---|
| 1 | `nfs3/OpenFileCtxCache.java:121` | `OpenFileCtxCache.put` | `nfs.max.open.files` (`NfsConfigKeys.DFS_NFS_MAX_OPEN_FILES_KEY`, default 256) | enforcement | positive |
| 2 | `nfs3/OpenFileCtx.java:278` | `OpenFileCtx.waitForDump` | `OpenFileCtx.DUMP_WRITE_WATER_MARK` (constant, 1 MiB) | enforcement | positive |
| 3 | `nfs3/OpenFileCtx.java:379` | `OpenFileCtx.Dumper.run` | `OpenFileCtx.DUMP_WRITE_WATER_MARK` (constant, 1 MiB) | enforcement | positive |
| 4 | `nfs3/RpcProgramNfs3.java:781` | `RpcProgramNfs3.read` | `nfs.rtmax` (`NfsConfigKeys.DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY`, default 1048576) | enforcement | positive |
| 5 | `nfs3/RpcProgramNfs3.java:684` | `RpcProgramNfs3.readlink` | `nfs.rtmax` | enforcement | negative |
| 6 | `nfs3/RpcProgramNfs3.java:1989` | `RpcProgramNfs3.fsinfo` | `nfs.wtmax` (`NfsConfigKeys.DFS_NFS_MAX_WRITE_TRANSFER_SIZE_KEY`, default 1048576) | capacity-set only | negative |
| 7 | `nfs3/RpcProgramNfs3.java:1992` | `RpcProgramNfs3.fsinfo` | `nfs.dtmax` (`NfsConfigKeys.DFS_NFS_MAX_READDIR_TRANSFER_SIZE_KEY`, default 65536) | capacity-set only | negative |
| 8 | `nfs3/DFSClientCache.java:147` | `DFSClientCache.<init>(NfsConfiguration,int)` | `DFSClientCache.DEFAULT_DFS_CLIENT_CACHE_SIZE` (constant, 256) | capacity-set only | undetermined |
| 9 | `nfs3/DFSClientCache.java:152` | `DFSClientCache.<init>(NfsConfiguration,int)` | `DFSClientCache.DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE` (constant, 1024) | capacity-set only | positive |
| 10 | `nfs3/RpcProgramNfs3.java:217` | `RpcProgramNfs3.<init>` | literal `256` passed as `RpcCallCache` `maxEntries` | capacity-set only | negative |
| 11 | `nfs3/WriteManager.java:149` | `WriteManager.handleWrite` | `io.file.buffer.size` (`CommonConfigurationKeysPublic.IO_FILE_BUFFER_SIZE_KEY`, default 4096) | capacity-set only | negative |
| 12 | `nfs3/RpcProgramNfs3.java:995` | `RpcProgramNfs3.create` | `io.file.buffer.size` | capacity-set only | negative |
| 13 | `nfs3/AsyncDataService.java:54` | `AsyncDataService.<init>` | `AsyncDataService.CORE_THREADS_PER_VOLUME` (1) / `MAXIMUM_THREADS_PER_VOLUME` (4) | capacity-set only | negative |

## Entries

### 1. `nfs.max.open.files` — `OpenFileCtxCache.put`

| Field | Value |
|---|---|
| Place | [`OpenFileCtxCache.java:121`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L121); also [`:124`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L124), read at [`:53-54`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java#L53), eviction choice in `getEntryToEvict` `:69-116`; callers `WriteManager.java:187` and `RpcProgramNfs3.java:1017` |
| Estimate | `positive`: the gateway refuses to hold more than `maxStreams` `OpenFileCtx` objects, and each one pins an open `DFSOutputStream` (packet buffers, streamer thread) plus its own pending-write buffers, so the number of open write contexts on the gateway follows the key. |
| Ground | — |

**A1. The constraint.** `nfs.max.open.files`; configuration key, declared as `NfsConfigKeys.DFS_NFS_MAX_OPEN_FILES_KEY` with default `DFS_NFS_MAX_OPEN_FILES_DEFAULT = 256` ([`NfsConfigKeys.java:41-42`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L41)). No `hdfs-default.xml` entry (grep of the tree finds none), so the Java default 256 applies. The deprecated name `dfs.nfs3.max.open.files` maps to it (`NfsConfiguration.java:54-55`). Unit: number of open file streams. Set in `hdfs-site.xml` of the NFS gateway; read by the NFS3 gateway daemon in `OpenFileCtxCache.<init>` (`OpenFileCtxCache.java:53-54`). `WriteManager.<init>` also reads it into `WriteManager.maxStreams` (`WriteManager.java:98-100`) but that field is never used afterwards.

**A2. What it caps.** The number of entries in `OpenFileCtxCache.openFileMap` (`OpenFileCtxCache.java:45`), i.e. the number of concurrently open HDFS write streams (`OpenFileCtx`, each with an `HdfsDataOutputStream`, a `pendingWrites` map and possibly a dump file) the gateway keeps. The quantity compared is `size()` = `openFileMap.size()` (`:190-192`).

**A3. Mechanism.**
1. A new `OpenFileCtx` is created on the first WRITE to a file without a context (`WriteManager.java:140-185`, after `dfsClient.append`) or on CREATE (`RpcProgramNfs3.java:993-1015`), then offered to the cache via `addOpenFileStream` → `OpenFileCtxCache.put` (`WriteManager.java:81-83`).
2. In `put`, under the cache lock: `Preconditions.checkState(size() <= maxStreams)` (`:121`); if `size() == maxStreams` (`:124`), `getEntryToEvict()` (`:125`) picks the first inactive context (`:81-86`), else the idlest context that has no pending writes/commits (`:87-98`) provided it has been idle at least `NfsConfigKeys.DFS_NFS_STREAM_TIMEOUT_MIN_DEFAULT` = 10 s (`:104-114`).
3. If a victim exists it is removed (`:132`) and `cleanup()`ed outside the lock (`:141-143`), closing its output stream and deleting its dump file (`OpenFileCtx.java:1218-1282`). If none, `put` returns false (`:126-127`).
4. On false: the WRITE path closes the freshly appended stream and answers `NFS3ERR_JUKEBOX` so the client retries (`WriteManager.java:187-202`); the CREATE path closes the stream, and later writes go through the append path (`RpcProgramNfs3.java:1017-1021`).
5. Idle contexts are also removed by `StreamMonitor` every 5 s based on `nfs.stream.timeout` (`OpenFileCtxCache.java:148-184, 239-271`) — a time rule, not the count.
Bypass/overshoot: the check counts contexts, not bytes — the memory each context holds is only bounded by entries 2/3. `openFileMap.put(h, context)` (`:137`) overwrites an existing entry for the same handle without cleaning up the old context, so a race of two first-WRITEs on one handle could leave an untracked open context (the second `append` normally fails with `AlreadyBeingCreatedException`, `WriteManager.java:157-164`, which limits this).

### 2. `DUMP_WRITE_WATER_MARK` — `OpenFileCtx.waitForDump`

| Field | Value |
|---|---|
| Place | [`OpenFileCtx.java:278`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L278); also [`:284`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L284), [`:294`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L294); counter updated at `:572`, `:360`, `:1156`; called from `:659` |
| Estimate | `positive`: per open file, the bytes of out-of-order (non-sequential) writes held on heap are tracked and, once they reach 1 MiB, the RPC handler blocks until the dumper has spilled them to local disk; with dumping working, heap use for out-of-order writes per file follows the water mark (plus one in-flight write per handler). |
| Ground | — |

**A1. The constraint.** `OpenFileCtx.DUMP_WRITE_WATER_MARK = 1024 * 1024` ([`OpenFileCtx.java:73`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L73)); a `private static` (non-final) constant, not configurable. Unit: bytes. Documented as "certain threshold (e.g., 1MB)" in the `nfs.dump.dir` description (`hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml:2281-2289`) and `HdfsNfsGateway.md:121-126`. Used by the NFS3 gateway daemon. Whether dumping is possible depends on `nfs.file.dump` (`NfsConfigKeys.java:29-30`, default true) and `nfs.dump.dir` (`:31-32`, default `/tmp/.hdfs-nfs`, same in `hdfs-default.xml:2281-2282`).

**A2. What it caps.** Heap held per `OpenFileCtx` by `WriteCtx` entries in state `ALLOW_DUMP` (writes whose offset is beyond `nextOffset`, `OpenFileCtx.java:562-563`). The quantity compared is `nonSequentialWriteInMemory` (`:179`), incremented by the request `count` when such a write is buffered (`:570-573`) and decremented when it is dumped (`:358-361`) or written to HDFS (`:1152-1156`).

**A3. Mechanism.**
1. WRITE → `receivedNewWriteInternal` (`:642`) → `addWritesToCache` (`:515-587`) buffers the request data and adds `count` to the counter if `ALLOW_DUMP`.
2. If the write is not sequential (`checkAndStartWrite` false, `:656-657`), `waitForDump()` is called (`:659`) on the RPC handler thread.
3. `waitForDump` returns immediately if `enabledDump` is false (`:273-276`) or the counter is below the mark (`:278-280`). Otherwise, under the context lock, it starts the `Dumper` daemon or notifies it (`:284-291`) and waits while the counter is ≥ the mark (`:294-299`). The WRITE reply is sent only after it returns (`:665-681`), so the client is throttled.
4. The dumper (entry 3) writes `ALLOW_DUMP` data to the per-file dump file `nfs.dump.dir/<fileId>` and drops the heap buffer (`WriteCtx.java:150-183`: `data = null`, state `DUMPED`).
Bypasses/overshoot:
- The increment happens before the check, so each concurrent handler can add one write (up to the client's WRITE size; see entry 6) above the mark.
- The counter adds `count`, but the retained buffer is the whole opaque array of the request (`WriteCtx` keeps `request.getData()`, `:566`); `WRITE3Request.deserialize` wraps the full opaque (hadoop-nfs `WRITE3Request.java`, `deserialize`), and only `data.length >= count` is checked (`RpcProgramNfs3.java:860-864`), so a client can make the real retained size exceed the counted size.
- Writes added as `NO_DUMP` (offset == `nextOffset`) are not counted.
- If the dump file cannot be created/written, `enabledDump` is set false (`:318-329`, `:337-342`, `:362-367`) and from then on there is no bound. With `nfs.file.dump=false`, `writeDumpDir` is set to `null` (`RpcProgramNfs3.java:211-212`) but CREATE still builds the path `"null/<fileId>"` (`:1014`), so `enabledDump` stays true and the first dump fails on a relative path; the append path always uses `nfs.dump.dir` regardless of `nfs.file.dump` (`WriteManager.java:182-185`). In those failure cases the `Dumper` exits without `notifyAll` (loop at `:377` ends, `:383` not taken) while a writer may be waiting at `:296`, so the handler can hang rather than overshoot.
- A trimmed in-memory `ALLOW_DUMP` write is switched to `NO_DUMP` by `WriteCtx.trimData` (`WriteCtx.java:244-253`) and is then never subtracted (`OpenFileCtx.java:1152`), so the counter can drift above real usage (conservative for memory, may block writers).
- The mark is per file; the gateway-wide bound is roughly `nfs.max.open.files` × 1 MiB (entry 1) plus overshoot. Disk use under `nfs.dump.dir` is not capped by anything in scope.

### 3. `DUMP_WRITE_WATER_MARK` — `OpenFileCtx.Dumper.run`

| Field | Value |
|---|---|
| Place | [`OpenFileCtx.java:379`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L379); also [`:383`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java#L383); `dump()` at `:306-373` |
| Estimate | `positive`: this is the side that brings the counted heap back under the mark by moving out-of-order write data to the local dump file, so heap usage follows the mark while dumping works. |
| Ground | — |

**A1. The constraint.** Same as entry 2: `OpenFileCtx.DUMP_WRITE_WATER_MARK` (`OpenFileCtx.java:73`), 1 MiB constant, NFS3 gateway daemon.

**A2. What it caps.** Same counter `nonSequentialWriteInMemory`: heap held by `ALLOW_DUMP` write buffers of one open file. As a side effect it consumes local disk in `nfs.dump.dir` (unbounded in scope).

**A3. Mechanism.**
1. The `Dumper` daemon thread is started by `waitForDump` (`:286-288`) and loops while `activeState && enabledDump` (`:377`).
2. If the counter ≥ mark (`:379`) it calls `dump()`: creates `dumpFilePath` once (`:308-331`), opens a `RandomAccessFile` for read-back (`:334-343`), then iterates `pendingWrites` (largest offset first, `ReverseComparatorOnMin`, `:237-238`) calling `WriteCtx.dumpData` and subtracting the dumped size (`:348-369`) while the counter > 0.
3. Under the context lock, if the counter < mark (`:383`) it `notifyAll`s the waiting writers and waits to be woken (`:384-391`).
4. Dumped data is read back into a fresh `byte[count]` only when it is written to HDFS (`WriteCtx.getData`/`loadData`, `WriteCtx.java:215-242`).
Failure paths: any dump error disables dumping (`:321`, `:340`, `:366`) and the thread exits without notifying (see entry 2); a `Throwable` notifies and marks the context inactive (`:396-404`). If the counter is above the mark but nothing is left in `ALLOW_DUMP` (drift, entry 2), the loop calls `dump()` repeatedly without progress.

### 4. `nfs.rtmax` — `RpcProgramNfs3.read`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:781`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L781); also `:779-780` (read of key), `:782` (allocation), `:797` (read); advertised to clients in `fsinfo` at `:1986-1988`, `:2006` |
| Estimate | `positive`: the per-READ heap buffer is `new byte[min(rtmax, count)]`, so the allocation follows the key whatever `count` the client sends. |
| Ground | — |

**A1. The constraint.** `nfs.rtmax`; configuration key `NfsConfigKeys.DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY`, default `1024 * 1024` ([`NfsConfigKeys.java:34-35`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L34)); `hdfs-default.xml:2292-2293` value `1048576` (same). Deprecated alias `dfs.nfs.rtmax` (`NfsConfiguration.java:66`). Unit: bytes. Read by the NFS3 gateway on every READ (`RpcProgramNfs3.java:779-780`). Docs: `HdfsNfsGateway.md:282`.

**A2. What it caps.** The size of the heap buffer allocated per READ request (`readbuffer`, `:782`), which is then wrapped into the READ3 response (`:823-824`).

**A3. Mechanism.**
1. `count` comes from the client's READ3 request (`:727`); `count == 0` is answered without a buffer (`:743-768`).
2. `buffSize = Math.min(rtmax, count)` (`:781`); `readbuffer = new byte[buffSize]` (`:782`).
3. The positional read is issued with length `count`, not `buffSize` (`:797`). When `count > rtmax`, `FSInputStream.validatePositionedReadArgs` throws `IndexOutOfBoundsException` (`hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSInputStream.java:109-114`, reached via `DFSInputStream.read(long,byte[],int,int)`, `DFSInputStream.java:1456-1458`), an unchecked exception not caught by the `IOException` handler (`:826`). So an over-limit READ fails rather than allocating more; memory stays capped.
4. FSINFO advertises `rtmax` as `rtmax`/`rtpref` (`:2006`), so conforming clients do not ask for more.
Overshoot: a negative `count` gives a negative `buffSize` and `NegativeArraySizeException`; not a memory overshoot. The incoming request copy in `handleInternal` (`:2165-2166`) is small for READ.

### 5. `nfs.rtmax` — `RpcProgramNfs3.readlink`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:684`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L684); key read at `:682-683` |
| Estimate | `negative`: the check compares an already-fetched symlink target with `rtmax` only to choose the reply status; the target string is in memory before the check, and HDFS paths are far below the default 1 MiB. |
| Ground | The bytes are allocated by `dfsClient.getLinkTarget` (`:665`) and `getBytes` (`:684`) before the comparison, so the check bounds no allocation; symlink targets are limited upstream by HDFS path limits (`HdfsServerConstants.MAX_PATH_LENGTH = 8000`, `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/common/HdfsServerConstants.java:54`), so with any normal `rtmax` the branch is never taken and the reply size does not follow the key in a memory-significant way. |

**A1. The constraint.** `nfs.rtmax`, as in entry 4 (`NfsConfigKeys.java:34-35`, `hdfs-default.xml:2292`), default 1048576 bytes, read per READLINK.

**A2. What it caps.** The size of the READLINK3 reply payload (the UTF-8 symlink target).

**A3. Mechanism.** After fetching the target (`:665`) and attributes (`:667-681`), if `rtmax < target.getBytes(UTF_8).length` (`:684`) it logs and returns `NFS3ERR_IO` with an empty payload (`:685-688`); otherwise it returns the target bytes (`:691-692`). No allocation is avoided by the check.

### 6. `nfs.wtmax` — `RpcProgramNfs3.fsinfo`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:1989`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1989); also `:1990-1991`, `:2007` |
| Estimate | `negative`: the gateway only advertises `wtmax` in FSINFO; no code in scope compares a WRITE's size with it, so a client that ignores FSINFO can send larger WRITEs and the gateway buffers them. |
| Ground | The WRITE path checks only `data.length < count` (`RpcProgramNfs3.java:860-864`, `WriteManager.java:124-131`) and never reads `nfs.wtmax`; the RPC frame decoder accepts any fragment length (`hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java:75-96`) and `handleInternal` copies the whole message (`:2165-2166`). Only clients that honour FSINFO (e.g. a kernel client clamping `wsize`) stay under it, so a test with such a client would look compliant while a raw RPC client would not. |

**A1. The constraint.** `nfs.wtmax`; configuration key `NfsConfigKeys.DFS_NFS_MAX_WRITE_TRANSFER_SIZE_KEY`, default `1024 * 1024` ([`NfsConfigKeys.java:36-37`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L36)); `hdfs-default.xml:2302-2303` value `1048576` (same), described as "the maximum size in bytes of a WRITE request supported by the NFS gateway". Deprecated alias `dfs.nfs.wtmax` (`NfsConfiguration.java:68`). Unit: bytes. Read by the NFS3 gateway only in `fsinfo`.

**A2. What it caps.** Intended: the size of one WRITE request held on the gateway heap (request copy, `WriteCtx` buffer). Actually: only the `wtmax`/`wtpref` values sent to the client.

**A3. Mechanism.** `fsinfo` reads the key (`:1989-1991`) and returns it as `wtmax` and `wtpref` in `FSINFO3Response` (`:2006-2007`). That is the only use in scope (grep for `DFS_NFS_MAX_WRITE_TRANSFER_SIZE_KEY` in the scope finds only `:1990-1991`). Nothing in scope enforces it.

### 7. `nfs.dtmax` — `RpcProgramNfs3.fsinfo`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:1992`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L1992); also `:1993-1994`, `:2007` |
| Estimate | `negative`: advertised as `dtpref` only; READDIR/READDIRPLUS size their replies from the client's count and the NameNode listing batch, never from this key. |
| Ground | `readdir` uses `min(fstatus.length, count-2)` entries (`:1662`) and `readdirplus` `min(fstatus.length, dirCount-2)` (`:1820`), with `count`/`dirCount` from the client; `maxCount` is validated (`:1725-1730`) but not used to bound the reply. The reply size is bounded by the NameNode's listing batch (`listPaths`, `:1506-1523`), not by `nfs.dtmax`. |

**A1. The constraint.** `nfs.dtmax`; configuration key `NfsConfigKeys.DFS_NFS_MAX_READDIR_TRANSFER_SIZE_KEY`, default `64 * 1024` ([`NfsConfigKeys.java:38-39`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L38)); no `hdfs-default.xml` entry, so the Java default applies. Deprecated alias `dfs.nfs.dtmax` (`NfsConfiguration.java:70`). Unit: bytes. Read by the NFS3 gateway only in `fsinfo`.

**A2. What it caps.** Only the `dtpref` (preferred READDIR size) value sent to clients.

**A3. Mechanism.** Read at `:1992-1994` and passed as `dtpref` in `FSINFO3Response` (`:2007`). No other use in scope.

### 8. `DEFAULT_DFS_CLIENT_CACHE_SIZE` — `DFSClientCache.<init>`

| Field | Value |
|---|---|
| Place | [`DFSClientCache.java:147`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L147); constant at `:64`, passed at `:138`; removal listener `:276-291` |
| Estimate | `undetermined`: Guava caps the number of cached `DFSClient`s at 256 and closes evicted ones, so the count follows; but each `DFSClient` is a small object (shared `ClientContext`, config reference) plus a per-user IPC connection, so whether the cap bounds a memory-significant quantity is unclear. |
| Ground | — |

**A1. The constraint.** `DFSClientCache.DEFAULT_DFS_CLIENT_CACHE_SIZE = 256` ([`DFSClientCache.java:64`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L64)); package-private constant, not configurable (production uses the one-argument constructor, `RpcProgramNfs3.java:191` → `DFSClientCache.java:137-139`). Unit: number of `DFSClient` instances (keyed by user name and NameNode id, `:112-135`). NFS3 gateway daemon.

**A2. What it caps.** Entries of `clientCache` (`:62`), one `DFSClient` per (user, NameNode).

**A3. Mechanism.** `CacheBuilder.newBuilder().maximumSize(clientCache)` (`:146-149`); enforcement is inside Guava (shaded `org.apache.hadoop.thirdparty.com.google.common.cache`, `:45`), which evicts entries as the size approaches the maximum; the removal listener closes the evicted client (`:276-291`). Clients are created on demand in `getDfsClient` (`:324-332`). An evicted client can still be referenced by an `OpenFileCtx` (`OpenFileCtx.java:103`), so closing it may break that stream; the object is then not freed until the context goes.

### 9. `DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE` — `DFSClientCache.<init>`

| Field | Value |
|---|---|
| Place | [`DFSClientCache.java:152`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L152); constant at `:76`; TTL `:77`, `:153`; removal listener `:293-308` |
| Estimate | `positive`: the number of open `DFSInputStream`s the gateway keeps for READ is capped at 1024 by Guava, evicted streams are closed, and each open stream holds block locations and, after a read, a block reader with its buffers and socket. |
| Ground | — |

**A1. The constraint.** `DFSClientCache.DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE = 1024` ([`DFSClientCache.java:76`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java#L76)); constant, not configurable; companion TTL `DEFAULT_DFS_INPUTSTREAM_CACHE_TTL = 600` s (`:77`). Unit: number of input streams (keyed by user, inode path, NameNode id, `:82-110`). NFS3 gateway daemon.

**A2. What it caps.** Entries of `inputstreamCache` (`:70-71`): wrapped `DFSInputStream`s opened for NFS READ (`:310-322`), used by `RpcProgramNfs3.read` (`RpcProgramNfs3.java:789-790`).

**A3. Mechanism.** `maximumSize(DEFAULT_DFS_INPUTSTREAM_CACHE_SIZE)` and `expireAfterAccess(600 s)` (`:151-155`), enforced inside Guava; the removal listener closes the stream (`:293-308`). `invalidateDfsInputStream` (`:347-352`) removes stale streams on "Stream closed". The per-stream memory (located blocks, block reader buffers) is not bounded here.

### 10. `RpcCallCache` max entries `256` — `RpcProgramNfs3.<init>`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:217`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L217); used at `:2193-2209`, `:2300-2302` |
| Estimate | `negative`: the cap is enforced (LRU eviction above 256 entries), but it bounds a count of small objects — cached replies of non-idempotent metadata calls. |
| Ground | Only non-idempotent procedures are cached (`:2193`, `:2300`): CREATE, MKDIR, SYMLINK, MKNOD, REMOVE, RMDIR, RENAME, LINK (`hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Constant.java:45-52`); their replies are attribute/handle records of a few hundred bytes. READ/WRITE/COMMIT are idempotent and not cached, so 256 entries hold well under a megabyte. |

**A1. The constraint.** The literal `256` passed as `maxEntries` to `new RpcCallCache("NFS3", 256)` (`RpcProgramNfs3.java:217`); hard-coded, not configurable. Unit: number of (client address, xid) entries. NFS3 gateway daemon.

**A2. What it caps.** Entries in the duplicate-request cache: `CacheEntry` with the `RpcResponse` of a completed non-idempotent call.

**A3. Mechanism.** Enforcement is outside the scope: `RpcCallCache` uses a `LinkedHashMap` whose `removeEldestEntry` returns `size() > maxEntries` (`hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java:108-120`). In scope, `handleInternal` checks/adds (`:2194-2208`) and records the completed reply (`:2301`).

### 11. `io.file.buffer.size` — `WriteManager.handleWrite`

| Field | Value |
|---|---|
| Place | [`WriteManager.java:149`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java#L149); also `:150-154` |
| Estimate | `negative`: the value is passed as `buffersize` to `DFSClient.append`, which ignores it. |
| Ground | `DFSClient.append(String,int,EnumSet,String[],Progressable)` never uses `buffersize` (`hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java:1498-1506`); the output stream's buffers are sized from the packet size (`DFSOutputStream.java:140-143`), not from this key. |

**A1. The constraint.** `io.file.buffer.size`; configuration key `CommonConfigurationKeysPublic.IO_FILE_BUFFER_SIZE_KEY`, default `IO_FILE_BUFFER_SIZE_DEFAULT = 4096` (`hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeysPublic.java:291`); `core-default.xml:867-868` value `4096` (same). Unit: bytes. Read by the NFS3 gateway when it opens an append stream.

**A2. What it caps.** Nominally the buffer of the HDFS output stream opened for append; in practice nothing.

**A3. Mechanism.** Read at `:149-151` and passed to `dfsClient.append(fileIdPath, bufferSize, EnumSet.of(APPEND), null, null)` (`:153-154`), where it is dropped.

### 12. `io.file.buffer.size` — `RpcProgramNfs3.create`

| Field | Value |
|---|---|
| Place | [`RpcProgramNfs3.java:995`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L995); read at `:196-198` |
| Estimate | `negative`: passed as `buffersize` to `DFSClient.create`, which ignores it. |
| Ground | `DFSClient.create(..., int buffersize, ChecksumOpt, InetSocketAddress[], String, String)` builds the stream with `DFSOutputStream.newStreamForCreate` without `buffersize` (`DFSClient.java:1291-1305`). |

**A1. The constraint.** `io.file.buffer.size`, as in entry 11 (`CommonConfigurationKeysPublic.java:291`, `core-default.xml:867`), default 4096 bytes; read once in the `RpcProgramNfs3` constructor (`:196-198`).

**A2. What it caps.** Nominally the buffer of the HDFS output stream created for NFS CREATE; in practice nothing.

**A3. Mechanism.** `dfsClient.create(fileIdPath, permission, flag, false, replication, blockSize, null, bufferSize, null)` (`:994-995`); the value is dropped in `DFSClient`.

### 13. `CORE_THREADS_PER_VOLUME` / `MAXIMUM_THREADS_PER_VOLUME` — `AsyncDataService.<init>`

| Field | Value |
|---|---|
| Place | [`AsyncDataService.java:54`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java#L54); constants `:37`, `:39`; queue `:56` |
| Estimate | `negative`: the constants size a thread pool (threads, not memory or disk), and its task queue is unbounded. |
| Ground | Thread counts are not a memory/disk capacity; the `LinkedBlockingQueue` has no capacity (`:56`), so queued write-back tasks are not bounded, and with an unbounded queue a `ThreadPoolExecutor` never grows past the core size (JDK `ThreadPoolExecutor` docs), so `MAXIMUM_THREADS_PER_VOLUME` has no effect. |

**A1. The constraint.** `AsyncDataService.CORE_THREADS_PER_VOLUME = 1` and `MAXIMUM_THREADS_PER_VOLUME = 4` (`AsyncDataService.java:37`, `:39`); private constants, not configurable. Unit: threads. NFS3 gateway daemon (started via `WriteManager.startAsyncDataService`, `WriteManager.java:104-111`).

**A2. What it caps.** The number of write-back threads that drain `OpenFileCtx.pendingWrites` to HDFS.

**A3. Mechanism.** `new ThreadPoolExecutor(1, 4, 60 s, new LinkedBlockingQueue<Runnable>(), ...)` (`:54-56`); tasks submitted by `OpenFileCtx.checkAndStartWrite` (`OpenFileCtx.java:632`) at most one per open file at a time (`asyncStatus`, `:627-631`). No memory or disk is compared.

## Places looked at and not reported

- `nfs3/WriteManager.java:90-97`, `nfs3/OpenFileCtx.java:190-192, 939-957` — `nfs.stream.timeout` (default 10 min, min clamp `DFS_NFS_STREAM_TIMEOUT_MIN_DEFAULT` 10 s): a time limit for closing idle streams; it frees memory indirectly but caps time, not memory/disk.
- `nfs3/OpenFileCtxCache.java:104-106` — `DFS_NFS_STREAM_TIMEOUT_MIN_DEFAULT` as minimum idle time of an eviction victim; time rule, covered under entry 1's mechanism.
- `nfs3/OpenFileCtxCache.java:240, 256-261` — `StreamMonitor` 5 s rotation; time.
- `nfs3/RpcProgramNfs3.java:200-215, 232-245` — `nfs.dump.dir` / `nfs.file.dump`: the directory is cleared and created, but no size limit exists on it; no constraint to report (the doc says "make sure the directory has enough space", `hdfs-default.xml:2286-2287`).
- `nfs3/RpcProgramNfs3.java:1921-1930` — `dfs.max.objects` read and reported in FSSTAT as file-count limits; a NameNode object count, only advertised, not enforced here.
- `nfs3/RpcProgramNfs3.java:1910-1912` — FSSTAT reports HDFS capacity/remaining from `getDiskStatus`; reporting only, no comparison.
- `nfs3/RpcProgramNfs3.java:192-195, 994-995` — `dfs.replication`, `dfs.blocksize` passed to `create`: file properties, not caps on usage.
- `nfs3/RpcProgramNfs3.java:1662, 1820` — READDIR/READDIRPLUS entry counts bounded by client-supplied counts and the NameNode listing; no Hadoop constraint (see entry 7).
- `nfs3/RpcProgramNfs3.java:2061-2062` — `HdfsServerConstants.MAX_PATH_LENGTH` advertised in PATHCONF; path length, not memory/disk.
- `nfs3/Nfs3Utils.java:103-105` — `getDirSize` synthesizes a directory size (32 bytes per child) for attributes; not a limit.
- `nfs3/Nfs3Metrics.java:77-108` — quantile metrics sized by `nfs.metrics.percentiles.intervals` count; a handful of objects.
- `nfs3/PrivilegedNfsGatewayStarter.java:457-463` — `nfs.registration.port` range check; a port.
- `nfs3/Nfs3HttpServer.java`, `nfs3/Nfs3.java`, `nfs3/OffsetRange.java` — no capacity logic.

## Sources read

- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/AsyncDataService.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3HttpServer.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Metrics.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OffsetRange.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtx.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/OpenFileCtxCache.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/PrivilegedNfsGatewayStarter.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteCtx.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/WriteManager.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java`
- `hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java` (deprecation table)
- `hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml` (NFS section, lines 2270-2320)
- `hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md` (dump dir and transfer-size passages)
- `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/common/HdfsServerConstants.java` (line 54)
- `hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCallCache.java`
- `hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java` (frame decoder)
- `hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java` (grep)
- `hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Constant.java` (NFSPROC3 idempotency)
- `hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/WRITE3Request.java` (`deserialize`)
- `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java` (constructor, `create`, `append`)
- `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSOutputStream.java` (grep, buffer sizing)
- `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java` (positional read)
- `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSInputStream.java` (`validatePositionedReadArgs`)
- `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSDataInputStream.java` (positional read delegation)
- `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeysPublic.java` (line 291)
- `hadoop-common-project/hadoop-common/src/main/resources/core-default.xml` (`io.file.buffer.size`)
- Cited from general API knowledge, not fetched in this session: Guava `CacheBuilder.maximumSize` (https://guava.dev/releases/snapshot-jre/api/docs/com/google/common/cache/CacheBuilder.html#maximumSize(long)); JDK `ThreadPoolExecutor` queuing rules (https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ThreadPoolExecutor.html).
