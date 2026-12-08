# Hadoop: unauthenticated interfaces under the "reachable interfaces" rule (2026-12-07)

This is a read-only source analysis by one agent working as Jingsong. It applies the owner's rules of 2026-12-07 in
[`../../../../OOM-exp/README.md`](../../../../OOM-exp/README.md): "malicious users are in scope", "harm to others only" and
"reachable interfaces". The owner asked for two checks: the NameNode image-transfer servlet under `simple` auth, and any
other default-on unauthenticated Hadoop interface that delivers attacker bytes into a daemon's heap and is not a normal
client RPC. The question raised is item 4 of the earlier re-triage
([`retriage-2026-12-07-malicious-user.md`](retriage-2026-12-07-malicious-user.md), Notes).

**Advisory only.** I ran nothing on any node. I did not edit `phase1-oom-candidates.md` and did not commit. The rows in
§4 are proposals for phase 2 or the owner to copy. OC numbers were free when I checked at the end (last row OC-267).

**Source.** `systems/hadoop/source/` (3.4.2). Abbreviations:
- `hdfs/` = `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/`
- `hdfs-client/` = `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/`
- `common/` = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/`
- `hdfs-default.xml` = `hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml`
- `core-default.xml` = `hadoop-common-project/hadoop-common/src/main/resources/core-default.xml`

## Verdicts

| # | Interface (port) | Verdict | Row |
|---|---|---|---|
| A1 | NN `/imagetransfer` GET `getimage` / `getedit` / `getaliasmap` (9870) | **not** an OOM path: streams a file with one 4 KiB buffer (a data leak, not memory) | — |
| A2 | NN `/imagetransfer` PUT (checkpoint upload) (9870) | upload itself: **not** an OOM path (streams to disk with one 4 KiB buffer). **Positive candidate as a planted file:** the uploaded fsimage becomes the newest image and is parsed at the next NN start; its section headers carry counts that are allocated before any data (one ~100-byte file → `Requested array size exceeds VM limit`), so the NN cannot start | proposed **OC-268** |
| A3 | SecondaryNameNode loading the planted image | possible second arm, **unsure**: only where a 2NN runs (start-dfs.sh starts one; the OOM-exp layout does not) and only with a txid that lines up with a finalized edit segment | arm of OC-268 |
| A4 | JournalNode `/getJournal` (8480) and JN RPC (8485) | **not** in the default deployment (HA/QJM only); the servlet streams files like A1 | — |
| A5 | DataNode data-transfer port, op header of every op (9866) | **positive candidate:** the vint-prefixed protobuf op header has no size cap (up to 2 GiB − 1 per connection) and is parsed into the heap while it arrives, before any op runs; 4,096 xceivers | proposed **OC-269** |
| A6 | DataNode HTTP (9864), other NN servlets | not examined in depth; no candidate | — |

## 1. NameNode image-transfer servlet (`/imagetransfer`, port 9870)

### 1.1 Reachability at defaults

- **Registered on the NN HTTP server** as an internal servlet: `hdfs/server/namenode/NameNodeHttpServer.java:247-248`
  (`PATH_SPEC = "/imagetransfer"`, `ImageServlet.java:79`). `dfs.namenode.http-address` = `0.0.0.0:9870`,
  `dfs.http.policy` = `HTTP_ONLY` (`hdfs-default.xml:166-167`, `:197-198`).
- **No filter, no auth.** Internal servlets get no filters "except internal Kerberos filters"
  (`common/http/HttpServer2.java:1084-1096`), and in 3.4.2 the `requireAuth` argument is not used at all (`:1097-1123`).
  The default filter is `StaticUserWebFilter` (`core-default.xml:42-43`) and auth is `simple` (`:119-120`).
- **The requestor check is skipped under `simple`.** `validateRequest` calls `isValidRequestor` only when
  `UserGroupInformation.isSecurityEnabled()` (`ImageServlet.java:233-235`). So under `simple`,
  `isValidRequestor` (`:295-348`: NN, 2NN and other-NN principals, or HTTP admins) never runs, and
  `dfs.namenode.secondary.http-address` (`hdfs-default.xml:109-110`) plays no part.
- **The only other gate is the storage-info string**, and it is optional for GET and leaked for PUT. `validateRequest`
  compares `layoutVersion:namespaceID:cTime:clusterID` only if the request carries one (`:246-255`). A PUT must carry
  one (`PutImageParams`, `:731-734`), but a wrong one is answered with HTTP 403 whose reason text contains the NN's own
  string ("This namenode has storage info …", `:249-251`). One probe gives the attacker the right value. (It is also in
  the fsimage that an unauthenticated GET returns, and in `versionRequest` on the NN RPC port.)

**Level:** unauthenticated client (no user claim at all), any host that reaches port 9870.

### 1.2 GET paths (`getimage`, `getedit`, `getaliasmap`): not an OOM path

- `GetImageParams` (`ImageServlet.java:408-455`) accepts exactly one of `getimage=1&txid=<n|latest>` (`:418-435`),
  `getedit=1&startTxId=&endTxId=` (`:436-439`) and `getaliasmap=1` (`:442-448`).
- `getimage` serves `getHighestFsImageName()` or `getFsImage(txid)` (`:150-156`); `getedit` serves
  `findFinalizedEditsFile(start, end)`, which fails unless a finalized segment with exactly those bounds exists
  (`:172-173`). Both stream through `serveFile` → `TransferFsImage.copyFileToStream` with one
  `new byte[IO_FILE_BUFFER_SIZE]` (`TransferFsImage.java:358-361`; `io.file.buffer.size` = 4,096,
  `core-default.xml:867-868`), throttled at `dfs.image.transfer.bandwidthPerSec` = 50 MiB/s (`hdfs-default.xml:1523-1524`;
  `ImageServlet.java:210-213`, `:270-279`).
- A huge image, a huge range or many slow readers cost one 4 KiB buffer and one Jetty thread each; nothing is buffered
  per response. A slow reader blocks its Jetty thread on the socket; that is thread exhaustion, not heap.
- `getaliasmap` with the in-memory alias map off passes `null` to `InMemoryAliasMap.transferForBootstrap`
  (`ImageServlet.java:181-185`; `hdfs/server/aliasmap/InMemoryAliasMap.java:238-256`) and fails.
- **Not OOM, but for the owner:** any unauthenticated client can download the whole current fsimage (the namespace,
  and the delegation-token master keys in its SecretManager section).

### 1.3 PUT path (`putimage`): what runs, where the bytes go

`doPut` (`ImageServlet.java:537-702`), in order:
1. `PutImageParams` (`:722-735`): `txid`, `storageInfo`, `File-Length` (`Util.FILE_LENGTH`, `hdfs/server/common/Util.java:68`)
   and `imageFile` = any `NameNodeFile` name (default `IMAGE`). Only non-zero/non-empty is checked.
2. `validateRequest` (§1.1): no requestor check; the storage-info string must match (leaked).
3. **HA state** (`:575-586`): must be ACTIVE or OBSERVER. A non-HA NN is always ACTIVE
   (`hdfs/server/namenode/NameNode.java:1189-1193`).
4. **Concurrency** (`:595-611`): rejects while an upload with an equal or higher txid is running.
5. **Recent-image check** (`:637-654`): only for `IMAGE`, and only if *both* fewer than
   `dfs.namenode.checkpoint.period` × 0.75 = 2,700 s have passed *and* `txid − lastCheckpointTxId` < 1,000,000
   (`hdfs-default.xml:1354-1355`, `:1365-1366`). A txid ≥ last + 10⁶ passes; `IMAGE_ROLLBACK` skips it.
6. **Existing file** (`:657-664`): rejects only a txid that already has an image.
7. **Receive** (`:666-672`) → `TransferFsImage.handleUploadImageRequest` (`TransferFsImage.java:129-146`) →
   `Util.receiveFile` (`Util.java:199-330`): writes `fsimage.ckpt_<txid>` in every image dir through one
   `new byte[IO_FILE_BUFFER_SIZE]` (`:265`), MD5 computed on the fly; the length is compared with `File-Length` only at
   the end (`:307-314`); an `X-MD5-Digest` header is optional (`:321-327`). **No heap proportional to the upload.**
8. **Install** (`:673-674`) → `FSImage.saveDigestAndRenameCheckpointImage` (`FSImage.java:1449-1476`): writes the `.md5`
   from the computed digest, renames to `fsimage_<txid>`, and sets `mostRecentCheckpointTxId` to the attacker's txid
   (`:1471-1472`).
9. **Purge** (`:682`) → `NNStorageRetentionManager.purgeOldStorage` (`NNStorageRetentionManager.java:113-…`): keeps the
   newest `dfs.namenode.num.checkpoints.retained` = 2 images (`hdfs-default.xml:1406-1407`) and purges older images and
   finalized edits below the second-newest image's txid minus 10⁶ (`:118-161`; `hdfs-default.xml:1416-1417`).

**The running NN never parses the uploaded file.** Nothing in `doPut` or the rename loads or validates its content
(the MD5 is of the bytes received). So the upload alone is not an OOM path: it is disk only, throttled at 50 MiB/s.

**Not OOM, but for the owner (integrity):** two uploads with large txids make the attacker's files the two newest
images, and step 9 then deletes the real fsimages and the finalized edit segments. An unauthenticated client can destroy
the namespace this way, or fill the name directory's disk (the length is unbounded until step 7 ends).

### 1.4 The OOM path: the planted image at the next NameNode start (proposed OC-268)

- **The planted image is the one loaded.** At startup `FSImage.loadFSImage` (`FSImage.java:671-775`) inspects `IMAGE`
  and `IMAGE_ROLLBACK` files and takes the newest txid first (`:682-688`). It selects edits from that txid + 1 up to
  `seen_txid` (`:710-719`); with the planted txid above `seen_txid` the gap check has nothing to check, so no error
  comes before the image load. The `.md5` matches (written from the upload), and it is compared only after the load
  anyway (`:966-977`). A failed load falls back to an older image only for an `Exception` (`:746`); an
  `OutOfMemoryError` propagates and the NN start fails.
- **The loader allocates from counts in the file before reading data.** `FSImageFormat.LoaderDelegator.load` checks the
  magic `HDFSIMG1` (`FSImageFormat.java:215-229`). `FSImageFormatProtobuf.Loader.loadInternal` reads the trailing
  `FileSummary` (`:358-369`; `FSImageUtil.loadSummary`, `FSImageUtil.java:53-81`: the summary length must fit inside the
  file, so this one allocation is data-bounded), needs the layout version to equal the software's (`:364-369`; known
  from the leaked storage info), sorts the attacker's section list (`:378-393`) and dispatches (`:425-470`). Then:
  - `SECRET_MANAGER`: `Lists.newArrayListWithCapacity(numKeys)` and `(numTokens)` straight from the section header
    (`FSImageFormatProtobuf.java:531-538`). `numKeys` = 2³¹ − 1 → `new Object[2147483647]` → `Requested array size
    exceeds VM limit` at any heap; `numKeys` ≈ heap/4 → `Java heap space`.
  - `CACHE_MANAGER`: the same for `numPools` / `numDirectives` (`:552-559`); erasure-coding policies (`:576`).
  - `STRING_TABLE`: `SerialNumberManager.newStringTable(numEntry, …)` → `new HashMap<>(numEntry)`
    (`:520-528`; `SerialNumberManager.java:119-134`); the table (up to 2³⁰ slots, 4–8 GiB) is allocated at the first
    `put`, i.e. after one 3-byte entry.
  - A valid but large image is the data-proportional arm (protobuf inodes are ~10× smaller on disk than in the heap),
    but it needs gigabytes uploaded at 50 MiB/s; the count arm needs about 100 bytes.
- **Endpoint:** the NN fails to start with an OOM, at every start until an operator removes the file. The holder is a
  single refused allocation (owner ruling 2026-12-06, U3) in the shared NameNode. Every HDFS user loses service.
- **Trigger timing:** the OOM fires at the next NN start, not at upload. Any restart counts: an operator's, or a crash
  caused by another case. A Cassandra precedent exists for a restart-time endpoint (commit-log replay cases). **Owner
  call:** whether an OOM that lands only at the next start counts; if not, this row is `skipped` and §1.3's integrity
  note is the finding.
- **Scope:** fsimage is in the README's "stays out unless the interface lets the attacker supply it" list. This
  interface does supply it, so it is in scope under the reachable-interfaces rule.
- **Duplicates:** none. It is not OC-139…144 (edit logs, still operator-side), and not U3 (an RPC token blob). It has
  the U3 / B19 T2 shape: a declared count allocated before the data.

### 1.5 SecondaryNameNode arm (unsure)

- The 2NN registers the same servlet (`SecondaryNameNode.java:496-497`), but its PUT fails because the 2NN context has no
  NameNode for the state check (`ImageServlet.java:575-576` → `NameNodeHttpServer.java:294-295`).
- A running 2NN does load images: `doCheckpoint` (`SecondaryNameNode.java:525-597`) takes `sig.mostRecentCheckpointTxId`
  from the NN (now the attacker's txid, `FSImage.java:1471-1472`), asks for edits from txid + 1 (`:555-556`) and, if the
  first finalized segment starts exactly there (`:397-406`), downloads and merges that image (`:417-426`, `:559-563`).
  So the 2NN parses the planted image only if the attacker picks txid = (start of a finalized segment) − 1, usually via
  `IMAGE_ROLLBACK` to avoid the recent-image check. In-progress segment names are visible in the NN's JMX
  (`NameJournalStatus`); I did not confirm that path.
- `start-dfs.sh` starts a 2NN by default (`hadoop-hdfs-project/hadoop-hdfs/src/main/bin/start-dfs.sh:117-132`), but the
  OOM-exp layout starts daemons one by one without a 2NN ([`node-requirements.md`](../../../../OOM-exp/hadoop/node-requirements.md),
  "Layout"). Keep it as an optional arm.

### 1.6 JournalNode endpoints: not in the default deployment

- JNs run only with QJM (HA). `GetJournalEditServlet` checks the requestor only under security
  (`hdfs/qjournal/server/GetJournalEditServlet.java:135-146`, check at `:138-139`), then checks the storage info
  (`:149-…`, `:203`) and streams a finalized segment with `copyFileToStream` (`:232`): same as A1, no heap per byte.
- JN RPC (8485, `journal()` and the epoch calls) would also accept any caller under `simple`, but this is an HA-only
  daemon, and the rule keeps edit logs out unless an interface supplies them. Not pursued.

## 2. DataNode data-transfer op header (port 9866): proposed OC-269

- **Reachable without credentials.** `dfs.datanode.address` = `0.0.0.0:9866` (`hdfs-default.xml:125-126`);
  `dfs.block.access.token.enable` = false (`:634-635`). Under `simple` with no data-transfer encryption,
  `SaslDataTransferServer.receive` returns the plain streams (`hdfs/protocol/datatransfer/sasl/SaslDataTransferServer.java:117-126`).
- **Path.** `DataXceiver.run` wraps the socket (`hdfs/server/datanode/DataXceiver.java:236-241`), sets the read timeout to
  `dfs.client.socket-timeout` = 60 s for the first op (`:266-271`; `hdfs-default.xml:4624-4625`), reads the version and op
  (`Receiver.java:71-79`) and calls `processOp` (`DataXceiver.java:293`). Every op starts with
  `OpXxxProto.parseFrom(vintPrefixed(in))` (`Receiver.java:151` READ_BLOCK, `:171` WRITE_BLOCK, `:204`, `:229`, `:248`,
  `:262`, `:275`, `:292`, `:305`, `:320`).
- **No size bound.** `PBHelperClient.vintPrefixed` reads a varint length and wraps the stream in a `LimitInputStream`
  of that length (`hdfs-client/protocolPB/PBHelperClient.java:525-536`); nothing caps it below 2³¹ − 1. The protobuf
  runtime is the shaded 3.25 (`hadoop-project/pom.xml:96-100`, thirdparty 1.4.0). In its `CodedInputStream`,
  `DEFAULT_SIZE_LIMIT` = `Integer.MAX_VALUE` and large `bytes`/`string` fields are read in 4 KiB chunks
  (`readRawBytesSlowPathRemainingChunks`), checked with `javap` on
  `~/.m2/…/hadoop-shaded-protobuf_3_25-1.4.0.jar`. So the heap grows with the bytes actually received, not with the
  declared length, and nothing is freed until the message completes or the read times out.
- **Holder:** the partially parsed op header in each `DataXceiver` thread: chunk list of one huge `clientName` or
  token field (≈ 1 B of heap per byte sent; ×2 at the final copy), or unknown fields kept in the message's
  `UnknownFieldSet` (many small unknown varints: estimated several bytes of heap per wire byte; not measured).
- **Multiplicity:** up to `dfs.datanode.max.transfer.threads` = 4,096 concurrent xceivers (`hdfs-default.xml:1651-1652`;
  `DataXceiverServer.java:189-191`, refusal at `:246-249`), each up to 2 GiB − 1. The attacker keeps a connection alive
  by sending at least one byte per 60 s and never completing the header.
- **Size:** heap held = bytes in flight. A DataNode at a 2 GiB arm heap needs about 2 GB sent (less with unknown-field
  amplification), e.g. 16 connections × 128 MiB, then a trickle. It is data-proportional, like C1's stalled IPC frame,
  but with no per-connection cap at all (C1 is bounded by `ipc.maximum.data.length` = 128 MiB per frame).
- **Level:** unauthenticated client, any host that reaches port 9866 (every HDFS client needs that anyway).
- **Duplicates:** not C5 / OC-33 (the per-pipeline `PacketReceiver` buffer of a WRITE_BLOCK, bounded at 16 MiB, after
  the header), not OC-40/41 (idle xceiver threads), not C1 (NN IPC). No row cites `vintPrefixed` or `Receiver.java`.
- **Uncertain:** that the DN keeps the parser's chunks while the read blocks (it should: parsing is synchronous in the
  xceiver thread); whether a large heap (JVM default) makes the byte volume impractical; the unknown-field amplification.

## 3. Other default-on interfaces (brief)

- **DataNode HTTP (9864):** netty with `HttpRequestDecoder` (`hdfs/server/datanode/web/DatanodeHttpServer.java:158`,
  `:216`) in front of WebHDFS, which streams to a normal DFS write. Not examined further; no candidate.
- **NN HTTP, other servlets:** WebHDFS is the normal client REST; `/jmx`, `/conf`, `/stacks`, `/logLevel` and `/fsck`
  carry no attacker body into the heap. Not examined further.
- **NN / RM / NM IPC:** normal client RPC, covered by C1. **Shuffle:** B8 / B10. **JHS REST:** OC-22.

## 4. Proposed rows (do not add without phase 2 / owner)

Format as in [`../phase1-oom-candidates.md`](../phase1-oom-candidates.md). Next free numbers when checked: OC-268, OC-269.

```
| OC-268 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | NameNode fsimage loader at startup, fed by an unauthenticated upload: under `simple` auth the NN's `/imagetransfer` PUT (port 9870) skips its requestor check (`ImageServlet.java:233-235`), and its storage-info gate is leaked in its own 403 text (`:249-251`); a txid ≥ last checkpoint + 10⁶ passes the recent-image check (`:637-654`), and the file is installed as the newest `fsimage_<txid>` with a matching `.md5` (`FSImage.java:1449-1472`). The running NN never parses it, but the next start loads the newest image first (`FSImage.java:682-688`) and the protobuf loader allocates from section-header counts before any data: `SECRET_MANAGER` `newArrayListWithCapacity(numKeys)` (`FSImageFormatProtobuf.java:531-538`), `CACHE_MANAGER` (`:552-559`), `STRING_TABLE` `new HashMap<>(numEntry)` (`:520-528`; `SerialNumberManager.java:131-134`). A ~100-byte file with `numKeys` = 2³¹−1 → `Requested array size exceeds VM limit` at any heap; the OOM is an Error, so no fallback to an older image (`FSImage.java:746`) and the NN fails at every start until the file is removed. Unauthenticated client on 9870. Owner call: an OOM that lands at the next start. Optional arm: a running 2NN loads the same image if the txid aligns with an edit segment (`SecondaryNameNode.java:397-426`). [details](runs/interfaces-2026-12-07.md#14-the-oom-path-the-planted-image-at-the-next-namenode-start-proposed-oc-268) | — | open |
| OC-269 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | DataNode op-header parse with no size cap: every data-transfer op begins with `OpXxxProto.parseFrom(vintPrefixed(in))` (`Receiver.java:151`, `:171`, …), where the varint length (up to 2³¹−1) only wraps a `LimitInputStream` (`PBHelperClient.java:525-536`); the shaded protobuf 3.25 has no default size limit and reads big fields in 4 KiB chunks, so the xceiver thread holds every byte of a never-finished header (a huge `clientName`/token field, or many unknown fields). No block token or SASL under `simple` (`SaslDataTransferServer.java:117-126`), 60 s read timeout per read (`DataXceiver.java:266-271`), up to 4,096 xceivers (`DataXceiverServer.java:246-249`) × up to 2 GiB each: heap held = bytes sent, e.g. 16 trickled connections × 128 MiB fill a 2 GiB DN. Unauthenticated client on 9866. Not C5 (post-header packet buffer, 16 MiB cap), not C1 (NN IPC, 128 MiB cap). [details](runs/interfaces-2026-12-07.md#2-datanode-data-transfer-op-header-port-9866-proposed-oc-269) | — | open |
```

## 5. What needs a node test

1. **OC-268, upload:** `curl -X PUT` with a wrong `storageInfo` (read the 403 reason), then with the right one,
   `txid` = last + 10⁶, `imageFile=IMAGE`, `File-Length` = body size; expect `fsimage_<txid>` and its `.md5` in the name dir.
2. **OC-268, load:** a hand-built image (`HDFSIMG1`, one `SECRET_MANAGER` section with `numKeys` = 2³¹−1, a `FileSummary`
   with the current layout version and on-disk version 1); restart the NN; expect the OOM in `loadSecretManagerSection`.
   A `Java heap space` arm with `numKeys` ≈ heap/4. Owner ruling on the restart-time endpoint first.
3. **OC-268, 2NN arm:** only if the owner wants it; needs a 2NN in the layout and a txid aligned with a segment start.
4. **OC-269:** N connections each sending version + `READ_BLOCK` + a varint length of 2 GiB − 1, then K bytes of a
   `clientName` field, then one byte per 30 s; heap histogram of the DN; then the unknown-field variant.
