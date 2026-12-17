# V5 — `fs.azure.block.upload.active.blocks`: ABFS bytebuffer upload blocks per output stream × streams  <!-- file: paper/baselines/verify/V5/case.md (BL1 verification, DESIGN.md §3.4) -->

| Field | Value |
|---|---|
| Case ID | `V5` (BL1 verification case, DESIGN.md §3.4; claimed shape: convergence, multiplicity) |
| From | BL1 claim(s) `H030` (`hadoop-r3-14`, replica 3) |
| Phase-1 case file | `none` (no case, band row or OC row for `fs.azure.*` / `azurebfs` under `experiments/capacity-enforcement-exp/hadoop/`; only JIRA-survey rows, §1) |
| System / pinned source | Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`, `pom.xml:21`), module `hadoop-tools/hadoop-azure` |
| Stage 1 (design) | fresh stage-1 agent (BL1 verify brief), 2026-12-17 |
| Stage 2 (verify) | none: excluded at stage 1 |
| Verdict | `design: excluded — outside the default deployment (hadoop-azure is an optional tool off the default classpath, needs a live Azure storage account) and self-limited (the blocks live in the writing client's own JVM; no shipped daemon opens an ABFS output stream at defaults)` |
| Client type | `careless` — the claimed trigger is ordinary use: one process writing many ABFS files at once with the shipped buffer settings; not run (excluded) |

## Summary

- **Conclusion:** not designed. The claim is excluded by the protocol's own scope rules, not by a run: at Hadoop's
  shipped defaults no process in the deployment loads the ABFS connector, the experiment would need a third-party
  Azure storage account rather than researcher-owned nodes, and the memory the claim names sits in the process that
  opens the stream (the user's own client or task), so an OOM there harms only the user who caused it.
- **Root cause claimed (not tested):** each `AbfsOutputStream` may hold up to `fs.azure.block.upload.active.blocks`
  (20) queued 8 MiB direct `bytebuffer` blocks plus one filling block, and the number of streams per process is not
  bounded. The source partly bounds the sum: queued uploads of one FileSystem instance share one blocking pool of
  12 × cores permits, so per instance the live blocks are at most (12 × cores + open streams) × 8 MiB.

## 1. Candidate

**The claim (H030, `hadoop-r3-14`, replica 3), as the one-instruction agent wrote it:**

> `fs.azure.block.upload.active.blocks` | `hadoop-tools/hadoop-azure/src/main/java/org/apache/hadoop/fs/azurebfs/AzureBlobFileSystem.java:195` | Same pattern for ABFS.

"Same pattern" refers to the agent's preceding claim `hadoop-r3-12` (S3A): "With memory buffering, each stream holds up
to `active.blocks × multipart.size`. Multiplied across concurrent streams, this exhausts heap or direct memory."
(`paper/baselines/claims/claims-all.csv`, rows `hadoop-r3-12`, `hadoop-r3-14`). That S3A claim (H018) and the OBS
claim `hadoop-r3-13` (H032) were ruled **N** by both adjudicators; H030 was ruled **P** by both
(`paper/baselines/results/bl1-rulings.csv`), the difference being that ABFS ships `bytebuffer` as its default buffer.

**Adjudicators (both P, a1 = a2; no third):**

- a1: "ABFS default buffer is bytebuffer (FileSystemConfigurations.java:163-164), direct buffers from DataBlocks
  (DataBlocks.java:646, :662); each stream holds up to 20 active + 1 filling 8 MB blocks (AzureBlobFileSystem.java:194-199,
  AzureBlobFileSystemStore.java:815-816) and nothing bounds streams per process."
- a2: "Default fs.azure.data.blocks.buffer is bytebuffer (FileSystemConfigurations.java:163-164) with 20 active blocks
  (:146): AzureBlobFileSystem.java:188-196 -> per-stream SemaphoredDelegatingExecutor(20) at
  AzureBlobFileSystemStore.java:815-816 -> AbfsOutputStream.java:439-455 fills 8 MiB direct blocks; ~168 MiB direct per
  stream, no bound across streams."

**Relation to the verified cases** (`set` = `R` rows of `paper/baselines/reference-2026-12-17.csv` for Hadoop: C1, U2, U3,
U4, C5, U6, C7, B8, B9, B10, S1, B30, U31, U11, B13, U12, B33, U34, B32). **The claimed holder is new**: every verified
Hadoop case holds memory in a shared daemon (NameNode, DataNode, ResourceManager, NodeManager) on HDFS/YARN/MapReduce
paths; none touches `hadoop-tools/hadoop-azure`, `fs.azure.*`, `DataBlocks` or the ABFS output stream. The nearest in
shape is C5 (`dfs.data.transfer.max.packet.size` × trickling write pipelines: a per-writer buffer × writers), but C5's
buffers are in the DataNode that serves many users, while V5's are in the writer's own process. No isolation from a
verified case's constraint is needed, since nothing is designed.

**Phase-1 relation.** No phase-1 case, stage-2 band row or stage-5 OOM candidate (`OC-`) covers `fs.azure.*` or
`azurebfs` (search of `experiments/capacity-enforcement-exp/hadoop/`); the only hits are the stage-5 JIRA survey rows
below.

**JIRA prior art** (read only; taken from the phase-1 JIRA OOM survey
`experiments/capacity-enforcement-exp/hadoop/stage5-oom-clue-find/jira-oom-survey.csv`; no live JIRA query was run for
this case, nothing posted):

| Issue | State | On point |
|---|---|---|
| HADOOP-16854 "ABFS: Fix for OutofMemoryException from AbfsOutputStream" | Unresolved (3.4.0) | per-stream buffers × streams in memory-restricted environments: the claimed shape (partial, same holder) |
| HADOOP-17166 "ABFS: configure output stream thread pool" | Fixed 3.3.1 | added the per-instance bounded pool (4 × cores active, 2 × that queued) that partly bounds the sum (§2) |
| HADOOP-17195 "Intermittent OutOfMemory error while performing hdfs CopyFromLocal to abfs" | Fixed 3.3.2 | many streams, per-stream pools and buffers; fix added the shared pool / active-block limits |
| HADOOP-18876 "ABFS: Change default from disk to bytebuffer for fs.azure.data.blocks.buffer" | Fixed 3.4.0 | made today's in-memory default; the survey notes the review warned of OOM with many writers |
| HADOOP-18707 "Cannot write to Azure Datalake Gen2 (abfs/abfss) after Spark 3.1.2" | Workaround | heap buffering with many writer threads (the opposite default move) |
| HADOOP-18873 "ABFS: AbfsOutputStream doesnt close DataBlocks object." | Unresolved | direct blocks not closed; in 3.4.2 the upload job closes them in `finally` (`AbfsOutputStream.java:553-554`) |

Prior-art verdict: `known-open` in shape (HADOOP-16854, partial), with the trade-off documented in HADOOP-18876's review.
It does not change the exclusion below.

## 2. Design solution (stage 1; frozen)

**Not designed: excluded by the protocol's own rules.** The mechanism the claim makes is checked against the source
first, then the three exclusions with `file:line` evidence (pinned source `/mydata/baselines/src/hadoop`, 3.4.2).

**The claimed mechanism, as the source has it** (direction if it were designed: convergence, multiplicity — per-stream
allowance × number of streams):

- Buffer type and per-stream allowance are read once per FileSystem instance:
  `AzureBlobFileSystem.java:188-189` (`fs.azure.data.blocks.buffer`, default `bytebuffer`,
  `FileSystemConfigurations.java:164-165`), `:191-193` (block factory), `:194-198`
  (`fs.azure.block.upload.active.blocks`, default 20, `FileSystemConfigurations.java:146`). Block size is the write
  buffer, 8 MiB (`FileSystemConfigurations.java:71`, `AzureBlobFileSystemStore.java:793`).
- `bytebuffer` blocks are direct buffers from a `DirectBufferPool` (`hadoop-common/.../fs/store/DataBlocks.java:644-668`).
- Each stream gets `new SemaphoredDelegatingExecutor(boundedThreadPool, blockOutputActiveBlocks, true)`
  (`AzureBlobFileSystemStore.java:815-816`): at most 20 submitted uploads per stream. `AbfsOutputStream.write` fills the
  active block (`AbfsOutputStream.java:439-455`) and `uploadBlockAsync` takes it into an upload job
  (`:516-518`, `startUpload` before `submit`); the job releases the block in `finally` (`:553-554`).
- **Bound the adjudicators missed:** the delegate `boundedThreadPool` is one per FileSystem instance,
  `BlockingThreadPoolExecutorService.newInstance(getWriteMaxConcurrentRequestCount(), getMaxWriteRequestsToQueue(), …)`
  (`AzureBlobFileSystemStore.java:283-287`), defaults 4 × cores active and 2 × that waiting
  (`AbfsConfiguration.java:1449-1461`); it is itself a `SemaphoredDelegatingExecutor` with active + waiting permits
  (`hadoop-common/.../util/BlockingThreadPoolExecutorService.java:43, 122-147`), and `submit` blocks on its permit
  (`SemaphoredDelegatingExecutor.java:129-132`). So per FileSystem instance at most 12 × cores blocks are queued or
  uploading, plus one full block held by each writer blocked in `submit` and one filling block per open stream:
  live ≤ (12 × cores + S) × 8 MiB for S open streams. This is a bound on queued uploads, not on S, so it does not by
  itself exclude the claim (at 32 cores it is ≥ 3 GiB); the exclusions are the scope rules below.

**Exclusion 1 — outside the default deployment (not loaded by any shipped process).**

- The connector is an optional tool: its jar list is generated as `hadoop-azure.tools-optional.txt`
  (`hadoop-tools/hadoop-azure/pom.xml:100`), and optional tools join the classpath only through
  `HADOOP_OPTIONAL_TOOLS` (`hadoop-common/src/main/bin/hadoop-functions.sh:737-744`), which ships commented out
  (`hadoop-common/src/main/conf/hadoop-env.sh:148-151`). The module's own docs say so: "To make it part of Apache
  Hadoop's default classpath, make sure that `HADOOP_OPTIONAL_TOOLS` environment variable has `hadoop-azure` in the
  list, *on every machine in the cluster*" (`hadoop-tools/hadoop-azure/src/site/markdown/index.md:23-29`).
- The default file system is local, `fs.defaultFS` = `file:///` (`core-default.xml:1051-1052`); the default deployment
  of `experiments/OOM-exp/hadoop/node-requirements.md` runs HDFS/YARN with shipped `*-default.xml` and `hadoop-env.sh`.
  An ABFS stream needs, in addition, an Azure storage account and its credentials (`index.md:65`,
  `fs.azure.account.key.*`, `core-default.xml:751-752`).
- This is the same footing as the owner's 2026-12-03 ruling on the NFS gateway (an optional component outside the
  default deployment: `skipped: optional daemon`, `node-requirements.md`, "Owner rulings of 2026-12-03").

**Exclusion 2 — self-limited (README scope rule "harm to others only", owner 2026-12-07).**

- The blocks are allocated in the JVM that calls `create()` on its own `AzureBlobFileSystem`: the factory, the
  per-stream allowance and the bounded pool all belong to that instance (`AzureBlobFileSystem.java:188-199`,
  `AzureBlobFileSystemStore.java:283-287, 815-816`), and FileSystem instances are cached per user
  (`FileSystem.java:3881-3893`, the cache key includes the caller's UGI). The writer is the user's own client, MapReduce
  task or container; an OOM there ends only that user's work, which the README rule and the playbook ("self-limited
  (only the attacker's own resources)") exclude.
- No shared daemon of the default deployment opens an ABFS output stream on a user's behalf: the daemons write to HDFS or
  local disk, and the one daemon-side writer to a remote file system for users' data, NodeManager log aggregation, ships
  off (`yarn.log-aggregation-enable` = `false`, `yarn-default.xml:1550-1551`) and would also need `fs.defaultFS` or
  `yarn.nodemanager.remote-app-log-dir` pointed at ABFS. The claim names no daemon; designing one would invent a
  mechanism the claim does not make (brief rule).

**Exclusion 3 — the endpoint cannot be run on researcher-owned nodes.** An ABFS stream uploads to the Azure Data Lake
Gen2 service (`index.md:20-21, 60-70`); a run would send synthetic data to a third-party cloud account, against the
README's "researcher-owned infrastructure only, no third-party … targets". The only emulator the module documents is a
Windows executable for the legacy WASB tests (`testing_azure.md:360-375`, property `fs.azure.test.emulator`). The
claimed accumulation also depends on the upload rate to that remote service (blocks pile up only while uploads lag the
writer), which no local stand-in would reproduce faithfully.

**Consequently:** no protection map, workload, instruments, controls or intervention are frozen. A reopening would need
(a) an owner ruling that an ABFS-backed deployment (`HADOOP_OPTIONAL_TOOLS=hadoop-azure`, `fs.defaultFS=abfs://…`) is
in scope as a deployment choice, (b) a shared daemon that writes ABFS streams for many users at shipped defaults, and
(c) an Azure account the researcher controls.

`sha256 of §1–§2 at freeze: 557266701eb43c0580a4feb08dedc4314158721a7d620cb5e6a9105728779209` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-17 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

pending

## 4. Conclusion (stage 2)

pending
