# U4 — SerialNumberManager.USER: every name of an accepted ACL entry stays in the NameNode's user-name table (≈ 2 × the request bytes per `setAcl`, never removed, replayed at restart)  <!-- file: hadoop/cases/SerialNumberManager.USER--setacl-long-names-interned-forever/SerialNumberManager.USER--setacl-long-names-interned-forever.md -->

| Field | Value |
|---|---|
| Case ID | `U4` = `hadoop:U4` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"; wave-1 number = triage rank 4) |
| From | `hadoop:OC-124` of the phase 1 OOM candidate list (triage rank 4 of 2026-12-03); duplicates `hadoop:OC-125` (short names up to the 2²⁴ cap; supporting arm A125 here), `OC-128`, `OC-132` (same holder, §1.2). Not absorbed: `OC-127`/`OC-130` (transient decode of the same request, a separate holder) |
| Phase-1 case file | [`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md) (Jingsong, order 32); `OC-132` came from its twin [`…-MAX_ENTRIES-2--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous.md) (order 33) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514`; shaded protobuf 3.25 (`hadoop-thirdparty` 1.4.0) |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-124/`) |
| Stage 2 (verify) | `pending` (a fresh session) |
| Verdict | `pending` |

## Summary

- **Conclusion:** `pending` (stage 2).
- **Hypothesis under test (stage 1):** a named ACL entry's name goes from the RPC into the NameNode's
  `SerialNumberManager.USER` (or `GROUP`) table when the ACL is stored (`AclStorage.createAclFeature` →
  `AclEntryStatusFormat.toInt` → `SerialNumberMap.get`, `AclStorage.java:319-338`, `AclEntryStatusFormat.java:85-98`,
  `SerialNumberMap.java:58-82`). The table keeps the request's own `String`; `SerialNumberMap` has **no remove**, so the
  name stays after the ACL is replaced, removed or its inode deleted, for the life of the NameNode, and edit-log replay
  interns it again after a restart. Nothing bounds a name's length (`AclEntry.Builder.setName` drops only null/empty,
  `AclEntry.java:164-169`; `MAX_ENTRIES` counts entries, `AclTransformation.java:319-331`). One owner of one directory
  can therefore loop `setAcl` with 56 fresh names (28 access + 28 default named entries, inside the 32/32 cap): with
  names of 786,432 ASCII characters each call is a 44.04 MB request and a 44.04 MB `OP_SET_ACL` (under the 50 MiB
  `dfs.namenode.max.op.size` replay limit) and leaves **R = 88,087,104 B (84.0 MiB) per call** pinned (JDK 8, 2 B/char).
- **Predicted endpoint:** a Java heap `OutOfMemoryError` in the NameNode at accepted call k ∈ [14, 22] at a 2 GiB heap
  (k ∈ [242, 351] at the JVM-default ≈ 30 GiB heap), with the user-name table holding ≥ 75 % of the heap; first OOM in
  an IPC handler during request decode (caught, NameNode up with the heap pinned) or in the `FSEditLogAsync` thread
  (journal disabled → `terminate(1)`, NameNode exits). A restart from the edits at the same heap brings the same names
  back.
- **Root cause claimed:** unprotected accumulation (retention) — a process-wide intern table with no removal and no byte
  bound, fed by request-controlled names that the only applicable limits (entries per ACL, frame and op size per call)
  bound per call, not in total. Interpretation: suspected implementation defect (HDFS-7454 packed ACL entries into ints
  by interning names, reusing a table that was built for owner/group names and never shrinks), made unbounded per name
  by the absence of any name-length check (HDFS-4236 removed the only user-name length limit).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-06)

> | OC-124 | 2026-11-25 | `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous` | autonomous | NameNode SerialNumberManager USER/GROUP string tables (SerialNumberMap t2i/i2t) holding ACL entry names [details](runs/p1-hadoop-2026-11-24.md#oc-124) | — | open |

> | OC-125 | 2026-11-25 | `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous` | autonomous | NameNode SerialNumberManager USER/GROUP string tables, count of distinct names [details](runs/p1-hadoop-2026-11-24.md#oc-125) | — | duplicate of OC-124 (triage 2026-12-03; owner 2026-12-06) |

> | OC-128 | 2026-11-25 | `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous` | guided | NameNode SerialNumberManager USER/GROUP string tables (SerialNumberMap) holding ACL entry names [details](runs/p1-hadoop-2026-11-24.md#oc-128) | CP-2, CP-14, CP-10, CP-1 | duplicate of OC-124 (triage 2026-12-03; owner 2026-12-06) |

> | OC-132 | 2026-11-25 | `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous` | guided | SerialNumberManager.USER / SerialNumberManager.GROUP name string tables (SerialNumberMap t2i/i2t ConcurrentHashMaps) in NameNode heap [details](runs/p1-hadoop-2026-11-24.md#oc-132) | CP-1, CP-2, CP-14, CP-15 | duplicate of OC-124 (triage 2026-12-03; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-124`), in short: names have no length check on the `setAcl`/`modifyAclEntries`
path; an accepted ACL interns each name; `SerialNumberMap` has no remove, so names survive ACL replacement, removal and
inode deletion and are written into every fsimage; any inode owner can do it; "~256 MiB retained per call on JDK 8
(~90 MiB per call when kept under the 50 MiB `dfs.namenode.max.op.size` edit limit); ~20–45 calls exhaust a 2–4 GB
NameNode heap; the Standby replays and retains the same". OC-125 (`#oc-125`): short fresh names per call, only stop the
24-bit field (16,777,215 names per table, then `IllegalStateException("serial number map is full")` for every new
user/group name NameNode-wide), "≈ 150 B per short name → ≈ 2.5 GB per table … after ≈ 600 K calls". OC-128 and OC-132
restate OC-124 ("~100 MB permanent heap per 50 MB request, ~10–20 requests fill a 1–2 GiB heap"; "checkpoints copy the
whole table transiently").

Triage (`runs/triage-2026-12-03.md`, rank 4): "default-reachable: yes (checked: `SerialNumberMap` has no remove; ACLs on
by default)"; single node; daemon NN (also Standby by replay); lowest 3-b level "any user name"; suggested run "minutes,
then a restart arm: the fsimage and edits reload the same strings, so the NameNode may fail to start at the same heap".
Notes 3: persisted holders "should have a restart arm (a crash loop at the same heap)"; JDK 8 strings cost 2 B per
character.

Checked against the source for this design (§2.1): the rows' claims hold at 3.4.2, with four refinements.
(1) **Per-call size.** A 128 MiB request would leave ≈ 256 MiB, but its `OP_SET_ACL` (> 52,428,800 B) could not be
replayed (`FSEditLogOp.java:5248-5251`; no write-side check), so the NameNode could not restart from its edits — an
availability failure of a different kind. The design keeps every op at 44.04 MB (8.39 MB under the limit): R = 88.1 MB
per call, the rows' "~90 MiB". (2) **k.** With the edit-log double buffer that each 44 MB op leaves at 2 × 64 MiB and
Parallel GC's generations, the first OOM is predicted at k ∈ [14, 22] at 2 GiB and [30, 45] at 4 GiB (§2.4), the rows'
"20–45 calls for 2–4 GB". (3) **Restart.** Edit replay re-interns every name of every `OP_SET_ACL`
(`FSDirAclOp.unprotectedSetAcl(…, fromEdits = true)` → `AclStorage.updateINodeAcl` → `createAclFeature`), so a restart
without a checkpoint brings back exactly the pre-restart table. The fsimage is different: `saveStringTableSection`
writes every name, including those of removed ACLs (`FSImageFormatProtobuf.java:976-990`), the loader holds the whole
table in a `HashMap` (`:520-528`), but only names referenced by a loaded ACL or owner are interned again
(`FSImageFormatPBINode.java:109-116`, `:184-186`, `:549-551`) — the only path that ever drops a name. (4) **Scope.** The
default deployment is one NameNode (no Standby, no checkpointer), so the Standby clause is not designed; the rows' cite
`FSDirAclOp.java:46-53` is the `modifyAclEntries` body; `setAcl` is `:133-151` (same order: owner check, transform,
store, log).

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-124` | user/group name tables; long fresh names per `setAcl` | yes, primary (T arms, controls, intervention, restart arms) |
| `OC-125` | same tables; many short fresh names, up to the 2²⁴ cap | yes, as supporting arm **A125** (2 GiB, 16-character names) and calibration R0(e); at heaps ≥ 4 GiB the cap, not an OOM, comes first (§2.4) |
| `OC-128`, `OC-132` | same holder and trigger as OC-124 | yes (identical) |
| `OC-127`, `OC-130` | per-call decoded ACL spec before the count check (transient, up to 128 MiB of entries) | **no** — separate holder (OC-127 stays `open`); its per-call copies are only the D2 transient here, with ≤ 64 entries |

Related, not covered: OC-129/131/133 (per-inode `AclFeature`, skipped), OC-126 (closed by C1), OC-151 (xattrs; their
names go to the `XATTR` table of the same manager but are bounded by `dfs.namenode.fs-limits.max-xattr-size`). A second
route into the same `USER` table exists — under `simple` auth a client may claim an arbitrarily long user name, which is
interned when it creates an inode (`INodeWithAdditionalFields.java:66-76`) — it is noted for the owner (§2.8), not
designed. Stage 1 changes no Status in the repository; the filing session marks `OC-124` `picked: U4` (OC-125/128/132
already read "duplicate of OC-124").

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous` (constraint
  `AclTransformation.MAX_ENTRIES` = 32, a hard-coded per-scope entry count; check `AclTransformation.java:319-331`, also
  run on the raw spec at `:462-466`). Estimate `positive`: the per-inode `AclFeature` (≤ 61 packed ints) and the
  `OP_SET_ACL` record are capped; its A3/A4 already note that a rejected ACL interns no name, and that "the user and group
  name string tables (`SerialNumberManager`, 24-bit name field) grow with distinct names and are never shrunk".
- **Stage 4** (`stage4-runtime-verification/jingsong/results/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md`,
  2026-11-25, `pc72`, NameNode `-Xmx1g` Parallel GC, 10,000 directories): true positive, effect `caps` on both tiers
  (k ≤ 28 named per scope accepted, 29…1000 rejected with no heap or edit change; a patched cap of 1024 grew `[I` by
  38.9 MB), plus a load-path bypass (fsimage and edit replay skip the count check). Its "findings beyond the verdict" (2)
  names "the never-shrunk `SerialNumberManager` name table (one entry per distinct user name)" as a holder worth an OOM
  look. It used short names (`u<j>`, `x<i>`), so it never measured name bytes; nothing in it bounds them.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON kept in `jira/` of this
folder (`q1.json`–`q17.json`, issue files `<KEY>.json`; copy of `~/writeup-hadoop/oom/OC-124/jira/`); query script
`scripts/jq.sh`.

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "SerialNumberManager"` | 16 | none on retention; HDFS-7454 (origin of ACL-name interning), HDFS-5793, HDFS-8900, HDFS-17463 — related |
| q2 | `text ~ "SerialNumberMap"` | 8 | HDFS-16798, HDFS-16933 (counter and race fixes, 3.4.0) — related; nothing on removal or memory |
| q3 | `text ~ "\"serial number map is full\""` | 3 | HDFS-16798, HDFS-16933, HDFS-17175 — none reports reaching the cap |
| q4 | `summary ~ "ACL" AND (summary ~ memory/OOM/heap/OutOfMemory OR text ~ "OutOfMemoryError")` | 2 | HDFS-5620 (won't fix: global ACL set), YARN-6918 (YARN queue ACLs) — related / none |
| q5 | `summary ~ "ACL" AND summary ~ "name" AND summary ~ (length/long/limit/size/validate/validation)` | 0 | — |
| q6 | `text ~ "AclEntryStatusFormat"` | 5 | HDFS-7454 — related; HDFS-13668 (AIOOBE), HDFS-8748 — none |
| q7 | `summary ~ "ACL" AND summary ~ (entries/entry) AND summary ~ (limit/maximum/max/large)` | 4 | HDFS-5617, HDFS-7582 (the 32 cap), HDFS-7447, HDFS-15248 (not a problem) — related |
| q8 | `summary ~ ("user name"/username/"group name") AND summary ~ (length/long/limit)` | 4 | HDFS-4236 (removed the 31-char user-name limit) — related |
| q9 | `text ~ "string table" AND text ~ (memory/leak/grow/"never removed")` | 82 | none on point (first 50 read by summary) |
| q10 | `summary ~ (setAcl/modifyAclEntries) AND summary ~ (large/memory/OOM/size/long)` | 0 | — |
| q11 | `project = HDFS AND summary ~ "NameNode" AND summary ~ (OOM/OutOfMemory/"out of memory") AND text ~ "ACL"` | 0 | — |
| q12 | `text ~ "dfs.namenode.max.op.size"` | 1 | HDFS-5995 (test OOM on a corrupt edit body) — none |
| q13 | `summary ~ "ACL" AND summary ~ "intern"` | 0 | — |
| q14 | `summary ~ (owner/user/group) AND summary ~ "string table"` | 0 | — |
| q15 | `text ~ "setAcl" AND text ~ (OutOfMemoryError/OOM)` | 0 | — |
| q16 | `summary ~ "ACL" AND summary ~ "NameNode"` | 17 | the HDFS-4685 subtasks (HDFS-5612…5623), HDFS-7560 — related only |
| q17 | `summary ~ ("AclEntry"/"ACL entry") AND summary ~ (name/user/group)` | 3 | HDFS-5739 (RPC must allow a null name) — none |

Issues read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match |
|---|---|---|---|
| HDFS-7454 "Reduce memory footprint for AclEntries in NameNode" (2014) | Closed, Fixed 2.7.0 (`0653918dad8`, in 3.4.2) | packs each `AclEntry` into an int; "the `Name` field can be mapped to an id using `SerialNumberManager`" | related: **origin of the holder** (ACL names in the never-shrunk table); no word on removal, name length or growth |
| HDFS-5620 "Global ACL Set as a memory optimization" | Resolved, Won't Fix | de-duplicate `AclFeature`s; closed after measuring ACL memory "in a presumed 50 GB NameNode" | related (ACL memory sized by inode count, not names) |
| HDFS-7447, HDFS-15248 "make the maximum number of ACL entries configurable" | Resolved, Not A Problem | quotes the HDFS-4685 design: the cap of 32 is "to simplify management, and to limit resource consumption … more memory and storage" | related: the count cap is documented as a resource control — of one ACL's entries, not of name bytes or of the shared table |
| HDFS-5617, HDFS-7582 (the 32 cap, then per scope) | Duplicate / Fixed 2.8.0 | entry-count enforcement | related (the D4 control) |
| HDFS-4236 "Regression: HDFS-4171 puts artificial limit on username length" (2012) | Closed, Fixed 2.0.3-alpha | removes the 31-character user-name limit as artificial; "usernames essentially unlimited" | related: no length limit on user names is intended |
| HDFS-16798, HDFS-16933, HDFS-17175 | Resolved, Fixed (3.4.0) / reverted | `SerialNumberMap.get` counter and race fixes ("capacity … less than expected") | related (same class; correctness, not memory) |
| HDFS-17463 "Support the switch StringTable Split ID feature" | Open | fsimage string-table format / downgrade | none on memory |
| HDFS-8900 "Compact XAttrs" | Resolved, Fixed 2.8.0 | xattr names interned into the same manager | related (XATTR table; bounded names) |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` of 2026-12-06,
`~/writeup-hadoop/oom/OC-124/git-history.txt`): **no** commit touches `SerialNumberMap.java`, `SerialNumberManager.java`,
`AclEntryStatusFormat.java`, `AclTransformation.java`, `AclStorage.java`, `FSDirAclOp.java` or `AclFeature.java`; the 7
commits touching `PBHelperClient.java`, `FSImageFormatProtobuf.java`, `FSImageFormatPBINode.java` or `AclEntry.java` are
unrelated (thread classes, a blocks metric, fsimage load progress, parallel + compressed images). Trunk still has
`SerialNumberMap.get(T)` with no remove and `AclEntry.Builder.setName` without a length check. No upstream fix after 3.4.2.

Documented? `HdfsPermissionsGuide.md:248` says only "A file with an ACL incurs an additional cost in memory in the
NameNode compared to a file that has only permission bits"; `hdfs-default.xml` (`dfs.namenode.acls.enabled`, `:602`) and
`core-default.xml:2585-2590` (`ipc.maximum.data.length`) say nothing about names being kept after an ACL is gone or about
their size. Not `documented`.

**Stage-1 prior-art verdict:** `new` — no issue on the name table's retention, removal or name length; the enabling
change (HDFS-7454) is a fixed memory optimisation. Picked as a normal candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — retention**; technique note: [`bypass-playbook.md`](../../../bypass-playbook.md) "Ownership/release defect" for the set → replace → remove cycles, the identical-batch control (CA) and the idle window)

Paths are under `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/` (`namenode/` = `server/namenode/`)
at 3.4.2 unless named.

1. **Request.** The attacker calls `DFSClient.setAcl(src, spec)` (hadoop-hdfs-client `DFSClient.java:2794-2797`; no
   client-side check) → `SetAclRequestProto { required string src = 1; repeated AclEntryProto aclSpec = 2; }`
   (hadoop-hdfs-client `acl.proto:99-102`); each `AclEntryProto` has three required enums and `optional string name = 4`
   (`acl.proto:55-58`): L + 14 wire bytes for a name of L ASCII characters. The IPC Reader accepts a frame
   ≤ `ipc.maximum.data.length` = 134217728 B (`ipc/Server.java:2446-2459`) and allocates it whole (`:2544`).
2. **Parse and convert.** The handler parses the request from the frame (`ipc/ProtobufRpcEngine2.java:613`;
   `RpcWritable.java:119-135`, byte[]-backed `CodedInputStream`, no size limit set): one `ByteString` copy per name.
   `ClientNamenodeProtocolServerSideTranslatorPB.java:1590-1593` → `PBHelperClient.convertAclEntry`
   (hadoop-hdfs-client `PBHelperClient.java:1216-1229`): `e.getName()` decodes each name into a `String` (UTF-16, 2 B per
   character on JDK 8) and `AclEntry.Builder.setName` keeps it (hadoop-common `AclEntry.java:164-169`, drops only null or
   empty). No length check, no check that the user or group exists, anywhere on the path.
3. **Checks.** `NameNodeRpcServer.setAcl` (`namenode/NameNodeRpcServer.java:2219-2222`) → `FSNamesystem.setAcl`
   (`namenode/FSNamesystem.java:8064-8086`: write lock, safe-mode check) → `FSDirAclOp.setAcl`
   (`namenode/FSDirAclOp.java:133-151`): ACLs enabled (`:137`, `dfs.namenode.acls.enabled` = true,
   `hdfs-default.xml:602`), `resolvePath`, `checkOwner` (`:142`; the caller owns the directory) → `unprotectedSetAcl`
   (`:179-198`) → `AclTransformation.replaceAclEntries` (`namenode/AclTransformation.java:199-230`): the raw spec is sorted
   and counted (`ValidatedAclSpec`, `:462-466`), masks are calculated, then `buildAndValidateAcl` (`:271-315`) rejects
   duplicate (scope, type, name) keys and runs `checkMaxEntries` (`:319-331`: ≤ 32 access and ≤ 32 default entries;
   `MAX_ENTRIES` = 32, `:64`). Nothing counts bytes.
4. **Interning (the holder).** `AclStorage.updateINodeAcl` (`namenode/AclStorage.java:270-304`) removes the inode's old
   `AclFeature` (`:289-291`) and calls `createAclFeature` (`:319-338`) → `AclEntryStatusFormat.toInt(List)`
   (`namenode/AclEntryStatusFormat.java:114-120`) → `toInt(AclEntry)` (`:85-98`) → for a named USER/GROUP entry
   `SerialNumberManager.USER|GROUP.getSerialNumber(name)` (`namenode/SerialNumberManager.java:71-73`) →
   `SerialNumberMap.get(T)` (`namenode/SerialNumberMap.java:58-82`): an unseen name gets `sn = current.getAndIncrement()`
   and is stored by `t2i.putIfAbsent(t, sn)` and `i2t.put(sn, t)` — the request's own `String` (no copy, no
   `String.intern()`) plus a boxed `Integer`, in two `ConcurrentHashMap`s (`:44-47`). **The class has no remove method**
   (`:40-113`). Its only bound is `max = (1 << 24) − 1` names per table (`:55`, `:68-70`; 24 bits from
   `AclEntryStatusFormat.NAME`, `:42`, and `PermissionStatusFormat.USER/GROUP`, `INodeWithAdditionalFields.java:40-41`),
   after which `get` throws `IllegalStateException(name + ": serial number map is full")`. The tables are fields of the
   enum constants (`SerialNumberManager.java:29-54`): one per NameNode process, alive until it exits.
5. **Replacement frees nothing.** The next `setAcl` on the same directory drops the previous `AclFeature` (its packed
   ints; reference-counted in `AclStorage.UNIQUE_ACL_FEATURES`, `:67-68`) but none of its names; `removeAcl` (`FSDirAclOp.java:113-131`)
   and deleting the directory do the same. Retained memory therefore grows with the number of accepted calls that carry
   fresh names, not with the number of inodes or with anything `MAX_ENTRIES` caps.
6. **Edit log.** `FSDirAclOp.setAcl` logs the new ACL (`FSEditLog.java:1269-1274`, `logSetAcl`); with
   `dfs.namenode.edits.asynclogging` = true (`hdfs-default.xml:5301`) the `FSEditLogAsync` thread serializes it
   (`FSEditLog.doEditTransaction`, `:489-504`; `FSEditLogOp.Writer.writeOp`, `FSEditLogOp.java:4978-4997`;
   `SetAclOp.writeFields`, `:4429-4435`: all 64 entries of the new ACL, 56 of them named) into the stream's
   `EditsDoubleBuffer` (`namenode/EditsDoubleBuffer.java:51-56`, `:141-170`): two `TxnBuffer`s, each a `DataOutputBuffer`
   over a `ByteArrayOutputStream` (hadoop-common `DataOutputBuffer.java:50`) that starts at 512 KiB
   (`FileJournalManager.java:69`), grows by doubling and keeps its capacity on `reset()` (`:163-168`). A 44 MB op leaves
   **each buffer at 64 MiB until the segment rolls**; in the default single-NameNode deployment the segment rolls only
   after 0.5 × 1,000,000 transactions (`hdfs-default.xml:3100`, `:1365`; checked every 5 min) — never within a run.
   `FSNamesystem.setAcl` then waits in `logSync` (`FSNamesystem.java:8084`) and returns.
7. **Replay limit.** The edit reader rejects an op larger than `dfs.namenode.max.op.size` = 52,428,800 B
   (`FSEditLogOp.java:5228-5251`; `DFSConfigKeys.java:1251-1252`; `hdfs-default.xml:5386-5387`); the writer has no such
   check. The workload keeps every op at 44,041,081 B (§2.4), so every edit log written in a run can be replayed and the
   workload stays inside this documented limit too.
8. **Persistence across restart.** (a) **Edits:** replaying `OP_SET_ACL` (`SetAclOp.readFields`, `FSEditLogOp.java:4419-4426`)
   runs `unprotectedSetAcl(…, fromEdits = true)` → `updateINodeAcl` → `createAclFeature` → `toInt`: every name of every
   logged call is interned again, including names of ACLs replaced later. The default deployment has no checkpointer;
   at startup the NameNode saves a new image only if the last one is older than `dfs.namenode.checkpoint.period` = 3600 s
   or more than 1,000,000 edits were loaded (`FSImage.java:869-881`; `hdfs-default.xml:1354`, `:1365`). (b) **Fsimage**
   (after `saveNamespace` or a checkpoint): `saveStringTableSection` writes every entry of every table
   (`FSImageFormatProtobuf.java:976-990`, `SerialNumberManager.getStringTable`, `:101-116`); load reads the whole section
   into a `HashMap` (`FSImageFormatProtobuf.java:520-528`) but interns only names referenced by a loaded ACL or owner
   (`FSImageFormatPBINode.java:109-116`, `:184-186`, `:549-551`).
9. **Owners and multiplicity.** One table for the process; a single caller on a single directory it owns is enough; the
   isolated variable is **k, the number of accepted `setAcl` calls with 56 fresh names**, at a fixed name length L.
10. **Failure path.** An `OutOfMemoryError` in the handler (decode, conversion, transformation) is caught by
    `RpcCall.run`'s `catch (Throwable)` (`ipc/Server.java:1248`): the caller gets `RemoteException(java.lang.OutOfMemoryError)`,
    the NameNode stays up (`Handler.run` catches only `InterruptedException` and `Exception`, `:3200-3215`; an OOM thrown
    again outside `RpcCall.run` kills that handler thread). An OOM while the `FSEditLogAsync` thread serializes the op is
    caught per journal by `JournalSet.mapJournalsAndReportErrors` (`JournalSet.java:387-421`): the only journal is
    disabled, the write fails "for too many journals", and `logSync` calls `terminate(1, "Could not sync enough journals to
    persistent storage …")` (`FSEditLog.java:739-748`); an OOM elsewhere in that thread → `terminate(t)`
    (`FSEditLogAsync.java:277-285`). An OOM in the IPC Reader allocating the frame → `"Bug in read selector!"` →
    `ExitUtil.terminate(1)` (`ipc/Server.java:1522-1524`, as in C1). If the handler OOMs after `createAclFeature` but before
    `logSetAcl`, the names are interned but not logged (recorded if seen).

Direction: the holder (D1 below) has **no applicable control**. `MAX_ENTRIES` (D4) counts the entries of one live ACL; it
is documented as a resource limit (HDFS-4685 design, quoted in HDFS-7447), but the names outlive the ACL, so even a
byte-counting per-ACL cap would not bound a table that never shrinks. The 2²⁴ cap (D5) counts names and exists because
the packed field has 24 bits; at 56 names per call it is ≈ 300 K calls away and does not bound bytes. The frame limit (D6)
and the op-size limit (D7) bound one call. By the protocol's "Unprotected results" this is **unprotected accumulation
(retention)**, not a bypass: no control's contract covers the table, and every counter stays within its limit while U grows
(K ≤ C for D4–D7 in every run). The workload stays within every documented limit and accepted input: ≤ 32 + 32 entries,
one directory the caller owns, frames ≤ 128 MiB, ops ≤ 50 MiB, names of ASCII letters and digits; HDFS does not require
ACL names to be existing users or groups and has no name-length limit (HDFS-4236 removed the only one as artificial). The
project does not document the retention as by design.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 name table** `SerialNumberManager.USER` (and `GROUP`) → `SerialNumberMap.t2i`/`i2t` | the request's `String` (`char[L]`) + 2 CHM nodes + `Integer` per new name (`SerialNumberMap.java:67-77`); **never released** while the NameNode runs (no remove) | **none in bytes**; count ≤ 2²⁴ − 1 names per table (`:55`, `:68-70`), an encoding limit | one table per process; one entry per distinct name ever accepted | none; implicit bound 16,777,215 × (2 L + 136) B with L bounded only per call (D6/D7) | standing for the process; re-created from edits at restart (§2.1 step 8) | NameNode Java heap (`-Xmx` per arm) |
| **D2 per-call copies** | frame `byte[]` W (`Server.java:2544`, live through the call); `ByteString`s ≈ W (garbage once converted); `String`s 2 W (become D1); `AclEntry` lists, sort, `ArrayList`s (KB); edit serialization: one `byte[3 L]` per name (protobuf UTF-8 encode, garbage after each) | per frame `ipc.maximum.data.length` = 134217728 B of wire bytes | one set per call in progress; one call at a time here | none in bytes; call queue 100 per handler (`ipc.server.handler.queue.size`) | transient (the call) | heap |
| **D3 edit double buffer** `EditsDoubleBuffer.bufCurrent/bufReady` | `ByteArrayOutputStream.buf` grown by doubling to hold the largest op (`EditsDoubleBuffer.java:141-170`) | none (start 512 KiB, no cap; the op-size limit is read-side only) | 2 per edit stream; 1 stream (one name dir, no QJM) | none | until the segment rolls (≥ 500 K txns or a checkpoint): standing in a run | heap: 2 × 64 MiB after two 44 MB ops |
| **D4 entry cap** `AclTransformation.MAX_ENTRIES` | `checkMaxEntries` (`AclTransformation.java:319-331`, `:462-466`) | ≤ 32 access + ≤ 32 default entries per ACL, hard | per ACL (per inode) | — | — | (K: 32 / 32 in every call) |
| **D5 name-count cap** `SerialNumberMap.max` | `:68-70` | ≤ 16,777,215 names per table; then `IllegalStateException` for any new name | per table | — | — | (K: names in the table; ≪ cap in T arms) |
| **D6 frame limit** `ipc.maximum.data.length` | `Server.java:2446-2459` | 134217728 B per frame (wire) | per call | — | — | (K: `ReceivedBytes`) |
| **D7 replay limit** `dfs.namenode.max.op.size` | reader only, `FSEditLogOp.java:5248-5251` | 52,428,800 B per op | per op | — | — | (workload ops 44.04 MB) |
| **D8 per-inode ACL** `AclFeature` | `int[]` ≤ 61 ints (`AclStorage.java:319-338`), freed on replace | D4 | one directory here | — | replaced each call | heap (≈ 0.3 KB, constant) |
| **D9 OOM handling** | `RpcCall.run` (`Server.java:1248`); `JournalSet` (`:387-421`) → `FSEditLog.java:739-748`; `FSEditLogAsync.java:277-285`; Reader `Server.java:1522-1524` | not a control: acts after the OOM | — | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 on `MAX_ENTRIES` (§1.3) confirms D4 and that rejected ACLs intern
nothing; it says nothing about D1's bytes. Every row above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run
  (`cp -a … /mydata/jingsong-oom/U4/<run>/hadoop`); no patch in test, control, I2 and restart arms (I1 uses a separate
  patched copy, §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM, no swap expected (record `swapon --show`),
  cgroup v2 with no memory limit on the daemon (record `/proc/<pid>/cgroup` and the unit's `memory.max`).
- **JDK and GC:** OpenJDK `1.8.0_514` (`JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64`). The shipped `hadoop-env.sh` sets no
  GC flag: JDK 8 server default **Parallel GC** (`NewRatio=2`, `SurvivorRatio=8`, `UseGCOverheadLimit` on, adaptive
  sizing on); compressed oops (heaps < 32 GiB). Record `jcmd <pid> VM.flags`. No `-Xms`. Sizes below assume JDK 8 `char[]`
  strings (2 B/char), compressed oops, 8-byte alignment.
- **Capacity constraints (all at shipped defaults; V6):** `dfs.namenode.acls.enabled` = true; `AclTransformation.MAX_ENTRIES`
  = 32 (constant); `SerialNumberMap` max = 2²⁴ − 1 (constant); `ipc.maximum.data.length` = 134217728;
  `dfs.namenode.max.op.size` = 52428800; `dfs.namenode.handler.count` = 10; `ipc.server.handler.queue.size` = 100;
  `ipc.server.max.connections` = 0; `dfs.namenode.edits.asynclogging` = true; `dfs.namenode.edits.dir` =
  `${dfs.namenode.name.dir}` (one dir); `dfs.namenode.checkpoint.period` = 3600; `dfs.namenode.checkpoint.txns` = 1000000;
  `dfs.namenode.edit.log.autoroll.multiplier.threshold` = 0.5; `dfs.namenode.write-lock-reporting-threshold-ms` = 5000;
  `dfs.permissions.enabled` = true; `hadoop.security.authentication` = `simple`. None derives from the heap. Record the
  resolved values with `hdfs getconf -confKey <k>` and the NameNode command line (`ps -o args`) in each run folder.
- **Bring-up settings (environment, not capacity):** as C1/U2 — `fs.defaultFS=hdfs://<node FQDN>:8020`, `hadoop.tmp.dir`,
  name/data dirs, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder, `dfs.replication=1` (one
  DataNode). **Workload setup** (as the HDFS superuser, the NameNode's OS user): `hdfs dfs -mkdir -p /user/mallory
  /user/victim` and `-chown` each to its user (ordinary home directories). Full `*-site.xml` diffs kept in the run folder.
- **Client-side settings (attacker and probe JVMs only; client behaviour, not a server constraint):** `HADOOP_USER_NAME=mallory`
  / `victim`; attacker `ipc.client.rpc-timeout.ms=600000` (default 120000) so a slow call near the endpoint is not retried
  mid-measurement; attacker JVM `-Xmx2g` (it builds 56 names of 1.5 MB and a 44 MB request per call). Recorded.
- **Instrumentation flags on the NameNode (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/` in
  the 2 and 4 GiB arms only.
- **Budget (V7): the NameNode's Java heap**, set with `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79`, applied as `-Xmx` by
  `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal; main condition for V1–V5.
  - **4, 8, 16 GiB** — upward search.
  - **JVM default** (no `HADOOP_HEAPSIZE_MAX`, as shipped) — `MaxHeapSize` resolved by the JVM on these nodes (30.0 GiB
    in C1 and U2; record it); the shipped deployment and the largest budget tried.
  - Direct memory: not involved (all holders are heap arrays; the edit flush copies through a transient native buffer of
    the op size, recorded by RSS only). Container/cgroup: none.
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=1g`, recorded.

### 2.4 Ceiling arithmetic

Request shape (fixed per arm): `setAcl("/user/mallory/d", spec)` on a directory mallory created; spec = `user::rwx`,
28 × `user:<name_i>:r-x`, `group::r-x`, `other::r-x`, `default:user::rwx`, 28 × `default:user:<name_j>:r-x`,
`default:group::r-x`, `default:other::r-x` (62 entries, masks calculated by the NameNode → 32 access + 32 default stored,
exactly the cap). All 56 names are distinct and new in each call (**fresh** mode): `m` + 6-digit call index + `e` + 2-digit
entry index + `a` × (L − 10), with **L = 786,432** characters (ASCII, 1 wire byte → 2 heap bytes on JDK 8).

- **R (retained per accepted call, D1):** per name `char[L]` 16 + 2 L = 1,572,880 B + `String` 24 + two CHM nodes 64 +
  `Integer` 16 = 1,572,984 B (+ table slots, < 0.01 %); **R = 56 × 1,572,984 = 88,087,104 B (84.01 MiB) ± 0.1 %.**
- **W (request, K for D6):** 56 × (L + 14) + 6 × 8 + src + headers ≈ **44,041,143 B (42.0 MiB)**; the attacker prints
  `SetAclRequestProto.getSerializedSize()` and refuses to send if > 52,000,000 B.
- **Op (D7):** `OP_SET_ACL` with 64 entries ≈ **44,041,081 B**, 8,387,719 B under the 52,428,800 B limit.
- **E (D3):** 2 × 64 MiB = **128 MiB** once two ops have been written (calls 1 and 2), then constant.
- **T (transient peak of one call, D2):** frame W + `ByteString`s ≈ W while converting, then the call's own new `String`s
  (2 W = R, retained if accepted); serialization temps 3 L = 2.25 MiB per name, one at a time; ≈ **W + R** at the end of
  decoding (126 MiB), the fullest point of every call. During calls 1–2 the edit buffer's growth adds ≤ 96 MiB (old 32 +
  new 64 MiB), once.
- **Σ contract capacity:** D1 has none; implicit ceiling 16,777,215 names × ≥ 1.57 MB per name of this shape ≫ any heap.
  Feasibility holds at every budget.
- **Baseline B:** fresh-format NameNode + 1 DataNode, empty namespace: 40–100 MiB after full GC (measured in R0).
- **Prediction of k** (index of the first call during which the NameNode throws `OutOfMemoryError`): the call fails when
  B + E + (k − 1) R + T exceeds the usable heap. Lower bound: the retained set must fit the old generation (⅔ H) —
  k_low = ⌊(⅔ H − B − E) / R⌋ + 1; upper bound: Parallel GC leaves live objects in eden once the old generation is full, so
  at most the heap minus one survivor space (H − H/30) is usable — k_up = ⌊(H − H/30 − B − E − W) / R⌋ + 1. With B from 40
  to 100 MiB:

  | Arm | H | ⅔ H | k_low | k_up | **predicted k** | cap (calls tried) |
  |---|---|---|---|---|---|---|
  | T-2G | 2 GiB | 1,365 MiB | 14–15 | 21–22 | **[14, 22]** | 40 |
  | T-4G | 4 GiB | 2,731 MiB | 30–31 | 44–45 | [30, 45] | 80 |
  | T-8G | 8 GiB | 5,461 MiB | 63–64 | 92 | [63, 92] | 150 |
  | T-16G | 16 GiB | 10,923 MiB | 128–129 | 186–187 | [128, 187] | 280 |
  | T-def | JVM default ≈ 30.0 GiB | 20,480 MiB | 242 | 351 | **[242, 351]** (scale to the recorded `MaxHeapSize`) | 450 |

  U2's runs on the same nodes and JVM sat near the upper side of such bands at large heaps; no point estimate is claimed
  inside the band. At the endpoint D1 holds (k − 1) R ≥ 75 % of the heap at every budget (2 GiB: ≥ 13 × 84 MiB = 1,092 MiB).
- **Ratio to what a control counts (U/K):** retained per call R / W = 2.00 (JDK 8 UTF-16 of ASCII); against D4, each call
  stores the same 32 + 32 entries (K constant) while U grows by R; against D5, k × 56 names ≤ 19,656 at the largest cap
  (T-def, 450 calls), 0.12 % of 2²⁴.
- **A125 (OC-125 shape, short names):** 16-character fresh names, per name ≈ 48 (`char[16]`) + 24 + 64 + 16 + table slots
  ≈ 168 B (c, measured in R0(e)); at 2 GiB the OOM comes after (⅔ H − B) / c … (H − H/30 − B) / c ≈ **8.1–12.0 M names
  (145 K–214 K calls of 56)**, before the 2²⁴ cap (16.8 M). At ≥ 4 GiB the cap comes first (16.8 M × 168 B ≈ 2.6 GiB per
  table): `IllegalStateException("USER: serial number map is full")` and every later new user name fails NameNode-wide
  (service loss, not an OOM; not run, recorded as arithmetic only).

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (32–40 cores, 125 GiB), whichever is free (C1 used `pc99`, U2
  `pc91`); take `/mydata/s4/NODE-LOCK` (HANDOFF rules, node-requirements.md). Single node: NameNode + 1 DataNode
  (environment.md §4: `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode|datanode`, never
  `start-dfs.sh`); attacker and probe on the same node against the node's FQDN. Run data under
  `/mydata/jingsong-oom/U4/<run>/`, never `/proj`. Fresh format for every run (clean start); workload setup after safe mode
  is OFF; then mallory runs `mkdir /user/mallory/d` (it owns `d`). Disk: up to 450 × 44 MB ≈ 20 GB of edits per T-def run;
  deleted after each run (keep sizes and `oev -p stats` output).
- **Attacker** `harness/AclNames.java` (compiled with `javac -cp $(hadoop classpath)`; runs as `HADOOP_USER_NAME=mallory`,
  one `DistributedFileSystem`, calls `dfs.getClient().setAcl(dir, spec)` directly). Parameters: `--dir /user/mallory/d`,
  `--len 786432`, `--named 28` (per scope; 56 names per call), `--mode fresh|same` (`same`: the names of call 0 in every
  call), `--calls N`, `--gap 1` s between a reply and the next call, `--after-oom 5` (calls sent after the first OOM reply or
  connection loss before stopping), `--threads 1` (A125: 8, one directory each), `--hold 600` s idle at the end,
  `--remove-at-end` (CB: `removeAcl` then `delete -r` of the directory, then hold 300 s). Names are built from one `char[]`
  template per call. One call outstanding per thread. Per call it logs: send and reply epoch ms, outcome class (OK,
  `AclException`, `RemoteException(java.lang.OutOfMemoryError)`, other remote exception, timeout, connection error), first
  200 chars of any message, the serialized request size, L. After call 1 and at the end: `getAclStatus(dir)` (expect 28 +
  28 named entries, each name of length L).
- **Victim probe** `harness/NnProbe.java` (as U2; `HADOOP_USER_NAME=victim`, one long-lived `FileSystem`): every 1 s
  `getFileStatus("/")`, `mkdirs("/user/victim/p<seq>")` + `delete`, and `setAcl("/user/victim/q", user:alice:r-x + base
  entries)` (one fixed short name, interned once), logging epoch ms, latency and outcome per operation. Starts 30 s before
  the attacker and stops at the end of the hold (or 30 s after a NameNode exit).
- **Sequence per run:** format → start NN (+ DN) → safe mode OFF → workload setup → start sampler → start probe → 30 s
  baseline → attacker → endpoint, cap or hold end → diagnostics (§2.6, post-run only) → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability and calibration (1 run, 2 GiB, diagnostic):** (a) one fresh call: reply OK; `getAclStatus` shows 28
    + 28 named entries of length L; `jcmd <pid> GC.class_histogram` before and after (two full GCs): `[C` total + 56 ×
    1,572,880 = 88,081,280 B ± 1 %, instances of `[C` of exactly 1,572,880 B (`char[786432]`) = 56; (b) a second call in
    `same` mode (call 0's names): `[C` unchanged ± 1 MiB (names found, nothing added); (c) `removeAcl` then delete the
    directory: `char[786432]` still 56 after full GC; (d) two more fresh calls: the two `byte[67108864]` (D3) appear in the
    histogram; measure B, E, per-call latency and the per-call heap-before-GC peak (T) from `gc.log`; (e) short-name
    calibration: 1,000 fresh calls of 56 names of 16 characters (8 threads), histogram before/after: c = Δheap / 56,000
    (predicted 168 ± 30 B). If (a) shows no retention, stop: O5.
  - **T arms (test):** fresh calls of the arm's shape until the first OOM (reply `RemoteException(OutOfMemoryError)`, a
    connection error or a NameNode exit) plus `--after-oom` calls, or the cap; then the 600 s hold if the NameNode is up;
    budgets and repetitions in §2.8.
  - **A125 (supporting, OC-125 shape):** 2 GiB, 16-character fresh names, 8 threads × own directory, until the first OOM,
    90 min or the 2²⁴ cap.
  - **RS-E, RS-I (supporting, restart):** §2.8.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap after each GC; old-gen occupancy after each full GC); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | 2 and 4 GiB T arms: heap dump on the first OOM → count of `char[]` of length 786,432 (= names retained; expect 56 × (k − 1) ± 56) and their path to GC roots (`String` ← `ConcurrentHashMap$Node` ← `SerialNumberMap.t2i` ← `SerialNumberManager.USER` static enum constant), retained size of `SerialNumberManager.USER.serialMap`, the two `EditsDoubleBuffer$TxnBuffer` arrays; Eclipse MAT if installable, else JDK 8 `jhat -J-Xmx16g` OQL (`select count(heap.objects('[C', false, 'it.length == 786432'))`); all arms after the hold or between phases of controls: `jcmd <pid> GC.class_histogram` (`[C` total; `char[786432]` count from a `jmap -histo:live` is not per length, so take it from the dump or from `[C` total ÷ 1,572,880); no forced GC during a T attack | at OOM / end of hold / control phases | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, counted quantities** | attacker-side request size per call; NameNode JMX `RpcActivityForPort8020` (`ReceivedBytes`, `RpcProcessingTimeAvgTime`, `CallQueueLength`); entries per stored ACL from `getAclStatus` (D4: 32 / 32); names in the table = 56 × accepted fresh calls (D5); op sizes from `hdfs oev -p stats` on the run's edits after the run (count of `OP_SET_ACL`, must equal accepted calls) and the edits file size | 1 s / per call / after | they are K |
| **Endpoint** | NameNode `.log`: first `OutOfMemoryError` with thread and stack (handler `logException` WARN; `Error: write op failed for (journal …)`; `Could not sync enough journals`; `Bug in read selector!`; `Exception while edit logging`); `.out` (uncaught handler death); exit code / pid; `dmesg` (no kernel OOM-kill expected); attacker log: `RemoteException(java.lang.OutOfMemoryError)` or connection loss | after the run | — |
| **Service** | probe: success rate, latency p50/p99, first failure, per operation; GC: STW share per 60 s window from `gc.log` (service-loss criterion: ≥ 90 % over ≥ 60 s) | 1 s / window | — |
| **Restart** (RS arms) | NameNode `.log` startup lines (image, edits loaded, `Leaving safe mode`, time to start), `gc.log` peak during load, histogram after start | per restart | yes |

Clocks: all on one node; daemon logs are UTC and shell logs local (case-notes.md) — the sampler writes epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T-2G run: every call returns OK in ≈ 0.5–3 s until near k; after call i and
the next full GC the heap is B + E + i × R (R = 84.0 MiB ± 1 %; E appears over calls 1–2); `ReceivedBytes` rises by
44.04 MB per call; full GCs become frequent from about ⅔ H. At call k ∈ [14, 22] the NameNode throws
`java.lang.OutOfMemoryError: Java heap space` (or `GC overhead limit exceeded`), most likely (a) in an IPC handler during
`ProtobufRpcEngine2`/`PBHelperClient.convertAclEntry` decode or `AclTransformation` — caught, the attacker receives
`RemoteException(java.lang.OutOfMemoryError)`, the NameNode stays up — or (b) in the `FSEditLogAsync` thread while
serializing the op — `Error: write op failed for (journal …)` with the OOM stack, then `Could not sync enough journals to
persistent storage`, exit status 1. (c) the IPC Reader (`Bug in read selector!`, exit) is the least likely first site
(the frame is allocated at the emptiest point of a call). The 2 GiB dump holds 56 × (k − 1) (± 56) `char[786432]`
reachable only through `SerialNumberManager.USER`, ≥ 75 % of the used heap, plus the two 64 MiB edit buffers. If the
NameNode stays up: later fresh calls keep failing with OOM, heap after GC stays at B + E + (k − 1) R (± 2 %, no decline
over the 600 s hold), the probe's small operations keep succeeding (≥ 95 %) with longer latencies. Same at 4, 8, 16 GiB
and at the JVM default with k per §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | first heap OOM at k in band (handler, `FSEditLogAsync` or Reader) with the dump/histogram showing D1 as the dominant holder (≥ 75 % of heap) | **mechanism confirmed; endpoint Java heap OOM** (record NameNode up / exit) → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | first OOM in another thread (DataNode-protocol handler, `RedundancyMonitor`, Jetty, lease manager …) while D1 holds most of the heap | OOM confirmed with the holder (V5 needs the first error + dump); record the thread and whether the process exits |
| O3 | handler thread(s) die (`.out` shows an uncaught OOM; fewer live handlers at the end) | OOM endpoint + lasting degradation; record |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) up to the cap without an OOM | `verified-gap · service-loss` → retry |
| O5 | no retention: after R0 (a) or a T call, `[C` returns to B (names not interned, or interned and released) | mechanism refuted at defaults → false positive if the load was reached |
| O6 | calls rejected (`AclException`, `RpcException` for frame size, op refused) or `getAclStatus` shows fewer named entries / shorter names | invalid run: fix the harness, rerun |
| O7 | k outside the band but the holder confirmed | O1 with the arithmetic corrected (record B, E, generation sizes, actual R) |
| O8 | OOM first in the transient decode (D2) with D1 well below 75 % of the heap | transient-dominated (OC-127 shape) → retry with smaller W and more calls |
| O9 | the 2²⁴ cap reached (`serial number map is full`) — expected only in A125 at ≥ 4 GiB, not designed | service loss for new user names; record |

**Stopping budget.** Per run: the arm's cap of calls (or first OOM + 5 calls), then the 600 s hold, or 15 min after the
last call, whichever first; per call a 600 s client timeout; A125 ≤ 90 min. Whole stage 2: ≤ 30 runs, ≤ 10 h of node time
(the T-def runs may go to a second free node of the five, one victim per node). No escalation after an OOM beyond the
listed budgets; the JVM-default heap is the last budget. After every run: no Hadoop daemon left (`jps`, `ps …
NameNode|DataNode`), attacker and probe stopped, edits and name dirs deleted (sizes and `oev` stats kept), heap dumps
analysed then deleted (keep size, sha256 prefix, findings).

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build, same flags, fresh format, probe running. k₁ = the failing call index of the
first T-2G run; fixed after that run and recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | fresh, L = 786,432, ≤ 40 calls | O1 in 3/3, k ∈ [14, 22] |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | fresh, ≤ 80 / 150 / 280 calls | O1, k per §2.4 |
| **T-def** shipped heap | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (≈ 30.0 GiB) | fresh, ≤ 450 calls | O1 (or O2) in 3/3, k ∈ [242, 351]; the largest budget that reaches the endpoint (if not reached, the boundary is the largest of 2–16 GiB that did) |
| **CA** matched payload, repeated names (V2, attribution) | 3 | defaults, H = 2 GiB | **same** mode: identical requests, ops and edit bytes (44.04 MB each), the same 56 names every call, 40 calls (≥ 1.8 × k_up), then hold 600 s | no OOM; heap after GC flat at B + E + R ± 2 % from call 2 on; `char[786432]` = 56 at the end; probe ≥ 99 % — the growth comes from fresh names, not from request size, decode or edit logging |
| **CB** low multiplicity + release attempt (V2) | 3 | defaults, H = 2 GiB | fresh, k_B = ⌊0.7 × (k₁ − 1)⌋ calls, hold 600 s, then `removeAcl` + `delete -r /user/mallory/d`, hold 300 s | no OOM; heap after GC = B + E + k_B R ± 2 %, flat over the hold (< 1 MiB/min decline) and unchanged ± 2 % after the ACL and directory are gone — nothing releases the names |
| **I1** intervention: bound the name length (V4) | 3 | H = 2 GiB, **diagnostic build**: patch `AclTransformation.ValidatedAclSpec` (`:462-466`) to throw `AclException("Invalid ACL: entry name longer than 255")` for any name > 255 characters (255 = `dfs.namenode.fs-limits.max-component-length`); diff saved; separate distribution copy (hadoop-hdfs jar rebuilt with `mvn -o package -DskipTests` in a `copy-source.sh` copy, as phase-1 stage 4 did); the unpatched build must still give O1 | same as T-2G (fresh, 40 calls) | no OOM in 40 calls; every attacker call `AclException`, no `OP_SET_ACL` logged; heap after GC back to B ± 20 MiB after each call (no E growth either); probe's short-name `setAcl` keeps succeeding (useful ACL work kept); cost: names > 255 characters rejected |
| **I2** intervention, shipped knob (supporting) | 1 | H = 2 GiB, `dfs.namenode.acls.enabled=false` (changed **only in this arm**, V6 exception) | same as T-2G | no OOM; every ACL call rejected (`FSDirAclOp.java:137`, after decode), heap back to B; cost: the probe's `setAcl` fails too — ACLs unavailable to every user |
| **RS-E** restart from the edits (supporting) | 1 (3 if time) | defaults, H = 2 GiB | fresh, k_s = k₁ − 4 calls; histogram (H_pre, `[C`); `hdfs --daemon stop namenode`; restart at 2 GiB (no `saveNamespace`); histogram after `Leaving safe mode`; then resume fresh calls to the endpoint; if the NameNode exited at the endpoint (or after stopping it if up), restart once more at 2 GiB | after the first restart: all `OP_SET_ACL` replayed, heap after GC = H_pre − E ± 5 %, `[C` = pre-restart ± 1 %: the table survives restart; the endpoint then comes after k₁ − k_s ± 2 more calls (cumulative k as in T-2G); second restart: **S1** the NameNode starts with the heap ≥ 85 % pinned and the first or second new fresh call OOMs again (predicted: replay needs ≈ B + k R + 92 MiB, about 78 MiB less than the failing state), or **S2** it fails during edit loading with `OutOfMemoryError` (crash loop at this heap) — either is recorded; recovery only by raising the heap |
| **RS-I** restart from an fsimage (supporting, admin step) | 1 | defaults, H = 2 GiB | fresh, k_s calls; `removeAcl` + `delete -r` as mallory; as the superuser `dfsadmin -safemode enter`, `-saveNamespace`, `-safemode leave`; restart at 2 GiB | fsimage ≥ 56 k_s L B (dead names written); during load `gc.log` peak ≥ B + k_s R (the whole string table in the loader's `HashMap`); after start and full GC `[C` back to B ± 20 MiB (no ACL references the names: the only release path); if the load OOMs, record S2 |
| **A125** short names (supporting, OC-125) | 1 | defaults, H = 2 GiB | fresh, 16-character names, 8 threads × own directory, ≤ 90 min | heap OOM after 8.1–12.0 M names (scaled with R0(e)'s c), before the 2²⁴ cap; histogram/dump: CHM nodes + `[C` of 48 B dominate |

V-mapping: V1 = T-2G (3/3) and T-def (3/3); V2 = CA (matched payload) and CB (low multiplicity, release attempt); V3 =
`char[786432]` count / `[C` histogram / dump vs K (request bytes, 32/32 entries, names ≪ 2²⁴, ops ≤ 50 MiB); V4 = I1 (3/3;
I2 supporting); V5 = first error + dump at 2 GiB (4 GiB too), GC log + histogram at larger heaps; V6 = every capacity
setting default in T arms (§2.3); V7 = 2 GiB (standing rule) up to the JVM-default heap.

Open points for the owner (not design changes): (1) if the first OOM is caught in a handler and the NameNode stays up, the
same owner call as U2 applies (is a caught handler OOM enough); (2) a single op above 50 MiB (up to the 128 MiB frame) is
accepted by the active NameNode but cannot be replayed — the NameNode then cannot restart from its edits. That is an
availability failure outside this case (the OC-146/148 shape on `setAcl`), not designed; (3) the second route into the
same table — a claimed long user name creating an inode under `simple` auth — is not designed (§1.2).

Stage 3-b note (not part of the design): the trigger is ordinary `setAcl` by **any user name** that owns a directory (its
home directory here; any directory it can create); under Kerberos it needs any principal with a writable directory.

`sha256 of §1–§2 at freeze: 296735634fd0d9548099b1f3aae1b90250c14984d1afe6bc9304b85d16fe4a3b` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

`pending`

## 4. Conclusion (stage 2)

`pending`
