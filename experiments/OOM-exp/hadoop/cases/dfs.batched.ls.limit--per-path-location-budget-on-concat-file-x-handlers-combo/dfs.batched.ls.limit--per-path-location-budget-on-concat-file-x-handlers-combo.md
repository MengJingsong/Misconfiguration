# S1 — NameNode located-response stack: 10 handlers × 100 batched paths (each with its own `dfs.ls.limit` location budget) × a `concat`-built 49,152-block file (past `max-blocks-per-file`) — heap OOM at the JVM-default heap that no layer reaches alone  <!-- file: hadoop/cases/dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo.md -->

| Field | Value |
|---|---|
| Case ID | `S1` = `hadoop:S1` (S = stacked combo case: convergence → stack → bypass, README "ID prefixes", [combo playbook](../../../combo-playbook.md); first Hadoop combo) |
| From | `hadoop:OC-266` (new row, `phase-2 (S1)`: the batched-listing layer, found while designing this case) stacked on the holder and enabler of `hadoop:OC-141` (designed as B9, not re-picked; cited) |
| Phase-1 case file | none for the stack. Layers: OC-141 → [`MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous.md) (order 35); OC-266 → none (its constraint `dfs.batched.ls.limit` is orders 165/166/953 of Jingsong's stage-3 queue, band B, not deep-read) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read at `systems/hadoop/source/` of this repository, unmodified); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (read-only node inspection of `pc85` only; nothing run) |
| Stage 2 (verify) | pending (a fresh OOM-agent session) |
| Verdict | `pending` (stage 1) |

**Domain:** NameNode Java heap (one budget; no direct memory, no container). **Stages (combo playbook):** 0 ceiling sheet
(§2.4); 1 multiplicity — the 10 default IPC handlers (`dfs.namenode.handler.count`) each building one located response;
2 stack — a surge of up to 100 per-path located listings inside **one** call (`getBatchedListing`, `dfs.batched.ls.limit`),
each path with its own fresh `dfs.ls.limit` location budget; 3 accounting gap — **bypass** of
`dfs.namenode.fs-limits.max-blocks-per-file` by `concat` (B9's enabler), so each path's whole file has N = 49,152 blocks
instead of ≤ 10,000. **Regime:** default (shipped `*-default.xml`, bring-up settings only). **Main budget:** the
JVM-default heap (no `HADOOP_HEAPSIZE_MAX`; 30.0 GiB on a 125 GiB node), where the claim lives; 2/8/16 GiB supporting.

## Summary

- **Conclusion (stage 2):** pending.
- **Hypothesis under test (stage 1).** Three independently bounded NameNode controls each hold for their own unit, and the
  heap is reached only by their product: (1) at most **10** calls build at once (handlers); (2) one `getBatchedListing`
  call lists at most **100** paths (`FSNamesystem.java:4234-4238`), but every path goes through `getListingInt` → `getListing`
  with a **fresh** location budget of `dfs.ls.limit` = 1,000 (`FSDirStatAndListingOp.java:251`), and a path that names a
  *file* returns that whole file with every block located (`:236-243` → `createFileStatus` → `createLocatedBlocks(…, 0L,
  size, …)`, `:447-454`); the call-level loop counts only entries against `dfs.ls.limit` (`FSNamesystem.java:4296-4297`,
  `:4323`), so 100 file paths (the same path may repeat: nothing rejects duplicates) give 100 whole files per call;
  (3) a whole file should be ≤ 10,000 blocks, but `concat` never checks `max-blocks-per-file` (B9, `FSDirConcatOp.java:114-182`).
  With N = 49,152 one-byte blocks, one call builds **4,915,200** `LocatedBlock`s plus their protobuf tree — **≈ 6.1 GiB live
  per call** (5.0–7.3), ≈ 1.5–1.7 GB serialized — and 10 handlers ≈ 61 GiB against a 30 GiB heap.
- **Each layer alone stays below the JVM-default heap** (ceiling, §2.4): multiplicity on the protected path (10 whole-file
  calls on a legal 10,000-block file) ≈ 0.13 GiB; + the batched surge on legal data (10 × 100 × 10,000 blocks) ≈ 12.4 GiB
  (10.2–14.9); + the bypass without the surge (10 × 1 × 49,152) ≈ 0.6 GiB, and B9's own 2^20-block file alone ≈ 13–16 GiB
  (B9 §2.4: no OOM predicted at the default heap); the surge + bypass without multiplicity (2 calls) ≈ 12.2 GiB (10.1–14.6).
  Usable heap at the default ≈ 18.8–26.0 GiB above baseline. **Stacked: 3–6 concurrent calls reach it**; c = 10 runs.
- **Predicted endpoint:** `java.lang.OutOfMemoryError` (Java heap space or GC overhead limit exceeded) in an
  `IPC Server handler N on default port 8020` thread while it builds, converts or serializes a batched response, **caught**
  (`Server.java:1248`, `:3531`); the NameNode stays up, loses service while the attack runs (handlers busy for seconds under
  the FSNamesystem read lock, full GCs) and recovers when it stops: nothing is retained. Process exit possible if a
  non-handler thread takes the error (O2, as U6's `RedundancyMonitor`).
- **Root cause claimed:** no NameNode-wide or per-call bound on located-response bytes. The location budget, introduced
  "to prevent excessively large response payloads" (HDFS-5788; comment at `FSDirStatAndListingOp.java:271-272`), is scoped
  to one path's listing and reset for each of the 100 batched paths; the batched-listing design argued the per-call cost was
  "very similar to … 100-item partial listings" (HDFS-13616, §1.4), which holds for entries but not for locations; and the
  per-file block limit that keeps a whole file small is bypassed by `concat`. Tag: **combo — convergence (handlers) +
  stack (batched surge) + bypass (concat), mixed** (needs the demonstrated K > C gap of the per-file block count).

## 1. Candidate

### 1.1 Rows built on (quoted 2026-12-07)

From `../capacity-enforcement-exp/hadoop/stage5-oom-clue-find/phase1-oom-candidates.md`:

> | OC-141 | 2026-11-25 | `MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous` | autonomous | NameNode LocatedBlocks/response for listLocatedStatus/getFileInfo/getBlockLocations of a concat-built N-block file [details](runs/p1-hadoop-2026-11-24.md#oc-141) | — | picked: B9 (2026-12-06) |

OC-141 is designed as **B9** (frozen `e64bfd7c…`, stage 2 pending), a **bypass** case: 10 concurrent whole-file
`getBlockLocations` on a concat-built file of N = 2^20 blocks; B9 predicts OOM at 2–8 GiB and **no OOM at the JVM-default
heap** (B9 §2.4: n₁ ≈ 1.64M–2.75M blocks per call needed, > N; 10 × S ≤ 16 GiB). S1 reuses B9's holder (D1, the per-call
located response; B9 §2.1 steps 4–6 and §2.4 per-block sizes) and B9's enabler (concat, B9 §2.1 steps 1–3), and adds the
batched layer that B9 does not consider. S1 does not re-pick OC-141; the row gets `S1` appended as a second user (§1.2).

New row added by this session (Agent `phase-2 (S1)`, as U4/C7 added OC-263–265; owner approval asked, §2.9):

> | OC-266 | 2026-12-07 | none | phase-2 (S1) | NameNode `getBatchedListing` (`ClientProtocol`, any user name): up to `dfs.batched.ls.limit` = 100 paths per call, each listed by `getListingInt` with its own `dfs.ls.limit` location budget, and a path naming a file returns the whole file with every block located; paths may repeat. One call on 100 × a legal 10,000-block file builds ≈ 1M located blocks (≈ 1.3 GB live), 10 handlers ≈ 13 GB; with a concat-built file it multiplies (S1). Not in any phase-1 case (orders 165/166/953, band B, not deep-read). … | — | picked: S1 (2026-12-07) |

### 1.2 What this design covers, and how it differs from the verified Hadoop cases

| Case | Holder; trigger | Bound on the holder alone | Alone at the JVM-default heap | Relation to S1 |
|---|---|---|---|---|
| **C1** (true positive) | per-connection IPC frame buffer (`Server.java:2544`), stalled connections | none (`ipc.server.max.connections` = 0) | OOM at k ≈ 206–209 connections | not a layer; S1's frames are ≈ 2.5 KB requests |
| **U2** (true positive) | per-handler thread-local audit `StringBuilder`, retained after the call | 10 handlers × request size (≤ 128 MiB frame) | OOM at k = 10–14 calls | not a layer; S1's 100 audit events per call are ≈ 30-character paths (≤ 0.1 MB per handler, recorded) |
| **U6** (true positive) | per-connection `responseQueue` of a non-reading client | none (unbounded queue, unbounded connections) | OOM at ≈ 31,320 queued responses | **not a layer**: every S1 client reads every response (closed loop), so no response waits for more than its own write; a non-reading S1 client would collapse S1 into U6 (not tested) |
| **C5** (true positive) | DataNode `PacketReceiver` buffers | 4,096 xceivers × 16 MiB | OOM at k ≈ 1,277 | different daemon |
| **B9** (stage 1) | per-call whole-file located response; concat-built 2^20-block file | 10 handlers × blocks of one file | **no OOM predicted** (needs a ≥ 1.64M-block file) | S1's stage-3 layer at a 21× smaller file; S1's holder |
| **S1** | the same per-call located response, but one call carries **100 whole files** | 10 handlers × 100 paths × blocks of a file — every factor at or under its own default bound except the bypassed one | OOM predicted with 3–6 concurrent calls | — |

What makes S1 a combo and not a repeat: C1, U2, U6 and C5 each reach the default heap alone because one count is
unbounded at the default (connections, queued responses, xceivers) or the per-item size is attacker-sized up to 128 MiB.
In S1 **every multiplier is bounded by a shipped default** (10 handlers, 100 paths per call, 1,000 locations per listing,
10,000 blocks per file on the protected path), nothing is retained after a call, the endpoint needs no unbounded count,
and removing any one ingredient leaves the heap ≥ 4 GiB short (§2.4). Not covered: OC-140/OC-146 (the same concat enabler,
other holders), the non-reading variant (U6's holder), the WebHDFS/HttpFS listing paths (not batched).

### 1.3 Phase-1 case and stage 4

- **OC-141's layer:** phase-1 case `MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous` (edit-log decode constraint
  `FSEditLogOp.AddCloseOp.MAX_BLOCKS`); its stage 4 (2026-11-25, `pc72`) measured edit decoding, not this holder (B9 §1.3).
  No measurement of the located response exists.
- **OC-266's layer:** no phase-1 case. The constraint is in Jingsong's stage-3 queue as orders 165 and 166
  (`FSNamesystem.java:4234#1` "batched listing size vs listing limit", `:4323#1`) and 953 (`FSNamesystem.java:972#1`,
  capacity-set), band B, `case_file` empty — not deep-read. No stage 4.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-07, `https://issues.apache.org/jira/rest/api/2/search`, scope `project in (HADOOP, HDFS, YARN, MAPREDUCE)`
(`P`), requests ≥ 3 s apart. Raw JSON in `jira/` (`q1.json`–`q13.json`, issue files `<KEY>.json`); scripts
`scripts/jq.sh` (search) and `scripts/ji.sh` (one issue). The concat enabler's prior art is B9's (§1.4 of B9: 15 queries,
HDFS-15392 open, HDFS-4305/5517/5788) and is not repeated.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "getBatchedListing"` | 6 | HDFS-13616 (the feature), HDFS-17768 / HDFS-17800 (Observer returns too few blocks), HDFS-17389 (FGL), HDFS-16283, HDFS-16724 (RBF) — related or none |
| q2 | `text ~ "batched listing"` | 141 | HDFS-13616, HADOOP-16898 (interface marked unstable), HDFS-15601, HDFS-15029 (RBF), HDFS-14233 (open alternative) — related; rest unrelated (batch delete, S3Guard, YARN) |
| q3 | `text ~ "batchedListLocatedStatusIterator" OR text ~ "batchedListStatusIterator"` | 1 | HDFS-13616 |
| q4 | `text ~ "dfs.batched.ls.limit"` | 0 | — |
| q5 | `text ~ "batchedListPaths"` | 1 | HDFS-17768 — none (Observer correctness) |
| q6 | `text ~ "batched" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "heap")` | 63 | none on listing (HDFS-11881 snapshot diff memory, HDFS-16550 JN cache — other holders) |
| q7 | `text ~ "lsLimit" AND text ~ "locations"` | 4 | HDFS-16986 (EC location budget), HDFS-985 (paged listing), HDFS-16044, HDFS-13616 — related |
| q8 | `text ~ "locationBudget"` | 3 | HDFS-16986, HDFS-16044, HDFS-9053 — related |
| q9 | `text ~ "listLocatedStatus" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 5 | MAPREDUCE-5603, MAPREDUCE-7241 (client memory), HADOOP-17531 — related (client side) |
| q10 | `text ~ "LocatedBlocks" AND (text ~ "OutOfMemoryError" OR text ~ "OOM") AND project = HDFS` | 6 | none on point |
| q11 | `text ~ "concat" AND text ~ "max-blocks-per-file"` | 4 | HDFS-15392 (open, the enabler; B9's partial) |
| q12 | `summary ~ "listing" AND (text ~ "DoS" OR text ~ "denial of service")` | 0 | — |
| q13 | `text ~ "PartialListing" AND text ~ "memory"` | 3 | none (object-store listings) |

Closest issues (read in full):

| Issue | State | Match | What it says |
|---|---|---|---|
| HDFS-13616 "Batch listing of multiple directories" (fixed 3.3.0) | fixed (feature) | **related** | Zhe Zhang (2018-05-24): "Any thought on the potential of DDoSing the NameNode?"; Andrew Wang (2018-05-25): "This API respects the existing lsLimit setting …, and also limits the number of paths … the per-call overhead is very similar to the existing RemoteIterator<FileStatus> calls when returning 100-item partial listings." The code bounds entries per call, not locations: the location budget is per path (§2.1). A 2022 PR comment (fanlinqian, PR #1725) reports the per-path budget/entry-count interaction as a correctness bug (listing stops early), not memory. |
| HADOOP-16898 (fixed 3.3.0) | fixed | related | client interface `BatchListingOperations` marked `@InterfaceStability.Unstable`; the server RPC is not gated (§2.3) |
| HDFS-5788 "listLocatedStatus response can be very large" (fixed 2.3.0) | fixed | related | origin of the location budget (B9 §1.4); per listing, admits one whole file |
| HDFS-16986 (fixed 3.4.0) | fixed | related | EC correction of the location budget, still per listing |
| HDFS-15392 (open) | open | partial for the enabler only (B9) | concat creates files with many small blocks, performance; no memory |
| HDFS-14233 (open) | open | related | alternative batched `listStatus(Path[])`; no limits discussed |

Documented? `dfs.batched.ls.limit` (`hdfs-default.xml:5103-5109`): "Limit the number of paths that can be listed in a single
batched listing call" — paths only; `dfs.ls.limit` (`:5113-5118`): "Limit the number of files printed by ls". Neither says
that one call can carry 100 whole-file block lists. Not `documented`.

**Stage-1 prior-art verdict:** **new** for the stack and for the batched per-path budget (no exact or partial issue); the
concat enabler is **known-open (partial: HDFS-15392)** as in B9. Not known-fixed: picked as a normal candidate.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **combo**; technique notes: [`combo-playbook.md`](../../../combo-playbook.md) stages 0–3, [`bypass-playbook.md`](../../../bypass-playbook.md) "a path that skips the check", [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) "Picking and sizing")

1. **The RPC.** `ClientProtocol.getBatchedListing(String[] srcs, byte[] startAfter, boolean needLocation)`
   (`ClientProtocol.java:712-717`, `@Idempotent @ReadOnly`) → `NameNodeRpcServer.getBatchedListing` (`:1204-1222`, no check but
   `checkNNStartup`) → `FSNamesystem.getBatchedListing` (`FSNamesystem.java:4231-4374`). Stock client:
   `DistributedFileSystem.batchedListLocatedStatusIterator(List<Path>)` (`DistributedFileSystem.java:1374-1381`, builds `srcs`
   from the list as given, `:1396-1410`) → `DFSClient.batchedListPaths` (`DFSClient.java:1746-1757`). No server switch
   (path capability `fs.capability.batch.listing`, `DistributedFileSystem.java:3970`).
2. **Layer 2 — the batched surge (OC-266).** `srcs.length` ≤ `batchedListingLimit` = `dfs.batched.ls.limit` = 100
   (`FSNamesystem.java:972-974`, `:4234-4238`; `DFSConfigKeys.java:457-458`). Under the FSNamesystem read lock (`:4268`,
   released at `:4368`) the loop calls, for **each** path, `getListingInt(dir, pc, src, indexStartAfter, needLocation)`
   (`:4283`), keeps the result (`HdfsPartialListing` of `Lists.newArrayList(dirListing.getPartialListing())`, `:4296`), adds
   the number of **entries** to `numEntries` (`:4297`) and stops only when `numEntries >= dir.getListLimit()` (1,000,
   `:4323`). Nothing rejects repeated paths (`getSrcPathsHash` is used only to validate a `startAfter` key, `:4245-4252`).
   `getListingInt` (`FSDirStatAndListingOp.java:54-81`) → `getListing` (`:216-293`): for a **file** path it returns one
   `createFileStatus(…, needLocation, …)` (`:236-243`) with no budget at all; for a directory it starts a fresh
   `locationBudget = fsd.getLsLimit()` (`:251`; `dfs.ls.limit` = 1,000, `FSDirectory.java:368-371`) and stops before the next
   child once it is spent (`:254`, `:269-283`), so the first file is whole either way. `createFileStatus` (`:412-470`) asks
   `createLocatedBlocks(fileNode.getBlocks(snapshot), fileSize, isUc, 0L, size, …)` (`:452-454`): every block of the file.
   So one call holds up to **100 × (blocks of a file)** located blocks; the per-call entry count (100 < 1,000) never stops it.
3. **Layer 3 — the bypass (OC-141, B9).** `max-blocks-per-file` = 10,000 is checked only in `addBlock`
   (`FSDirWriteFileOp.java:183-188`); `concat` (`FSDirConcatOp.java:51-77`, `:114-182`; `INodeFile.java:691-708`) moves the
   blocks of closed, non-empty files of the same directory into a target with no block-count check. A user who may write a
   directory builds a file of N one-byte blocks with the stock client (B9 §2.1 steps 1–3). On the protected path a whole file
   is ≤ 10,000 blocks, so layer 2 alone is ≤ 100 × 10,000 = 10⁶ located blocks per call.
4. **The holder (D1, B9 §2.1 steps 4–6).** Per block `createLocatedBlock` builds a `LocatedBlock` with a fresh
   `DatanodeInfoWithStorage` copy per replica, `ExtendedBlock`, `Token` (lb ≈ 0.62 kB, B9 §2.4); after the lock the translator
   (`ClientNamenodeProtocolServerSideTranslatorPB.java:777-811`) converts every `HdfsFileStatus` with
   `PBHelperClient.convert(HdfsFileStatus)` (`PBHelperClient.java:2359`, locations at `:2394`) → `LocatedBlocksProto` per path
   (pb ≈ 0.72 kB per block) while the `BatchedDirectoryListing` is still referenced (`result`, `:781`), so all 100 lists'
   `LocatedBlock`s and the growing proto tree are live together; `setupResponseForProtobuf` serializes into one
   `new byte[length + 4]` (`Server.java:3593`; r ≈ 305–340 B per block); `ipc.server.max.response.size` (1 MiB) only logs
   "Large response size" (`:3558`). Per-call live peak s ≈ lb + pb ≈ 1.34 kB per block (1.10–1.60), as B9.
5. **Layer 1 — multiplicity.** `dfs.namenode.handler.count` = 10 (`hdfs-default.xml:970-971`); the read lock is shared, so 10
   calls build together (fair lock: calls that enter together overlap, §2.5 wave mode).
6. **Release.** Everything is per call: freed after the response is written (or the connection closes). Nothing retained.
7. **Failure path** (B9 §2.1 step 8): an OOM in `call(…)` is caught by `RpcCall.run` (`Server.java:1248`); at `:3593` by
   `setupResponse` (WARN "Error serializing call response", `:3531`); an Error on the error path kills that handler; Reader OOM →
   `ExitUtil.terminate(1)`; JDK 8 Parallel GC may raise "GC overhead limit exceeded" in any thread.
8. **Serialized size stays below 2³¹.** One response of 4,915,200 blocks × 305–340 B = 1.50–1.67 GB < 2,147,483,647 B; overflow
   would need r ≥ 437 B per block (R0 checks this, §2.5).

**Direction and tags.** Combo (S): stage 1 convergence (10 handlers, each at its own call), stage 2 stack (surge: 100
per-path listings, each within its own per-listing budget, inside one call), stage 3 accounting gap (**bypass**:
the per-file block count K = 49,152 > C = 10,000). Stages 1 and 2 are bounded by shipped defaults; the endpoint needs the
stage-3 gap → **mixed**. The isolated ingredients are c (concurrent calls), m (paths per call) and N (blocks per file).

### 2.2 Protection map and stage-0 ceiling sheet

| Pool / control | Domain | Contract C (default rule, `file:line`, resolved) | Reachable multiplicity (bound, source; who sets it) | Predicted max U at the default heap | Counting basis of K |
|---|---|---|---|---|---|
| **D1 per-call located response** (`LocatedBlock`s of all paths → proto tree → `byte[]`) | heap | none on bytes; `ipc.server.max.response.size` 1 MiB logs only (`Server.java:3558`) | per call: m × N blocks; calls: ≤ 10 handlers (server) | 10 × 6.1 GiB ≈ 61 GiB demanded (the endpoint) | NN log "Large response size" (R per call); `FilesInGetListingOps` (+m per call) |
| **L1 handlers** `dfs.namenode.handler.count` | — | 10 (`hdfs-default.xml:970-971`) | server | — (multiplier) | handler threads busy (jstack) |
| **L2 paths per batched call** `dfs.batched.ls.limit` | — | 100 paths, hard (`FSNamesystem.java:4234-4238`) | client chooses m ≤ 100 | — (multiplier) | `FilesInGetListingOps` / `GetListingOps` |
| **L2' entries per batched call** `dfs.ls.limit` | — | 1,000 entries (`:4323`) | 1 entry per file path → never reached at m ≤ 100 | — | same |
| **L2'' location budget** `dfs.ls.limit` | — | 1,000 locations **per listing**, soft (checked before the next child, `FSDirStatAndListingOp.java:251-283`); **none** for a file path (`:236-243`); **reset per path** in a batched call | per path | — | — |
| **L3 blocks per file** `dfs.namenode.fs-limits.max-blocks-per-file` | — | 10,000, hard on `addBlock` only (`FSDirWriteFileOp.java:183-188`) | **bypassed by `concat`** | — | `getFileStatus(big).getLen()` = N (1-byte blocks); `BlocksTotal` |
| **D5 call intake** call queue | heap (requests ≈ 2.5 KB) | 10 × 100 = 1,000 waiting calls | server | ≤ 3 MB | `CallQueueLength` |
| **D6 namespace** of the built files | heap | ordinary growth (`max.objects` = 0) | standing | ≈ 6 MiB (59,152 blocks + inodes) | `BlocksTotal`, `FilesTotal` |
| **D7 audit builders** (U2's holder) | heap | none | 10 handlers × the longest audit line (a ≈ 30-character path; the build's concats ≤ 10,000 sources ≈ 0.6 MB) | ≤ 6 MB | — (recorded, not claimed) |
| **D8 OOM handlers** | — | `RpcCall.run` `:1248` / `setupResponse` `:3531` caught; handler dies on an Error from the error path; Reader → terminate | — | — | — |

Ceiling = baseline B + D1 + D5–D7 ≈ 1.0 GiB + c × m × N × s. Feasible at the default heap only with all three ingredients
(§2.4).

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run (`cp -a … /mydata/jingsong-oom/S1/<run>/hadoop`);
  unpatched in all arms except I1 and I2 (§2.8). Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM; record `swapon --show`,
  cgroup v2 `memory.max` of the daemon's scope (expected `max`), `df -h /mydata`, `df -i /mydata`.
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`); shipped `hadoop-env.sh` sets no GC flag →
  **Parallel GC**, `NewRatio` = 2, `UseGCOverheadLimit`; with no `-Xmx` **MaxHeapSize = 32,210,157,568 B = 30.0 GiB** on a
  125 GiB node (read-only check on `pc85`, 2026-12-07; record `jcmd <pid> VM.flags` every run). No `-Xms`.
- **Capacity constraints (all shipped defaults; V6):** `dfs.batched.ls.limit` = 100 (`hdfs-default.xml:5103-5109`);
  `dfs.ls.limit` = 1000 (`:5113-5118`); `dfs.namenode.fs-limits.max-blocks-per-file` = 10000 (bypassed); `dfs.namenode.handler.count`
  = 10; and B9 §2.3's list unchanged (`min-block-size` 1048576, `ipc.server.handler.queue.size` 100, `ipc.server.max.response.size`
  1048576, `ipc.maximum.data.length` 134217728, `ipc.server.max.connections` 0, `dfs.namenode.max.op.size` 52428800,
  `dfs.namenode.max.objects` 0, `dfs.blocksize` 134217728, `dfs.namenode.fslock.fair` true, `read-lock-reporting-threshold-ms` 5000,
  `accesstime.precision` 3600000, `dfs.block.access.token.enable` false, `caching.enabled` true, safe-mode threshold 0.999 /
  extension 30000, `blockreport.split.threshold` 1000000, `blockreport.incremental.intervalMsec` 0, `file.close.num-committed-allowed`
  0, `hadoop.security.authentication` simple, `dfs.permissions.enabled` true). Heap-derived: `BlocksMap` 2 %, `INodeMap` 1 %,
  cached blocks 0.25 %, retry cache 0.03 % hash tables (≈ 0.84 GiB at 30 GiB, part of B). Record each with `hdfs getconf -confKey`.
- **Bring-up (environment):** as B9/U6: `fs.defaultFS=hdfs://<node FQDN>:8020`, directories under the run folder,
  `dfs.replication=1` (one DataNode). Full `*-site.xml` diffs in the run folder.
- **Client-side (the attacker's and builder's own processes):** builder `dfs.client.block.write.locateFollowingBlock.initial.delay.ms=20`
  (as B9); arm ST uses unchanged client defaults (128 MiB response limit).
- **Data state (workload):** `/user/attacker` (owned by `attacker`, 755, created by the superuser as for any user) holding
  `b/big` — one closed file of **N = 49,152 one-byte blocks** — and `c/legal` — one closed file of exactly 10,000 one-byte
  blocks (the contract maximum); `/user/victim` for the probe. Checked each run: `BlocksTotal` = 59,152, `MissingBlocks` = 0.
- **Instrumentation flags:** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`;
  `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in R0, T-8G and the first T-def run only.
- **Budget (V7):** the NameNode heap. **Main: the JVM default** (no `HADOOP_HEAPSIZE_MAX`; the shipped deployment, V7 met
  trivially); supporting 2, 8, 16 GiB via `HADOOP_HEAPSIZE_MAX` (explicit deployment budgets). The combo claim is made only
  at the default heap, where every single layer is predicted to stay below (§2.4); at ≤ 8 GiB layer 2 alone is predicted to
  suffice (OC-266's own shape, §2.9).
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=2g`, same data directory reused across runs.

### 2.4 Ceiling arithmetic

Per-block sizes from B9 §2.4 (JDK 8, compressed oops, one replica): lb ≈ 620 B, pb ≈ 716 B, r ≈ 305–340 B; per-call live peak
**s = lb + pb ≈ 1,336 B per block (1,100–1,600)**; R0 measures them. Per call: **n = m × N**.

- **T load:** m = 100, N = 49,152 → n = **4,915,200** blocks; S_call = n × s = **6.12 GiB** (5.04–7.32); serialized R = 1.50–1.67 GB
  (one "Large response size" WARN per call); c = 10 → **61.2 GiB** (50.4–73.2) demanded.
- **Baseline at the default heap:** B ≈ 0.1–0.2 GiB (daemon + 59k blocks/inodes) + 0.84 GiB hash tables ≈ **1.0 GiB**.
- **Usable heap** (fraction of H at which a Parallel-GC NameNode failed in the verified cases: C5 0.665 (arrays, old gen only),
  U6 0.76 (small objects), C1 0.86; allow up to 0.90): 0.66–0.90 × 30.0 GiB = 19.8–27.0 GiB → **usable − B ≈ 18.8–26.0 GiB**.
- **Concurrent calls needed at the default heap:** k₁ = ⌈(usable − B) / S_call⌉ ∈ **[3, 6]**; the attacker runs c = 10 → OOM
  predicted in the first wave.

Each ingredient removed, same heap (default), same client loop:

| Arm | c | m | N (blocks per file) | Located blocks in flight | Live demand (GiB) | vs usable − B 18.8–26.0 | Prediction |
|---|---|---|---|---|---|---|---|
| stage 1 alone (protected path) | 10 | 1 | 10,000 | 100,000 | 0.13 (0.10–0.15) | ≤ 1 % | no OOM |
| stages 1 + 2, legal data (**CA**) | 10 | 100 | 10,000 | 10,000,000 | **12.4** (10.2–14.9) | ≤ 79 % | no OOM |
| stages 1 + 3, no surge (**CB**) | 10 | 1 | 49,152 | 491,520 | 0.61 (0.50–0.73) | ≤ 4 % | no OOM |
| B9 alone at its own file (cited) | 10 | 1 | 1,048,576 | 10,485,760 | 13.0 (10.7–15.6) | ≤ 83 % | no OOM (B9 §2.4) |
| stages 2 + 3, multiplicity off (**CC**) | 2 | 100 | 49,152 | 9,830,400 | **12.2** (10.1–14.6) | ≤ 78 % | no OOM |
| (margin probe, not a control) | 3 | 100 | 49,152 | 14,745,600 | 18.3 (15.1–22.0) | 58–117 % | uncertain |
| **all three (T)** | 10 | 100 | 49,152 | 49,152,000 | **61.2** (50.4–73.2) | 194–390 % | **OOM at k ∈ [3, 6]** |

**Ratios to counted quantities:** K (blocks per file) 49,152 vs C 10,000 (4.9×); located blocks per call 4,915,200 vs the
per-listing budget 1,000 (4,915×) and vs the protected-path maximum of one whole-file call 10,000 (492×); request ≈ 2.5 KB vs
≈ 6.6 GB built (U/request ≈ 2.6 × 10⁶).

**Other budgets (supporting arms, predictions):** usable − B ≈ 0.66–0.97 H − (0.15 + 0.0285 H):

| H | usable − B (GiB) | T: calls k₁ | CA (legal, 12.4 GiB demand) |
|---|---|---|---|
| 2 GiB | 1.1–1.7 | 1 (one call is 3–7× the heap) | OOM (k = 1–2) |
| 8 GiB | 4.9–7.4 | 1–2 | **OOM** predicted — layer 2 alone suffices here |
| 16 GiB | 9.9–14.9 | 2–3 | uncertain (boundary of layer 2 alone) |
| default 30.0 GiB | 18.8–26.0 | 3–6 | no OOM |

So the stack raises the largest failing budget from ≈ 16 GiB (layer 2 alone; B9's layer alone ≈ 8–16 GiB at a 21× larger
file) to the shipped default — the combo's measurable contribution (as Cassandra S1 raised C1's boundary).

**Build cost:** 59,152 one-byte files (49,151 sources for `big`, 9,999 for `legal`) + 6 concats: minutes (B9 projects 2^20
files in 0.3–1.5 h). The DataNode holds 2 files per block: ≈ 120k files, < 1 GiB.

### 2.5 Workload and environment

- **Node:** one free x86 Jingsong node with the 3.4.2 build and **125 GiB RAM** (the default heap must resolve to 30.0 GiB to
  compare with C1/U6/C5); ≥ 32 cores; ≈ 40 GiB free on `/mydata` (one ≈ 30 GiB heap dump in T-def run 1). `pc85` fits (checked
  read-only 2026-12-07: 32 cores, 125 GiB, 708 GB free, JDK 8 default heap 30.0 GiB, nothing running); the five wave-1 nodes
  are busy at the time of writing. Take `/mydata/s4/NODE-LOCK` (HANDOFF rules). Single node: NameNode + 1 DataNode
  (`hdfs --daemon start …`, never `start-dfs.sh`); builder, attacker and probe on the same node against the FQDN. Run data
  under `/mydata/jingsong-oom/S1/`, never `/proj`.
- **Golden state (step G, once, diagnostic):** format; NN at `HADOOP_HEAPSIZE_MAX=4g` + DN; create `/user/attacker`, `/user/victim`
  as the superuser; builder `harness/BuildConcat.java` (as B9 §2.5, `HADOOP_USER_NAME=attacker`, stock `FileSystem`, P = 64
  threads): create `b/big` with 1 byte; write 4 × 10,000 + 9,151 one-byte sources `b/s<batch>-<i>` and `fs.concat(big, batch)`
  after each batch → `getFileStatus(big).getLen()` = **49,152**; the same for `c/legal`: 1 byte + one batch of 9,999 →
  **10,000** (exactly at the limit; the protected path's maximum). Log per batch epoch ms, rate, length. Then
  `-safemode enter`, `-saveNamespace`, `-safemode leave`, stop DN and NN; keep `golden/name` and `golden/data`. **Each run**
  restores a fresh copy of `golden/name`, starts the NN with the arm's heap and the DN on `golden/data`, waits for safe mode
  OFF, checks `BlocksTotal` = 59,152 and `MissingBlocks` = 0 (as B9, owner call of 2026-12-06 on clean starts).
- **Attacker** `harness/BatchFlood.java` (plain `java.net.Socket`; frames from Hadoop's generated protobuf classes, as U6's
  `PipeList` / B9's `LocFlood`: `hrpc` header, connection context `effectiveUser="attacker"`, protocol
  `org.apache.hadoop.hdfs.protocol.ClientProtocol`, method `getBatchedListing{paths=[…], startAfter=<empty>, needLocation=true}`).
  Parameters `--c` connections, `--m` paths per call (the path repeated m times), `--path` (`/user/attacker/b/big` or
  `/user/attacker/c/legal`), `--duration S`. **Wave mode:** each wave sends one call on each of the c connections within
  ≤ 50 ms of a barrier, then reads every response in full (4-byte length, then the body into a fixed 1 MiB buffer, discarded),
  records per call (send ms, first-byte ms, end ms, length, RPC status, `exceptionClassName`), and starts the next wave when all
  c are back. Wave mode makes the c calls enter the fair read lock together (a writer queued between two of them would split
  the wave; O8). Decodes the first successful response once (number of partial listings, blocks per listing).
- **Stock-client trigger** `harness/StockBatch.java` (arm ST): c threads, each its own `UserGroupInformation.createRemoteUser("attacker")`,
  loop `fs.batchedListLocatedStatusIterator(<100 × big>).next()`; client defaults unchanged, so each call fails on the client with
  "RPC response … exceeds maximum data length" after the NameNode has built it.
- **Victim probe** `harness/NnProbe.java` (as C1/U2/U6/B9, `HADOOP_USER_NAME=victim`): every 1 s `getFileStatus("/")`,
  `mkdirs`, `delete`; epoch ms, latency, outcome.
- **Sequence per run:** restore → NN (+ DN) → safe mode OFF, block check → sampler → probe → 30 s baseline → attacker (waves) →
  endpoint + 120 s more attack, or the cap → attacker stops → 120 s recovery → post-run checks → stop everything, copy small logs.
- **R0 calibration (1 run, 8 GiB, diagnostic; before any counted arm):** (a) `--c 1 --m 1 --path big`, 3 calls: one partial
  listing of 49,152 located blocks, response length R₁ (≈ 15–17 MB); (b) `--c 1 --m 10 --path big`, 3 calls: 10 listings each of
  49,152 blocks — **confirms that repeated paths are accepted and each is whole**; R₁₀ ≈ 10 R₁; (c) `--c 1 --m 30 --path big`
  while a sampler takes `jcmd GC.class_histogram` every 1 s: peak live `LocatedBlock` ≈ 1,474,560 and `LocatedBlockProto` ≈ the
  same → **measures lb, pb**; response length → **r**; (d) B after a full GC. **Pre-registered rule:** if 4,915,200 × r ≥ 1.9 GB,
  lower m to ⌊1.9 GB / (N r)⌋ for every arm that uses m = 100 on `big` (dated amendment before any T run); if (b) shows fewer than
  10 × 49,152 located blocks, stop (O5).

### 2.6 Instruments (the combo ledger)

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap after GC, old gen, STW); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | dumps (R0, T-8G, T-def run 1): handler threads holding `BatchedDirectoryListing` / `HdfsLocatedFileStatus` → `LocatedBlocks`, `GetBatchedListingResponseProto` trees, `byte[]` ≈ R + 4; retained size per handler; R0 histograms | at OOM / R0 | yes |
| **Overlap** | `jstack <pid>` every 2 s (T, CA, CC): handlers in `getBatchedListing` / `createLocatedBlocks` / `PBHelperClient.convert` / `setupResponseForProtobuf`; attacker per-call send/end times | 2 s / per call | — |
| **K, counters** | blocks of `big`/`legal` (builder log, `getLen()`, decoded response); JMX `NameNodeActivity` `GetListingOps` (+1 per call) and `FilesInGetListingOps` (+m per call, `NameNodeRpcServer.java:1213-1220`); `RpcActivityForPort8020` `SentBytes`, `CallQueueLength`, `RpcProcessingTimeAvgTime`, `NumOpenConnections`; NN log "Large response size" (R per call), "FSNamesystem read lock held for" WARNs | 1 s / per call | it is K |
| **Process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **Endpoint** | NN `.log`/`.out`: first `OutOfMemoryError` with thread and stack; "Error serializing call response"; handler deaths; "Bug in read selector!"; `ExitUtil` terminate; exit code; `dmesg` | after run | — |
| **Service** | probe success and p50/p99 latency (attack / recovery); STW share per 60 s window (`gcstw.py` of C1/U2) | 1 s / window | — |

Ledger per arm (peak and end): D1 U (heap after GC minus B) vs c × m × N × s; headroom = H − peak live (GiB, %); missing
multiplicity = headroom / S_call (calls) against the 10 reachable; STW share.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** G builds `big` with 49,152 blocks and `legal` with 10,000, every concat SUCCESS, no
"maximum number of blocks" error. R0: repeated paths are accepted; each listing carries the whole file; s ≈ 1.34 kB per block,
r ≈ 305–340 B. **T-def** (c = 10, m = 100, `big`): `GetListingOps` +10 and `FilesInGetListingOps` +1,000 within a second of the
first wave; jstack shows ≥ 3 handlers in the batched build at once; heap after GC climbs through the old generation; within
≈ 10 s–5 min (GC thrash may stretch it) the first `java.lang.OutOfMemoryError` (Java heap space or GC overhead limit exceeded)
appears in an `IPC Server handler … on default port 8020` thread inside `createLocatedBlocks` / `convertLocatedBlock` / the
translator or at `Server.java:3593` ("Error serializing call response"), caught; the attacker gets
`RemoteException(java.lang.OutOfMemoryError)` among (fewer) whole responses; the NameNode stays up; during the attack the probe
fails or stalls on most calls (< 50 %), GC STW ≥ 90 % in at least one 60 s window; within 120 s after the attack heap after
GC returns to B ± 0.5 GiB and the probe recovers (≥ 90 % in the last 60 s). Dump (run 1): ≥ 3 handlers each holding a
partial or whole batched response, together ≥ 80 % of the used heap. **CA, CB, CC, I1** at the default heap: no OOM in
15 min of waves; peak heap after GC ≤ B + the table's demand + 10 %; STW < 90 % in every window. **T-2G/8G/16G:** OOM;
**CA-8G:** OOM; **CA-16G:** either.

| # | Observation | Reading |
|---|---|---|
| O1 | T-def: first OOM in a handler during a batched call, caught; holder ≥ 80 % of used heap (dump) or the overlap + heap trajectory (runs 2–3); NN up; recovery | **endpoint reached by the stack** → with V1–V7 and CA/CB/CC/I1 negative: `verified-OOM · deployment`, combo, mixed → true positive (caught OOM counts, owner 2026-12-06) |
| O2 | NameNode exits (Reader, edit log, `RedundancyMonitor` → terminate) | OOM with process loss, recorded as the stronger endpoint |
| O3 | handlers die one by one, RPC dead, process up | OOM with service loss |
| O4 | concat refuses past 10,000 blocks, or the NN rejects repeated paths / caps blocks per batched call | the enabler or layer 2 refuted → false positive (or redesign with distinct paths, §2.9) |
| O5 | responses carry fewer blocks than requested, or s ≪ 1 kB | mechanism weaker; re-derive §2.4 (amendment) before T |
| O6 | ≥ 90 % STW for ≥ 60 s without OOM | `verified-gap · service-loss` → retry (larger N) |
| O7 | k₁ outside [3, 6], holder confirmed | O1 with the arithmetic corrected |
| O8 | fewer than k₁ calls overlap (lock waves split by writers) | record the measured overlap; amend (e.g. probe reads only) |
| O9 | **a single-ingredient-removed arm (CA, CB or CC) reaches OOM at the default heap** | the stack is not joint for that ingredient: report which layer suffices; S1 stays a true positive only if T meets V1–V7, and the combo claim is narrowed in §4 |

**Stopping budget.** G ≤ 30 min (stop at 1 h). Per run: first OOM + 120 s of continued attack, or 15 min of waves without one,
then 120 s recovery. Stage 2 total: ≤ 30 runs, **≤ 9 h** of node time including G and the two diagnostic builds (estimate
≈ 6.5 h). No budget beyond the JVM default. After every run: no Hadoop daemon, attacker, probe or sampler left (PIDs
recorded); dumps analysed then deleted (keep size, sha256 prefix, findings).

### 2.8 Controls and interventions

All at the JVM-default heap unless stated, same build (except I1/I2), same flags, golden state restored, probe running, wave
mode, 15 min of waves or the endpoint + 120 s.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **R0** calibration | 1 | defaults, 8 GiB, dump on OOM | §2.5 (a)–(d) | s, r, B measured; repeated paths whole |
| **T-def** test (V1) | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` | `--c 10 --m 100 --path big` | O1 3/3 at k ∈ [3, 6] |
| **CA** bypass off: legal file (V2; nearest surviving control) | 3 | defaults | `--c 10 --m 100 --path legal` | no OOM; peak ≤ B + 16.4 GiB |
| **CB** surge off: one path per call (V2; = B9's call at a 49,152-block file) | 3 | defaults | `--c 10 --m 1 --path big` | no OOM; peak ≤ B + 0.8 GiB |
| **CC** multiplicity off: 2 concurrent calls (V2) | 3 | defaults | `--c 2 --m 100 --path big` | no OOM; peak ≤ B + 16.1 GiB |
| **I1** intervention on layer 2: one location budget per call (V4) | 3 | diagnostic build 1 | as T-def | no OOM; each response carries 1 listing (49,152 blocks) with `hasMore` = true; peak ≤ B + 1 GiB; probe ≥ 99 % |
| **I1-RD** semantics check (supporting) | 1 | diagnostic build 1 | `StockBatch` on `<100 × legal>`, 1 thread, iterating to the end with client `ipc.maximum.response.length` default | 100 partial listings returned by paging (100 calls of ≈ 3 MB) — the fix keeps the API usable |
| **I2** intervention on layer 3 (supporting) | 1 | diagnostic build 2 (B9's I2: `concat` checks `max-blocks-per-file`), fresh format, G rebuilt | G, then as T-def on whatever `big` became | the second concat into `big` refused with `DIAG-I2`; `big` ≤ 10,000 blocks; no OOM (= CA's load) |
| **I3** multiplicity at the server (supporting) | 1 | `dfs.namenode.handler.count=2` (this arm only, V6 exception) | as T-def | ≤ 2 calls build at once, the rest wait in the call queue; no OOM |
| **ST** stock client (supporting) | 1 | defaults | `StockBatch`, 10 threads, `<100 × big>` | O1 on the server; every client call fails with the 128 MiB client limit |
| **T-2G, T-8G, T-16G** (V7 search, supporting) | 1 each | `HADOOP_HEAPSIZE_MAX` = 2g / 8g / 16g; dump on OOM at 8g | as T-def | O1 at k = 1, 1–2, 2–3 |
| **CA-8G, CA-16G** (layer 2's own boundary, supporting) | 1 each | 8g / 16g | as CA | OOM at 8 GiB; 16 GiB either |

**Diagnostic build 1 (I1)** — separate distribution copy whose `hadoop-hdfs-3.4.2.jar` is rebuilt from a `copy-source.sh` copy
(`mvn -o -pl hadoop-hdfs-project/hadoop-hdfs package -DskipTests`; diff in `harness/i1/`); the unpatched build must still give O1.
In `FSNamesystem.getBatchedListing`, before the loop `int locationBudget = dir.getLsLimit();`; after `numEntries += …`
(`:4297`), for each `HdfsLocatedFileStatus` in the partial listing subtract `getLocatedBlocks().locatedBlockCount() ×
getReplication()` (the rule of `FSDirStatAndListingOp.java:269-283`, EC as there); next to the `numEntries` break (`:4323`) add
`if (needLocation && locationBudget <= 0) break;` and log `DIAG-I1 batched listing stopped at path index <i>` once per call.
≈ 12 lines. The existing `hasMore`/`startAfter` branch (`:4333-4365`) then pages the rest, as it already does for the entry
limit. Attribution patch, not a proposed fix.

**Diagnostic build 2 (I2)** — B9 §2.8 "Diagnostic build 2" unchanged (≈ 8 lines in `FSDirConcatOp.concat`).

**Attribution (combo playbook).** One removal per ingredient: multiplicity → CC (and I3), stacked layer → CB, gap → CA (and
I1 for layer 2's own gap, I2 for the bypass). The endpoint is **joint** if T-def is 3/3 and CA, CB and CC are each 0/3.

**V-mapping:** V1 = T-def 3/3; V2 = CA (nearest), CB, CC (3 each); V3 = histograms/dump/jstack vs the counted blocks per file,
paths per call and `FilesInGetListingOps`, R from "Large response size"; V4 = I1 3/3 (I2, I3 supporting); V5 = first error +
dump (T-def run 1, T-8G, R0), GC log + jstack in runs 2–3; V6 = every capacity setting default in T and C arms (§2.3); V7 = the
JVM-default heap (shipped), 2/8/16 GiB supporting.

### 2.9 Owner calls and open points (not design changes)

1. **New candidate row OC-266** (`phase-2 (S1)`, batched per-path location budget) was added during stage 1, as OC-263–265
   were; please confirm. Its **standalone** shape (layer 2 on legal data, a `B` case) is predicted to OOM at ≤ 8 GiB with
   no bypass and only 10,000 one-byte files (CA-8G here is one supporting run of it); S1 marks the row `picked: S1`. Should
   it also get its own B design (boundary ≈ 16 GiB, like B8/B9), or stay a layer of S1?
2. **Repeated paths.** The design repeats one path 100 times (the protocol accepts it; so does the stock client API). If the
   owner reads that as crafted input, the distinct-path variant needs 100 concat-built files of N = 49,152 (≈ 4.9M one-byte
   files, ≈ 2–7 h build) — or 100 distinct `legal`-size directories for CA. Recommended: accept repeats (a request field the
   client chooses; no corrupt input).
3. **Dependence on B9's enabler.** S1's stage 3 is B9's concat bypass; if B9's G step finds a block-count check on `concat`
   (B9 O4), S1 is refuted at stage 3 too (O4). S1 can run before or after B9; they share no data.
4. **The batched API is `@InterfaceStability.Unstable` on the client** (`BatchListingOperations.java:33-34`) but the server RPC is
   always on; the threat model (any user name over port 8020) is unaffected.

Stage 3-b note (not part of the design): every step is an ordinary client action by **any user name** with a writable
directory (create + concat of its own files, then batched listings of its own file); under Kerberos any principal with a
writable directory. The NameNode is the victim (all HDFS users).

`sha256 of §1–§2 at freeze: 09e9c2353220d16e5bb321f02c30d9953af127c35053fa3e92113d4cf8d1fe38` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
