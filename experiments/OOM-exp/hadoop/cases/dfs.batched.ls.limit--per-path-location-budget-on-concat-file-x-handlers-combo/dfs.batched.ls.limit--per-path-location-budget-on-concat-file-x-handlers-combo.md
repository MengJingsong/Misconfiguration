# S1 — NameNode located-response stack: 10 handlers × 100 batched paths (each with its own `dfs.ls.limit` location budget) × a `concat`-built 49,152-block file (past `max-blocks-per-file`) — heap OOM at the JVM-default heap that no layer reaches alone  <!-- file: hadoop/cases/dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo.md -->

| Field | Value |
|---|---|
| Case ID | `S1` = `hadoop:S1` (S = stacked combo case: convergence → stack → bypass, README "ID prefixes", [combo playbook](../../../combo-playbook.md); first Hadoop combo) |
| From | `hadoop:OC-266` (new row, `phase-2 (S1)`: the batched-listing layer, found while designing this case) stacked on the holder and enabler of `hadoop:OC-141` (designed as B9, not re-picked; cited) |
| Phase-1 case file | none for the stack. Layers: OC-141 → [`MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous.md) (order 35); OC-266 → none (its constraint `dfs.batched.ls.limit` is orders 165/166/953 of Jingsong's stage-3 queue, band B, not deep-read) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read at `systems/hadoop/source/` of this repository, unmodified); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (read-only node inspection of `pc85` only; nothing run) |
| Stage 2 (verify) | fresh OOM-agent session working as Jingsong, 2026-12-07, `pc85` (07:47–14:48 MST): 27 runs, ≈ 7.0 h of node time; notes N1–N5 and amendments A1–A3 in [`amendments.md`](amendments.md) |
| Verdict | **true positive** — `verified-OOM · deployment`, combo (convergence + stack + bypass), mixed (a caught handler OOM counts, owner 2026-12-06) |
| Client type | malicious — 49,152-block file built from one-byte files + concat, then getBatchedListing naming it 100 times per call on 10 connections; deliberate repetition (stock client arm ST also OOMed) (owner rule 2026-12-08) |

**Domain:** NameNode Java heap (one budget; no direct memory, no container). **Stages (combo playbook):** 0 ceiling sheet
(§2.4); 1 multiplicity — the 10 default IPC handlers (`dfs.namenode.handler.count`) each building one located response;
2 stack — a surge of up to 100 per-path located listings inside **one** call (`getBatchedListing`, `dfs.batched.ls.limit`),
each path with its own fresh `dfs.ls.limit` location budget; 3 accounting gap — **bypass** of
`dfs.namenode.fs-limits.max-blocks-per-file` by `concat` (B9's enabler), so each path's whole file has N = 49,152 blocks
instead of ≤ 10,000. **Regime:** default (shipped `*-default.xml`, bring-up settings only). **Main budget:** the
JVM-default heap (no `HADOOP_HEAPSIZE_MAX`; 30.0 GiB on a 125 GiB node), where the claim lives; 2/8/16 GiB supporting.

## Summary

- **Conclusion (stage 2): true positive, `verified-OOM · deployment`** (§4). On `pc85` at shipped defaults and the JVM-default
  heap (30.0 GiB), one `simple`-auth user's concat-built 49,152-block file named 100 times in 10 concurrent `getBatchedListing`
  calls → NameNode `OutOfMemoryError: GC overhead limit exceeded` at 453 / 494 / 557 s (3/3), caught in IPC handlers building the
  located listings (first error also in a Jetty thread in 1 run), the live heap 98 % `LocatedBlock` build (≈ 8 calls' worth =
  3.8 × S_call), no call answered, service not recovered after the attack (process up). Controls CA (legal file), CB (one path
  per call), CC (2 calls) 0/3 each — CC narrowly (old generation 95.5–96.8 % after full GC, retained trees of answered calls);
  I1 (one location budget per call) 0/3, API still usable (I1-RD); I2 (concat checks the limit) refuses `big` at 10,000 → no OOM;
  I3 (2 handlers) no OOM but 100 % STW service loss (O6); ST (stock client) OOM at 517 s; T-2G/8G/16G OOM at 25/109/332 s;
  layer 2 alone: CA-8G OOM (127 s), CA-16G 100 % STW without OOM. Owner calls in §4.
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

Run by a fresh OOM-agent stage-2 session working as Jingsong, 2026-12-07 07:45 – 14:48 MST (node clock), node **`pc85`**
(lock `/mydata/s4/NODE-LOCK` taken 07:47:53 MST). Freeze hash `09e9c235…` checked before any run. Every deviation is dated in
[`amendments.md`](amendments.md) (implementation notes N1–N5, amendments A1–A3, all written before the readings they affect).
Harness: [`harness/`](harness/) (`golden.sh`, `run.sh`, `batch.sh`, `BatchFlood.java`, `StockBatch.java`, `BuildConcat.java`
and `NnProbe.java` (B9's, unchanged), `jsum.py`, `summarize.py`, `gcstw.py`, `stwpre.py`, `onoom.sh`, `hprof-oome.py`,
`mkdiag.sh`, `i1/`, `i2/`, `spec-*.txt`). Small per-run excerpts: [`logs/<run>/`](logs/) (run log, endpoint, summary JSON,
histograms, thread-dump summaries `overlap.log`, GC/STW, probe, NameNode markers); raw logs, GC logs and full thread dumps
stayed on the node (§3.12).

### 3.1 Environment and configuration audit

- **Node:** `pc85` (`pc85.cloudlab.umass.edu`), 32 cores, 125 GiB RAM, Ubuntu 22.04, kernel `5.15.0-203-generic`, `/mydata`
  703 GB free; an 8 GiB swap partition, excluded for the NameNode by its transient systemd scope (`MemorySwapMax=0`,
  `memory.swap.max` 0, `memory.max` max: no container limit). Nothing else ran on the node (checked at lock time).
- **Build:** `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied to `dist-base` (hdfs jar sha256 `87f1a7ae…`) and
  per run into the run folder; I1 build `cbe920e1…`, I2 build `5632f4a0…` (N2; diffs `harness/i1/i1-FSNamesystem.java.diff`,
  `harness/i2/i2-FSDirConcatOp.java.diff`).
- **JDK/GC:** OpenJDK `1.8.0_514`, Parallel GC (`-XX:+UseParallelGC`, `NewRatio` 2, `UseGCOverheadLimit` on); the NameNode
  command line has no `-Xmx` in the default-heap arms: `MaxHeapSize` = **32,210,157,568 B (30.0 GiB)**, `MaxNewSize`
  10,736,369,664 (`vmflags.txt`; jstat capacity 30,716–30,718 MiB). Instruments (N3, A2, A3): GC log with stop times; heap dump
  on OOM where §2.3/A3 says; `-XX:OnOutOfMemoryError=onoom.sh`.
- **Capacity settings (V6), every T and C arm (`getconf.txt`):** `dfs.batched.ls.limit` 100, `dfs.ls.limit` 1000,
  `dfs.namenode.fs-limits.max-blocks-per-file` 10000, `dfs.namenode.handler.count` 10, `min-block-size` 1048576,
  `ipc.server.handler.queue.size` 100, `ipc.server.max.response.size` 1048576, `ipc.maximum.data.length` and
  `ipc.maximum.response.length` 134217728, `ipc.server.max.connections` 0, `dfs.namenode.max.op.size` 52428800,
  `dfs.namenode.max.objects` 0, `dfs.blocksize` 134217728, `fslock.fair` true, `read-lock-reporting-threshold-ms` 5000,
  `accesstime.precision` 3600000, `block.access.token.enable` false, `caching.enabled` true, safe mode 0.999f / 30000,
  `blockreport.split.threshold` 1000000, `incremental.intervalMsec` 0, `file.close.num-committed-allowed` 0,
  `hadoop.security.authentication` simple, `dfs.permissions.enabled` true. Heap-derived maps at 30.0 GiB: `BlocksMap` 2^26,
  `INodeMap` 2^25, `cachedBlocks` 2^23, retry cache 2^20 entries (`maps.txt`). Site files: `fs.defaultFS`,
  `hadoop.tmp.dir`, name/data directories and `dfs.replication=1` only (`conf-diff.txt`); arm I3 adds
  `dfs.namenode.handler.count=2` (its V6 exception).
- **B (baseline, full-GC histogram 30 s after safe mode OFF):** 476.0–476.1 MB at the default heap (the heap-derived hash
  tables: 4 `LightWeightGSet$LinkedElement[]` = 440.4 MB), 133.1 MB at 8 GiB (R0).

### 3.2 Step G — golden state (once, diagnostic; 07:55:43 – 07:56:41 MST)

Format; NameNode 4 GiB + DataNode 2 GiB; `/user/attacker/{b,c}` (owner `attacker`), `/user/victim`; builder as user `attacker`
with the stock `FileSystem` (P = 64): `b/big` = 1 + 4 × 10,000 + 9,151 = **49,152** one-byte blocks (49,151 source files in 16 s,
≈ 3,700 files/s, 0 write retries), `c/legal` = 1 + 9,999 = **10,000** (3 s). **Every concat SUCCESS**, no "maximum number of
blocks" error (`limit-errors.txt` 0): the enabler holds (O4 not observed). `fsck` HEALTHY for both (49,152 and 10,000 blocks
of 1 B); `BlocksTotal` 59,152, `MissingBlocks` 0; saveNamespace; name directory 28 MB, data 467 MB
([`logs/golden/`](logs/golden/)). Every run started from a copy of this name directory and checked `BlocksTotal` 59,152 /
`MissingBlocks` 0 at start.

### 3.3 R0 — reachability and calibration (8 GiB, diagnostic; 07:56:41 – 07:59:16 MST)

| Step | Load | Result |
|---|---|---|
| (a) | c = 1, m = 1, 3 calls | 1 listing, 1 entry, **49,152 located blocks** (fileLength 49,152), response 14,468,372 B; 0.8 s / 0.24 s / 0.20 s |
| (b) | c = 1, m = 10 (the same path 10 ×), 3 calls | **10 listings × 49,152 blocks** (491,520), `parentIdx` 0…9, 144,683,369 B; 1.4–3.1 s — repeated paths accepted, each whole |
| (c) | c = 1, m = 30, 3 calls, histogram every ≈ 1 s | 30 × 49,152 = 1,474,560 blocks, 434,050,030 B; 10–14 s per call (slowed by the forced full GCs); peak `histo-c-8` 2.94 GB with 1,474,590 `LocatedBlock` + 2,596,471 `LocatedBlockProto` (the in-flight call and the previous call's retained tree) |
| (d) | B | 133.1 MB |

Serialized **r = 294.4 B/block** in every response (design 305–340; `4,915,200 × r` = 1.447 GB < 1.9 GB → m stays 100, rule
§2.5). **pb ≈ 763 B/block** (one whole retained tree after (b) and after (c)), **lb ≈ 561 B/block** (from `histo-c-8`), **s ≈
1,324 B/block** (design 1,336) → S_call ≈ 6.06 GiB (design 6.12): §2.4 stands, no O5/O7 amendment (dated line in
`amendments.md`). No OOM at 8 GiB (no dump). Side reading: after each step one whole protobuf tree of the last call stayed
live (1.26 GB after (c)) until the next step's new connection — the closed-connection retention of U6 (A1) and B9 (R0).

### 3.4 T-def — test arm at the JVM-default heap (V1; c = 10, m = 100, `big`, wave mode)

| Run | Attack start (MST) | First OOM (s into attack) | First OOM thread (source) | Handlers in the batched build | Live heap at the endpoint (full-GC histogram) | `LocatedBlock`s live (calls' worth of 4,915,200) | STW before the OOM | Attack calls answered | Probe |
|---|---|---|---|---|---|---|---|---|---|
| 1 (dump) | 08:01:48 | **557** (`GC overhead limit exceeded`, JVM report in `.out`) | not named: the `.log` stops at 08:08 (log4j `RootLogger` lock held by a stalled Jetty thread), all 10 handlers still building afterwards; dump deleted before A3 | 10 / 10 from +2 s to the end | 25,050.5 MB (B 476.1) | 39,537,488 (8.04) | 97 % of 557 s; ≥ 90 % windows from +17 s | 0 / 10 | last OK at +0 s; 0 / 7 during the attack |
| 2 | 08:26:11 | **453** (A2 timer 1796657624300) | **IPC Server handler 8, `getBatchedListing`**: `OutOfMemoryError: GC overhead limit exceeded` at `BlockManager.createLocatedBlock(:1528)` ← `createLocatedBlocks(:1601)` ← `FSDirStatAndListingOp.createFileStatus(:452)` ← `getListing(:240)` ← `FSNamesystem.getBatchedListing(:4283)`, caught by `Server$RpcCall.run(:1246)` (WARN logged 7 s later) | 10 / 10 | 22,709.1 MB | 35,772,882 (7.28) | 96 % of 453 s; ≥ 90 % from +24 s | 0 / 10 | last OK at +0.4 s; 1 / 7 |
| 3 (dump, A3) | 08:40:54 | **494** | **Jetty acceptor** (dump: fake `OutOfMemoryError.<init>` over `AbstractEndPoint.<init>` ← `ServerConnector.newEndPoint` ← `ManagedSelector$Accept.run`, caught, WARN by `ManagedSelector`), and in the same log second **IPC Server handler 0, `getBatchedListing`**: `GC overhead limit exceeded` at `LocatedBlock.convert(:135)` ← `BlockManager.newLocatedBlock(:5430)`, caught | 10 / 10 | 25,051.6 MB | 39,540,550 (8.04) | 95 % of 494 s; ≥ 90 % from +45 s | 0 / 10 | last OK at +0 s; 0 / 6 |

Readings common to the three runs: every handler entered the batched build within 2 s of the first wave (`overlap.log`:
`build=10` from the first sample; the 10 calls never split — no lock wait, O8 not observed); the old generation filled
(20,478 MiB of 20,478) and full GCs ran back to back (59–73 per run, heap after full GC up to 23,891 MiB = 0.78 of H); no
call reached the conversion phase before the OOM (0 `LocatedBlockProto` in the endpoint histograms): the 10 builds advance
together and exhaust the heap at **≈ 8 calls' worth of `LocatedBlock`s, i.e. 3.8 × S_call** (24.6 GB above B at 621 B/block,
measured lb; §2.4's k₁ ∈ [3, 6] in S_call units, O7 not triggered). The live heap at the endpoint is **98 % D1** (growth above
B, all of it `LocatedBlock`, `DatanodeInfoWithStorage`, `Token`, `Text`, `ExtendedBlock`, `String`/`byte[]`/`char[]` per block
in proportion 1:1 with the located blocks). The NameNode process stayed up in every run; no attack call and almost no
probe call was answered from the first seconds of the attack to the end of the run; after the attacker closed its connections the
other in-flight builds kept going (overlap: 8–10 handlers still building at the end, one reached `convert`), so the heap
stayed pinned (histo-end 24.6–24.9 GB) and the probe did not recover in the 120 s window (the §2.7 "recovers when it stops"
prediction failed; the B9 behaviour). Dumps: run 1 35,547,351,116 B (sha256 `62fe2024…`), run 3 35,548,692,930 B
(`529b892f…`), both deleted (`logs/deleted-dumps.txt`).

### 3.5 Controls CA, CB, CC — one ingredient removed each (V2; default heap, 15 min of waves + 120 s recovery)

Old-generation capacity 20,970,496 K (20,479 MiB) in every default-heap run; "after full GC" = whole heap after the full GCs
of the attack (GC log), worst of the run.

| Run | Attack start (MST) | OOM | Calls answered (all SUCCESS) | Blocks per response | Heap after full GC, max (old gen after full GC, max) | Worst 60 s STW | Handlers building at once | Probe during attack / last 60 s | Live at run end (full-GC histogram) |
|---|---|---|---|---|---|---|---|---|---|
| CA-1 (`legal`, c 10, m 100) | 09:00:40 | **no** (900 s) | 550 (55 waves), p50 14–38 s | 1,000,000 (100 × 10,000), 298,026,140 B | 16,435 MiB (16,830,418 K = 80 %) | 62 % | 10 | 354 / 354, p99 16.3 s / 62 / 62 | 6,580 MB (8,000,801 `LocatedBlockProto`) |
| CA-2 | 09:19:28 | **no** | 550 | same | 15,355 MiB | 61 % | 10 | 353 / 353 / 63 / 63 | 6,580 MB (8.0 M) |
| CA-3 | 09:38:15 | **no** | 522 | same | 16,603 MiB | 72 % | 10 | 343 / 343 / 63 / 63 | 7,344 MB (9.0 M) |
| CB-1 (`big`, c 10, m 1) | 09:57:03 | **no** | 17,657 (1,766 waves), p50 0.45–1.5 s | 49,152, 14,664,984 B | 695 MiB (old ≤ 1,830 MiB) | 3 % | 10 | 904 / 904, p50 141 ms / 61 / 61 | 730 MB |
| CB-2 | 10:15:46 | **no** | 17,920 | same | 494 MiB | 3 % | 10 | 903 / 903 / 61 / 61 | 519 MB |
| CB-3 | 10:34:29 | **no** | 18,290 | same | 480 MiB | 3 % | 10 | 904 / 904 / 61 / 61 | 504 MB |
| CC-1 (`big`, c 2, m 100) | 10:53:13 | **no** | 52 (26 waves), p50 29–64 s | 4,915,200, 1,466,494,540 B | 19,828 MiB (20,304,424 K = **96.8 %**) | 79 % | 2 | 436 / 436, p99 18.9 s / 63 / 63 | 7,978 MB (9,830,601 = 2 calls' trees) |
| CC-2 | 11:12:01 | **no** | 52, p50 28–75 s | same | 19,798 MiB (20,273,879 K = 96.7 %) | **95 %** (11:22:35) | 2 | 451 / 451, p99 13.8 s / 63 / 63 | 7,978 MB (2 trees) |
| CC-3 | 11:30:48 | **no** | 56 | same | 19,558 MiB (20,027,679 K = 95.5 %) | 79 % | 2 | 474 / 474, p99 11.3 s / 62 / 62 | 467 MB (released) |

- **No control reached an OOM (0/9)**: the stack is joint on the pre-registered criterion (§2.8 "Attribution"), O9 not observed.
  Every response was whole and as predicted (CA 100 listings × 10,000 blocks, CB one listing of 49,152, CC 100 × 49,152;
  `GetListingOps` / `FilesInGetListingOps` = calls + probe, × 100 for m = 100), no `RemoteException`.
- **CB** (surge off) is far below: ≤ 0.7 GiB after full GC, 3 % STW, the probe unaffected — B9's own call at N = 49,152.
- **CA** (bypass off) holds 10 whole 1-M-block calls: ≤ 16.6 GiB after full GC (prediction ≤ B + 16.4 GiB = 16.9 GiB: met), 61–72 %
  STW (< 90 %: met), every probe answered (p99 14–16 s).
- **CC** (multiplicity off, 2 calls) is a **near miss**: 2 calls in flight (≈ 2 × 6.1 GiB) plus the protobuf trees of the previous
  2 calls that stay live after their connections close (≈ 2 × 3.75 GB, the R0 side reading) filled the old generation to
  95.5–96.8 % after full GC in all three runs, 0.7 GB short of it; heap after full GC 19.6–19.8 GiB exceeded the predicted
  ≤ B + 16.1 GiB (16.5 GiB) by ≈ 3.3 GiB (the retained trees were not in §2.4's ceiling for CC), and CC-2 had one 60 s window at
  95 % STW (prediction < 90 % in every window: missed once). Still no OOM in 3 × 15 min, every attack call answered and every
  probe answered (p99 11–19 s). Read in §4.
- After the attack, the protobuf trees of the last calls stayed live in CA (8–9 calls' worth, 6.6–7.3 GB) and CC-1/2 (2 calls,
  8.0 GB) until a later connection; CC-3 released them (467 MB). Same retention as R0 (side reading, not claimed).

### 3.6 I1 — one location budget per batched call (V4; diagnostic build 1, T-def's load, default heap)

| Run | Attack start (MST) | OOM | Calls answered (all SUCCESS) | Each response | `DIAG-I1` lines | Heap after full GC, max | Worst 60 s STW | Probe during attack / last 60 s |
|---|---|---|---|---|---|---|---|---|
| I1-1 | 11:49:32 | **no** (900 s) | 18,438 (1,844 waves), p50 0.43–1.3 s | 1 listing of 49,152 blocks, `hasMore` = true, `startAfter` set, 14,664,971 B | 18,440 (= calls + probe), all "stopped at path index 0 of 100 (location budget −48152)" | 624 MiB | 3 % | 902 / 902, p50 137 ms, p99 508 ms / 61 / 61 |
| I1-2 | 12:08:14 | **no** | 18,200 | same | 18,210, all index 0 | 454 MiB | 3 % | 903 / 903 / 61 / 61 |
| I1-3 | 12:27:02 | **no** | 17,560 | same | 17,570, all index 0 | 445 MiB | 3 % | 903 / 903 / 61 / 61 |

The patch did what §2.8 says and nothing else: the first path spends the call's whole budget (1,000 − 49,152), the loop stops
after it, and the existing `hasMore`/`startAfter` branch returns the rest for paging; the calls now cost what CB's do (≈ 0.5
GiB heap after full GC, 3 % STW, probe unaffected), against T-def's OOM at 453–557 s with the same load and the same build
otherwise. Prediction (no OOM; 1 listing of 49,152 with `hasMore`; ≤ B + 1 GiB; probe ≥ 99 %) met 3/3. NameNode "Large response
size" WARNs: 14,665,006 B per call (T-def/CC: 1,466,494,540 B).

### 3.7 Supporting arms I1-RD, I3, ST (default heap)

- **I1-RD** (12:45:45 MST, build 1, stock `DistributedFileSystem.batchedListStatusIterator` on 100 × `legal`, 1 thread, walked
  to the end, client `ipc.maximum.response.length` default): **100 listings, 100 entries, 1,000,000 located blocks in 12.2 s**,
  100 RPCs of 2,980,322 B each (NameNode "Large response size"), 100 `DIAG-I1` lines, one per path index 0…99 — the client
  pages through `hasMore`/`startAfter` transparently. Heap after full GC 445 MiB, probe 17 / 17 and 61 / 61. Prediction met: the
  fix keeps the API usable.
- **I3** (12:49:40 MST, `dfs.namenode.handler.count=2`, T-def's load): ≤ 2 calls built at once (`overlap.log`: `handlers=2`
  throughout), the other calls waited in the call queue, and **no OOM in 900 s** — but not because the heap stayed low: 16 calls
  were answered (10 in wave 0 over 175 s, 6 of wave 1, the last at 12:56:31 = +411 s), then the two handlers stayed in
  `convert` to the end of the run, **heap after full GC 23,891 MiB (the T-def plateau, old generation 100 %)**, 140 full GCs,
  **100 % STW** in every 60 s window from 12:58:05 to the end, the probe 4 / 12 during the attack and 0 / 1 after it (NameNode
  unresponsive; `end check` empty), JVM up. The end histogram (after the attacker had closed, 25,052 MB) holds the two
  in-flight builds (9,830,600 `LocatedBlock`) **plus 24,706,296 `LocatedBlockProto` = 5.03 whole response trees of calls
  already answered**, and 40 live `Server$RpcCall`. So with 2 builders the heap is still filled — by finished calls' protobuf
  trees that stay reachable after their responses were written (holder not identified: no dump in I3; `RpcCall.rv` is
  never cleared after the response is sent, `Server.java:1175`/`:1210`, only `rpcResponse` is, `:1876`). Prediction ("no OOM")
  met literally; its premise (two builders keep the heap low) failed: outcome **O6 (≥ 90 % STW ≥ 60 s without OOM)** for this
  supporting arm. Read in §4.
- **ST** (13:09:39 MST, stock client, 10 threads, `<100 × big>`, no paging; dump on): server **OOM at 517 s**
  (`GC overhead limit exceeded`, `.out`; dump 35,532,123,976 B in 164 s, sha256 `e6ca3657…`, deleted). First OOM thread (A3,
  dump): a **Jetty selector** thread (`EatWhatYouKill` ← `ManagedSelector$SelectorProducer.processUpdates` ← `ArrayDeque.iterator`),
  caught and logged by Jetty; in the same millisecond of the log **IPC Server handler 1, `getBatchedListing` Call#2 Retry#0**
  logged its own `GC overhead limit exceeded` (caught: "caught an exception"), and a Jetty `/jmx` request (the sampler's) a third.
  All 10 handlers in the batched build from +2 s; endpoint histogram 25,036.5 MB with 37,381,819 `LocatedBlock` (7.6 calls'
  worth); STW 97 % of the 517 s, ≥ 90 % windows from +27 s; probe 2 / 10, none after. Client side: **all 80 stock calls failed with
  `SocketTimeoutException` after 120 s** (`ipc.client.rpc-timeout.ms`), never reaching the 128 MiB response limit the prediction
  named; each `StockBatch` thread sent its next call 200 ms after each timeout (handler 1's OOM was on Call#2 of its
  connection), while the builds of the abandoned calls went on. Server endpoint as predicted (O1 with the stock client); the
  client failure mode differs from the prediction (timeout, not the length limit).

### 3.8 V7 sweep T-2G / T-8G / T-16G (supporting; T-def's load, `HADOOP_HEAPSIZE_MAX` set, dump on OOM per §2.3/A3)

| Run | Attack start (MST) | B | First OOM (s) | First OOM thread (dump, A3) | Live at the endpoint (full-GC histogram) | `LocatedBlock`s live (calls' worth) | STW before the OOM | Attack calls | Dump (deleted) |
|---|---|---|---|---|---|---|---|---|---|
| T-2G | 13:32:11 | 49.9 MB | **25** | **IPC handler, `getBatchedListing`** (`LocatedBlock.convert(:135)` ← `newLocatedBlock(:5430)` ← `createLocatedBlocks` ← `FSNamesystem.getBatchedListing(:4283)`), caught; 31 handler OOM WARNs in the log; `NameNodeResourceMonitor` also died of an uncaught OOM (`.out`) | 1,514.7 MB | 2,358,988 (0.48) | 94 % of 25 s | **8 `RemoteException(java.lang.OutOfMemoryError)`** returned | 2,376,891,233 B, `75dadaf8…` |
| T-8G | 13:38:46 | 143.0 MB | **109** | **IPC handler, `getBatchedListing`** (`Token.<init>` ← `LocatedBlock.<init>` ← `createLocatedBlock` ← `createFileStatus(:452)` ← `getListing(:240)`), caught (`Server$RpcCall.run(:1246)`); first log WARN handler 8 | 6,680.4 MB | 10,531,924 (2.14) | 94 % of 109 s; ≥ 90 % from +0 s | 0 answered | 9,481,761,671 B, `d5a1aecd…` |
| T-16G | 13:47:20 | 254.1 MB | **332** | **`GcTimeMonitor`** daemon thread (uncaught, "Exception in thread GcTimeMonitor …": that thread died); IPC handlers 3, 5, 8 logged caught `getBatchedListing` OOMs in the same second | 13,362.8 MB | 21,100,099 (4.29) | 97 % of 332 s; ≥ 90 % from +9 s | 0 answered | 18,957,280,013 B, `837e26ed…` |

All 10 handlers were in the build from +2 s in every run; NameNode process up at the end of every run, service not recovered
(probe 1/3, 0/2, 0/5 during the attack, 0/1 in the last 60 s); heap after full GC max 1,592 / 6,371 / 12,743 MiB of 2,039 /
8,192 / 16,384. Prediction (O1 at k = 1, 1–2, 2–3) met in S_call terms: the `LocatedBlock` volume at the OOM grows with the heap
at ≈ 0.27 calls' worth of located blocks per GiB (0.48, 2.14, 4.29, and 8.04 at 30.0 GiB, §3.4), i.e. the build is the holder at
every size, and at 2 GiB the first OOM is already inside one call (0.48 × 4,915,200 blocks).

### 3.9 CA-8G / CA-16G — layer 2 alone on legal data (supporting; CA's load, `legal`, no bypass)

- **CA-8G** (14:01:30 MST, B 143.0 MB): **OOM at 127 s** (A2 timer; no dump in this arm), first logged in **IPC Server handler 5,
  `getBatchedListing`**, `GC overhead limit exceeded` in the protobuf conversion (`LocatedBlockProto$Builder.addAllStorageIDs`
  ← `PBHelperClient.convertLocatedBlock(:1040)` ← `ClientNamenodeProtocolServerSideTranslatorPB.getBatchedListing(:802)`), caught;
  handlers 7 and 2 followed. Endpoint histogram 6,019 MB: 9,000,900 `LocatedBlock` (9 calls of 1,000,000) + 422,966
  `LocatedBlockProto`; STW 96 % of the 127 s; the attacker got **2 `RemoteException(java.lang.OutOfMemoryError)`** and no whole
  response. Unlike every `big` arm it **recovered**: end histogram 132.1 MB (≈ B), probe 61 / 61 in the last 60 s. Prediction (OOM
  at 8 GiB) met.
- **CA-16G** (14:09:36 MST, B 254.2 MB): **no OOM in 900 s**, but the first wave's 10 calls (answered after 36–37 s, 298 MB each) were
  the only ones: the second wave's 10 builds ran for the remaining ≈ 860 s under **100 % STW** (342 full GCs, heap after full GC
  12,687 MiB of 16,384, the old generation full), probe 4 / 12 during the attack and 0 / 1 after it. End histogram 13,304 MB =
  10 builds in progress (10,001,000 `LocatedBlock`) + 9,273,720 `LocatedBlockProto` (≈ 9.3 of wave 0's answered trees, still live).
  Prediction ("either") met: **O6** (service loss without OOM) for layer 2 alone at 16 GiB.
- So OC-266's standalone shape (no bypass, one legal 10,000-block file) OOMs at 8 GiB and holds the NameNode in GC thrash at
  16 GiB; at the JVM default (30.0 GiB, CA ×3) it stays below with 61–72 % STW.

### 3.10 I2 — `concat` checks `max-blocks-per-file` (supporting; diagnostic build 2, fresh format, G rebuilt)

Format with the I2 jar (`5632f4a0…`, N2), G rebuilt the same way (`golden-i2`, 14:27:47 – 14:28:37 MST): the first concat into
`b/big` made it 10,000 blocks; the **second was refused**: `RemoteException: DIAG-I2 concat would make 19999 blocks >=
max-blocks-per-file 10000` (`FSDirConcatOp.concat(:75)`), the builder stopped with `big` at **10,000 blocks** (its 9,999 unconcatenated
sources stayed, `FilesTotal` 10,008, `BlocksTotal` 29,999); `legal` built normally (10,000) ([`logs/golden-i2/`](logs/golden-i2/)).
**I2 run** (14:30:08 MST, T-def's load on that `big`): **no OOM in 900 s**; 430 calls answered, each 100 listings × 10,000 blocks
(1,000,000; = CA's load), p50 18–39 s; heap after full GC max 18,818 MiB, worst 60 s STW 71 %; probe 283 / 283 (p99 20.1 s) and
62 / 62 in the last 60 s; end histogram 7,342 MB with 9,000,901 retained `LocatedBlockProto` (deviation 4). Prediction (the second
concat refused with `DIAG-I2`, `big` ≤ 10,000 blocks, no OOM = CA's load) met.

### 3.11 Deviations from the predictions (§2.7), all recorded, none a design change

1. **No recovery after the attack (T-def, ST, T-2G/8G/16G).** §2.7 predicted heap back to B ± 0.5 GiB and the probe back within
   120 s; instead the builds of calls whose connections had closed went on (8–10 handlers still building at the run's end), the
   heap stayed at the plateau and the probe never recovered — the stronger outcome, as in B9. Only CA-8G (legal data) recovered.
2. **Time to the OOM at the default heap was 453–557 s**, not "≈ 10 s – 5 min": every handler builds in lockstep from +2 s, the
   heap reaches the old-generation limit at ≈ 6–7 calls' worth, and GC thrash (≥ 90 % STW from +17–45 s) stretches the rest. The
   OOM comes at ≈ 8 calls' worth of `LocatedBlock`s (3.8 × S_call), inside §2.4's k₁ ∈ [3, 6] (O7 not triggered). No call reached
   `convert` before the endpoint; the attacker got 0 whole responses and no `RemoteException` at 30.0 GiB (8 at 2 GiB, 2 in CA-8G).
3. **The first `OutOfMemoryError` is not always a handler's.** Under thrash the thread that allocates next takes it: an IPC
   handler (T-def 2, T-2G, T-8G), a Jetty acceptor/selector thread (T-def 3, ST; the sampler's `/jmx` polls keep Jetty busy),
   the `GcTimeMonitor` thread (T-16G); handlers took their own caught OOMs in the same second in every named case.
   Daemon threads died of uncaught OOMs: `GcTimeMonitor` (T-16G), `NameNodeResourceMonitor` (T-2G) — the process stayed up
   (no O2).
4. **Retained protobuf trees of answered calls.** After a call's response was written, its `LocatedBlockProto` tree often stayed
   live: one after each R0 step, 8–9 calls' worth in CA and I2, 2 in CC, 5 in I3, ≈ 9 in CA-16G (released in CC-3 and CA-8G). It
   pushed CC's heap after full GC to 19.6–19.8 GiB (prediction ≤ 16.5 GiB) and turned I3 into GC thrash (item 5). Holder not
   identified (no dump in those arms); `RpcCall.rv` is not cleared after the response is sent (`Server.java:1175`, `:1210`, `:1876`).
5. **I3 (2 handlers) did not keep the heap low** (O6 instead of the predicted calm no-OOM), and **CC-2 had one 95 % STW window**
   (prediction < 90 %).
6. **ST's stock client failed by its 120 s RPC timeout**, not by the 128 MiB response limit, and kept re-sending.

### 3.12 Run count, time, node leftovers and cleanup

**Runs:** G + R0 + T-def ×3 + CA ×3 + CB ×3 + CC ×3 + I1 ×3 + I1-RD + I3 + ST + T-2G/8G/16G + CA-8G/16G + G-I2 + I2 = **27** (plus
the aborted T-def-2 start, A2, no readings), within ≤ 30. Node time 07:47:53 – 14:48 MST ≈ **7.0 h** (estimate 6.5 h, cap 9 h);
no arm dropped. Batch driver: `harness/batch.sh` with `spec-1/2/2b/2c.txt`, detached (`setsid`), PID file
`/mydata/s4/DRIVER-S1.pid` removed by the driver at the end ([`logs/batch.log`](logs/batch.log)).

**Cleanup (14:48 MST):** `ps -u jason92 -o pid=,args=` on `pc85` lists only the login session's `systemd --user`/`sd-pam`
(Linger = no) and the checking `sshd`: no Hadoop daemon, attacker, probe, sampler, jstat or driver left (every run also checked
`leftover: 0`). Heap dumps: 6 written (T-def 1, T-def 3, ST, T-2G, T-8G, T-16G), each analysed (histograms, A3 thread trace)
and deleted (`logs/deleted-dumps.txt`: size, sha256 prefix, time); no `.hprof` left on `/mydata`. Trimmed: the distribution
copies `dist-base`, `dist-i1`, `dist-i2` (1.1 GB each; rebuildable from `/mydata/jingsong-s4/hadoop-base` + `harness/i1`, `i2`,
jar sha256 in N2), the aborted run's distribution copy, and both golden data directories (blocks). **Left on `pc85`:
`/mydata/jingsong-oom/S1/` 326 MB** — `runs/<run>/` 164 MB (per run: run log, configuration, NameNode/DataNode logs, GC log,
jstat, sampler, probe, thread-dump samples, histograms, summary), `golden/` 103 MB and `golden-i2/` 54 MB (name directories +
logs + builder events), `excerpts/` 4.3 MB (copied to `logs/`), `build-i1/`, `build-i2/` (diagnostic-build logs and class
files), `harness/` (identical to the repository's), `batch.log`, `deleted-dumps.txt`. `/mydata/jingsong-s4/` (the shared
3.4.2 build) untouched. Lock `/mydata/s4/NODE-LOCK` removed at 14:48 MST (`/mydata/s4/` left empty).

## 4. Conclusion (stage 2)

**Verdict: true positive.** **Protocol status: `verified-OOM · deployment`** — combo, mixed (convergence: 10 handlers + stack:
100 batched paths, each with its own `dfs.ls.limit` location budget + bypass: `concat` past `max-blocks-per-file`); caught
OOMs count (owner, 2026-12-06); the NameNode process stayed up but lost service until restart.

**Reason.** At shipped defaults and the JVM-default heap (30.0 GiB), one ordinary user (`simple` auth) who concat-builds one
49,152-block file of 1-byte blocks (every concat accepted; `max-blocks-per-file` = 10,000 is not checked by `concat`) and sends
10 concurrent `getBatchedListing` calls naming it 100 times drives the NameNode to `java.lang.OutOfMemoryError: GC overhead limit
exceeded` in **3/3 runs (453, 494, 557 s)**: all 10 IPC handlers build whole located listings in lockstep (each call 4,915,200
`LocatedBlock`s, because every one of the 100 paths gets a fresh location budget and a file path returns the whole file located),
the live heap at the endpoint is 98 % this build (≈ 8 calls' worth of `LocatedBlock`s = 3.8 × S_call, inside §2.4's k₁ ∈ [3, 6]),
handlers take caught OOMs in `getBatchedListing`, no call is answered from the first seconds, and service does not come back after
the attacker stops (in-flight builds of closed calls continue). Each ingredient removed alone stays below at the same heap —
legal 10,000-block file (CA) 0/3, one path per call (CB) 0/3, 2 concurrent calls (CC) 0/3 — and the intervention on layer 2 (one
location budget per batched call, I1) removes the OOM 3/3 with the API still usable (I1-RD pages through all 100 listings); I2
(`concat` checks the block limit) refuses the build at 10,001+ blocks and the same load becomes CA's (no OOM). The OOM also
occurs at 2/8/16 GiB (25 / 109 / 332 s) and with the stock client (ST, 517 s).

| Condition | Evidence | Met |
|---|---|---|
| V1 endpoint at the claimed regime | T-def 3/3 OOM at 30.0 GiB (JVM default, no `HADOOP_HEAPSIZE_MAX`), §3.4 | yes |
| V2 controls | CA 0/3, CB 0/3, CC 0/3 OOM in 15 min each, §3.5 (CC a near miss, below) | yes |
| V3 holder = mechanism | endpoint histograms: `LocatedBlock` + per-block objects 1 : 1 = 98 % of live growth, 8.04 / 7.28 / 8.04 calls' worth; responses 100 × 49,152 blocks, 1,466,494,540 B ("Large response size"), `FilesInGetListingOps` = 100 × calls; sweep 0.48 / 2.14 / 4.29 calls' worth at 2 / 8 / 16 GiB | yes |
| V4 intervention | I1 0/3 OOM, heap ≤ 0.6 GiB, probe 100 % (§3.6); I2 supporting (§3.10) | yes |
| V5 first error + stack | T-def 2 (handler 8 stack in `getBatchedListing`), T-def 3 / T-2G / T-8G / T-16G / ST dumps (A3), GC logs + 2 s thread-dump summaries | yes (first thread not always a handler, §3.11 item 3) |
| V6 defaults | every capacity setting default in T and C arms (`getconf.txt`), §3.1; I3's handler count is its own exception | yes |
| V7 heap | JVM default 30.0 GiB on the 125 GiB node (shipped behaviour); 2 / 8 / 16 GiB supporting | yes |

**Combo attribution (rigor).** The endpoint is **joint** on the pre-registered rule (§2.8: T-def 3/3 and CA, CB, CC each 0/3):
- **CB** (surge off) is far below: ≤ 0.7 GiB after full GC, 3 % STW, probe untouched.
- **CA** (bypass off) is below with margin: ≤ 16.6 GiB after full GC (old generation ≤ 80 %), 61–72 % STW, every call and probe
  answered. Layer 2 alone is *not* harmless at smaller heaps: CA-8G OOMs (127 s) and CA-16G stays in 100 % STW for 14 min without
  an OOM (§3.9) — so "each layer alone stays below" holds **at the JVM-default heap only**, which is the claim's regime (V7).
- **CC** (multiplicity off, 2 calls) stays below but **narrowly**: no OOM in 3 × 15 min, every call and probe answered, but the
  old generation reached 95.5–96.8 % after full GC (≈ 0.7 GB short) and CC-2 had one 95 % STW window, because the protobuf trees
  of the 2 previous answered calls stayed live beside the 2 builds (§3.11 item 4). The stack's multiplicity margin is therefore
  2 → ≥ 3 concurrent calls, consistent with k₁ ∈ [3, 6]; the claim "2 calls ≈ 12.2 GiB" in §2.4 under-counted the retained trees.
- **I3** (2 handlers, 10 connections) shows the multiplicity is not only the handler count: two builders plus the retained trees
  of answered calls reached the T-def plateau (23.9 GiB after full GC, 100 % STW, NameNode unresponsive) without an OOM in
  15 min (O6). Cutting handlers removes concurrent *builds* but not the heap exhaustion; I1 (layer 2) and I2 (the bypass) do.
- Narrowed statement: **the OOM needs all three ingredients at the default heap; GC-thrash service loss is reached with fewer**
  (layer 2 alone at 16 GiB; the stack with 2 handlers but 10 connections at the default heap).

**Owner calls and proposals (not decided here).**
1. **CC near miss.** Accept CC as "below" on the pre-registered criterion (recommended; the protocol counts OOMs), or ask for a
   CC with c = 3 to place the multiplicity boundary (predicted OOM by k₁ ≥ 3).
2. **New holder proposal (not added to any list):** *protobuf response trees of answered NameNode calls stay reachable after the
   response is written* — seen in R0, CA, CC, I2, I3, CA-16G (up to ≈ 9 trees, 7–8 GB at 30 GiB; released only sometimes). Holder
   not identified: `RpcCall.rv` is never cleared (`Server.java:1175`, `:1210`; only `rpcResponse` is nulled, `:1876`), and U6's A1
   path (Listener accept key → last accepted connection) explains at most one connection. Naming it needs a `jmap -dump:live`
   root-path read after an answered large call; it may deserve its own candidate row (retention, CP-14) or an amendment to U6.
3. **OC-266 standalone (answers §2.9.1 with data):** layer 2 on legal data OOMs at 8 GiB (127 s), thrashes without OOM at 16 GiB,
   stays below at 30.0 GiB → OOM boundary (8, 16] GiB (in B9's notation), service-loss boundary (16, 30.0] GiB. A separate B design
   would be a boundary case like B9 (whose own boundary is (16, 30.0]); recommended to keep it as S1's layer unless a
   below-default deployment heap is in scope.
4. **Repeated paths (§2.9.2)** stay the owner's call: the verdict relies on one path named 100 times (accepted by the server and
   by the stock client API, `DistributedFileSystem.batchedListLocatedStatusIterator`).
5. **Side finding:** under the heap exhaustion two NameNode daemon threads died of uncaught OOMs and were not restarted
   (`GcTimeMonitor` at 16 GiB, `NameNodeResourceMonitor` at 2 GiB — the latter stops the low-disk safe-mode check); the process
   did not exit (no O2). Recorded only.

**Clue pattern.** Covered by existing patterns — CP-7 (a per-path location budget × 100 paths per call × 10 handlers), CP-10 (the
`concat` path skips `max-blocks-per-file`), CP-8 (shipped defaults that together over-commit the heap), CP-12 (one whole file
located per path) — no new pattern.

**Owner rulings on the calls above (2026-12-07).**
1. **CC near miss:** accepted as "below" on the pre-registered criterion; no c = 3 run.
2. **New holder (retained protobuf trees of answered calls):** to be located with a live dump after an answered large call
   (post-verdict diagnostic on `pc85`, recorded in [`amendments.md`](amendments.md) as A4), then proposed as a candidate row with
   Agent `phase-2 (S1)`, designed by a fresh stage-1 session and verified by a fresh stage-2 session. S1's verdict does not change.
3. **OC-266 standalone counts as an OOM** (the ruling of 2026-12-06, "a heap boundary below the JVM default still counts", as
   B8 and B9): it gets its own case (reserved ID `hadoop:B30`), designed and verified like any other case; CA-8G / CA-16G above
   are its first evidence, not its verdict.
4. **Repeated paths are compliant.** New scope rule: malicious users are in scope, and a malformed or abnormal request through
   any interface the user's role reaches is a valid trigger ([`../../../README.md`](../../../README.md), "Scope rule (owner,
   2026-12-07)"); S1's verdict stands without qualification.
5. **Side finding:** recorded; the owner asked for the process state (answered in the session of 2026-12-07 from §3.4, §3.8, §3.11).
