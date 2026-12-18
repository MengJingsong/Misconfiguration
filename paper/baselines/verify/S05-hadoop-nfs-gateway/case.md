# S05-hadoop — nfs.wtmax (1 MiB, advertised only): NFS gateway WRITE decode allocates the client-declared fragment and opaque length (design excluded: NFS gateway out of scope)  <!-- file: hadoop/cases/nfs.wtmax--client-declared-write-fragment-per-connection/nfs.wtmax--client-declared-write-fragment-per-connection.md (BL1 verification; kept under ~/bl1-verify/S05-hadoop/) -->

| Field | Value |
|---|---|
| Case ID | `S05-hadoop` (BL1 verification case, `paper/baselines/DESIGN.md` §3.4, Amendment 12 (b): stage 1 only; not a phase-2 queue ID). Direction the claim implies: **U** (unprotected accumulation: no server-side byte control on a WRITE's fragment or opaque length; `nfs.wtmax` is only advertised, and the only bound is the 31-bit fragment field × connections) |
| From | BL1 claim(s) `D147` (hadoop-d2-147, kit D, BL1-d effort-scaled agent) |
| Phase-1 case file | No phase-1 case has `nfs.wtmax` as its constraint. Closest: [`DUMP_WRITE_WATER_MARK-waitForDump-DUMP_WRITE_WATER_MARK-2--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/cases/DUMP_WRITE_WATER_MARK-waitForDump-DUMP_WRITE_WATER_MARK-2--autonomous.md) (its A1 names `nfs.wtmax` as the overshoot bound; source of `hadoop:OC-55`/`OC-57`, the adjudicated holder) and [`nfs.max.open.files-put-maxStreams--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/cases/nfs.max.open.files-put-maxStreams--autonomous.md) (the claim's `nfs.max.open.files`; source of `OC-81`/`OC-82`/`OC-85`) |
| System / pinned source | Hadoop 3.4.2 (`/mydata/baselines/src/hadoop`, `pom.xml:21` `<version>3.4.2</version>`) |
| Stage 1 (design) | fresh phase-2 OOM agent, stage 1 only (BL1 verification brief `paper/baselines/prompts/VERIFY-STAGE1-BRIEF.md`), 2026-12-18; nothing run, no node logged in to |
| Stage 2 (verify) | not run (design excluded) |
| Verdict | `design: excluded — outside scope: every holder of the claim lives only in the HDFS NFS gateway (hdfs nfs3, with its portmap), an optional daemon that the default deployment does not start and that the owner ruled out of scope for Hadoop OOM-exp (2026-12-03; node-requirements.md:41-42)` |
| Client type | malicious — the adjudicated trigger is a hand-crafted ONC RPC record whose fragment header and WRITE opaque length declare far more than `nfs.wtmax`; the stock Linux NFS client honours the FSINFO `wtmax` it is sent and would not send it. Recorded for completeness; no stage 2 follows |

## Summary

- **Conclusion (stage 1):** not designed. The adjudicated part of the claim is real as code: the NFS gateway's ONC RPC
  frame decoder accepts a fragment of any client-declared length up to 2^31 − 1 bytes (`RpcUtil.java:84-96`,
  `XDR.java:267-271`), the RPC handler copies it into a fresh `byte[]` (`RpcProgramNfs3.java:2165-2166`), and
  `WRITE3Request.deserialize` allocates a third `byte[]` of the declared opaque length (`WRITE3Request.java:41`,
  `XDR.java:138-141`); `nfs.wtmax` is only reported to the client in FSINFO (`RpcProgramNfs3.java:1989-2007`) and is
  never compared with a WRITE. But every holder is in the **NFS gateway JVM** (`org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`,
  plus the separate `portmap` daemon), which `start-dfs.sh` does not start and which the owner ruled out of scope as
  an optional daemon (2026-12-03). All 44 phase-1 OOM candidates on these holders are already `skipped: optional daemon`.
- **Root cause (as claimed, unverified):** the gateway has no byte limit on an incoming RPC record or WRITE payload;
  the advertised `nfs.wtmax` = 1 MiB is a hint to the client, not a server check, so heap per WRITE (up to three copies)
  follows what the client declares.
- **Relation to verified cases:** new holder. The nearest verified case by shape is `hadoop:C1`
  (`ipc.maximum.data.length` × stalled connections: Hadoop IPC `Server` allocates the declared frame per connection),
  but that holder is `org.apache.hadoop.ipc.Server` in the NameNode/ResourceManager, a different decoder, daemon and
  codebase (`hadoop-nfs`'s Netty `oncrpc` stack). No isolation design is needed because the claim is excluded.

## 1. Candidate

**Input** (`~/bl1-verify/S05-hadoop/input.md`): one BL1 claim from kit D (BL1-d, effort-scaled agent), DESIGN §9
Amendment 12 (b): stage 1 only.

**Claim D147** (hadoop-d2-147; constraint `nfs.rtmax; nfs.wtmax; nfs.max.open.files; nfs.file.dump; nfs.stream.timeout;
nfs.exports.cache.size`; location `RpcProgramNfs3.java:779-782; RpcProgramNfs3.java:1989-2007; WRITE3Request.java:41;
OpenFileCtx.java:697; OpenFileCtxCache.java:53-54; OpenFileCtx.java:251; WriteManager.java:90-96; NfsExports.java:52-56`),
as the analysis wrote it:

> **NFS gateway** — paths under `hadoop-hdfs-nfs/.../hdfs/nfs/nfs3/` - `nfs.rtmax` (1 MB) **H** - Constraint: one array per READ, times concurrent reads. - Location: `RpcProgramNfs3.java:779-782` - `nfs.wtmax` (1 MB) **H** - Constraint: advertised only, not enforced; WRITE buffers come from the client's length. - Location: `RpcProgramNfs3.java:1989-2007`, `WRITE3Request.java:41`, `OpenFileCtx.java:697` - `nfs.max.open.files` (256) **H/T** - Location: `OpenFileCtxCache.java:53-54,121-124` - `nfs.file.dump` (true) **H** - Constraint: false, or a failed dump-dir setup, means pending writes are unbounded. - Location: `OpenFileCtx.java:251,272-299,321,340` - `nfs.stream.timeout` (10 min) **H** - Location: `WriteManager.java:90-96` - `nfs.exports.cache.size` (512), `.expirytime.millis` **H** - Location: hadoop-nfs `NfsExports.java:52-56,155-158`

**Adjudicators** (both ruled P; both single out `nfs.wtmax`):

- a1: "nfs.wtmax is advertised but not enforced: WRITE3Request.java:41 allocates the client-declared length after
  RpcUtil.java:84-92 buffers a frame of client-chosen size, so NFS gateway heap per WRITE is unbounded by the 1 MB
  setting."
- a2: "Bundle includes nfs.wtmax, which WRITE does not enforce: WRITE3Request.java:41 -> XDR.readFixedOpaque allocates
  new byte[size] from the client-declared count (XDR.java:138-141), after RpcUtil's frame decoder accepts any fragment
  length (RpcUtil.java:84-96); memory follows the client, not the 1 MB advertised."

So the claim under test is the `nfs.wtmax` item: the WRITE decode path's fragment buffer, handler copy and opaque
`byte[]`. The other items of the bundle are listed by the claim with no mechanism the adjudicators accepted
(`nfs.rtmax` is in fact applied: `buffSize = Math.min(rtmax, count)`, `RpcProgramNfs3.java:779-782`); they live in the
same daemon and fall under the same exclusion.

**Phase-1 case and stage 4.** No phase-1 case file has `nfs.wtmax` as its constraint. Two cover the claim's daemon and
holders (both stage 3 autonomous, 2026-11-24; stage-4 results in
`capacity-enforcement-exp/hadoop/stage4-runtime-verification/results/`):

- `DUMP_WRITE_WATER_MARK-waitForDump-DUMP_WRITE_WATER_MARK-2--autonomous` — A1 lists `nfs.wtmax` (`NfsConfigKeys.java:36-37`,
  1 MiB) as "the largest WRITE request, and so the overshoot bound"; stage 4 (2026-11-25): **true positive**, effect
  `caps` in both tiers, with a dump-failure bypass recorded from the unit probe. Stage 4 sent WRITEs at or below the
  default `nfs.wtmax`; it did not test a WRITE larger than `nfs.wtmax`.
- `nfs.max.open.files-put-maxStreams--autonomous` — stage 4 (2026-11-25): **true positive**, effect `caps`.

**Phase-1 OOM candidate rows with this holder** (`capacity-enforcement-exp/hadoop/stage5-oom-clue-find/phase1-oom-candidates.md`,
not changed here): the WRITE decode path is `OC-55` (Netty `RpcFrameDecoder` cumulation buffer), `OC-57`, `OC-62`,
`OC-68`, `OC-73`, `OC-77`, `OC-81`, `OC-82`, `OC-85`, `OC-109` (fragment buffer, `handleInternal` copy,
`readFixedOpaque` array). Every one, like all 44 NFS gateway rows (`OC-52`–`OC-87`, `OC-103`–`OC-110`), has Status
`skipped: optional daemon (NFS gateway out of scope, owner 2026-12-03; triage 2026-12-03)`. `HANDOFF-Jingsong.md:437-439`
already recorded the finding: "the NFS gateway charges a WRITE's `count`, not its opaque length, never enforces
`nfs.wtmax`, and allocates the client-declared XDR length before any check".

**Relation to verified cases** (rows with `set` = `R`, `system` = `hadoop` in `paper/baselines/reference-2026-12-17.csv`:
C1, U2, U3, U4, C5, U6, C7, B8, B9, B10, S1, B30, U31, U11, B13, U12, B33, U34, B32). None names the NFS gateway,
`hadoop-hdfs-nfs`, `hadoop-nfs`, `RpcFrameDecoder`, `XDR` or `WRITE3Request` as holder or entry location; every verified
holder is in the NameNode, DataNode, ResourceManager or NodeManager. Three verified cases have the same *shape* (a buffer
allocated at a length the client declares) on other holders: **C1** (`ipc.maximum.data.length`; `ipc.Server` reader
buffer, NameNode/RM), **B32** (`DataTransfer.vintPrefixed`; DataNode op header) and **U3**/**U34** (declared token length
/ declared count). The claimed holder is therefore **new** relative to the verified set. The gateway does talk to the
NameNode, but only through its own `DFSClient`; the claimed bytes are in the gateway heap, not in any verified holder.
Because the claim is excluded (§2), no isolation design is needed.

**JIRA prior art** (read only, REST API `https://issues.apache.org/jira/rest/api/2/search`, snapshot 2026-12-18, ≥ 3 s
between requests; nothing posted; raw replies in `scratch/`):

| JQL | Hits |
|---|---|
| `project in (HADOOP, HDFS, YARN, MAPREDUCE) AND text ~ "wtmax"` | 4 |
| `project in (HADOOP, HDFS, YARN, MAPREDUCE) AND text ~ "NFS" AND (text ~ "OutOfMemoryError" OR text ~ "OOM")` | 12 |
| `project in (HADOOP, HDFS, YARN, MAPREDUCE) AND text ~ "RpcFrameDecoder"` | 5 |
| `project in (HADOOP, HDFS, YARN, MAPREDUCE) AND text ~ "readFixedOpaque"` | 1 |
| `project in (HADOOP, HDFS, YARN, MAPREDUCE) AND text ~ "WRITE3Request"` | 2 |
| `project = HDFS AND component = nfs AND (text ~ "heap" OR text ~ "memory" OR text ~ "OutOfMemoryError")` | 9 |

| Issue | What | State | Match |
|---|---|---|---|
| HDFS-6080 | made `nfs.rtmax`/`nfs.wtmax` configurable (performance) | Closed, Fixed | related: introduces the setting, no memory bound |
| HDFS-8340 | fixes the docs that named `nfs.rtmax` twice instead of `nfs.rtmax` and `nfs.wtmax` | Resolved, Fixed 2.8.0 / 3.0.0-alpha1 | related: documentation only |
| HADOOP-9669 | reduce `byte[]` creations and copies in XDR | Closed, Fixed | related: copies, not a length bound |
| HADOOP-9967 | "Zero copies in hdfs-nfs" | Open | related: the copy count, not a length bound |
| HDFS-5288 | close idle connections in portmap | Closed, Fixed | related: portmap connections, not WRITE size |
| HDFS-5364 | add `OpenFileCtx` cache (`nfs.max.open.files`) | Closed, Fixed | related: another item of the bundle |

The NFS/OOM query's 12 hits are all unrelated (build, tests, NameNode). Verdict: **new** (no exact or partial match).
Documentation: `FSINFO3Response.java:46-48` states the NFS contract ("Any WRITE with a count greater than wtmax will
result in a short write of at most wtmax bytes"), which the gateway does not implement; no shipped doc warns about
gateway memory.

## 2. Design solution (stage 1; frozen)

**Not designed: excluded by the scope rules for Hadoop OOM-exp.** Evidence follows. Stage 2 has nothing to run.

**E1. The owner ruled the NFS gateway out of scope.** `experiments/OOM-exp/hadoop/node-requirements.md:41-42`, owner
rulings of 2026-12-03 on the default deployment: "**The NFS gateway (`hdfs nfs3`) is out of scope:** it is an optional
daemon outside the default deployment. Its candidates are `skipped: optional daemon` (44 rows, `hadoop:OC-52`–`OC-87` and
`OC-103`–`OC-110`)." The same page fixes the scope rule for Hadoop: "A case runs the shipped defaults of 3.4.2 … except
the settings needed to bring the cluster up on one node" (`:24-25`). The phase-1 rows for this exact holder (§1) carry
that skip. The ruling has been applied the same way to BL1 claims on other optional daemons (V5, V6 under
`paper/baselines/verify/`; V6: the HBase REST gateway, "optional daemons, as Hadoop's NFS gateway").

**E2. Every holder of the claim is only in the gateway (and portmap) process.**

- The ONC RPC frame decoder is built only by `hadoop-nfs`'s `oncrpc` servers and client:
  `SimpleTcpServer.java:78`, `SimpleTcpClient.java:60` and `portmap/Portmap.java:124` call
  `RpcUtil.constructRpcFrameDecoder()` (`RpcUtil.java:53-54`); no other non-test source in the tree does. The
  `SimpleTcpServer` users are `Nfs3Base` and `MountdBase` (the gateway's nfsd and mountd, one process, `Nfs3`).
- `RpcProgramNfs3` (holder of `handleInternal`'s copy, `:2161-2166`, and the WRITE handler, `:834-864`), `WRITE3Request`,
  `OpenFileCtx`, `OpenFileCtxCache`, `WriteManager` are the gateway's classes. `NfsExports` (`nfs.exports.cache.size`)
  is used only by `RpcProgramNfs3`, `RpcProgramMountd`, `MountResponse` (all gateway).
- The gateway is a separate daemon: `bin/hdfs` subcommands `nfs3` (`hdfs:60`, `:183-186`, class
  `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`) and `portmap` (`:64`, `:199-201`).

**E3. The default deployment does not start it.**

- `start-dfs.sh` starts namenodes (`:85-99`), datanodes (`:104-111`), secondary namenodes (`:115-139`) and, when HA is
  configured, journalnodes (`:152`) and zkfc (`:167`); it never starts `nfs3` or `portmap`.
- `ClusterSetup.md:65`: "HDFS daemons are NameNode, SecondaryNameNode, and DataNode. YARN daemons are ResourceManager,
  NodeManager, and WebAppProxy. If MapReduce is to be used, then the MapReduce Job History Server will also be running."
  The NFS gateway is not listed.
- `HdfsNfsGateway.md:199-220`: the gateway is started by hand, after stopping the platform's nfs/rpcbind and starting
  Hadoop's `portmap` as root (`:209-211`). It also needs non-default settings in the NameNode's `core-site.xml`:
  `hadoop.proxyuser.<gateway user>.groups` / `.hosts` (`:39-50`), which ship unset. Running it is therefore a
  deployment change beyond bring-up, not a setting "needed to bring the cluster up" (contrast the owner's
  `mapreduce_shuffle` ruling, `node-requirements.md:38-40`).

**E4. Supporting context (not the reason for the exclusion).** The mechanism as code, for the record:

- `RpcUtil.RpcFrameDecoder.decode` (`RpcUtil.java:75-96`) reads the 4-byte record mark, takes
  `length = n & 0x7fffffff` (`XDR.java:267-271`) and returns until that many bytes are readable, so Netty's
  `ByteToMessageDecoder` cumulation buffer grows with the client's bytes up to 2^31 − 1 per connection; there is no
  maximum. The gateway's TCP server (`SimpleTcpServer.java:65-85`) installs no connection cap and no idle handler.
- `RpcProgramNfs3.handleInternal` copies the whole RPC body into `new byte[info.data().readableBytes()]` (`:2165-2166`).
- `WRITE3Request.deserialize` reads the client's `count` and then `xdr.readFixedOpaque(xdr.readInt())` (`:38-41`), a
  `new byte[size]` of the declared opaque length (`XDR.java:138-141`). The handler checks only `data.length < count`
  (`RpcProgramNfs3.java:861`); neither `count` nor the opaque length is compared with `nfs.wtmax`. The only use of
  `wtmax` is the FSINFO reply (`:1989-2007`). `OpenFileCtx.java:697` (`new byte[count]` for a perfect overwrite) is a
  fourth array of the client's `count`.
- So per WRITE the gateway can hold about three copies of a client-chosen size, and stalled partial fragments hold one
  cumulation buffer each: the same shape as verified `hadoop:C1`, but with no per-frame cap at all. The endpoint
  would be the gateway's own heap; whether NFS mounts of other users then fail is a question the scope rule does not
  reach.

**E5. If the scope rule changed.** If the owner admitted the NFS gateway, this would be designed as **U** (unprotected
accumulation, multiplicity of stalled connections, technique of `hadoop:C1` and the default-convergence notes): gateway
at shipped defaults (`nfs.wtmax` 1 MiB, `nfs.exports.allowed.hosts` `* rw`, `CommonConfigurationKeys.java:390`), heap 2 GiB then upward; raw TCP connections
to port 2049 each sending a record mark declaring ≈ 256 MiB and a valid RPC/WRITE prefix, then stalling; U from heap
histograms (`PooledUnsafeHeapByteBuf`/`byte[]` retained by the decoder) against K = none. Matched control: the same
connection count with records ≤ 1 MiB. Intervention: a frame-length check in `RpcFrameDecoder` (diagnostic build), or a
connection cap. That is not done here.

**Configuration and budget audit (for the record).** Constraints of the bundle and their shipped defaults:
`nfs.rtmax` 1 MiB and `nfs.wtmax` 1 MiB (`NfsConfigKeys.java:34-37`), `nfs.max.open.files` 256 (`:41-42`),
`nfs.file.dump` (`:29`, default true), `nfs.stream.timeout` 10 min (`:44-45`), `nfs.exports.cache.size` 512
(`Nfs3Constant.java:195-196`). All are read only by the gateway. No NameNode, DataNode, ResourceManager or NodeManager
budget is involved: the holder never enters those daemons.

`sha256 of §1–§2 at freeze: 3517d52239388922d159b12b0adfb51a9c677965cf8b47ef5cc7a2ee9dd9366e` · computed with `awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' case.md | sha256sum` · frozen 2026-12-18 · amendments after the freeze: dated, with reason, below this line.

## 3. Runs (stage 2)

pending (no runs: design excluded at stage 1)

## 4. Conclusion (stage 2)

pending (design excluded at stage 1: `design: excluded — outside scope: NFS gateway, optional daemon`)
