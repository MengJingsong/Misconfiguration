# B9 — dfs.namenode.fs-limits.max-blocks-per-file: a `concat`-built file of 2^20 one-byte blocks makes every NameNode `getBlockLocations` / located listing of it build the whole block list (≈ 1.3 GiB of heap per call, ×10 handlers)  <!-- file: hadoop/cases/dfs.namenode.fs-limits.max-blocks-per-file--concat-file-whole-located-blocks-per-call/dfs.namenode.fs-limits.max-blocks-per-file--concat-file-whole-located-blocks-per-call.md -->

| Field | Value |
|---|---|
| Case ID | `B9` = `hadoop:B9` (B = bypass case; README "ID prefixes"; 9 = wave-1 triage rank) |
| From | `hadoop:OC-141` of the phase 1 OOM candidate list (triage rank 9 of 2026-12-03); no duplicates (triage: "single") |
| Phase-1 case file | [`MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous.md) (Jingsong, order 35; OC-141 came from its stage-5 autonomous draft, not from its constraint) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-141/`) |
| Stage 2 (verify) | OOM-agent stage-2 session working as Jingsong, 2026-12-06 23:56 – 2026-12-07 06:16 MST, node `pc99` (§3) |
| Verdict | **true positive** (`verified-OOM · deployment`; heap boundary (16, 30.0] GiB for N = 2^20) |
| Client type | malicious — 2^20 one-byte files concatenated into one file, then getBlockLocations in a closed loop on 10 raw sockets; also honest readers of such a file trigger it, but the build is deliberate (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive**, `verified-OOM · deployment` (§4). At defaults an ordinary user concat-built a
  1,048,576-block file (no limit error); 10 closed-loop whole-file `getBlockLocations` callers ran the NameNode out of heap
  (caught IPC-handler OOM) in 26–29 s at 2 GiB (3/3; one run ended in the NameNode's exit via an IPC Reader OOM), 57 s at
  4 GiB, 134 s at 8 GiB, 230 s at 16 GiB; none in 20 min at the JVM-default 30.0 GiB (boundary (16, 30.0] GiB). Live per
  call 1.40 GB (s = 1,338 B/block); D1 0.89–0.97 of the live heap; n₁(2 GiB) = 100,000 blocks. Controls CA (legal
  10,000-block file) and CA2 (70,000 blocks per call) 0/3 OOM each; I1 (per-call build capped at 10,000) 0/3 OOM with the
  stock reader still reading the whole file; I2 (concat checks the limit) refuses the build. Service stayed lost after
  the attacker stopped (queued calls of closed connections keep building).
- **Hypothesis under test (stage 1):** `dfs.namenode.fs-limits.max-blocks-per-file` (10,000) is the NameNode's bound on blocks
  per file, and with it on every per-file located-block response: it is checked only when a writer asks for a new block
  (`FSDirWriteFileOp.java:183-188`). `concat` moves the blocks of any number of closed, non-empty files of the same directory
  into a target with no block-count check (`FSDirConcatOp.java:114-182`, `INodeFile.java:691-708`), so a user who may write
  one directory can build a file of N ≫ 10,000 one-byte blocks with the stock client (`hadoop fs -concat`). Every
  `getBlockLocations(src, 0, len)` on that file (the stock client's `open()` asks for 10 × 128 MiB = 1.34 GB of range,
  `DfsClientConf.java:236-237`, i.e. every block of a 1-byte-block file) and every located listing of its directory (the
  `dfs.ls.limit` location budget is checked only before the *next* file, `FSDirStatAndListingOp.java:251-283`) then builds a
  `LocatedBlock` for **every** block (`BlockManager.java:1594-1601`, `newLocatedBlocks(Integer.MAX_VALUE)`; loop
  `:1448-1455`), converts all of them to a protobuf tree (`PBHelperClient.java:1002-1052`, `:2268-2289`) and serializes it into
  one `byte[]` (`Server.java:3593`). Live peak per call ≈ 1.34 kB per block (0.62 kB of `LocatedBlock` objects + 0.72 kB of
  protobuf, both live during the conversion; then 0.72 kB + 0.31 kB serialized), i.e. **≈ 1.3 GiB per call at
  N = 2^20 = 1,048,576 blocks**, against ≈ 13 MB for a file at the 10,000-block contract. Nothing bounds the per-call size;
  the 10 default handlers (`dfs.namenode.handler.count`) run 10 such calls at once.
- **Predicted endpoint:** `java.lang.OutOfMemoryError` (Java heap space or GC overhead limit exceeded) first thrown in an
  `IPC Server handler N on default port 8020` thread while it builds or serializes a whole-file response, **caught** by
  `RpcCall.run` (`Server.java:1246-1249`) or `setupResponse` (`:3528-3539`); the NameNode is predicted to stay up and lose
  service while the attacker keeps calling, and to recover when it stops (the memory is per call, not retained). With 10
  concurrent whole-file calls (n = N) the endpoint is predicted at 2, 4 and 8 GiB (per-call size at the first OOM n₁ ≈
  97k–174k, 207k–357k, 427k–725k blocks), uncertain at 16 GiB (n₁ ≈ 0.87M–1.46M) and **not** at the JVM-default ≈ 30 GiB
  heap (n₁ ≈ 1.64M–2.75M > N): the handler count caps the multiplicity. A process exit is possible if a non-handler thread
  takes the error first (IPC Reader → `ExitUtil.terminate(1)`, C1's path).
- **Root cause claimed:** **bypass** of a count control by a path it was never applied to: the per-file block limit
  (HDFS-4305, lowered to 10,000 by HDFS-5517 because "an individual file with 10s of thousands of blocks can cause problems")
  is enforced in `addBlock` only, and the read side trusts it (it builds whole-file responses unconditionally). The listing
  location budget added against this response family (HDFS-5788, "to lower the risk of a DoS") admits one whole file by
  design. Interpretation: suspected implementation defect (missing check on `concat`); the enabler is known open upstream
  (HDFS-15392, 2020, performance only, no fix; §1.4).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-06)

> | OC-141 | 2026-11-25 | `MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous` | autonomous | NameNode LocatedBlocks/response for listLocatedStatus/getFileInfo/getBlockLocations of a concat-built N-block file [details](runs/p1-hadoop-2026-11-24.md#oc-141) | — | open |

Details (`runs/p1-hadoop-2026-11-24.md#oc-141`), in short: `createFileStatus` asks `createLocatedBlocks` for 0..size
(`FSDirStatAndListingOp.java:447-454`); the builder is `newLocatedBlocks(Integer.MAX_VALUE)` (`BlockManager.java:1589`) and the
loop covers every block (`:1427-1458`); the `dfs.ls.limit` location budget is checked only before the next file
(`FSDirStatAndListingOp.java:251-283`); each `LocatedBlock` copies the `DatanodeInfo` per replica
(`DatanodeInfoWithStorage.java:30-36`): "about 1-2 KB per block including the protobuf response, so at N = 1 M about 1-2 GB per
call and about 10-20 GB with the default 10 handlers busy. Normally capped near 10-20 MB by max-blocks-per-file, which concat
bypasses. Triggered by FileInputFormat listing at job submission." The client's 128 MiB response limit "does not help, because
the NameNode has already built the response."

Triage (`runs/triage-2026-12-03.md`, rank 9): "default-reachable: yes (concat bypasses `max-blocks-per-file`, which is enforced
only in `addBlock`)"; single node (one DN, replication 1); daemon NN; lowest 3-b level "any user name"; "about 1–2 KB per block
per call, so 100–200 MB at N = 100k and 1–2 GB at N = 1M; 10 handlers multiply it … about 0.5–1 h to build 100k one-byte files
and concat them, then concurrent listings, optionally with non-reading clients (OC-28)". Overlaps: "OC-140 and OC-146 (same
enabler)". Notes 3: "`concat` bypasses `max-blocks-per-file` … It is the enabler of OC-140, OC-141, OC-145, OC-146 and OC-148."

**Checked against the source (§2.1), corrections and additions to the row:**
- **Line numbers.** The builder is created at `BlockManager.java:1594-1595` (`providedStorageMap.newLocatedBlocks(Integer.MAX_VALUE)`,
  which returns a plain `LocatedBlockBuilder` when PROVIDED storage is off, `ProvidedStorageMap.java:167-171`); the row's `:1589`
  is the method header region. `createFileStatus`'s call is at `FSDirStatAndListingOp.java:452-454`.
- **Per-block size, split by lifetime.** ≈ 0.62 kB of `LocatedBlock` objects (not 0.8 kB: `ExtendedBlock` references the live
  `BlockInfo` instead of copying it, `ExtendedBlock.java:45-48`; the DataNode's strings are shared) + ≈ 0.72 kB of protobuf
  (`LocatedBlockProto` with its lists, `DatanodeInfoProto`, `DatanodeIDProto`, `ExtendedBlockProto`, `TokenProto`) + ≈ 0.31 kB
  serialized. Two copies per replica are fresh on every call: `DatanodeID`'s copy constructor builds a new `xferAddr` string and
  a new `ByteString` of the 36-character DataNode UUID (`DatanodeID.java:67-80`, `:106-118`, `:120-125`, `:132-139`). Peak live ≈ 1.34 kB
  per block per call (§2.4) — inside the row's 1–2 kB.
- **The stock read path triggers it too**, not only listings: `DFSClient.open` asks for `dfs.client.read.prefetch.size`
  (unset → 10 × `dfs.blocksize` = 1,342,177,280 B, `DfsClientConf.java:236-237`), which covers every block of a file of
  1-byte blocks. On the client side the reply then exceeds `ipc.maximum.response.length` (128 MiB, `Client.java:1937-1940`) and
  the read fails — after the NameNode has built it. So `hadoop fs -cat` of the file is a trigger, and an honest reader cannot
  read the file.
- **Build cost.** Each block is one 1-byte file written through a DataNode pipeline (`dfs.namenode.fs-limits.min-block-size`
  = 1 MiB stops tiny *block sizes*, not tiny *blocks*; `hdfs-default.xml:475-481`); the build is ≈ 2^20 one-byte writes, estimated
  0.3–1.5 h on one node with a parallel stock-client builder (§2.5), not 0.5–1 h per 100k.

### 1.2 What this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-141` | whole-file `LocatedBlocks` + protobuf + serialized response per call on a concat-built N-block file; `getBlockLocations`, `listLocatedStatus`, `getFileInfo` with locations | **yes** (primary: `getBlockLocations(src, 0, n)` on port 8020; supporting arms L = located listing, ST = stock `open()`; `getLocatedFileInfo` shares `createFileStatus` and is shown by code only) |
| `OC-140` | async edit queue holding whole-file block-list copies after `append` on a concat-built file | **no**: same enabler, different holder (`editPendingQ`), needs `append` + `fsync` load |
| `OC-146` | edit-log `TxnBuffer`s that keep the size of one huge `OP_CONCAT_DELETE` | **no**: same enabler, different holder. This design keeps every concat op small (10,000 short paths ≈ 0.3 MB) so it does not stray into OC-146 |
| `OC-145` (U2) | per-handler audit `StringBuilder` of the concat source list | **no**; the build's successful concats leave ≤ 1 MB per handler in it (recorded, §2.2 D7) |
| `OC-28` (U6) | per-connection `responseQueue` of a non-reading client | **no** (main design reads every response); optional stacked arm S-def only (§2.8) |

Stage 1 changes no Status in the repository; the filing session marks `OC-141` `picked: B9`.

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous` (constraint `FSEditLogOp.AddCloseOp.MAX_BLOCKS` = 64 Mi,
  check `FSEditLogOp.java:695`, edit-log decoding). Estimate `positive`; its A1/A3(7) name `dfs.namenode.fs-limits.max-blocks-per-file`
  as the write-path bound that keeps legitimate ops far from `MAX_BLOCKS` ("files are capped at 10,000 blocks on write"). OC-140
  and OC-141 came from the stage-5 autonomous draft of this order, which found that `concat` is a write path that skips it.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous.md`, 2026-11-25,
  `pc72`): **true positive** (caps) on both tiers, for the edit-decode allocation (`16 + 4N` bytes up to 64 Mi, clean rejection
  above). It did not build a concat file, call `getBlockLocations` or measure any response. **No prior measurement of this
  holder.** One useful prior: the cluster tier ran a NameNode on these nodes from a crafted name directory, so a restored name
  directory (this design's golden state, §2.5) is a known-good procedure.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06 (19:05–19:18 UTC), public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON in `jira/` here
(`q1.json`–`q15.json`, issue files `<KEY>.json`; also `~/writeup-hadoop/oom/OC-141/jira/`); query script `scripts/jq.sh`
(wraps the JQL in parentheses after `P AND`). The first runs of q5, q9 and q13 failed on reserved JQL words (`limit`, `file`,
`size`); the saved files are the quoted reruns.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "\"max-blocks-per-file\""` | 5 | **HDFS-15392**, HDFS-4305, HDFS-5517, HDFS-5463 (dup of 4305); YARN-3561 off point |
| q2 | `text ~ "maxBlocksPerFile"` | 1 | HDFS-5463 |
| q3 | `summary ~ concat AND (text ~ "blocks per file" OR "number of blocks" OR "block count")` | 3 | **HDFS-15392**, **HDFS-15401**; HDFS-14519 (quota) off point |
| q4 | `text ~ concat AND (text ~ OutOfMemoryError OR OOM)` | 5 | none (audit logging, edit-log toleration, PROVIDED, inode map, block-report encoding) |
| q5 | `summary ~ getBlockLocations AND summary ~ (memory/OOM/large/heap/"limit"/huge)` | 0 | — |
| q6 | `text ~ "createLocatedBlocks"` | 30 | none on memory (corrupt-replica NPE/AIOOBE fixes, EC); HDFS-17860 (NPE after concat + restart in a test harness, open) related |
| q7 | `text ~ "LocatedBlocks" AND (OutOfMemoryError/OOM/heap/memory)` | 9 | client-side: MAPREDUCE-7241, MAPREDUCE-5603 — related |
| q8 | `text ~ "\"dfs.ls.limit\""` | 6 | **HDFS-5788** (location budget); HDFS-985, HDFS-16081 related |
| q9 | `summary ~ "\"file\"" AND summary ~ blocks AND summary ~ (many/large/huge/millions)` | 4 | **HDFS-15400**, **HDFS-15401**; HDFS-9303, HDFS-7480 off point |
| q10 | `text ~ "\"ipc.maximum.response.length\""` | 2 | HDFS-12594 (snapshot diff over the client limit) related |
| q11 | `project = HDFS AND ("large number of blocks"/"too many blocks") AND NameNode AND (OOM/OutOfMemoryError/heap)` | 4 | none (namespace memory designs: HDFS-6658, HDFS-9260, HDFS-6088 won't fix) |
| q12 | `summary ~ listLocatedStatus OR summary ~ "\"located status\""` | 23 | HDFS-5788; MAPREDUCE-6219 (client memory) related; rest connectors |
| q13 | `summary ~ (response/responses) AND summary ~ (NameNode/RPC) AND summary ~ (large/huge/"size")` | 6 | HADOOP-7158, HADOOP-4802, HADOOP-9224 related (RPC response size), none on this holder |
| q14 | `summary ~ concat AND summary ~ (DoS/"denial of service"/abuse/malicious/small)` | 1 | **HDFS-15392** |
| q15 | `text ~ "\"HDFS-15392\"" OR "\"HDFS-15401\"" OR "\"HDFS-5788\""` | 3 | HDFS-15400, HDFS-15401, HDFS-5788 (no other issue links them) |

Closest issues, read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match (stage-3-a scale) |
|---|---|---|---|
| **HDFS-15392** "DistrbutedFileSystem#concat api can create large number of small blocks" (2020-06-05) | **Open**, unresolved, no patch | "If the api is repeatedly used on small files it can create large number of small blocks in the target file." Wei-Chiu Chuang: "A file with lots of blocks is known to slow down … we reduced the default max limit"; suggests a warning in fsck and in the NN log "when concate()/append() finds the file has more than a certain number of blocks". | **same enabler** (concat makes files past the per-file block limit), performance only; no memory, response or OOM. Stage-1 reading: **partial** (stage 3-a decides); state **open** |
| HDFS-15401 / HDFS-15400 (2020-06-09) | Open, no patch | NN log / fsck warning for files with many blocks (from HDFS-15392's comment) | related: proposals for warnings, not bounds |
| HDFS-4305 "Add a configurable limit on number of blocks per file, and min block size" (2012) | Fixed 2.1.0-beta | Introduced `max-blocks-per-file` (then 1M) and `min-block-size` after "a user … created a single file with hundreds of thousands of blocks" (edit-log op size, "efficiency issues in the NN"); check placed in block allocation only | related: origin of the control and of its one enforcement point |
| HDFS-5517 "Lower the default maximum number of blocks per file" (2013) | Fixed 3.0.0-alpha2 | "an individual file with 10s of thousands of blocks can cause problems"; default 1M → 10,000 | related: sets the contract this design bypasses |
| HDFS-5788 "listLocatedStatus response can be very large" (2014) | Fixed 2.3.0 | Added the location budget: "This can chew up very large amounts of memory in the NN if lots of clients try to do this simultaneously"; Daryn Sharp: ~6–7k tasks' 1 MB responses bloated the heap "by over 8G … NN was unresponsive for up to 5m"; Nathan Roberts: "always returning only whole entries, so we could send more than this number of locations … lower the risk of a DoS" | **related**: same response family and the same NN-memory concern; its contract admits one whole file, which the per-file limit was trusted to bound |
| HADOOP-8942 "Thundering herd of RPCs with large responses leads to OOM" (2012) | Open | no flow control between handlers and the Responder | related (U6's holder) |
| HDFS-5463 | Duplicate of HDFS-4305 | "no limit to number of blocks user can write to a file" | related |
| HDFS-17860 "NPE in BlocksMap After NameNode Concat and Restart" (2025) | Open, PR #8202 | NPE in `BlocksMap.numNodes()` from `getBlockLocations` on a concat-built file after a restart inside one test JVM (`BlocksMap.close()` sets `blocks = null`) | related; relevant only as a risk for the golden-state restart (R0 checks it, §2.5) |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` of 2026-12-06): commits touching
`FSDirConcatOp`, `FSDirWriteFileOp`, `FSDirStatAndListingOp`, `LocatedBlockBuilder`, `LocatedBlock` are HDFS-17896 (move
`logAllocatedBlock` out of the lock) and fine-grained-lock refactors (HDFS-17388, -17414, -17691); `BlockManager` changes after
3.4.2 (HDFS-17990, -17931, -17905, -17906, FGL) do not touch `createLocatedBlocks`. Trunk still has no block-count check in
`FSDirConcatOp` (source checks at `:153`, the same "empty or under construction" test) and still builds
`newLocatedBlocks(Integer.MAX_VALUE)` (`BlockManager.java:1606`); the only `maxBlocksPerFile` check is still in
`FSDirWriteFileOp` (`:185`). Commit-message search (`--grep` concat / blocks per file) finds HDFS-4305 (`ce7e5565f41`), HDFS-5517
(`7226a71b1f6`) and concat fixes unrelated to block counts. **No fix after 3.4.2.**

Documented? `dfs.namenode.fs-limits.max-blocks-per-file` (`hdfs-default.xml:485-490`): "Maximum number of blocks per file,
enforced by the Namenode on write. This prevents the creation of extremely large files which can degrade performance." — it says
"on write" and "performance"; nothing says `concat` can exceed it or warns about NameNode memory. `dfs.ls.limit`
(`:5113-5118`) speaks of files printed by ls. Not `documented`.

**Stage-1 prior-art verdict:** **known-open (partial: HDFS-15392)** — the enabler (concat creating a file with many small
blocks past the per-file limit) is open since 2020 with no patch, reported as a performance problem; no issue reports the
per-call whole-file `LocatedBlocks` response or a NameNode OOM from it. HDFS-5788 (fixed) bounds the listing family except for one
whole file. Not known-fixed, so picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — a count control applied on one write path only**; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "a path that skips the check" with a protected matched payload, [`combo-playbook.md`](../../../combo-playbook.md) "multiplicity" for the 10 handlers)

Paths below are under `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/` (`server/namenode/…`,
`server/blockmanagement/…`) or `hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/` (`protocol/…`,
`protocolPB/…`) at 3.4.2; `Server.java` is `hadoop-common/…/ipc/Server.java`.

1. **The control and its only check.** `maxBlocksPerFile` = `dfs.namenode.fs-limits.max-blocks-per-file` = 10,000
   (`DFSConfigKeys.java:625-626`, `hdfs-default.xml:485-490`, read at `FSNamesystem.java:970-971`). It is compared once, in
   `validateAddBlock` (`FSDirWriteFileOp.java:183-188`: "File has reached the limit on maximum number of blocks"), i.e. when a
   writer asks for another block. `append(NEW_BLOCK)` also goes through `addBlock`. `min-block-size` (1 MiB) is checked at
   create and bounds the *preferred* block size, not the length of a block.
2. **The bypass: `concat`.** `FSNamesystem.concat` (`FSNamesystem.java:2292-2316`) → `FSDirConcatOp.concat` (`:51-77`). Source
   checks (`verifySrcFiles`, `:114-182`): same directory as the target (`:130-135`), not in a snapshot, not the target, **not
   under construction and not empty** (`:152-156`, `numBlocks() == 0`), preferred block size ≤ the target's, same EC policy,
   no duplicates. The target: not in an encryption zone, not under construction (`:99-112`). There is **no** check of the
   target's resulting block count. `unprotectedConcat` → `INodeFile.concatBlocks` (`INodeFile.java:691-708`) allocates
   `new BlockInfo[size + totalAddedBlocks]` and moves the sources' blocks; the sources are removed. The edit op
   (`logConcat`, `:76`) carries only paths. The stock shell exposes it: `hadoop fs -concat <target> <src> …`
   (`fs/shell/Concat.java`, registered as `-concat`). Permissions: WRITE on the target, READ on each source and WRITE on its
   parent (`:59-62`, `:122-126`) — a user's own directory (home directory, or a 1777 `/tmp`) suffices.
3. **One-byte blocks.** A file created with the default 128 MiB block size and 1 byte of data has one COMPLETE block of
   `numBytes` = 1. Repeating "write 10,000 one-byte files, concat them into the target" grows the target by 10,000 blocks per
   concat with no limit (each concat op is ≈ 10,000 short paths, far under `dfs.namenode.max.op.size` = 50 MiB,
   `hdfs-default.xml:5386`, and `FSEditLogOp.MAX_CONCAT_SRC` = 1 Mi, `FSEditLogOp.java:1250`). The target ends with N blocks
   and length N bytes.
4. **Whole-file response, unbounded.** `getBlockLocations(src, offset, length)` (`NameNodeRpcServer.java:788-797` →
   `FSNamesystem.getBlockLocations`, `FSNamesystem.java:2186-2259`) takes the FSNamesystem read lock (`:2195`) and calls
   `FSDirStatAndListingOp.getBlockLocations` (`:145-192`) → `BlockManager.createLocatedBlocks` (`BlockManager.java:1574-1624`).
   The builder is `newLocatedBlocks(Integer.MAX_VALUE)` (`:1594-1595`; `LocatedBlockBuilder.isBlockMax` is `size >= maxBlocks`,
   never true, `LocatedBlockBuilder.java:49-51`), and `createLocatedBlockList` (`:1427-1457`) adds one `LocatedBlock` per block
   while `curPos < offset + length` — with 1-byte blocks, `length` = n gives exactly n blocks (+ the separate `lastBlock`,
   `:1602-1615`). Per block `createLocatedBlock` (`:1487-1571`) counts replicas, allocates a `DatanodeStorageInfo[]`, an
   `ExtendedBlock` (`:1567`) and calls `BlockManager.newLocatedBlock` (`:5423-5431`) → `new LocatedBlock(…)`, whose `convert`
   creates a **new `DatanodeInfoWithStorage` per replica** (`LocatedBlock.java:127-140`) by copying the `DatanodeDescriptor`
   (`DatanodeInfoWithStorage.java:30-39`, `DatanodeInfo.java:93-111`, `DatanodeID.java:67-80`), including a fresh `xferAddr`
   string (`DatanodeID.java:132-139`) and a fresh `ByteString` of the DataNode UUID (`:71-80`, `:120-125`); each
   `LocatedBlock` also gets `new Token<>()` (`LocatedBlock.java:80`; `Token.java:96-101`). After the lock, `sortLocatedBlocks`
   (`FSNamesystem.java:2258`, `DatanodeManager.java:568-584`) walks every block. The NameNode applies no size limit: the client
   chose `length`. For the stock client `length` = `dfs.client.read.prefetch.size` = 10 × 128 MiB (`DfsClientConf.java:236-237`).
5. **The listing path is the same.** `getListing(src, startAfter, needLocation=true)` (`listLocatedStatus`, used by
   `FileInputFormat`) calls `createFileStatus` → `createLocatedBlocks(…, 0L, size, …)` for each file
   (`FSDirStatAndListingOp.java:447-454`); the location budget `dfs.ls.limit` (1000) is subtracted *after* a file is added and
   checked before the next (`:251-283`: "Once we hit lsLimit locations, stop. This helps to prevent excessively large response
   payloads."), so the first file is always whole.
6. **Conversion and serialization.** The translator keeps the `LocatedBlocks` while converting it
   (`ClientNamenodeProtocolServerSideTranslatorPB.java:464-479`) with `PBHelperClient.convert(LocatedBlocks)` (`:2268-2289`) →
   `convertLocatedBlocks2` → `convertLocatedBlock` per block (`:1002-1052`): a `LocatedBlockProto` with lists for locations,
   `isCached`, storage types and storage IDs, an `ExtendedBlockProto` (`:321-329`), a `TokenProto` (`ShadedProtobufHelper.java:142-149`)
   and one `DatanodeInfoProto` + `DatanodeIDProto` per replica (`:350-406`). `RpcCall.run` stores the response as `rv`
   (`Server.java:1262`) and `setupResponseForProtobuf` serializes it into `new byte[length + 4]` (`:3593`);
   `ipc.server.max.response.size` (1 MiB) only logs "Large response size" (`:3557-3559`). The `byte[]` and `rv` are released when
   the response has been written (U6, `:1863`, `:1876`). Peak live per call: `LocatedBlocks` + proto tree during the conversion,
   then proto tree + `byte[]`.
7. **Multiplicity.** `dfs.namenode.handler.count` = 10 (`hdfs-default.xml:970-971`; no service RPC address → the same handlers
   serve everything) run up to 10 such calls at once; the read lock is shared (`dfs.namenode.fslock.fair` = true, `:3525`), so
   they build concurrently. A response that is being written to a reading client adds briefly (≈ 0.1–0.3 s per 320 MB on
   loopback against seconds of build).
8. **Failure path** (as U6 §2.1 step 7): an `OutOfMemoryError` in `call(...)` is caught by `RpcCall.run` (`catch (Throwable)`,
   `Server.java:1246-1249`) and turned into an error response; one at `:3593` is caught by `setupResponse` (`:3528-3539`, WARN
   "Error serializing call response"). An Error on the error path leaves `RpcCall.run`; `Handler.run` catches only
   `InterruptedException` and `Exception` (`:3202`, `:3210`), so that handler dies. An OOM in the IPC Reader → `ExitUtil.terminate(1,
   "Bug in read selector!")` (`:1522-1524`, C1). The read lock is released in `finally` (`FSNamesystem.java:2219-2221`). With JDK 8
   Parallel GC the error may be "GC overhead limit exceeded" in any thread (edit-log, block-report, heartbeat threads included).

**Direction.** The memory of one whole-file response is bounded only because the per-file block count is bounded; the control
whose contract covers it is `max-blocks-per-file` (and, for listings, the location budget, whose documented contract admits
one whole file). Its counter K is the file's block count, which the NameNode knows exactly (`INodeFile.blocks.length`), so on the
bypassed file **K > C** and the per-call memory **U > C_S** (the contract response size): by the protocol table, **bypass —
enforcement failure (check on one path only)**. The endpoint needs the handler multiplicity (10 at the shipped default) at
heaps above ≈ 1.3 GiB per call; at the contract size 10 handlers hold ≈ 134 MB, so the multiplicity alone is harmless (§2.4).
The isolated variable is the **per-call block count n** (the client's `length` on the N-block file) at a fixed concurrency of
c = 10 calls; the realistic attacker uses n = N.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 per-call located response**: `LocatedBlocks` (`ArrayList<LocatedBlock>`, per block `LocatedBlock`, `ExtendedBlock`, `Token`, `DatanodeInfoWithStorage` + fresh `xferAddr` and UUID `ByteString`, small arrays) → `LocatedBlocksProto` tree → serialized `byte[]` | `BlockManager.java:1594-1615`, `LocatedBlock.java:127-140`, `PBHelperClient.java:1002-1052`, `Server.java:3593`; owned by the handler's stack, then `RpcCall.rv` / `rpcResponse`; released after the response is written (or the connection closes) | **per call: bounded only through the file's block count**: n ≤ blocks of the file ≤ `max-blocks-per-file` = 10,000 on the protected path → ≈ 13 MB; no byte limit (`ipc.server.max.response.size` logs only) | per call; ≤ 10 calls in handlers (`dfs.namenode.handler.count`) + responses being written | **none**: no reservation, no server-wide counter of response bytes | transient: seconds per call (build + conversion + write) | NameNode Java heap (`-Xmx` per arm) |
| **D2 `max-blocks-per-file`** | `FSDirWriteFileOp.java:183-188` | 10,000 blocks per file, **hard on `addBlock` only** | per file | **not on `concat`** (`FSDirConcatOp.java:114-182`): the bypass | — | — |
| **D3 location budget** `dfs.ls.limit` | `FSDirStatAndListingOp.java:251-283` | 1,000 locations per listing, checked before each next file: **soft, admits one whole file** (documented intent, HDFS-5788) | per listing call | does not apply to `getBlockLocations` | — | — |
| **D4 client response limit** `ipc.maximum.response.length` | `Client.java:1937-1940` | 128 MiB, **client side** | per client connection | rejects after the server has built and starts sending; not a server control | — | — |
| **D5 call intake** call queue | 10 × 100 = 1,000 calls waiting (`Server.java:3326-3331`, `:3116`) | bounds waiting calls | per server | does not bound response size | — | — |
| **D6 namespace of the built file** | N `BlockInfoContiguous` (+ triplets) in `BlocksMap`, `INodeFile.blocks` | ordinary namespace growth (`dfs.namenode.max.objects` = 0, unlimited, by design) | standing | — | standing (part of baseline B) | heap (≈ 90–100 B per block; baseline) |
| **D7 concat audit builder** (U2's holder) | per-handler `DefaultAuditLogger.STRING_BUILDER` from the build's successful concats | none | ≤ 10 handlers × ≈ 0.6 MB (10,000 sources × ≈ 30 B, escaped once) | — | standing | heap (≤ 10 MB; recorded, not claimed) |
| **D8 OOM handlers** | `RpcCall.run` `:1246-1249`, `setupResponse` `:3528-3539` (caught); `Handler.run` `:3202-3218` (thread dies on an Error from the error path); Reader `:1522-1524` (terminate) | not controls | — | — | — | — |

Existing verdicts used as leads only: the phase-1 stage 4 of order 35 (§1.3) concerns edit decoding, not this holder. Every row
above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run (`cp -a … /mydata/jingsong-oom/B9/<run>/hadoop`); no patch in test and control arms (patched builds only in I1/I2, §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show` (an 8 GiB swap partition exists on at least `pc99`, C1 env) and cgroup v2 `memory.max` of the daemon's scope (expected `max`). Record `df -h /mydata` and `df -i /mydata` (the DataNode holds 2 files per block).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`); shipped `hadoop-env.sh` sets no GC flag → JDK 8 server default **Parallel GC** with `UseGCOverheadLimit`; record `jcmd <pid> VM.flags`. No `-Xms`.
- **Capacity constraints (all at shipped defaults; V6):** `dfs.namenode.fs-limits.max-blocks-per-file` = 10000 (the bypassed control); `dfs.namenode.fs-limits.min-block-size` = 1048576; `dfs.ls.limit` = 1000; `dfs.namenode.handler.count` = 10; `ipc.server.handler.queue.size` = 100; `ipc.server.max.response.size` = 1048576; `ipc.maximum.data.length` = 134217728; `ipc.server.max.connections` = 0; `dfs.namenode.max.op.size` = 52428800; `dfs.namenode.max.objects` = 0; `dfs.blocksize` = 134217728 (`hdfs-default.xml:739`); `dfs.namenode.fslock.fair` = true; `dfs.namenode.read-lock-reporting-threshold-ms` = 5000 (`:3495`); `dfs.namenode.accesstime.precision` = 3600000 (`:1257-1258`); `dfs.block.access.token.enable` = false (`:634`); `dfs.namenode.caching.enabled` = true (`:2932`); `dfs.namenode.safemode.threshold-pct` = 0.999 (`:1022`), `.extension` = 30000 (`:1056`); `dfs.blockreport.split.threshold` = 1000000 (`:855`); `dfs.blockreport.incremental.intervalMsec` = 0 (`:4361`); `dfs.namenode.file.close.num-committed-allowed` = 0 (`:5345`); `hadoop.security.authentication` = `simple`; `dfs.permissions.enabled` = true. Heap-derived (resolved per arm, record): the `BlocksMap` (2 % of max heap), `INodeMap` (1 %) and cached-blocks (0.25 %) hash tables (`BlockManager.java:526`, `INodeMap.java:39`, `CacheManager.java:245`) — part of the baseline. Record each with `hdfs getconf -confKey <k>` in the run folder.
- **Bring-up settings (environment, not capacity):** as U6: `fs.defaultFS=hdfs://<node FQDN>:8020`, directories under the run folder, `dfs.replication=1` (one DataNode; the shipped default 3 would add ≈ 0.6 kB per block per extra replica, §2.4 — not tested). Full `*-site.xml` diffs in the run folder.
- **Client-side settings (attacker's and builder's own processes; client behaviour, not a NameNode constraint):** the builder sets `dfs.client.block.write.locateFollowingBlock.initial.delay.ms=20` (default 400, `hdfs-default.xml:3771`) so that `complete()` retries do not sleep 400 ms per file; the stock-client arm ST uses the shipped client defaults (128 MiB response limit, prefetch 10 × block size). Recorded.
- **Data state (workload, not a constraint):** `/user/attacker` (owned by `attacker`, mode 755, created by the superuser as for any user) holding `b/big`: one closed file of **N = 2^20 = 1,048,576 blocks of 1 byte** (length 1,048,576 B), built by `attacker` (§2.5); `/user/attacker/c/legal`: one file of exactly 10,000 one-byte blocks (the contract maximum, built the same way, ten concats of 1,000); `/user/victim` for the probe. Verified each run by NameNode JMX `BlocksTotal` = 1,058,576 and `MissingBlocks` = 0.
- **Instrumentation flags (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in the 2 GiB and 4 GiB arms only.
- **Budget (V7): the NameNode's Java heap**, set with `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79`, applied as `-Xmx` by `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*: **2 GiB** (main, V1–V5), **4, 8, 16 GiB** (upward search), **JVM default** (no `HADOOP_HEAPSIZE_MAX`; 30.0 GiB on these nodes in C1; record `MaxHeapSize`). Direct memory: not involved (heap arrays). Container: none.
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=4g` (≈ 1M replicas in its `ReplicaMap`, ≈ 0.2–0.3 GiB), recorded; the same DataNode data directory is reused across runs (§2.5).

### 2.4 Ceiling arithmetic

JDK 8, 64-bit, compressed oops, 8-byte alignment; one replica per block; hostnames and the pool ID of these nodes. ±20 % until
R0 measures them.

- **lb — `LocatedBlock` side, per block** (live from `createLocatedBlock` until the translator returns): `LocatedBlock` 48 B;
  `ExtendedBlock` 24 (references the live `BlockInfo`; `poolId.intern()`); `Token` 32 + two `byte[0]` 32 + two `Text` 48 = 112;
  `DatanodeInfoWithStorage[1]` 24; `String[1]` + `StorageType[1]` 48; `DatanodeInfoWithStorage` 200 (DatanodeID 8 references +
  4 ints, DatanodeInfo 12 longs + 9 int/reference fields, 2 own fields, header); fresh `xferAddr` `String` ≈ 80; fresh UUID
  `LiteralByteString` 24 + `byte[36]` 56 = 80; list slot ≈ 5 → **lb ≈ 620 B**.
- **pb — protobuf side, per block** (live from conversion until the response is written): `LocatedBlockProto` 80; `locs` list
  (ArrayList + `Object[1]` + unmodifiable wrapper) 72; `isCached` `BooleanArrayList` (capacity 10) 64; `storageTypes` list 72;
  `storageIDs` `LazyStringArrayList` + view 88; `TokenProto` 48 (empty `ByteString`s and kind/service shared);
  `ExtendedBlockProto` 64 (pool ID `ByteString` cached); `DatanodeInfoProto` 160; `DatanodeIDProto` 64 (its `ByteString`s are
  the `DatanodeInfoWithStorage`'s); list slot 4 → **pb ≈ 716 B**.
- **r — serialized, per block**: `b` ≈ 59 B (pool ID ≈ 44 characters), `offset` 4, `locs` ≈ 180 (DatanodeIDProto ≈ 90 with
  IP, hostname, UUID, ports; 13 numeric fields; location `/default-rack`), `corrupt` 2, `blockToken` 10, `isCached` 3,
  `storageTypes` 2, `storageIDs` 41, framing 3 → **r ≈ 305 B** with a 23-character hostname (`pcNN.cloudlab.umass.edu`),
  ≈ 340 B with the 55-character `nodeN.jason92-326665…` form; record the DataNode's registered hostname.
- **Per-call live peak** s = max(lb + pb, pb + r) = lb + pb ≈ **1,336 B per block** (range 1.10–1.60 kB). Transient garbage
  besides (builders, `NumberReplicas`, `DatanodeInfo[]`, a `LinkedList` per `DatanodeInfoWithStorage` and per
  `convertLocatedBlock`, `StringBuilder`s): ≈ 1 kB per block allocated and collectable.
- **Per call at n = N = 1,048,576:** S ≈ 1.40 GB = **1,336 MiB** (1,100–1,600 MiB); response R ≈ 305–340 MiB (> the client's
  128 MiB, > `ipc.server.max.response.size` → one "Large response size" WARN per call, the K-side record of R).
- **Contract capacity:** a file at the limit gives n ≤ 10,000 → S_C ≈ 13.4 MB (11–16 MB) per call, **≈ 134 MB for all 10
  handlers** (110–160 MB), ≈ 7 % of a 2 GiB heap; a located listing adds ≤ 1,000 more locations. Endpoint infeasible at the
  contract; only the bypass makes it feasible.
- **Baseline B(H):** a fresh NameNode (U2: 40.9 MiB used after GC at 2 GiB) + the namespace of 1,058,576 blocks
  (`BlockInfoContiguous` ≈ 56 B + `triplets` `Object[3]` 32 B → ≈ 90 MiB, + the inode's `BlockInfo[]` 4 MiB) + the heap-sized
  hash tables (≈ 2–3.25 % of H, rounded to powers of two) → **B ≈ 100–200 MiB + 0.03 H**. Measured in R0.
- **Prediction of n₁ = per-call blocks at the first OOM with c = 10 concurrent calls** (usable 0.85–0.97 H as C1/U6, minus B,
  over 10 × s; s = 1.10–1.60 kB):

  | H | usable − B (MiB) | predicted n₁ (blocks per call, c = 10) | T arm (c = 10, n = N = 1,048,576) | ramp steps (n) |
  |---|---|---|---|---|
  | 2 GiB | 1,480 … 1,830 | **97k–174k** | OOM (≈ 6–11 × the needed size) | 10k, 20k, 40k, 80k, 160k, 320k, then refine |
  | 4 GiB | 3,160 … 3,750 | 207k–357k | OOM | — |
  | 8 GiB | 6,520 … 7,600 | 427k–725k | OOM | 160k, 320k, 640k, N, then refine |
  | 16 GiB | 13,240 … 15,300 | 868k–1,459k | **uncertain** (OOM only if n₁ ≤ N: the lower ≈ 40 % of the band) | — |
  | default 30.0 GiB | 25,000 … 28,800 | 1.64M–2.75M | **no OOM predicted** (10 × S ≤ 16 GiB) | — |

  Equivalently, at n = N the number of concurrent whole-file calls needed is k ≈ 1–2 (2 GiB), 2–4 (4 GiB), 5–7 (8 GiB), 9–14
  (16 GiB), 16–27 (30 GiB) against the 10 handlers.
- **Ratio to the counted quantity:** K (blocks in the file) = 1,048,576 against C = 10,000 (104.9×); per call ≈ 60 B of request
  against ≈ 1.4 GB built (U/request ≈ 2 × 10^7).
- **Replication 3** (shipped `dfs.replication` default, not tested): + ≈ 0.6 kB per extra replica per block (`DatanodeInfoWithStorage`,
  its two fresh copies, `DatanodeInfoProto`, `DatanodeIDProto`, list slots) → s ≈ 2.5 kB, n₁ roughly halved. The single-DataNode
  design is the conservative one.

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` that is free (suggested `pc82`); take `/mydata/s4/NODE-LOCK`
  (HANDOFF rules, node-requirements.md). Single node: NameNode + 1 DataNode (environment.md §4: `hdfs --daemon start …`, never
  `start-dfs.sh`); builder, attacker and probe on the same node against the node's FQDN. Run data under `/mydata/jingsong-oom/B9/`,
  never `/proj`. Disk: ≈ 10 GiB and ≈ 2.2M inodes for the DataNode directory; heap dumps up to 4 GiB each (2/4 GiB arms).
- **Golden data state (built once; clean starts restore it).** Building 2^20 one-byte blocks takes ≈ 0.3–1.5 h, so each run does
  not rebuild it. Step G (once, diagnostic): format, start NN (`HADOOP_HEAPSIZE_MAX=8g` for the build only) + DN, create
  `/user/attacker` and `/user/victim`, run the builder, verify, `hdfs dfsadmin -safemode enter`, `-saveNamespace`, `-safemode
  leave`, stop DN and NN cleanly; keep `golden/name` (the name directory) and `golden/data` (the DataNode directory). **Each run:**
  copy `golden/name` to the run folder (fresh copy, seconds), start the NameNode from it with the arm's heap (fresh JVM), start
  the DataNode on `golden/data` (reused: the workload writes no blocks; its `BlocksTotal` and `MissingBlocks` are checked at the
  start and end of every run), wait for safe mode OFF. This is a clean start of the victim with an identical namespace (owner
  call 2, §2.9). R0 also checks that `getBlockLocations` works after this restart (HDFS-17860's NPE was a test-JVM artifact; if
  it occurs here: invalid, stop).
- **Builder** `harness/BuildConcat.java` (stock `FileSystem` API, `HADOOP_USER_NAME=attacker`, one `FileSystem`, P threads;
  compiled against `$(hadoop classpath)`): create `/user/attacker/b/big` with 1 byte; then repeat: P threads write 10,000 files
  `/user/attacker/b/s<batch>-<i>` of 1 byte each (create, write 1 byte, close; default block size and the site replication), then
  `fs.concat(big, srcs)` with those 10,000 paths; log per batch epoch ms, files/s, `getFileStatus(big).getLen()` (= blocks) —
  104 batches of 10,000 and one of 8,575 give exactly 1,048,576 blocks. Then the same for `/user/attacker/c/legal` (10 batches of
  1,000 → 10,000 blocks). P = 128 (step G records the rate after the first 20,000 files; if the projected build exceeds 3 h, stop
  at 2^19 = 524,288 blocks and record a dated amendment that halves N in §2.4 before any T run). Equivalent stock-shell form:
  `hadoop fs -concat /user/attacker/b/big <src>…` (noted; the Java builder is used for speed).
- **Attacker** `harness/LocFlood.java` (plain `java.net.Socket`, no Hadoop `Client`; frames built with Hadoop's generated protobuf
  classes as U6's `PipeList`: 7-byte `hrpc` header, connection context with `effectiveUser="attacker"`, protocol
  `org.apache.hadoop.hdfs.protocol.ClientProtocol`): **c** connections, each in a closed loop: send one call, read the 4-byte
  length and the whole response into a fixed 1 MiB buffer and discard it, record (epoch ms, latency, length, RPC status and
  `exceptionClassName` from `RpcResponseHeaderProto`), send the next. Calls: `--op loc` → `getBlockLocations{src, offset=0,
  length=n}`; `--op list` → `getListing{src=/user/attacker/b, startAfter=<empty>, needLocation=true}`. Parameters `--c`, `--n`,
  `--duration S` / `--calls M`, `--ramp n1,n2,…:S` (steps of S seconds), `--mode read|noread` (`noread` only for S-def: one
  connection, pipelined, never reads, as U6). Decodes the first successful response (block count, first/last offset) once.
- **Stock-client trigger** `harness/StockOpen.java` (arm ST): c threads, each with its own `UserGroupInformation.createRemoteUser
  ("attacker")` (its own connection), loop `fs.open(big).close()` and count `RpcException`s ("exceeds maximum data length"):
  the stock read path, client defaults unchanged.
- **Victim probe** `harness/NnProbe.java` (as C1/U2/U6; `HADOOP_USER_NAME=victim`): every 1 s `getFileStatus("/")`,
  `mkdirs("/user/victim/p<seq>")`, `delete(…)`; logs epoch ms, latency, outcome class. Starts 30 s before the attacker; stops at
  the end of the recovery window or 30 s after a NameNode exit.
- **Sequence per run:** restore name dir → start NN (+ DN) → safe mode OFF, `BlocksTotal` check → sampler → probe → 30 s
  baseline → attacker → endpoint, then 120 s more of attack (sustained) or the cap → attacker stops → 120 s recovery → post-run
  checks (`BlocksTotal`, `MissingBlocks`, handler-thread count) → stop everything, copy small logs.
- **Steps:**
  - **G build (once, diagnostic):** as above; records the build rate, the concat latency per batch and the final K (blocks of
    `big` = 1,048,576; of `legal` = 10,000); `hdfs fsck /user/attacker/c/legal` only (fsck of `big` would itself build the whole
    list on the NameNode; not run).
  - **R0 reachability and calibration (1 run, 8 GiB, diagnostic):** (a) `--op loc --c 1 --n N --calls 3`: 3 SUCCESS responses of
    length R (record; ≈ 305–340 MiB), 1,048,576 `LocatedBlockProto` in the first, per-call latency, one "Large response size"
    WARN per call; (b) `--mode noread --c 1 --n N --calls 1` held 60 s: `jcmd GC.class_histogram` → live `LocatedBlockProto`,
    `DatanodeInfoProto`, `DatanodeIDProto`, `TokenProto`, `ExtendedBlockProto` ≈ N each and one `byte[]` ≈ R + 4: measures pb
    and r; then close and a second histogram: back to B ± 20 MiB; (c) `--c 1 --n N` read mode while a sampler takes
    `GC.class_histogram` every 1 s until one shows ≈ N `LocatedBlock` and ≈ N `DatanodeInfoWithStorage` (forced GCs; diagnostic):
    measures lb; (d) B after a full GC with the namespace loaded, at 8 GiB, and the `BlocksMap`/`INodeMap` table sizes. If (a)
    shows fewer than 10,001 blocks per response, stop: O5.
  - **Ramp runs (diagnostic, 1 each at 2 GiB and 8 GiB):** `--op loc --c 10 --ramp <steps>:60` (steps in §2.4), stop at the first
    OOM; n₁ = the failing step, refined by one further ramp run between the last surviving and the failing step (halving, 2
    steps) at 2 GiB. n₁(2 GiB) fixes CA2 (§2.8) before any control runs.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap after each GC, old-gen occupancy, STW times); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | 2 and 4 GiB: heap dump at the first OOM → handler threads holding `LocatedBlocks` (`ArrayList` of `LocatedBlock`), `LocatedBlocksProto` trees and `byte[]` of ≈ R + 4; their retained size as a share of the used heap; the number of handlers busy with a whole-file call; R0 histograms (§2.5) | at OOM / R0 | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, counters** | blocks of the file (builder log; `getFileStatus().getLen()`; first decoded response's block count); NameNode JMX `NameNodeActivity` `GetBlockLocations` (and `GetListingOps` for L), `FSNamesystem` `BlocksTotal`, `MissingBlocks`; `RpcActivityForPort8020` `SentBytes`, `RpcProcessingTimeAvgTime`, `RpcQueueTimeAvgTime`, `CallQueueLength`, `NumOpenConnections`; NN log "Large response size N" (R per call) | 1 s / per call | it is K (and R, the serialized part) |
| **Endpoint** | NameNode `.log`/`.out`: first `OutOfMemoryError` with thread and stack; "Error serializing call response"; handler deaths (`Exception in thread "IPC Server handler …"`); `Bug in read selector!` / `Exiting with status 1`; "Out of Memory in server select"; "FSNamesystem read lock held for" WARNs; process alive or exit code; `dmesg` | after the run | — |
| **Service** | probe success rate and p50/p99 latency during attack / recovery; GC STW share per 60 s window (`gcstw.py` of C1/U2) | 1 s / window | — |
| **Attacker** | per call: start/end ms, response length, status, exception class | per call | — |

Clocks: all on one node; the sampler writes epoch ms (daemon logs UTC, shell logs local).

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** G builds `big` with 1,048,576 one-byte blocks with no error from the NameNode (no
"File has reached the limit on maximum number of blocks"; every concat SUCCESS). In R0 a single whole-file call returns all
1,048,576 blocks in a response of ≈ 305–340 MiB in a few seconds; the NameNode logs "Large response size"; the live heap per call
is ≈ 1.34 kB per block (lb ≈ 0.62, pb ≈ 0.72, r ≈ 0.31 kB). In each **T-2G** run (c = 10, n = N): `GetBlockLocations` +10 within
a second, heap after GC climbs past the old generation within the first wave, and within ≈ 5–60 s of the first call the
NameNode log shows the first `java.lang.OutOfMemoryError` (Java heap space or GC overhead limit exceeded) in an `IPC Server
handler N on default port 8020` thread — inside `createLocatedBlocks`/`convertLocatedBlock` (logged with the `getBlockLocations`
call) or at `setupResponseForProtobuf(Server.java:3593)` ("Error serializing call response"). The dump shows ≥ 2 handlers each
holding a partial or whole `LocatedBlocks`/`LocatedBlocksProto` of the file, together ≥ 80 % of the used heap. The attacker sees
`RemoteException(java.lang.OutOfMemoryError)` replies among (fewer) whole responses; the NameNode process stays up; while the
attack continues the probe fails or stalls on most calls (< 50 % success) and GC STW is ≥ 90 % in at least one 60 s window;
within 120 s after the attacker stops, heap after GC is back to B ± 50 MiB and the probe recovers (≥ 90 % in the last 60 s).
The same at 4 and 8 GiB; at 16 GiB uncertain; at the JVM-default heap no OOM (heap peaks ≈ 13–16 GiB, sustained full GCs
possible but not ≥ 90 % STW).

| # | Observation | Reading |
|---|---|---|
| O1 | first OOM in an IPC handler during a whole-file call, caught; dump shows D1 ≥ 80 % of used heap; NN stays up; recovery after the attack stops | **mechanism confirmed; endpoint Java heap OOM (caught)** → if V1–V7: `verified-OOM · deployment` → true positive (owner call 1) |
| O2 | NameNode process exits (Reader "Bug in read selector!", edit-log or another critical thread's OOM → terminate) | OOM with process loss; record the thread and first error |
| O3 | handler threads die one by one (`.out`), RPC on 8020 stops answering, process up | OOM endpoint with service loss; record the number of dead handlers |
| O4 | the NameNode rejects a step of the build (a block-count check on concat exists after all) | refuted at defaults → false positive (the enabler is not reachable) |
| O5 | responses carry fewer blocks than requested (a server-side cap), or the per-block size is ≪ 1 kB | mechanism refuted or much weaker; re-derive §2.4 (amendment) before any T run |
| O6 | ≥ 90 % STW over ≥ 60 s up to the cap without any OOM event | `verified-gap · service-loss` → retry (larger N, replication 3, or stacked) |
| O7 | n₁ / k outside the predicted band, holder confirmed | O1 with the arithmetic corrected (record lb, pb, r, B) |
| O8 | the handlers do not run 10 whole-file calls at once (lock serialization; fewer than c calls overlap in the dump/timestamps) | record measured overlap; the endpoint then needs larger n per call; amend |
| O9 | no OOM and < 90 % STW at a budget (predicted at the JVM default) | the boundary budget for N = 2^20 (V7 search), not a negative for the case |

**Stopping budget.** Build G ≤ 3 h (then 2^19, above). Per run: until the first OOM + 120 s of continued attack, or 10 min of
attack without one (20 min at the JVM default), then 120 s recovery. Whole stage 2: ≤ 32 runs, ≤ 9 h of node time including G.
No escalation after an OOM beyond the listed budgets; the JVM-default heap is the last budget. After every run: no Hadoop daemon
left (`jps`), builder/attacker/probe stopped, heap dumps analysed then deleted (keep size, sha256 prefix, findings). After stage
2: `golden/` deleted unless the owner keeps it for OC-140/OC-146 (§2.9).

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build (except I1/I2), same flags, golden state restored, probe running, the same attacker
program and pacing (closed loop, 10 connections, 10 min or until the endpoint + 120 s).

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | `--op loc --c 10 --n 1048576` | O1 in 3/3 |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | as T-2G | O1 at 4 and 8 GiB; 16 GiB uncertain |
| **T-def** shipped heap | 1 (+2 if it reaches O1) | defaults, no `HADOOP_HEAPSIZE_MAX` | as T-2G, 20 min | O9 (no OOM; heap peak ≈ B + 10 × S ≈ 13–17 GiB); reports the largest budget reaching the endpoint |
| **CA** matched payload at the contract (V2, protected path) | 3 | defaults, H = 2 GiB | `--op loc --c 10` on `/user/attacker/c/legal`, n = 10,000 (the whole legal file), 10 min | no OOM; heap after GC ≤ B + 200 MiB; ≥ 10× the T calls completed; probe ≥ 99 % |
| **CA2** low per-call size on the bypassed file (V2, margin) | 3 | defaults, H = 2 GiB | `--op loc --c 10 --n ⌊0.7 n₁⌋` on `big` (n₁ from the 2 GiB ramp), 10 min | no OOM; heap peak ≤ B + 0.7 × (usable − B) + 10 %; probe ≥ 90 % |
| **L** located listing (supporting) | 1 | defaults, H = 2 GiB | `--op list --c 10` on `/user/attacker/b` (contains only `big`) | O1: the location budget does not stop the first file |
| **ST** stock client (supporting) | 1 | defaults, H = 2 GiB | `StockOpen`, 10 threads (own UGIs) | O1 on the server; every client call fails with "RPC response has a length of … exceeds maximum data length" |
| **I1** intervention: bound the per-call build (V4) | 3 | diagnostic build 1, H = 2 GiB | as T-2G | no OOM; every response carries ≤ 10,001 blocks; one `DIAG-I1` WARN per truncated call; heap after GC ≤ B + 300 MiB; probe ≥ 99 % |
| **I1-RD** throughput check | 1 | diagnostic build 1 | `hadoop fs -cat /user/attacker/b/big | wc -c` (stock client) | prints 1048576: the stock reader pages through the file 10,000 blocks at a time; on the unpatched build the same command fails with the 128 MiB client limit (one supporting unpatched attempt recorded in T-2G run 1's post-run step) |
| **I2** intervention on the enabler (supporting) | 1 | diagnostic build 2, H = 8 GiB for the build, then 2 GiB | fresh format; the builder as G (no golden state); then `--op loc --c 10 --n <file length>` | the second concat into `big` beyond 10,000 blocks is rejected with `DIAG-I2`; `big` stays ≤ 10,000 blocks; the attack does not reach OOM |
| **S-def** stacked (optional, not the main claim) | 1 | defaults, JVM-default heap | U6's `noread` mode: one connection pipelining `--n N` calls, plus `--c 10` readers | OOM at ≈ 20–34 queued whole-file responses (pb + r ≈ 1.0 GiB each) — reaches the default heap via U6's holder; labelled stacked (B9 + U6) |
| **E21** (optional) | 1 | defaults, JVM-default heap | extend the golden file to 2^21 blocks (if G's rate ≥ 500 files/s), T-def again | O1 only if n₁ ≤ 2,097,152 (lower half of the band) |

**Diagnostic build 1 (I1)**, a separate distribution copy whose `share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar` is rebuilt from a patched
source copy (`mvn -o -pl hadoop-hdfs-project/hadoop-hdfs package -DskipTests`; the exact diff saved in `harness/i1/`; the
unpatched build must still give O1): in `BlockManager.createLocatedBlocks` replace `newLocatedBlocks(Integer.MAX_VALUE)`
(`:1595`) by `newLocatedBlocks(10000)` (the `max-blocks-per-file` default) and log `DIAG-I1 truncated located blocks of
<path-less block count> to 10000` once per call when `isBlockMax()` stops the loop. ≈ 6 lines. It changes only how many
`LocatedBlock`s one call returns (clients page with further `getBlockLocations` calls, as `DFSInputStream` does for large files);
it is an attribution patch, not a proposed fix (a located listing would return a partial block list for such a file).

**Diagnostic build 2 (I2):** in `FSDirConcatOp.concat` after `verifySrcFiles` (`:67`), sum the target's and sources' block counts
and throw `IOException("DIAG-I2 concat would make " + total + " blocks >= max-blocks-per-file " + max)` when the total exceeds
`fsd.getFSNamesystem().maxBlocksPerFile` — the check `addBlock` already makes, applied to the bypassing path. ≈ 8 lines.

V-mapping: V1 = T-2G (3/3) (and T-def if it reaches O1); V2 = CA (contract payload) and CA2 (3 each; L, ST supporting); V3 =
heap/dump/histograms vs the block count, `GetBlockLocations`, `SentBytes` and the logged response sizes; V4 = I1 (3/3) with I1-RD
for throughput, I2 supporting; V5 = first error with thread and stack + dump (2, 4 GiB) / GC log (larger); V6 = every capacity
setting default in T arms (§2.3); V7 = 2 GiB (standing rule) upward to the largest budget reaching the endpoint.

### 2.9 Owner calls before stage 2

1. **Caught handler OOM, per-call memory** (as U2/U6): the predicted first OOM is caught by the IPC layer and the NameNode stays
   up; unlike U2/U6 the memory is released when the calls end, so service loss lasts as long as the attacker (or honest readers
   of the file) keep calling. Same question as U2's verdict ("is a caught handler OOM enough").
2. **Golden state instead of a fresh format per run** (§2.5): each run is a fresh NameNode JVM on a restored copy of one saved
   name directory, with the DataNode directory reused read-only. Recommended default: accept as a clean start (rebuilding 2^20
   blocks per run would cost 0.3–1.5 h each).
3. **Direction B vs U.** `max-blocks-per-file` is documented as a performance limit "enforced … on write", not as a memory
   bound; this design treats it (with HDFS-5788's location budget, which relies on it) as the control whose contract covers the
   per-call response, so B9 is a **bypass**. If the owner rules that no memory control applies, the same design files as `U9`
   (unprotected accumulation) with no other change. Recommended default: B9.
4. **The JVM-default heap is predicted not reached** at N = 2^20 with replication 1 (the 10 handlers cap the multiplicity).
   Options: report the boundary (8 or 16 GiB) as the V7 result (recommended default), run E21 if the build is fast, or the
   stacked S-def (reaches it through U6's holder; would be filed as stacked evidence, not as B9's own).
5. **Golden state reuse:** OC-140 and OC-146 need a concat-built file too; keeping `golden/` after stage 2 saves their build.
   Recommended default: delete (≈ 10 GiB), unless one of them is picked next.

Notes for stage 3-b (not claims): the attacker needs only "any user name" with write access to one directory (its home
directory or a 1777 `/tmp`) and ≈ 1M small writes; once the file exists, any reader of it triggers the build — a world-readable
copy in a shared input directory would make honest `FileInputFormat` jobs (`listLocatedStatus`) and `hadoop fs -cat` trigger it.
`hdfs fsck` on the file builds the same whole list (not run).

`sha256 of §1–§2 at freeze: e64bfd7c761c19df2d89a870c21c3d878b900197117a314bf27bbcbeaaaaf7d7` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage-2 session: a fresh OOM-agent session working as Jingsong, 2026-12-06 23:55 – 2026-12-07 (node clock MST; daemon logs
UTC). Frozen hash `e64bfd7c…` checked before any run. Amendments and implementation notes: [`amendments.md`](amendments.md)
(N1–N6, A1–A2 and the dated n₁/CA2 line; none changes a load, budget or prediction). Harness: [`harness/`](harness/).
Small logs per run: [`logs/<run>/`](logs/) (no heap dumps; deleted dumps in `logs/deleted-dumps.txt`). The session paused
for the usage limit from 00:44 to 02:12 MST with the node idle (`logs/stage2-session-notes.md`).

### 3.1 Environment

- **Node `pc99`** (32 cores, 125 GiB RAM, 8 GiB swap partition, Ubuntu 22.04, kernel `5.15.0-203-generic`), node lock
  `/mydata/s4/NODE-LOCK` held for the whole stage. OpenJDK `1.8.0_514`, Parallel GC (`-XX:+UseParallelGC`, JDK 8 server
  default; `InitialHeapSize` 2,111,832,064 B = the JDK default 1/64 of RAM, no `-Xms` set). NameNode in a transient
  systemd scope, `memory.max` = `max`, `memory.swap.max` = 0 (no swap, no container limit); `nofile` 1,048,576.
- **Build:** the node's 3.4.2 distribution (`hadoop-hdfs-3.4.2.jar` sha256 `f2404d4c…`), copied per run; build 1 (I1)
  `32bbb462…`, build 2 (I2) `840cef52…` ([`harness/i1/`](harness/i1/), [`harness/i2/`](harness/i2/); one class each,
  compiled with `javac` against the 3.4.2 classpath and put into a copy of the jar).
- **Configuration:** only `fs.defaultFS`, `hadoop.tmp.dir`, `dfs.namenode.name.dir`, `dfs.datanode.data.dir` and
  `dfs.replication=1` (bring-up, §2.3). Resolved in every run (`logs/<run>/getconf.txt`): `max-blocks-per-file` 10000,
  `min-block-size` 1048576, `dfs.ls.limit` 1000, `handler.count` 10, `handler.queue.size` 100, `ipc.server.max.response.size`
  1048576, `ipc.maximum.data.length` and `ipc.maximum.response.length` 134217728, `max.connections` 0, `max.op.size`
  52428800, `max.objects` 0, `dfs.blocksize` 134217728, `fslock.fair` true, read-lock reporting 5000 ms, access-time
  precision 3600000, block tokens off, caching on, `dfs.client.read.prefetch.size` unset, no service RPC address, `simple`
  auth, permissions on. **Every capacity constraint at its shipped default (V6).** Heap-derived maps at 8 GiB: `BlocksMap`
  2^24, `INodeMap` 2^23, `cachedBlocks` 2^21 entries (`logs/r0/maps.txt`).
- **Budgets:** `HADOOP_HEAPSIZE_MAX` = 2g, 4g, 8g, 16g; T-def without it → `MaxHeapSize` 32,210,157,568 B (30.0 GiB). DataNode
  4 GiB. No direct-memory or container limit.
- **Clean start per run (owner call 2 accepted, node-requirements 2026-12-06):** fresh distribution copy, the saved golden
  name directory copied in, fresh NameNode JVM, the DataNode on the reused golden data directory; safe mode OFF after 44–49 s;
  `BlocksTotal` 1,058,576 and `MissingBlocks` 0 at the start and the end of every run whose NameNode was still up.

### 3.2 Step G — build (once, diagnostic; 2026-12-06 23:59 – 2026-12-07 00:11 MST)

`golden.sh` (NameNode 8 GiB), builder `BuildConcat` as `attacker` (stock `FileSystem` API, P = 128). `big`: 1 + 104 × 10,000 +
8,575 = **1,048,576 one-byte blocks**, `legal`: 1 + 9 × 1,000 + 999 = **10,000** (N2). Rate 2,300–3,450 one-byte files/s
(first 20,000 files: 2,308/s, projected 0.13 h); each 10,000-source `concat` took **58–90 ms** and returned SUCCESS; **no
"File has reached the limit on maximum number of blocks", no rejection of any concat past 10,000 blocks** (O4 not observed:
the bypass is reachable at defaults by an ordinary user in his home directory). Total ≈ 12 min including one restart of
the builder (N1: client ephemeral-port exhaustion, 7,878 `BindException`s in the client, handled by retries; not a
NameNode check). End state: `BlocksTotal` 1,058,576, `MissingBlocks` 0, fsck of `legal` HEALTHY; name directory 485 MB,
DataNode directory 8.2 GB. Logs: `logs/golden/`.

### 3.3 R0 — reachability and calibration (8 GiB, diagnostic; 00:12–00:28 MST)

- **(a)/(c) whole-file calls:** every `getBlockLocations(big, 0, 1,048,576)` returned **SUCCESS with all 1,048,576 blocks**
  (decoded: first offset 0, last 1,048,575, 1-byte blocks, one location `pc99.cloudlab.umass.edu`, `lastBlock` set) in a
  response of **317,686,986 B** (303.0 B per block); one "Large response size" WARN per call (118 in R0, the K-side record
  of R). Latency: 4.2 s to the first byte on a fresh heap; 47–52 s per call in (c), where a histogram loop forced ≈ 84 full
  GCs during the 4 calls (not a clean latency reading). O5 not observed (no server-side cap).
- **Holder sizes (U, from full-GC histograms, `logs/r0/`):** B = **233.7 MB** (2.36 M objects; 150.4 MB at 2 GiB, 345 MB at
  16 GiB, 567 MB at 30 GiB: the heap-sized hash tables). One completed call's protobuf tree alone (`histo-a`): 800.2 MB above
  B → **pb = 763 B/block** (design 716); the same with its serialized response held unread (`histo-b1`, 1,351.6 MB):
  + 317.7 MB → **r = 303 B/block** (design 305); the `LocatedBlock` side during a build (`histo-c-9`: 1,048,577
  `LocatedBlock` 50.3 MB, 1,048,577 `DatanodeInfoWithStorage` 209.7 MB, 2.10 M `Text`, 2.10 M `LiteralByteString`, …,
  total 2,117.4 MB with 1.68 M `LocatedBlockProto`): **lb ≈ 575 B/block** (design 620). **Peak live per block s = lb + pb ≈
  1,338 B** (design 1,336; band 1,100–1,600) → **≈ 1.40 GB per whole-file call**; pb + r = 1,066 B/block. O7 for the
  arithmetic: no (inside the band).
- **(b) release:** 10 s after the unread connection closed the heap was back at B (232.8 MB, `histo-b2`). One observation
  outside the design's readings: after the hand-stopped R0 (a) attacker (N6) and after the clean end of (c), one completed
  call's protobuf tree (≈ 800 MB) stayed live until the next connection was accepted (`histo-a`, `histo-c-end`
  1,033.9 MB → `histo-b2` 232.8 MB), as U6's amendment A1 found for this server (the last accepted connection stays
  reachable from the Listener's accept key).

### 3.4 Ramps — n₁ (diagnostic; c = 10 closed-loop whole-range calls, stop at the first OOM)

| Run | Heap | Steps (60 s each) | Completed calls per step | First OOM | n₁ |
|---|---|---|---|---|---|
| `ramp2g` (00:29) | 2 GiB | 10k, 20k, 40k, 80k, 160k, … | 8,943 / 3,067 / 1,098 / 417 / 4 | 270 s, 30 s into 160k: `IPC Server handler 5`, `GC overhead limit exceeded` in `PBHelperClient.convertLocatedBlock` (`getBlockLocations`, caught) | (80k, 160k] |
| `ramp2g-r` (02:13, A1.1) | 2 GiB | 100k, 120k, 140k, 160k | 10 (100k) | 36 s into 100k: `IPC Server handler 4`, `GC overhead limit exceeded` in `LocatedBlockProto.Builder.addAllStorageIDs` | **n₁(2 GiB) = 100,000** |
| `ramp8g` (00:37) | 8 GiB | 160k, 320k, 640k, N | 271 / 88 / 2 / – | 216 s, 36 s into N: `IPC Server handler 2`, `GC overhead limit exceeded` in `BlockManager.createLocatedBlocks` → `new LocatedBlock` → `Token.<init>` | **(640k, 1,048,576]** |

Predicted n₁ (§2.4): 97k–174k at 2 GiB (**inside**), 427k–725k at 8 GiB (the bracket (640k, 1,048,576] overlaps the band only
in 640k–725k, so n₁(8 GiB) is in the band's top or above it; 640k survived its 60 s, but only 2 calls of 640k completed in that
step, so 10 calls of 640k were in flight together only near its end; no refine run at 8 GiB). The ramps' service: the probe stayed up (239/239 and 66/66 successful during the ramps, p99 1.7 s and 7.9 s)
until the failing step; after the attacker stopped at the first OOM the probe answered again within 11 s and, at 2 GiB, the
heap returned to B (148 MB). At 8 GiB 1.33 GB of protobuf trees (1.44 M `LocatedBlockProto`) were still live at the end
(closed connections' completed calls, as R0 (b) above).

### 3.5 Test arms (c = 10, n = N = 1,048,576, closed loop, until the endpoint + 120 s or 10 min; 20 min at the default heap)

"Endpoint" = the first `OutOfMemoryError` in the NameNode `.log`/`.out`; D1 = growth over `histo-base` of every class
allocated ≥ 0.5 times per located block (`harness/table.py`), from the full-GC histogram taken right after the endpoint
(`histo-endpoint`, A2). Probe = one victim client, one `getFileStatus` + `mkdirs` + `delete` per second (a call can block up
to its 120 s RPC timeout). STW = the worst 60 s window of stopped time in `gc.log` (`gcstw.py`; values above 60 s mean a
pause that started in the window ran past it).

| Run (MST) | Heap | Endpoint after | First `OutOfMemoryError` (thread, site) | Attacker replies | Live at endpoint (D1 share) | Process | Probe during attack → after the stop | STW 60 s |
|---|---|---|---|---|---|---|---|---|
| T-2G-1 (02:18) | 2 GiB | **29 s** | Jetty thread serving the sampler's `/jmx` request (`MetricsRecordBuilderImpl.add`), then handlers 0–9 in `createLocatedBlocks` / `DatanodeID.<init>`; 17 OOM lines + `Hadoop-Metrics-Updater`, `JvmPauseMonitor`, `NameNodeResourceMonitor` threads died (.out) | 6 × `RemoteException(OutOfMemoryError)`, 0 whole responses | end: 1,670 MB, 2.45 M `LocatedBlock` (dump at the OOM, 2.38 GB, deleted unanalysed, A2) | **up** | 0 OK (calls timed out at 120 s and 188 s) → first OK 157 s after the stop | 69 s (≥ 90 %) |
| T-2G-2 (02:39) | 2 GiB | **29 s** | `IPC Server handler 8`, `getBlockLocations`: `GC overhead limit exceeded` at `LocatedBlock.convert` ← `BlockManager.newLocatedBlock` (caught by `RpcCall.run`); also `Java heap space` (handler 6, `ArrayList.grow`) | 6 × `OutOfMemoryError` | 1,529 MB; D1 1,368 MB = **0.90** of the live heap (0.99 of the growth); 2.22 M `LocatedBlock`; 7 of 10 handlers inside `createLocatedBlocks` | **up** | 0 OK → none until the run ended (≥ 135 s) | 69 s |
| T-2G-3 (02:46) | 2 GiB | **26 s** | `IPC Server handler 5`, `GC overhead limit exceeded` in `DatanodeID.getByteString` (UTF-8 encode of the UUID copy) | 5 × `OutOfMemoryError` | 1,670 MB; D1 1,508 MB = **0.90**; 2.45 M `LocatedBlock` | **exited**: IPC `Socket Reader` OOM → "Bug in read selector!" → `ExitUtil.terminate(1)` at 02:50:07, 48 s after the attacker stopped; `IPC Server idle connection scanner` thread died | 0 OK → NameNode gone | 70 s |
| T-4G (02:51) | 4 GiB | **57 s** | `IPC Server handler 8` (and 4, 7 in the same ms), `GC overhead limit exceeded` in `new LocatedBlock` → `Token.<init>` | 6 × `OutOfMemoryError` | 2,126 MB; D1 1,935 MB = **0.91**; 3.14 M `LocatedBlock` | **up** | 1 call took 177 s → first OK 116 s after the stop | 85 s |
| T-8G (02:58) | 8 GiB | **134 s** | Jetty `ManagedSelector`, 6 ms later `IPC Server handler 2` in `DatanodeID.getByteString` | 2 × `OutOfMemoryError` | 6,430 MB; D1 6,150 MB = **0.96**; 9.99 M `LocatedBlock` (several rounds of builds) | **up** | 2/3 OK → first OK 57 s after the stop | 70 s |
| T-16G (03:08) | 16 GiB | **230 s** | `IPC Server handler 4`, `GC overhead limit exceeded` at `LocatedBlock.convert`; then handler 7, Jetty | 10 whole responses (316,638,409 B, 75–78 s each), then the OOM | 13,285 MB; D1 12,940 MB = **0.97** (11.9 M `LocatedBlockProto` + 5.8 M `LocatedBlock`) | **up** | 3/6 OK → none until the run ended | 88 s |
| T-def-1 (03:18) | 30.0 GiB (default) | **none in 20 min** | — | 538 whole responses (p50 21 s, max 56 s per call), 0 errors | heap after full GC peaked at 16.3 GB; back to B (567 MB) after the stop | up | **118/118** OK (p99 22.9 s) → 122/122 | 54 s (90 %) |

Common to the T arms: the attacker's calls are all `getBlockLocations` (`GetBlockLocations` + 13–21 per run, + 548 in T-def);
no "Large response size" WARN before the first OOM at 2–8 GiB (no response was completed); the threads that receive the
error are those that allocate when the heap is full (IPC handlers in every run, the Jetty HTTP threads that served the 1 s
JMX sampler in T-2G-1 and T-8G first, by 1–6 ms). **After the attacker stopped, the heap did not return to B within the
120 s recovery window in any T run at 2–16 GiB** (end histograms 1.6 GB at 2 and 4 GiB, 5.5 GB at 8 GiB, 13.2 GB at 16 GiB,
still mostly `LocatedBlock`): each connection had sent its next call after its OOM reply, and the handlers kept building
whole-file responses for these queued calls of closed connections under continuous full GCs (≈ 1.3–2 s each), with nothing
that cancels a call whose client has gone; at 2 GiB this ended in the NameNode's exit in T-2G-3. T-2G-1's post-run stock
`hadoop fs -cat big` (the unpatched half of I1-RD) got no answer within its window (interrupted after 127 s, 0 bytes).

### 3.6 Controls and supporting arms (2 GiB, same build, flags, golden state, probe and attacker pacing)

| Run (MST) | Arm | Load | Outcome | Heap (after full GC, max) | Calls completed | Probe during attack | Prediction |
|---|---|---|---|---|---|---|---|
| CA-1/-2/-3 (03:41, 03:55, 04:09) | **CA** matched payload at the contract | `--c 10 --n 10000` on `legal` (10,000 blocks), 600 s | **no OOM 0/3** (0 OOM lines) | 215 / 208 / 215 MiB (≤ B + 65) | 101,117 / 104,084 / 101,112 whole-file responses of 3,010,220 B (p50 53–55 ms); ≈ 17,000 × T-2G's | 603/603 ×3, p99 63–72 ms | met (≤ B + 200 MiB, ≥ 10× the T calls, ≥ 99 %) |
| CA2-1/-2/-3 (04:23, 04:37, 04:51) | **CA2** 0.7 n₁ on the bypassed file | `--c 10 --n 70000` on `big`, 600 s | **no OOM 0/3** | 1,133 / 1,182 / 1,144 MiB (bound ≈ B + 0.7 (usable − B) + 10 % ≈ 1,390 MiB) | 4,555 / 4,152 / 4,362 responses of 21,108,455 B (p50 1.3–1.4 s); STW worst 60 s 74 % | 591/591, 576/576, 583/583, p99 1.5–1.6 s | met |
| L-1 (05:05) | **L** located listing | `--op list --c 10` on `/user/attacker/b` (`needLocation=true`) | **OOM after 30 s**: `IPC Server handler 2`, `getListing`, `GC overhead limit exceeded` at `new LocatedBlock` ← `createLocatedBlocks` ← `FSDirStatAndListingOp.createFileStatus:452` ← `getListing:261`; 15 OOM lines; process up; 5 × `RemoteException(OutOfMemoryError)` to the attacker | 1,592 MiB (heap full); endpoint D1 1,342 MB = 0.89 of live (2.18 M `LocatedBlock`) | 0 | 0/2 → none until the end | met (O1: the `dfs.ls.limit` budget does not stop the first file) |
| ST-1 (05:11) | **ST** stock client | `StockOpen`: 10 threads, own UGIs `attacker`, `fs.open(big).close()`, client defaults | **OOM after 29 s**: `IPC Server handler 1`, `getBlockLocations` (`length` = the default prefetch), in `DatanodeID.getByteString`; 16 OOM lines; process up | 1,592 MiB; endpoint D1 1,370 MB = 0.90 (2.23 M `LocatedBlock`) | client: 4 `RemoteException(OutOfMemoryError: GC overhead limit exceeded)`, 6 `SocketTimeoutException` (120 s), 1 `EOFException`, 10 interrupted at the stop | 2/4 → none until the end | server side met (O1); client side **not as predicted**: no call reached the 128 MiB client limit ("exceeds maximum data length"), because the server never completed a response |

### 3.7 Interventions (2 GiB; I1 = build 1 `32bbb462…`, I2 = build 2 `840cef52…`)

| Run (MST) | Arm | Load | Outcome | Heap (after full GC, max) | Calls / responses | Probe during attack → recovery | Prediction |
|---|---|---|---|---|---|---|---|
| I1-1/-2/-3 (05:17, 05:31, 05:45) | **I1** per-call build capped at 10,000 blocks | as T-2G: `--op loc --c 10 --n 1048576` on `big`, 600 s | **no OOM 0/3** (0 OOM lines in `.log` and `.out`); NN up, `BlocksTotal` 1,058,576 at the end | 215 / 215 / 215 MiB (B + 65); end 226 MB | 92,914 / 91,686 / 90,449 SUCCESS, 0 errors; every response 3,010,223–3,010,224 B carrying **10,000 blocks** (decoded: `fileLength` 1,048,576); one `DIAG-I1 truncated located blocks of a 1048576-block file to 10000` WARN per call (92,924 / 91,696 / 90,459 = `GetBlockLocations`); p50 60–61 ms; STW worst 60 s 12 % | 603/603 ×3 (p99 95–100 ms) → 121/121 ×3 | met (≤ 10,001 blocks, one WARN per call, ≤ B + 300 MiB, ≥ 99 %) |
| I1-RD (05:58) | **I1-RD** throughput | `--c 1 --n 10000` 30 s, then the post-run stock `hadoop fs -cat big \| wc -c` | **`1048576`** printed in 4 min 13 s; 105 paged `getBlockLocations` (DIAG-I1 729 = 624 attacker calls + 105) | 143 MiB | 624 SUCCESS | 33/33 → 130/130 | met: the stock reader pages through the whole file 10,000 blocks at a time (unpatched: no answer within 127 s, T-2G-1) |
| I2 (06:07) | **I2** concat checks the block limit | fresh format, NN 8 GiB, builder as G; then NN 2 GiB, `--op loc --c 10 --n <length of big>` 300 s | the **first** concat (target 1 block + 10,000 sources = 10,001) failed: `RemoteException: DIAG-I2 concat would make 10001 blocks >= max-blocks-per-file 10000` (one DIAG-I2 line); the builder stopped; `big` stayed at **1 block**; the attack: **no OOM** | 46 MiB (fresh namespace); 42.6 MB live at the end | 8,727,779 SUCCESS of a 1-block file, 0 errors; STW worst 60 s 1 % | 342/342 | met (the design wrote "the second concat beyond 10,000 blocks"; with batches of 10,000 the first concat already passes it) |

Logs: `logs/i1-1/` … `logs/i1rd/` (with `post-cat.txt`), `logs/i2/` (`build.jsonl`, `diag-i2.txt`, `ls.txt` trimmed); build
diffs and logs in `harness/i1/`, `harness/i2/`. No heap dump was written in I1, I1-RD or I2 (no OOM); the 6 dumps of the stage
(T-2G ×3, T-4G, L, ST) were deleted unanalysed after the endpoint histograms (A2; `logs/deleted-dumps.txt`).

### 3.8 Deviations from the design's predictions (recorded, none changes a reading of V1–V7)

1. **No recovery after the attacker stops** (§2.7 predicted heap back to B ± 50 MiB and probe ≥ 90 % within 120 s): in every
   T run at 2–16 GiB the handlers went on building whole-file responses for calls already queued by connections that had
   closed; the heap stayed at 1.6–13.2 GB and the probe came back 57–157 s after the stop or not within the run; at 2 GiB
   one run (T-2G-3) ended in the NameNode's exit (O2) 48 s after the stop. Worse than predicted, not weaker.
2. **First OOM thread:** in T-2G-1 and T-8G a Jetty HTTP thread serving the 1 s JMX sampler took the first error, 1–6 ms
   before an IPC handler (the sampler is part of the harness; the handlers' OOMs follow in the same second).
3. **R0 response size** 302.97 MiB, 0.7 % below the predicted 305–340 MiB band (r = 303 B/block vs 305); s inside its band.
4. **n₁(8 GiB)** is a bracket (640k, 1,048,576] that overlaps the predicted 427k–725k band only at its top (O7 at most).
5. **T-def STW:** the predicted "not ≥ 90 % STW" at the JVM default was missed by the worst window (54 s of 60 = 90 %);
   no OOM in 20 min, service kept (probe 118/118, p99 22.9 s). O9 as predicted; O6 would need ≥ 90 % over the whole
   attack, which it was not.
6. **ST client side:** no client call got "RPC response … exceeds maximum data length"; the server ran out of heap before
   any whole response was completed (§3.6).
7. **I1 responses** carry exactly 10,000 blocks (predicted ≤ 10,001); I2 rejected the first concat, not the second (above).

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment`.

| V | Evidence | Met |
|---|---|---|
| V1 reproduce | T-2G 3/3: first `OutOfMemoryError` 26–29 s into the attack, in IPC handlers building `getBlockLocations` responses (T-2G-1: a Jetty thread 1 ms first); NN up in 2, exited in 1 (Reader OOM → "Bug in read selector!" → `terminate(1)`, O2) | yes |
| V2 control | CA 3/3 (same load on the legal 10,000-block file: 0 OOM, heap ≤ 215 MiB, 101–104 k calls, probe 100 %); CA2 3/3 (0.7 n₁ = 70,000 blocks per call on `big`: 0 OOM, ≤ 1,182 MiB); L and ST supporting (both OOM) | yes |
| V3 attribution | endpoint histograms: D1 (`LocatedBlock` side + protobuf side) 0.89–0.97 of the live heap, 0.99 of the growth; 2.2–10 M `LocatedBlock` vs 1,048,576 per call; `GetBlockLocations` + 13–21; R0's per-block sizes (s = 1,338 B, design 1,336) | yes |
| V4 intervention | I1 3/3 (per-call build capped at 10,000 blocks, same load): 0 OOM, heap ≤ 215 MiB, probe 100 %, 90–93 k calls each; I1-RD: the stock reader still reads all 1,048,576 bytes; I2 (concat checks the limit): the build is refused at 10,001 blocks, attack without OOM | yes |
| V5 first error | thread and stack of the first error in every OOM run (`namenode-markers.txt`, `namenode-out-errors.txt`); dumps at 2 and 4 GiB written then deleted after the full-GC endpoint histograms (A2) | yes (histograms in place of dump analysis, A2) |
| V6 defaults | every capacity setting at its shipped default in all T arms (`getconf.txt`, §3.1) | yes |
| V7 budget | 2 GiB (standing rule) upward: OOM at 2, 4, 8, **16 GiB**; no OOM in 20 min at the JVM-default 30.0 GiB → **heap boundary (16, 30.0] GiB for N = 2^20** (owner ruling 2026-12-06: a boundary below the JVM default still counts) | yes, with the boundary named |

- **Reason:** `dfs.namenode.fs-limits.max-blocks-per-file` (10,000) is checked when a writer asks for a new block and
  nowhere else; `concat` adds any number of blocks to a file with no check. On pc99 at defaults, an ordinary user built a
  file of 1,048,576 one-byte blocks in his home directory in ≈ 12 min with the stock client API (every concat SUCCESS). Every
  `getBlockLocations` on that file (the stock `open()` included) and every located listing of its directory then builds a
  `LocatedBlock` and a protobuf message for every block, ≈ 1.34 kB per block live, ≈ 1.40 GB per call, and the 10 IPC
  handlers run 10 such calls at once. Ten closed-loop callers ran the NameNode out of heap in 26–29 s at 2 GiB, 57 s at
  4 GiB, 134 s at 8 GiB and 230 s at 16 GiB. The same load on a file at the 10,000-block contract (CA), or 70 % of the
  measured per-call size (CA2), stays far below; capping the per-call build at 10,000 blocks (I1) or checking the limit on
  `concat` (I2) removes the OOM. The NameNode does not cancel calls whose client has gone, so service stayed lost after
  the attacker stopped, and in 1 of 3 runs at 2 GiB the OOM reached an IPC Reader and the NameNode exited. Interpretation:
  bypass of a count control by a write path it was never applied to (`concat`), whose read side trusts the bound.
- **For retry:** not applicable.
- **Owner notes:** (a) **heap boundary (16, 30.0] GiB** for N = 2^20 with the 10 default handlers: at the shipped JVM default
  the NameNode stayed up (538 whole responses in 20 min, heap after GC up to 16.3 GB, worst 60 s window 90 % STW, probe
  118/118 with p99 22.9 s). E21 (2^21 blocks) and S-def (stacked with U6) were not run (optional; S1 covers the stacked
  layer). (b) **Extended service loss / exit after the stop** (deviation 1, §3.8): queued calls of closed connections keep
  running; T-2G-3 exited 48 s after the attacker stopped. (c) n₁(2 GiB) = 100,000 (inside the band); n₁(8 GiB) bracket
  (640k, 1,048,576] at or above the band's top. (d) The first OOM thread was a Jetty JMX thread (harness sampler) in 2 runs.
  (e) ST's client-side prediction was not met (the server failed first). (f) Owner call 1 (caught handler OOM counts), 2
  (golden state as clean start) and 3 (B, not U) applied as their recommended defaults; call 5: `golden/` deleted (S1 can
  rebuild in ≈ 12 min). (g) Clue patterns: covered by CP-10 ("a path that skips the limit") and CP-12 ("one item
  materialized whole"); no new pattern proposed.
- **Budget:** 25 runs (G, R0, 3 ramps, 7 T, 6 controls, L, ST, 3 I1, I1-RD, I2), 2026-12-06 23:56 – 2026-12-07 06:16 MST
  on pc99 (6 h 20 min wall clock including the 1 h 28 min idle pause; ≈ 4.9 h of node time), within ≤ 32 runs / ≤ 9 h.
- **Node state:** `pc99` after the last run (checked 2026-12-07 06:16 MST): no process of ours (NameNode, DataNode,
  builder, attacker, probe, `jstat`, `jhat`, drivers); node lock `/mydata/s4/NODE-LOCK` and `/mydata/s4/DRIVER-B9.pid`
  removed; 6 heap dumps deleted (`logs/deleted-dumps.txt`). `/mydata/jingsong-oom/B9/` holds ≈ 342 MB: `runs/` (24 run
  folders with logs only; name/data dirs and distribution copies removed per run; I2's 1 GB attacker log reduced to its
  head and tail), `excerpts/`, `harness/`, `batch.log`. Deleted: `golden/` (12 GB), `dist-base`, `dist-i1`, `dist-i2`
  (1.1 GB each), `build-i1`, `build-i2`; they can be rebuilt from `/mydata/jingsong-s4/hadoop-base` plus `harness/`.
  `pc99:/mydata/jingsong-oom/C1/` (another case) untouched.
