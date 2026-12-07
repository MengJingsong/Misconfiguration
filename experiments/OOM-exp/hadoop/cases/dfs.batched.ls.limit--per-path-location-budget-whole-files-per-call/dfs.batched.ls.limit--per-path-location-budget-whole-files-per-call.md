# B30 — dfs.batched.ls.limit / `dfs.ls.limit` location budget: one `getBatchedListing` call lists 100 legal (≤ 10,000-block) files, each path with its own fresh location budget, so one call builds ≈ 1M located blocks (≈ 1.3 GB of NameNode heap), ×10 handlers — no `concat` bypass  <!-- file: hadoop/cases/dfs.batched.ls.limit--per-path-location-budget-whole-files-per-call/dfs.batched.ls.limit--per-path-location-budget-whole-files-per-call.md -->

| Field | Value |
|---|---|
| Case ID | `B30` = `hadoop:B30` (B = bypass case, README "ID prefixes"; number reserved by the owner on 2026-12-07, S1 §4 ruling 3) |
| From | `hadoop:OC-266` (Agent `phase-2 (S1)`), standalone: S1's layer 2 without S1's `concat` bypass. Not a retry (OC-266 has no retry row; S1 is a true positive). |
| Phase-1 case file | none (the constraint `dfs.batched.ls.limit` is orders 165/166/953 of Jingsong's stage-3 queue, band B, not deep-read; S1 §1.3) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`; read at `systems/hadoop/source/` of this repository, unmodified); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc89`; OpenJDK `1.8.0_514` |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-07 (read-only inspection of `pc89`; nothing run) |
| Stage 2 (verify) | pending (a fresh session; node `pc89`) |
| Verdict | `pending` |

**Domain:** NameNode Java heap (one budget; no direct memory, no container). **Direction:** bypass · accounting mismatch
(the location budget meant to bound a located response is counted per path and reset for each of the 100 paths of one
response; a file path is not counted at all) × multiplicity (10 default handlers), as B9 is "bypass · multiplicity".
**Regime:** default (shipped `*-default.xml`, bring-up settings only; every file ≤ `max-blocks-per-file`). **Main budget:**
an explicit **8 GiB** heap (V1–V5); ladder 2 / 4 / 12 / 16 GiB and the JVM default (30.0 GiB on `pc89`). The claim is a
**below-default heap boundary** (owner ruling 2026-12-06, "a heap boundary below the JVM default still counts", as B8, B9).

## Summary

- **Conclusion (stage 2):** pending.
- **Hypothesis under test (stage 1).** `getBatchedListing` (`ClientProtocol`, any user name) accepts up to
  `dfs.batched.ls.limit` = 100 paths (`FSNamesystem.java:4234-4238`) and lists each through `getListingInt` → `getListing`
  (`:4283`); for a directory the listing starts its own fresh location budget of `dfs.ls.limit` = 1,000 (`FSDirStatAndListingOp.java:251`),
  for a **file** path it returns that one file with **every** block located and no budget at all (`:236-243` →
  `createFileStatus` → `createLocatedBlocks(…, 0L, size, …)`, `:447-454`). The call counts only **entries** against
  `dfs.ls.limit` (`FSNamesystem.java:4297`, `:4323`), so 100 file paths (the same path repeated, or 100 different files) give
  100 whole files located in **one** response. With files at the per-file contract (10,000 one-byte blocks, built with ordinary
  writes and `concat` **within** the limit) one call builds **1,000,000** `LocatedBlock`s plus their protobuf tree — **≈ 1.32–1.38 GB
  live per call** (S1 R0: s ≈ 1,324 B per block) against ≈ 14 MB for one listing at the contract — and the 10 default handlers
  build 10 such calls at once (≈ 13.2–13.8 GB).
- **Evidence already on file (S1, supporting, not this case's verdict):** S1's CA-8G (this load at 8 GiB) OOMed at 127 s in wave 0
  (IPC handler in `getBatchedListing`, caught); CA-16G held 100 % STW for 14 min without OOM (wave 0 answered; the later thrash
  came with retained trees of answered calls); CA ×3 at the 30.0 GiB default heap: no OOM, 61–72 % STW.
- **Predicted endpoint:** `java.lang.OutOfMemoryError` (GC overhead limit exceeded or Java heap space) in an `IPC Server handler N`
  thread inside the batched build or its protobuf conversion, caught (`Server.java:1246-1249`), in the **first wave**, before any
  call is answered: at 2, 4 and 8 GiB (8 GiB: 3/3, ≈ 60–240 s), likely at 12 GiB, **not** from this holder at 16 GiB, none at the
  JVM default (the 10 handlers cap the multiplicity at ≈ 10 × 1.35 GB). The NameNode process is predicted to stay up.
- **Root cause claimed:** no per-call bound on located-response size in `getBatchedListing`. The location budget, added "to prevent
  excessively large response payloads" (HDFS-5788; comment at `FSDirStatAndListingOp.java:271-272`), is scoped to one path's
  listing and reset for each of the 100 paths, and a file path is exempt; the batched-listing design argued the per-call cost was
  "very similar to … 100-item partial listings" (HDFS-13616), which holds for entries, not for locations. No other control is
  bypassed: every file stays within `max-blocks-per-file`.
- **Not claimed:** the protobuf trees of *answered* calls that stay reachable after their responses are written (S1 §3.11 item 4,
  S1 §4 ruling 2) are being located separately (S1 amendment A4). They are a possible confound at heaps where the endpoint comes
  after answered calls; §2.6 and §2.7 separate them from this holder.

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-07, before this session's write-back)

> | OC-266 | 2026-12-07 | none | phase-2 (S1) | NameNode `getBatchedListing` per-call located responses: one call lists up to `dfs.batched.ls.limit` = 100 paths (`FSNamesystem.java:4234-4238`), each through `getListingInt` with its own fresh `dfs.ls.limit` location budget (`FSDirStatAndListingOp.java:251`), and a path naming a file returns the whole file with every block located (`:236-243`, `:452-454`); the call counts only entries (`FSNamesystem.java:4323`) and paths may repeat. Any user name: 100 × a legal 10,000-block file ≈ 1M located blocks ≈ 1.3 GB live per call, 10 handlers ≈ 13 GB (OOM predicted at ≤ 8 GiB alone); stacked on a concat-built file it reaches the JVM-default heap (S1). Found while designing S1; its standalone low-heap shape is not designed. No phase-1 case (orders 165/166/953 of Jingsong's stage-3 queue, band B, not deep-read). [details](…/dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo.md) | — | true positive (S1) |

Owner rulings of 2026-12-07 (S1 §4, rulings 3 and 4): the standalone shape counts as an OOM on its own under the 2026-12-06
heap-boundary ruling and gets its own case, `hadoop:B30`, designed and verified like any other; S1's CA-8G / CA-16G are its first
evidence, not its verdict. Repeated paths in one call are a valid trigger under the scope rule "malicious users are in scope"
([`README.md`](../../../README.md), 2026-12-07).

### 1.2 What this design covers, and how it differs from S1 and B9

| Case | Per-call located blocks | What makes one call large | Bypass of `max-blocks-per-file` | Largest heap with OOM |
|---|---|---|---|---|
| **B9** (true positive) | 1,048,576 (one file) | one concat-built file past the limit | **yes** (concat) | 16 GiB; none at 30.0 GiB |
| **S1** (true positive) | 4,915,200 (100 × a 49,152-block file) | 100 paths × a concat-built file | **yes** | the JVM default (30.0 GiB) |
| **B30** | **1,000,000** (100 × a 10,000-block file) | 100 paths, each a file **at** the contract | **no**: every file ≤ 10,000 blocks | predicted 8–12 GiB; boundary (8, 16] |

B30 isolates S1's layer 2 (OC-266): the only control it relies on failing is the per-response location budget; the per-file block
limit holds (`legal` files of exactly 10,000 blocks; one arm with a file written in 10,000 ordinary 1 MiB blocks and no `concat`
at all). Not covered: directories as batched paths (each directory's budget admits one whole file, then stops: at most one file per
path, the same per-path size as a file path — noted, not run), WebHDFS/HttpFS (no batched listing), the router (RBF), the
retained-tree holder (S1 A4).

### 1.3 Phase-1 case and stage 4

None for this constraint: orders 165, 166 (`FSNamesystem.java:4234#1`, `:4323#1`) and 953 (`:972#1`, capacity-set) of Jingsong's
stage-3 queue, band B, `case_file` empty, no stage 4 (S1 §1.3). The only runtime evidence is S1's (§1.4 of this file lists it as
supporting).

### 1.4 JIRA prior art (read-only; nothing posted)

**Cited:** S1 §1.4 (snapshot 2026-12-07, 13 queries `q1`–`q13`, issues HDFS-13616, HADOOP-16898, HDFS-5788, HDFS-16986,
HDFS-15392, HDFS-14233 read in full): **new** for the batched per-path location budget; HDFS-13616 (the feature, fixed 3.3.0) is
**related** — a reviewer asked about "DDoSing the NameNode" and the answer was that the API "respects the existing lsLimit setting
… the per-call overhead is very similar to … 100-item partial listings"; HDFS-5788 (origin of the per-listing location budget) and
HDFS-16986 (its EC correction) are related. HDFS-15392 (the concat enabler) does not apply to B30 (no bypass of the block limit).

**Added for the standalone shape** (same snapshot date, scope `P` = `project in (HADOOP, HDFS, YARN, MAPREDUCE)`, requests ≥ 3 s
apart; JQL, hits and raw JSON in [`jira/`](jira/), `queries.txt`):

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| b1 | `text ~ "getBatchedListing" AND (text ~ "memory" OR text ~ "heap" OR text ~ "OOM")` | 0 | — |
| b2 | `text ~ "batched listing" AND text ~ "locations"` | 29 | HDFS-13616; HDFS-202 (bulk block locations, 2009); rest unrelated |
| b3 | `text ~ "batchedListLocatedStatusIterator"` | 0 | — |
| b4 | `text ~ "getBatchedListing" AND created >= "2025-01-01"` | 2 | HDFS-17768, HDFS-17800 (Observer correctness; S1) — none |
| b5 | `(text ~ "location budget" OR text ~ "locationBudget")` | 5 | HDFS-16986, HDFS-16044 (open, Patch Available), HDFS-9053 — related |
| b6 | `text ~ "batched" AND text ~ "duplicate" AND text ~ "paths" AND project = HDFS` | 30 | HDFS-14233 (open alternative API); nothing on duplicate paths in one batched call |
| b7 | `text ~ "needLocation" AND (text ~ "OutOfMemoryError" OR text ~ "OOM" OR text ~ "large response")` | 5 | HDFS-16044, HDFS-202, HDFS-13616, HDFS-16986 — related |
| b8 | `summary ~ "listing" AND summary ~ "batch" AND project = HDFS` | 5 | HDFS-13616, HDFS-15601, HDFS-15029 (S1) — related |

New issues read in full:

| Issue | State | Match | What it says |
|---|---|---|---|
| HDFS-202 "Add a bulk FileSystem.getFileBlockLocations" (fixed 0.22.0) | fixed (feature: `listLocatedStatus`) | **related** (design history) | Jakob Homan (2009-06-16): "a good idea to have a maximum number of files that can be returned at once in order to not overwhelm the namenode"; Hairong Kuang (2010-07-16/17): results fetched "one batch at a time so to avoid OOM", reusing `DFS_LIST_LIMIT`. The located-listing family was bounded per call by design; `getBatchedListing` keeps the entry bound and loses the per-call location bound. |
| HDFS-16044 "Fix getListing call getLocatedBlocks even source is a directory" (2021) | open (Patch Available) | related | per-child `getLocatedBlocks` cost in `getListing`, RPC time; no memory, no batched call |
| HDFS-8598 (2015) | invalid | none | client-side one-RPC located listing request |

Documented? `dfs.batched.ls.limit` ("Limit the number of paths that can be listed in a single batched listing call",
`hdfs-default.xml:5103-5109`) and `dfs.ls.limit` (`:5113-5118`) do not say that one batched call can carry 100 whole-file block
lists (S1). **Stage-1 prior-art verdict: new** (no exact or partial issue); not known-fixed: picked as a normal candidate.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **bypass — accounting mismatch of the per-response location budget**, × multiplicity; technique notes: [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" (fixed charged quantity, varying object shape) and "protected path versus suspect path", [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) "Picking and sizing" for the handler multiplicity)

1. **The RPC.** `ClientProtocol.getBatchedListing(String[] srcs, byte[] startAfter, boolean needLocation)` (`@Idempotent @ReadOnly`)
   → `NameNodeRpcServer.getBatchedListing` (`:1205-1222`, only `checkNNStartup`; afterwards `GetListingOps` +1 and
   `FilesInGetListingOps` + entries) → `FSNamesystem.getBatchedListing` (`FSNamesystem.java:4231-4374`). Stock client:
   `DistributedFileSystem.batchedListLocatedStatusIterator(List<Path>)` (`:1375`, sends the list as given) →
   `DFSClient.batchedListPaths` (`:1746`). No server switch; no caller inside Hadoop (the API is public, `@Unstable`; S1 §2.9.4).
2. **Per call: up to 100 paths, entries counted, locations not.** `srcs.length` ≤ `batchedListingLimit` = 100 (`:4234-4238`,
   `:972-974`; `DFSConfigKeys.java:457-458`). Under the FSNamesystem read lock (`:4268`) the loop calls `getListingInt(…, src,
   indexStartAfter, needLocation)` for each path (`:4283`), keeps every result (`Lists.newArrayList(dirListing.getPartialListing())`,
   `:4296`), adds the **entries** to `numEntries` (`:4297`) and stops only at `numEntries >= dir.getListLimit()` (1,000, `:4323`).
   Repeated paths are not rejected (`getSrcPathsHash` only validates a `startAfter` key, `:4245-4252`).
3. **Per path: a fresh budget, or none.** `getListing` (`FSDirStatAndListingOp.java:216-293`): a file path returns one
   `createFileStatus(…, needLocation, …)` with **no budget** (`:236-243`); a directory starts `locationBudget = fsd.getLsLimit()`
   (`:251`, 1,000) and checks it only before the next child (`:254`, `:269-283`), so its first file is whole as well.
   `createFileStatus` asks `createLocatedBlocks(fileNode.getBlocks(snapshot), fileSize, isUc, 0L, size, …)` (`:452-454`): every block.
4. **Contract on the protected path.** One `getListing` RPC (or one batched path) returns ≤ 1,000 locations plus at most one whole
   file; a whole file is ≤ `max-blocks-per-file` = 10,000 blocks, enforced on `addBlock` (`FSDirWriteFileOp.java:183-188`, the
   10,001st block is refused) — B30 never exceeds it. So one listing carries ≤ ≈ 11,000 located blocks at replication 1. One
   batched call carries 100 such listings: **1,000,000** located blocks with files at the contract (91× one listing).
5. **The holder (D1; B9 §2.1 steps 4–6, S1 §2.1 step 4).** Per block `createLocatedBlock` builds a `LocatedBlock` with
   `ExtendedBlock`, `Token`, a fresh `DatanodeInfoWithStorage` per replica (lb ≈ 561–621 B measured in S1); after the lock the
   translator (`ClientNamenodeProtocolServerSideTranslatorPB.java:777-811`) converts all 100 listings to `LocatedBlocksProto`s while
   `result` (`:781`) still holds the `LocatedBlock`s (pb ≈ 763 B per block, S1 R0); `setupResponseForProtobuf` serializes into
   one `new byte[length + 4]` (`Server.java:3593`; r ≈ 294 B per block, S1 R0); `ipc.server.max.response.size` (1 MiB) only logs
   "Large response size" (`:3558`). **Per-call live peak ≈ n × (lb + pb) = 1.32–1.38 GB at n = 10⁶.**
6. **Multiplicity.** `dfs.namenode.handler.count` = 10; the read lock is shared and fair, so calls that arrive together build
   together (S1 §3.4: all 10 handlers in the build within 2 s, no wave split).
7. **Release.** Per call: freed after the response is written or the connection closes, **except** the retained protobuf trees of
   answered calls S1 observed (S1 §3.11 item 4; `RpcCall.rv` is not cleared after the response is sent, `Server.java:1175`,
   `:1210`, `:1876`; holder under diagnosis in S1 A4). B30 does not claim that holder (§2.6, §2.7).
8. **Failure path** (B9 §2.1 step 8): OOM in `call(…)` caught by `RpcCall.run` (`Server.java:1246-1249`); at `:3593` caught by
   `setupResponse` ("Error serializing call response", `:3531`); Reader OOM → `ExitUtil.terminate(1)`; under Parallel-GC thrash any
   thread may take the first error (S1 §3.11 item 3).

**Why bypass and not convergence.** The protocol compares U with the control whose contract claims that memory (*Scope*). The
control that claims the size of a located response is the `dfs.ls.limit` location budget (HDFS-5788: "listLocatedStatus response
can be very large"; code comment "to prevent excessively large response payloads"), and the batched call itself claims the
listing-call bound (it counts entries against the same `dfs.ls.limit`; HDFS-13616: per-call cost "very similar to … 100-item
partial listings"). In one batched response the budget's counter K is reset per path and never sees a file path (K ≤ C for every
path), while the response holds U = 100 whole files (U ≫ C per response): **U > C, K ≤ C → bypass, accounting mismatch** (the
charged scope differs from the allocation's scope). If the owner reads the per-path scope as the contract, the same design files
as convergence (100 per-path allowances coexisting in one call, then ×10 handlers) under `C30` with no other change (§2.9).

### 2.2 Protection map

| Domain / control | Allocation and owner; release | Local contract (default rule, `file:line`, resolved) | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 per-call located response** (`LocatedBlock`s of every listed path → `LocatedBlocksProto` trees → `byte[]`) | `BlockManager.createLocatedBlocks` via `FSDirStatAndListingOp.java:452-454`; translator `:777-811`; `Server.java:3593`; handler stack, then `RpcCall.rv`/`rpcResponse` | **none on bytes**; `ipc.server.max.response.size` 1 MiB logs only (`Server.java:3558`) | m paths × N blocks per call (m ≤ 100, N ≤ 10,000 on the protected file path); ≤ 10 calls building (handlers) | **none**: no reservation, no server-wide counter of response bytes | seconds to minutes per call | NameNode heap (`-Xmx` per arm) |
| **L1 location budget** `dfs.ls.limit` | `FSDirStatAndListingOp.java:251-283` | 1,000 locations **per listing**, soft (checked before the next child; admits one whole file); **none for a file path** (`:236-243`) | **reset per path** in a batched call | — (the control bypassed by scope) | — | — |
| **L2 paths per batched call** `dfs.batched.ls.limit` | `FSNamesystem.java:4234-4238` | 100 paths, hard | client chooses m ≤ 100; repeats allowed | counts paths, not locations | — | — |
| **L2' entries per batched call** `dfs.ls.limit` | `:4297`, `:4323` | 1,000 entries | 1 entry per file path → never reached at m ≤ 100 | counts entries, not locations | — | — |
| **L3 blocks per file** `dfs.namenode.fs-limits.max-blocks-per-file` | `FSDirWriteFileOp.java:183-188` | 10,000, hard on `addBlock` | per file | **holds** in B30 (`concat` used only within it; W arm without `concat`) | — | — |
| **L4 handlers** `dfs.namenode.handler.count` | `hdfs-default.xml:970-971` | 10 | server | multiplier | — | — |
| **D5 call intake** call queue | `Server.java` call queue | 10 × 100 = 1,000 waiting calls (requests ≈ 2.5 KB; ≈ 3 MB for distinct paths) | server | — | transient | heap (≤ 3 MB) |
| **D6 namespace** of the built files | `BlocksMap`, inodes | ordinary growth (`max.objects` = 0) | standing | — | standing (part of B) | heap (≈ 0.1 GB for 1.01M blocks) |
| **D7 retained trees of answered calls** (S1 A4, **not claimed**) | `LocatedBlockProto` trees reachable after the response was written (holder unidentified) | none | ≤ calls answered (S1: 1–9 trees) | none | until a later connection / unknown | heap — a confound, read separately (§2.6) |
| **D8 OOM handlers** | `RpcCall.run` `:1246-1249`, `setupResponse` `:3531` (caught); `Handler.run` (dies on an Error from the error path); Reader → terminate | not controls | — | — | — | — |

### 2.3 Configuration and budget audit

- **Node:** `pc89` (`pc89.cloudlab.umass.edu`; read-only check 2026-12-07 15:57 MST): 32 cores (Xeon E5-2667 v2), 125 GiB RAM,
  Ubuntu 22.04, kernel `5.15.0-203-generic`; an 8 GiB swap partition (`/dev/sda99`, unused) → the NameNode runs in a transient
  systemd scope with `MemorySwapMax=0` as in S1 (N3); `/mydata` 708 GB and 50.1M inodes free; idle (load 0.00, no Java process);
  `/mydata/s4` does not exist yet (create it and the lock as S1's N1: `sudo mkdir`, `chown`); `/mydata/jingsong-s4/hadoop-base`
  present (hdfs jar sha256 `3f9b7720…`; source `FSNamesystem.java` sha256 `4443993a…` = the pinned file); `~/.m2/repository`
  present. The PATH `java` is OpenJDK 11: every daemon and tool runs with `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`
  (`1.8.0_514`) as in S1's `run.sh`.
- **Build:** the node's 3.4.2 distribution copied per run (`/mydata/jingsong-oom/B30/runs/<run>/hadoop`), unpatched in every arm
  except I1 (diagnostic build 1, §2.8).
- **JDK and GC:** JDK 8 Parallel GC (`UseParallelGC` true, `NewRatio` 2, `UseGCOverheadLimit`); no `-Xmx` → `MaxHeapSize`
  32,210,157,568 B = **30.0 GiB** (`MaxNewSize` 10,736,369,664) on `pc89` (checked). No `-Xms`. Record `jcmd <pid> VM.flags` per run.
- **Capacity constraints (all shipped defaults; V6), recorded with `hdfs getconf -confKey` per run:** `dfs.batched.ls.limit` 100;
  `dfs.ls.limit` 1000; `dfs.namenode.fs-limits.max-blocks-per-file` 10000 (holds); `dfs.namenode.fs-limits.min-block-size` 1048576;
  `dfs.namenode.handler.count` 10; and S1 §2.3's list unchanged (`ipc.server.handler.queue.size` 100, `ipc.server.max.response.size`
  1048576, `ipc.maximum.data.length` 134217728, `ipc.maximum.response.length` 134217728, `ipc.server.max.connections` 0,
  `dfs.namenode.max.op.size` 52428800, `dfs.namenode.max.objects` 0, `dfs.blocksize` 134217728, `dfs.namenode.fslock.fair` true,
  `read-lock-reporting-threshold-ms` 5000, `accesstime.precision` 3600000, `dfs.block.access.token.enable` false,
  `caching.enabled` true, safe mode 0.999 / 30000, `blockreport.split.threshold` 1000000, `incremental.intervalMsec` 0,
  `file.close.num-committed-allowed` 0, `hadoop.security.authentication` simple, `dfs.permissions.enabled` true). Heap-derived hash
  tables (`BlocksMap` 2 %, `INodeMap` 1 %, cached blocks 0.25 %, retry cache 0.03 %) resolved at each heap, part of B.
- **Bring-up (environment):** `fs.defaultFS=hdfs://pc89.cloudlab.umass.edu:8020`, directories under the run folder,
  `dfs.replication=1` (one DataNode; replication 3 would add ≈ 0.6 kB per block per extra replica, B9 §2.4 — not tested, the
  conservative choice). Full `*-site.xml` diffs in the run folder.
- **Client side (the attacker's and builder's own processes; client behaviour, not a NameNode constraint):** the builder sets
  `dfs.client.block.write.locateFollowingBlock.initial.delay.ms=20` (as B9/S1) and, for `w/wide` only, the per-file block size
  1,048,576 (= `min-block-size`; an ordinary `create(…, blockSize, …)` argument). Arm ST-D uses unchanged client defaults.
- **Data state (workload, not a constraint), built once (step G, §2.5):** under `/user/attacker` (owner `attacker`, 755, created by
  the superuser as for any user): **`d/f00` … `d/f99`** — 100 closed files of exactly **10,000 one-byte blocks** each (1 + one
  `concat` of 9,999 one-byte sources; the 10,000-block contract maximum, no limit error); **`w/wide`** — one closed file of exactly
  **10,000 blocks of 1 MiB** (10,485,760,000 B) written with one ordinary output stream, no `concat`; `/user/victim` for the probe.
  Checked each run: `BlocksTotal` = **1,010,000**, `MissingBlocks` = 0.
- **Instrumentation flags (all arms, as S1 after A2/A3):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps
  -XX:+PrintGCApplicationStoppedTime`; `-XX:OnOutOfMemoryError=onoom.sh` (S1 A2: the first-OOM timer); `-XX:+HeapDumpOnOutOfMemoryError
  -XX:HeapDumpPath=<run>/` in the arms named in §2.8 (S1 A3: `hprof-oome.py` names the throwing thread from the dump's
  FRAME/TRACE records; the dump is then deleted, size and sha256 prefix kept).
- **Budget (V7):** the NameNode heap via `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79`, applied by `hadoop-functions.sh:1494-1498`),
  labelled *explicit deployment budget*: **8 GiB main** (V1–V5; ≥ 512 MiB standing rule; an 8 GiB NameNode is a common small-cluster
  size), ladder **2, 4, 12, 16 GiB** and **the JVM default** (no `HADOOP_HEAPSIZE_MAX`, 30.0 GiB: the shipped behaviour, reported as
  below the boundary or as service loss). The Result line names the heap boundary (owner ruling 2026-12-06).
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=4g` (≈ 1.01M replicas, as B9), the same data directory reused across runs.

### 2.4 Ceiling arithmetic

Per-block sizes measured in S1 R0 / T-def on JDK 8, one replica, a 23-character `pcNN.cloudlab.umass.edu` hostname (the same length
on `pc89`): **lb ≈ 561–621 B**, **pb ≈ 763 B**, **r ≈ 294.4 B**; per-call live peak **s = lb + pb ≈ 1,324–1,384 B**. R0 re-measures
them (pre-registered rule, §2.5).

- **Per call** at m = 100 paths × N = 10,000 blocks: **n = 1,000,000** located blocks; build phase alone n × lb = **0.56–0.62 GB**;
  live peak S_call = n × s = **1.32–1.38 GB (1.23–1.29 GiB)**; serialized R ≈ **298.0 MB** (S1 CA: 298,026,140 B per call; one
  "Large response size" WARN per call). The protected-path maximum per listing (one whole legal file + ≤ 1,000 locations): ≈ 11,000
  blocks ≈ 15 MB; one path per call (CB): 10,000 blocks, S ≈ 13.6 MB, R ≈ 2.98 MB.
- **c = 10 concurrent calls (handlers):** build phase 5.6–6.2 GB; full overlap of the conversions **13.2–13.8 GB (12.3–12.9 GiB)**.
- **Baseline B** with 1.01M blocks (B9 measured 150 MB at 2 GiB, 234 MB at 8 GiB with 1.06M blocks; S1 476 MB at 30.0 GiB with
  59k blocks): **≈ 0.15 / 0.18 / 0.23 / 0.28 / 0.33 / 0.55 GB** at 2 / 4 / 8 / 12 / 16 / 30.0 GiB.
- **Live heap at the endpoint** (Parallel GC, JDK 8; measured in S1 and B9 at 2–30.0 GiB): **0.70–0.80 × H**. So the endpoint
  needs live demand ≥ 0.70–0.80 H, and k = calls' worth needed = (0.70–0.80 H − B) / S_call.

| H | H (GB) | 0.70–0.80 H − B (GB) | calls needed k (of S_call) | wave-0 demand vs headroom | Prediction (T: c = 10, m = 100, `d/f00`) |
|---|---|---|---|---|---|
| 2 GiB | 2.15 | 1.35–1.57 | 1.0–1.2 | build phase alone 5.6–6.2 GB ≫ 1.6 | **OOM in the build**, wave 0, ≈ 10–60 s; ≈ 2.2–2.8M `LocatedBlock` live |
| 4 GiB | 4.29 | 2.82–3.25 | 2.0–2.5 | build alone ≫ headroom | **OOM**, wave 0, ≈ 20–90 s; ≈ 4.5–5.8M `LocatedBlock` |
| **8 GiB (main)** | 8.59 | 5.78–6.64 | 4.2–5.0 | build 5.6–6.2 ≈ headroom; + conversions 7.6 | **OOM 3/3**, wave 0, at the end of the build / start of the conversion, ≈ 60–240 s (S1 CA-8G: 127 s, 9.0M `LocatedBlock` + 0.42M `LocatedBlockProto`) |
| 12 GiB | 12.88 | 8.74–10.02 | 6.3–7.6 | build 5.6–6.2 fits; OOM if ≥ 3–6 of the 10 conversions overlap | **OOM likely** (wave 0; lockstep builds make the conversions overlap); the boundary rung |
| 16 GiB | 17.18 | 11.70–13.41 | 8.5–10.2 | ≈ full-overlap demand 13.2–13.8 | **no wave-0 OOM predicted** (S1 CA-16G answered wave 0 in 36–37 s); later waves: GC thrash with retained trees (D7), **not claimed** |
| default 30.0 GiB | 32.21 | 22.0–25.2 | 15.9–19.1 | > the 10 handlers | **no OOM**; STW < 90 % (S1 CA ×3: 61–72 %); the handler count caps the multiplicity |

Predicted B30 boundary: **(8, 16] GiB, most likely (12, 16]**: OOM at every heap up to 8 GiB (probably 12), none from this holder at
16 GiB and above.

**Ratios to counted quantities:** per call 1,000,000 located blocks against the per-listing budget 1,000 (1,000×) and against the
protected-path maximum of one listing ≈ 11,000 (91×); request ≈ 2.5 KB (repeated) / ≈ 2.4 KB (distinct, ≈ 24-character paths)
against ≈ 1.35 GB built (U/request ≈ 5 × 10⁵); every file K = 10,000 = C of `max-blocks-per-file` (not exceeded).

**Build cost:** 999,900 one-byte source files + 100 targets + 100 concats (S1: ≈ 3,700 files/s; B9: 2,300–3,450 files/s → ≈ 5–8 min)
and one 10 GiB file in 1 MiB blocks (≈ 1–3 min on local disk). The DataNode holds ≈ 2.02M files (≈ 8 GB for the one-byte blocks
as B9, + 10 GiB): well inside 708 GB / 50M inodes.

### 2.5 Workload and environment

- **Node and layout:** `pc89` (§2.3), lock `/mydata/s4/NODE-LOCK` (HANDOFF rules), run data under `/mydata/jingsong-oom/B30/`, never
  `/proj`. Single node: NameNode + 1 DataNode (`hdfs --daemon start …`, never `start-dfs.sh`); builder, attacker and probe on the same
  node against the FQDN. One measured experiment on the node at a time.
- **Harness:** reuse S1's [`harness/`](../dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/harness/)
  (copied into this folder's `harness/` and adapted, every change listed in stage 2's notes): `run.sh`, `batch.sh`, `mkconf.sh`,
  `BatchFlood.java`, `StockBatch.java`, `BuildConcat.java`, `NnProbe.java`, `jsum.py`, `summarize.py`, `gcstw.py` (S1 N5's fixed
  version), `stwpre.py`, `onoom.sh`, `hprof-oome.py`, `mkdiag.sh`, `i1/apply-i1.py`. Adaptations needed: `BatchFlood` and `StockBatch`
  take a **path list** (`--paths <file>`: the 100 distinct paths) besides `--path P --m M` (P repeated M times); `BuildConcat` builds
  the 100 targets `d/fNN` (1 byte + one concat of 9,999 one-byte sources each) and `w/wide` (one stream, block size 1,048,576,
  10,485,760,000 bytes, then `close()`).
- **Golden state (step G, once, diagnostic):** format; NameNode at `HADOOP_HEAPSIZE_MAX=4g` + DataNode 4 GiB; create `/user/attacker`,
  `/user/attacker/{d,w}` (owner `attacker`), `/user/victim`; builder as `HADOOP_USER_NAME=attacker`, stock `FileSystem`, P = 64
  threads: `d/f00` … `d/f99` (each `getFileStatus().getLen()` = 10,000, every concat SUCCESS, **no** "maximum number of blocks"
  error), then `w/wide` (`getLen()` = 10,485,760,000, 10,000 blocks; `hdfs fsck /user/attacker/w/wide -blocks | tail` and
  `fsck /user/attacker/d/f00`: HEALTHY, 10,000 blocks each). Log per file epoch ms, rate, length. Then `-safemode enter`,
  `-saveNamespace`, `-safemode leave`, stop DN and NN; keep `golden/name`, `golden/data`. **Each run** restores a fresh copy of
  `golden/name`, starts a fresh NameNode JVM with the arm's heap and the DataNode on `golden/data` (the workload writes no blocks),
  waits for safe mode OFF, checks `BlocksTotal` = 1,010,000 and `MissingBlocks` = 0 (clean start, owner call of 2026-12-06 for B9).
- **Attacker** `BatchFlood` (plain `java.net.Socket`, Hadoop's generated protobuf classes; `hrpc` header, connection context
  `effectiveUser="attacker"`, `getBatchedListing{paths=[…], startAfter=<empty>, needLocation=true}`), **wave mode** (S1 §2.5): each wave
  sends one call on each of the c connections within ≤ 50 ms of a barrier, reads every response in full (into a fixed 1 MiB buffer,
  discarded), records per call send/first-byte/end ms, length, RPC status, `exceptionClassName`, and starts the next wave when all c
  are back; decodes the first successful response once (listings, entries, blocks per listing, `hasMore`). Parameters `--c`, `--m`,
  `--path` or `--paths`, `--duration S`.
- **Stock-client trigger** `StockBatch` (arm ST-D): 10 threads, each its own `UserGroupInformation.createRemoteUser("attacker")`, loop
  `fs.batchedListLocatedStatusIterator(<d/f00 … d/f99>).next()` (an ordinary-looking list of 100 different files), client defaults
  unchanged (expected client failure: 120 s RPC timeout or the 128 MiB response limit; the server builds regardless, S1 ST).
- **Victim probe** `NnProbe` (`HADOOP_USER_NAME=victim`): every 1 s `getFileStatus("/")`, `mkdirs`, `delete`; epoch ms, latency, outcome.
- **Sequence per run:** restore → NN (+ DN) → safe mode OFF, block check → sampler → probe → 30 s baseline (full-GC class histogram
  `histo-base` = B) → attacker → first OOM + 120 s of continued attack, or the arm's cap → attacker stops → 120 s recovery →
  post-run checks (`BlocksTotal`, `MissingBlocks`, handler threads alive) → stop everything, copy small logs.
- **R0 reachability and calibration (1 run, 8 GiB, diagnostic, before any counted arm):** (a) `--c 1 --m 1 --path d/f00`, 3 calls: one
  listing of 10,000 located blocks, R ≈ 2.98 MB; (b) `--c 1 --m 100 --path d/f00`, 3 calls: **100 listings × 10,000 blocks**
  (repeated paths accepted, each whole), R ≈ 298 MB; (c) `--c 1 --paths <d/f00…d/f99>`, 3 calls: the same with distinct paths;
  (d) `--c 1 --m 100 --path w/wide`, 2 calls: 100 × 10,000 blocks of 1 MiB, r measured; (e) during (b) a `jcmd GC.class_histogram`
  every ≈ 1 s → peak live `LocatedBlock` ≈ 10⁶ and `LocatedBlockProto`, and after each step the retained trees (D7) → lb, pb;
  (f) B after a full GC. **Pre-registered rules:** if (b) or (c) returns fewer than 100 × 10,000 located blocks (a server cap or
  dedup), stop: O4/O5; if repeated paths are refused but distinct are not, every `--m 100 --path d/f00` arm uses `--paths` instead
  (dated amendment); if the measured s or r differs from §2.4 by > 25 %, re-derive §2.4's table (dated amendment) before any T run.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap and old gen after each GC, STW times); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | full-GC class histograms: `histo-base`, `histo-endpoint` (right after the first OOM is logged or timed, S1 A1), `histo-end`; per class: `LocatedBlock`, `DatanodeInfoWithStorage`, `Token`, `ExtendedBlock` (build side, ≈ 1 per located block) vs `LocatedBlockProto`, `DatanodeInfoProto`, `LocatedBlocksProto`, `HdfsPartialListingProto`, `GetBatchedListingResponseProto` (conversion side and retained trees), `Server$RpcCall`; in units of one call's 10⁶ blocks | at the endpoint / end | yes |
| **Phase and overlap** | `jstack` every 2 s summarised by `jsum.py` (`overlap.log`): per IPC handler waiting / building in `FSNamesystem.getBatchedListing` / converting in the translator / serializing in `setupResponse` / writing / idle; attacker per-call times | 2 s / per call | — |
| **Retained-tree ledger (D7, the confound)** | per run: **n_ans** = SUCCESS responses to attack calls before the first OOM (attacker log); **L_b** = live `LocatedBlock` and **L_p** = live `LocatedBlockProto` at the endpoint; **h_c** = handlers converting or serializing (endpoint thread dump); in-flight protos ≤ h_c × 10⁶; **retained R_t = max(0, L_p − h_c × 10⁶)** blocks' worth, bytes R_t × 763 B, and its share of the live heap | at the endpoint | yes |
| **K, counters** | blocks per file (builder log, `getLen()`, decoded response); JMX `GetListingOps` (+1 per call), `FilesInGetListingOps` (+m per call, `NameNodeRpcServer.java:1213-1220`); `RpcActivityForPort8020` `SentBytes`, `CallQueueLength`, `NumOpenConnections`, `RpcProcessingTimeAvgTime`; NN log "Large response size" (R per call), "FSNamesystem read lock held for" WARNs; `DIAG-I1` lines (I1) | 1 s / per call | it is K |
| **Process** | `/proc/<pid>/status` VmRSS; process alive or exit code | 1 s | yes |
| **Endpoint** | `onoom.sh` timer (S1 A2); the throwing thread from the dump's FRAME/TRACE records (`hprof-oome.py`, S1 A3) where a dump is taken; NN `.log`/`.out`: each `OutOfMemoryError` with thread and stack, "Error serializing call response", handler deaths, "Bug in read selector!", `ExitUtil`; `dmesg` | after the run | — |
| **Service** | probe success, p50/p99 during attack / recovery; STW share per 60 s window (`gcstw.py`, S1 N5) | 1 s / window | — |

Ledger per arm: D1 U (live at the endpoint minus B minus D7 bytes) vs c × m × N × s; headroom; STW share; n_ans; D7 share.

**Separating B30's holder from the retained trees (D7).** The two holders have different class signatures: B30's in-flight builds
are `LocatedBlock` (+ per-block build objects 1 : 1) plus at most h_c calls' worth of `LocatedBlockProto`; retained trees are
`LocatedBlockProto` (+ `DatanodeInfoProto`, …) beyond that, with no `LocatedBlock`s. **Attribution rule (pre-registered):** a run's
endpoint counts for B30 when **n_ans = 0** (no attack call was answered before the first OOM, so no attack tree can be retained) **or**
the retained R_t bytes are **≤ 20 % of the live heap** at the endpoint; otherwise the run's endpoint is reported as "reached with the
retained-tree holder (S1 A4)" and does not count for B30's boundary. At heaps where wave 0 survives, the wave-0 outcome (10 calls,
no answered tree before them) is recorded separately as B30's own answer for that heap.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** G builds 100 files of 10,000 one-byte blocks and `w/wide` with 10,000 × 1 MiB blocks; every concat
SUCCESS, no limit error. R0: repeated and distinct paths both give 100 whole listings × 10,000 blocks, R ≈ 298 MB per call (`wide`
≈ 300 MB), s ≈ 1.32–1.38 kB per block, r ≈ 294–300 B. **T-8G** (c = 10, m = 100, `d/f00`, 8 GiB): `GetListingOps` +10 and
`FilesInGetListingOps` +1,000 within a second; ≥ 8 handlers in the batched build within 5 s; heap after GC climbs through the old
generation; ≥ 90 % STW in at least one 60 s window before the OOM; within **60–240 s** the first `java.lang.OutOfMemoryError` (GC
overhead limit exceeded or Java heap space), in an IPC handler inside `getBatchedListing` (`createLocatedBlock` /
`LocatedBlock.convert` / `PBHelperClient.convertLocatedBlock`) and caught — or first in another thread (Jetty, `GcTimeMonitor`) with
handlers' caught OOMs in the same second (S1 §3.11 item 3); **n_ans = 0**; `histo-endpoint` live 5.8–6.9 GB with 8–10M `LocatedBlock`
and ≤ 2M `LocatedBlockProto` (D1 ≥ 80 % of the growth above B); the attacker gets 0 whole responses and 0–3
`RemoteException(java.lang.OutOfMemoryError)`; the probe < 50 % during the attack; the NameNode process stays up. After the attack:
recovery within 120 s (probe ≥ 90 % in the last 60 s; S1 CA-8G recovered) is expected in ≥ 2 of 3 runs but is not part of the claim
(B9/S1 T-def saw in-flight builds of closed calls keep the heap pinned). **TD-8G, W-8G**: as T-8G (time to OOM within ± 50 %).
**ST-D**: server OOM as T-8G (later, the stock client re-sends after timeouts); client calls fail. **Ladder**: §2.4's table.
**CB, CC, I1**: no OOM in 10 min (numbers in §2.8).

| # | Observation | Reading |
|---|---|---|
| O1 | T-8G: first OOM during the batched build/conversion, caught; n_ans = 0 (or D7 ≤ 20 %); D1 ≥ 80 % of the growth above B; NN up | **endpoint reached by B30's holder** → with V1–V7 and CB/CC/I1 negative: `verified-OOM · deployment` (bypass · multiplicity) → true positive; the Result names the boundary from the ladder |
| O2 | NameNode exits (Reader → terminate, or another critical thread) | OOM with process loss, recorded as the stronger endpoint |
| O3 | handlers die one by one, RPC dead, process up | OOM with service loss |
| O4 | the NameNode refuses repeated **and** distinct paths, or caps the located blocks per batched call (R0 (b)/(c) < 10⁶ blocks) | mechanism refuted at defaults → false positive |
| O5 | s or r ≪ §2.4 (> 25 % off) | re-derive §2.4 (amendment) before T |
| O6 | T-8G: ≥ 90 % STW ≥ 60 s without OOM in 3 runs | **fallback (pre-registered):** the main condition moves to **4 GiB** (T-4G ×3, CB/CC/I1 ×3 at 4 GiB) by a dated amendment before those runs; 8 GiB is then the service-loss rung |
| O7 | T-8G's OOM comes only after answered calls with D7 > 20 % of the live heap | confounded with S1 A4 at 8 GiB: same fallback to 4 GiB as O6; 8 GiB reported as "with the retained-tree holder" |
| O8 | fewer than 5 handlers build together (lock waves split) | record the measured overlap; amend (e.g. the probe reads only) |
| O9 | a control reaches OOM: **CB** (one path per call) → the per-path budget is not the cause (redesign); **CC** (2 calls) → the multiplicity margin is smaller than predicted (report; the nearest surviving control is then c = 1, one amended run set); **I1** → V4 unmet | as stated |
| O10 | the JVM-default rung reaches OOM attributed to B30 | stronger than predicted: report the default heap as the boundary rung (the claim then needs T-def ×3: two more runs, inside the budget) |

**Boundary rule (pre-registered).** The ladder runs one run per rung. The **largest failing rung above 8 GiB** whose endpoint counts
for B30 (§2.6) gets **two more runs** (n/3 reported) and is named in the Result as the largest budget reaching the endpoint; the
smallest rung above it without a B30-attributed OOM is the boundary's upper end. If no rung above 8 GiB fails, the claim is "OOM at
2–8 GiB; boundary (8, 12] GiB".

**Stopping budget.** G ≤ 30 min (stop at 1 h). Per run: first OOM + 120 s of continued attack, or **10 min** of waves without one
(**15 min** at 12 GiB, 16 GiB and the default heap), then 120 s recovery. Stage 2 total: **≤ 30 runs, ≤ 8 h of node time** including
G and the I1 build (estimate ≈ 5.8 h, §2.8). No budget above the JVM default; no escalation after an OOM. After every run: no Hadoop
daemon, attacker, probe, sampler or jstat left (PIDs recorded; detached driver PID file under `/mydata/s4/`); dumps analysed for
the throwing thread, then deleted (size, sha256 prefix, findings kept); `golden/` deleted at the end unless the owner keeps it.

### 2.8 Controls and intervention

All at **8 GiB** unless stated, same build (except I1), same flags, golden state restored, probe running, wave mode.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **R0** calibration | 1 | defaults, 8 GiB, dump on OOM | §2.5 (a)–(f) | s, r, B measured; repeated and distinct paths both whole |
| **T-8G** test (V1) | 3 | defaults, `HADOOP_HEAPSIZE_MAX=8g`; dump on OOM in runs 1 and 3 | `--c 10 --m 100 --path d/f00` | O1 3/3, 60–240 s, n_ans = 0 |
| **CB** protected path: one path per call (V2, nearest) | 3 | defaults | `--c 10 --m 1 --path d/f00` (each call = one listing at the contract) | no OOM in 10 min; heap after full GC ≤ B + 0.3 GB; worst 60 s STW < 10 %; ≥ 10× T's answered calls; probe ≥ 99 % |
| **CC** multiplicity off: 2 concurrent calls (V2) | 3 | defaults | `--c 2 --m 100 --path d/f00` | no OOM in 10 min; heap after full GC ≤ B + 4.3 GB (2 in flight 2.76 GB + 2 retained trees 1.53 GB; 65–75 % of the endpoint level); worst 60 s STW < 90 %; every call and probe answered |
| **I1** intervention: one location budget per batched call (V4) | 3 | diagnostic build 1 (S1's I1 patch), 8 GiB | as T-8G | no OOM; each response 1 listing of 10,000 blocks with `hasMore` = true; one `DIAG-I1 … stopped at path index 0` per call; heap after full GC ≤ B + 0.3 GB; probe ≥ 99 % |
| **I1-RD** semantics (supporting) | 1 | diagnostic build 1 | stock `batchedListLocatedStatusIterator` on `<d/f00 … d/f99>`, 1 thread, walked to the end | 100 listings, 1,000,000 located blocks by paging (100 RPCs of ≈ 2.98 MB): the fix keeps the API usable (as S1 I1-RD) |
| **TD-8G** distinct paths (supporting) | 1 | defaults, dump on OOM | `--c 10 --paths <d/f00 … d/f99>` | as T-8G (repeats are not needed) |
| **ST-D** stock client, distinct paths (supporting) | 1 | defaults | `StockBatch`, 10 threads, `<d/f00 … d/f99>` | server O1; client calls fail (timeout or 128 MiB limit) |
| **W-8G** no `concat` at all (supporting) | 1 | defaults | `--c 10 --m 100 --path w/wide` (10,000 ordinary 1 MiB blocks) | as T-8G; r within + 3 % of `d/f00`'s (larger offset and length varints) |
| **T-2G, T-4G** ladder (V7) | 1 each | `HADOOP_HEAPSIZE_MAX` 2g / 4g, dump on OOM | as T-8G, 10 min cap | O1 in wave 0 (§2.4) |
| **T-12G** ladder | 1 (+2 by the boundary rule) | 12g, dump on OOM | as T-8G, 15 min cap | OOM likely, wave 0 |
| **T-16G** ladder | 1 (+2 by the boundary rule) | 16g, no dump unless it OOMs in wave 0 | as T-8G, 15 min cap | no wave-0 OOM; later GC thrash with D7 (not claimed) |
| **T-def** shipped heap | 1 (+2 by O10) | no `HADOOP_HEAPSIZE_MAX` (30.0 GiB) | as T-8G, 15 min cap | no OOM; worst 60 s STW < 90 % (reported as below the boundary) |

**Diagnostic build 1 (I1)** — S1's I1 unchanged ([`i1/apply-i1.py`](../dfs.batched.ls.limit--per-path-location-budget-on-concat-file-x-handlers-combo/harness/i1/apply-i1.py),
diff `i1-FSNamesystem.java.diff`; built with S1's `mkdiag.sh` from `pc89`'s source copy, whose `FSNamesystem.java` is the pinned
file, `4443993a…`): in `FSNamesystem.getBatchedListing` one call-wide `locationBudget = dir.getLsLimit()`, charged with
`locatedBlockCount() × replication` (EC as in `FSDirStatAndListingOp`) after each path, and `if (needLocation && locationBudget <= 0)
break;` next to the entry-limit break, with one `DIAG-I1` WARN; the existing `hasMore`/`startAfter` branch pages the rest. ≈ 12 lines;
an attribution patch, not a proposed fix. The unpatched build must still give O1 (T-8G).

**Attribution.** Suspect path vs protected path with the same files, heap, handlers and client: T (100 paths per call) vs CB (1 path
per call: the per-listing contract); multiplicity: CC; the gap itself: I1 (one budget per call restores the per-response bound and
removes the endpoint). The no-bypass claim: every file ≤ 10,000 blocks (G's checks), and W-8G without any `concat`.

**V-mapping.** V1 = T-8G 3/3; V2 = CB (nearest) and CC, 3 each; V3 = histograms (`LocatedBlock` count vs 10⁶ per call, D7 ledger)
vs the counted paths per call (`FilesInGetListingOps`), blocks per file and R per call ("Large response size"); V4 = I1 3/3 (I1-RD
supporting); V5 = first error with thread and stack (dumps in T-8G runs 1 and 3, T-2G, T-4G, T-12G, TD; `onoom.sh` timer everywhere)
+ GC logs + thread-dump summaries; V6 = every capacity setting default in T and C arms; V7 = 8 GiB main, ladder 2 / 4 / 12 / 16 GiB
and the JVM default, boundary named.

**Node time (estimate).** G ≈ 20 min; I1 build ≈ 10 min; R0 ≈ 10 min; T-8G 3 × 10 min; CB, CC, I1 9 × 15 min; I1-RD 6 min; TD, ST-D,
W 3 × 10 min; T-2G, T-4G 2 × 8 min; T-12G, T-16G, T-def 3 × 20 min; boundary repeats ≈ 2 × 15 min → **≈ 5.8 h**, ≈ 25 runs including G (cap
8 h, 30 runs).

### 2.9 Owner calls and open points (not design changes)

1. **Direction B vs C.** Designed as **B30** (the per-response location budget is charged per path: accounting mismatch, §2.1). If the
   owner reads the per-path scope as the contract (100 per-path allowances coexisting in one response, then ×10 handlers), the same
   design files as **C30** with no other change. Recommended: B30 (the call counts entries against the same `dfs.ls.limit`, and
   HDFS-13616 argued the per-call cost matched one listing call).
2. **Main budget 8 GiB, not 2 GiB.** V7's ideal is 2 GiB, but S1's CA-8G already showed the endpoint at 8 GiB; the main condition is
   placed at the largest budget with evidence, and 2/4 GiB are ladder rungs (predicted far past the endpoint). The pre-registered
   fallback (O6/O7) moves the main condition to 4 GiB if 8 GiB fails or is confounded.
3. **The retained-tree holder (S1 A4) is not claimed.** If A4 identifies the holder and yields a release patch before stage 2, an
   optional supporting arm (T-16G with that patch) would show whether 16 GiB fails from B30's holder alone; that arm would be a dated
   amendment, not part of the frozen design.
4. **Golden state reuse.** The 100 legal files (1M one-byte blocks) and `w/wide` could serve other batched/located-listing cases;
   default: delete at the end of stage 2 (≈ 18 GB).
5. **Replication 1** (one DataNode) is the conservative choice; at the shipped `dfs.replication` = 3 each located block carries three
   locations (+ ≈ 1.2 kB per block, B9 §2.4) and the boundary would move up. Not tested.

Stage 3-b note (not part of the design): every step is an ordinary client action by **any user name** with a writable directory
(its home directory): ordinary writes and `concat` within the limit, then batched listings of its own files — or **read-only**, given
any world-readable files whose blocks sum to ≈ 10⁶ across 100 paths (one 10,000-block file named 100 times). Under Kerberos any
principal with read access to such files. The NameNode is the victim (all HDFS users).

`sha256 of §1–§2 at freeze: daba9979db5b7755bc2e45f0d8e06c394ff96946c1d83ac1ee05cdaedf302302` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-07 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
