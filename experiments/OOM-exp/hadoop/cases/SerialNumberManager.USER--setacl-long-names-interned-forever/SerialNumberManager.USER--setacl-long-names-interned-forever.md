# U4 — SerialNumberManager.USER: every name of an accepted ACL entry stays in the NameNode's user-name table (≈ 2 × the request bytes per `setAcl`, never removed, replayed at restart)  <!-- file: hadoop/cases/SerialNumberManager.USER--setacl-long-names-interned-forever/SerialNumberManager.USER--setacl-long-names-interned-forever.md -->

| Field | Value |
|---|---|
| Case ID | `U4` = `hadoop:U4` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"; wave-1 number = triage rank 4) |
| From | `hadoop:OC-124` of the phase 1 OOM candidate list (triage rank 4 of 2026-12-03); duplicates `hadoop:OC-125` (short names up to the 2²⁴ cap; supporting arm A125 here), `OC-128`, `OC-132` (same holder, §1.2). Not absorbed: `OC-127`/`OC-130` (transient decode of the same request, a separate holder) |
| Phase-1 case file | [`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md) (Jingsong, order 32); `OC-132` came from its twin [`…-MAX_ENTRIES-2--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous.md) (order 33) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514`; shaded protobuf 3.25 (`hadoop-thirdparty` 1.4.0) |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-124/`) |
| Stage 2 (verify) | fresh OOM-agent sessions working as Jingsong, 2026-12-06/07, `pc72` (25 runs, ≈ 7.9 h; no design amendments, notes N1–N6 in [`amendments.md`](amendments.md)) |
| Verdict | **true positive** — `verified-OOM · deployment` (caught handler OOM, NameNode up; exit after a restart) |
| Client type | malicious — setAcl with 56 fresh 786,432-character entry names per 44 MB request, repeated; pathological names sized to the frame limit (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). One ordinary directory owner's `setAcl`
  calls with 56 fresh 786,432-character names each leave 88.08 MB per call in the NameNode's `SerialNumberManager.USER`
  table. The NameNode throws a caught `OutOfMemoryError: Java heap space` in an IPC handler at call k = 17 (3/3) at 2 GiB,
  36 / 73 / 147 at 4 / 8 / 16 GiB and 278, 278, 307 at the shipped 30.0 GiB default heap, all inside the predicted bands;
  it stays up with the names pinned (83–98 % of the used heap), and other users' small RPCs keep working (at the default
  heap after a full-GC thrash). The names survive `removeAcl` and deletion (CB) and come back from the edits at restart;
  after a restart the next such call kills the NameNode through the edit-log thread (exit status 1, 3/3). Repeated names
  with the same bytes (CA), a 255-character name limit (I1) and ACLs off (I2) remove the OOM. With 16-character names
  (A125, OC-125) the NameNode thrashes from ≈ 9 M names and OOMs at 11.4 M.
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

Stage 2 was run on **2026-12-06** on `pc72` by fresh OOM-agent sessions working as Jingsong (not the stage-1 session):
the first took the node lock `/mydata/s4/NODE-LOCK` (`jingsong-U4-oom-stage2`) at ≈ 16:16 MST, checked the freeze
(sha256 of §1–§2 = `29673563…`, the stated hash), built the harness and started the detached batch driver; its agent
stopped after T-4G, and a second fresh session took over at ≈ 20:00 with t8g running (amendments N5). The driver lost no
run. Times are pc72's clock (MST); daemon logs are UTC. **25 runs** from 16:23 to 00:17 on 2026-12-07, ≈ 7.9 h of node
time, within §2.7's ≤ 30 runs / ≤ 10 h. Design amendments after the freeze: **none**; implementation notes N1–N5 in
[`amendments.md`](amendments.md) (instruments, the hand-over, and the two optional RS-E repeats that §2.8 allows "if
time"). k₁ = **17** was fixed after T-2G run 1 and recorded before the controls (k_B = ⌊0.7 × 16⌋ = 11, k_s = 13).

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom/U4/harness/`): `AclNames.java` (attacker, §2.5:
`DFSClient.setAcl` with 28 + 28 named entries per call, `fresh`/`same` modes, `--check` = `getAclStatus`, `--remove` =
`removeAcl` + `delete -r`, 8-thread short-name mode for R0(e)/A125), `NnProbe.java` (victim probe, §2.5: every 1 s
`getFileStatus`, `mkdirs` + `delete`, `setAcl` with `user:alice:r-x`), `run.sh` (one run: fresh format, NameNode in a
transient systemd scope with swap 0 and no memory limit, DataNode with 1 GiB, setup, sampler, probe, 30 s baseline,
attacker, hold, endpoint extraction, `oev -p stats`, dump analysis then deletion, name/data dirs deleted), `batch.sh` +
`spec-r0.txt`, `spec-main.txt` (sequential driver; PID file `/mydata/s4/DRIVER-jingsong-U4.pid`), `dump-analyze.sh`
(JDK 8 `jhat` + OQL: `char[786432]` count, referrers, walk of `SerialNumberManager.USER`'s `t2i`/`i2t`, edit buffers),
`summarize.py` (one JSON line per run), `excerpt.sh`, and [`harness/i1/acl-name-cap.diff`](harness/i1/acl-name-cap.diff)
(the I1 patch, built into the separate copy `hadoop-i1` with `mvn -o package -DskipTests` in a `copy-source.sh` copy).
Excerpts of every run are in [`logs/`](logs/)`<run>/` (`summary.json`, `run.log`, `endpoint.txt`, histograms, dump
analyses, `oev` stats, full-GC lines, gzipped probe and sampler logs); all summaries in `logs/summary-all.jsonl`, the
driver log in `logs/batch.log`, the deleted dumps in `logs/deleted-dumps.txt`.

**Environment (recorded per run).** `pc72` (`pc72.cloudlab.umass.edu`; the JVM calls it
`node2.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 40 cores, Ubuntu 22.04, kernel `5.15.0-203-generic`,
125.8 GiB RAM, an 8 GiB swap partition that the NameNode's scope could not use (`memory.swap.max 0`, `memory.max max`;
VmSwap 0 in every sample). The 3.4.2 distribution from `/mydata/jingsong-s4/hadoop-base` copied to
`/mydata/jingsong-oom/U4/hadoop`, unpatched; I1 used `hadoop-i1`. OpenJDK `1.8.0_514`, `+UseParallelGC`,
`+UseCompressedOops`, no `-Xms`. MaxHeapSize 2,147,483,648 / 4 / 8 / 16 GiB per arm and **32,210,157,568 B (30.0 GiB)**
at the JVM default (no `HADOOP_HEAPSIZE_MAX`). `getconf.txt` in every run shows every §2.3 capacity constraint at its
default (`dfs.namenode.acls.enabled` true, `ipc.maximum.data.length` 134217728, `dfs.namenode.max.op.size` 52428800,
handler count 10, queue 100, async edit logging, one edits dir, checkpoint 3600 s / 1,000,000 txns, `simple` auth,
permissions on); the only exception is `dfs.namenode.acls.enabled=false` in I2. `conf-diff.txt` shows only the bring-up
settings of §2.3. Every attacker request was **44,041,041 B** (serialized size; the frame 44,041,131 B), each
`OP_SET_ACL` ≈ 44.04 MB (edit files grow 44.04 MB per accepted call; all replayed without error in the RS arms).
**B** (heap after the first full GCs, before the attack) = 47 MiB (histogram 43.0 MB) in every run; **E** (two
`byte[67108864]` edit buffers) appears with calls 1–2 and stays.

### 3.1 Runs and readings

**k** is the attacker call whose reply was `RemoteException(java.lang.OutOfMemoryError)` (attacker log; the NameNode log's
first `OutOfMemoryError` names the same `Call#`). **D1** = `char[786432]` (names of length L) in the dump or `[C` in the
class histogram. **Probe**: OK / rounds for each of the three operations over the whole run, p99 / max in ms.
**STW60** = the worst 60 s window of stopped time from `gc.log` (service-loss criterion ≥ 0.90).

| Run | Arm | Heap | Load | Endpoint | Key readings |
|---|---|---|---|---|---|
| r0 | **R0** calibration | 2 GiB | (a) 1 fresh call; (b) 1 `same`; (c) `removeAcl` + `delete -r`; (d) 2 fresh; (e) 1,000 calls × 56 names of 16 characters, 8 threads | none (by design) | (a) OK in 956 ms; `getAclStatus` 28 + 28 named entries, all of length 786,432; `[C` 4.40 → **92.48 MB (+88.08 MB; predicted 88,081,280 B ± 1 %)**; live dump: **56** `char[786432]`, `USER` table 60 entries; (b) `[C` 92.49 MB (+0.01): names found, nothing added; (c) `[C` 92.49 MB, dump still **56** `char[786432]` after the ACL and the directory are gone; (d) `[C` 268.66 MB (+2 × 88.08), dump **168**, two `byte[67108864]` (E = 133 MB); (e) 1,000/1,000 OK in 2.5 s, live heap +9.59 MB → **c = 171 B per short name** (predicted 168 ± 30); probe 70/70 |
| t2g-1 | **T-2G** | 2 GiB | 16 OK, then 6 more | **OOM** `Java heap space` in IPC handler 7 at `Arrays.copyOfRange` ← `ByteString.copyFrom` ← `CodedInputStream.readBytes` ← `AclEntryProto$Builder.mergeFrom` ← `SetAclRequestProto` parse ← `RpcWritable$ProtobufWrapper.readFrom` ← `ProtobufRpcEngine2.call(:613)` ← `RpcCall.run` (decode of call 17); caught: `RemoteException(OutOfMemoryError)`; **NameNode up** | **k = 17** (50 s into the attack); calls 17–22 all OOM; dump at the first OOM (1.71 GB): **896 `char[786432]` = 16 × 56**, every one held by a `String` whose referrers are the `ConcurrentHashMap$Node`s of `SerialNumberManager.USER` (`i2t` 896 of 900 entries, `t2i` 896 of 900); `[C` 1,413 MB = **83 % of the 1,698 MB in the dump**, plus the two 64 MiB edit buffers and the 44 MB frame; after the 600 s hold `[C` 1,413.6 MB, live **1,585.5 MB = B + E + 16 R** (predicted 1,586), full GCs flat at 1,511–1,593 MiB, no decline; 10/10 handlers alive; `OP_SET_ACL` 656 = 16 + 640 probe; probe 640/640 each (p99 ≤ 288, max 10.6 s); STW60 0.27 |
| t2g-2 | T-2G | 2 GiB | 16 + 6 | OOM, same stack, caught; NN up | **k = 17**; dump 896 `char[786432]`, `USER` 896 of 900; end live 1,585.6 MB; probe 643/643 (max 9.6 s); STW60 0.25 |
| t2g-3 | T-2G | 2 GiB | 16 + 6 | OOM, same stack, caught; NN up | **k = 17**; dump 896 `char[786432]`, `USER` 896 of 900; end live 1,585.4 MB; probe 642/642 (max 7.6 s); STW60 0.29 |
| ca-1..3 | **CA** matched payload, same names | 2 GiB | 40 identical calls (44.04 MB request and op each, 1.76 GB of edits, `ReceivedBytes` 1.76 GB), hold 600 s | **none** 3/3 | 40/40 OK in each; `[C` **92.63 MB** at the end (56 names), live 264.6–265.0 MB = **B + E + R**, full GC after the hold 252 MiB; 0 OOM lines; probe 707/707, 703/703, 704/704 (`setAcl` p99 ≤ 8 ms); STW60 0.02 — request size, decode and edit logging alone do not grow the heap |
| cb-1..3 | **CB** low multiplicity + release attempt | 2 GiB | k_B = 11 fresh calls, hold 600 s, `removeAcl` + `delete -r`, hold 300 s | **none** 3/3 | `[C` **973.30 MB** after the calls (= 4.40 + 11 × 88.08), **973.44 MB** after 600 s, **973.17 MB** 300 s after the ACL and the directory were removed (−0.01 %); live 1,145.0 → 1,145.8 → 1,144.5 MB in each run; probe 956/956 each; nothing releases the names |
| i1-1..3 | **I1** names > 255 characters rejected (diagnostic build) | 2 GiB | 40 fresh calls (same requests; `ReceivedBytes` 1.76 GB) | **none** 3/3 | 40/40 `AclException: Invalid ACL: entry name longer than 255`; `getAclStatus` 0 named entries; 0 attacker `OP_SET_ACL` (`OP_SET_ACL` = probe count 688/687/687), edits 1 MB; end live **43.3–43.8 MB = B**, `[C` 4.56 MB; per-call transient peak ≈ 700 MiB before GC, released; **probe `setAcl` 688/688, 687/687, 687/687 OK** (short-name ACLs keep working); the unpatched build gives O1 in T-2G 3/3 |
| i2-1 | **I2** `dfs.namenode.acls.enabled=false` | 2 GiB | 40 fresh calls | **none** | 40/40 `AclException: … Support for ACLs has been disabled`; end live 43.7 MB = B; 0 `OP_SET_ACL`; cost: **probe `setAcl` 0/688** (ACLs unavailable to every user), other probe operations 688/688 |
| rse-1 | **RS-E** restart from the edits | 2 GiB | 13 fresh; stop; restart; fresh calls to the endpoint; stop; restart; 1 fresh call | restart 1: up; endpoint at cumulative **k = 17** (handler OOM, caught); restart 2: **up (S1)**, then the first new fresh call → **OOM in `FSEditLogAsync`, NameNode exits with status 1** | before restart `[C` 1,149.47 MB, live 1,321.2 MB; restart 1 (7.4 s, 573.6 MB of edits replayed): `[C` **1,149.42 MB** (−0.004 %), live 1,190.7 MB = pre − E; calls 14–16 OK, call 17 OOM (k₁ − k_s = 4, predicted 4 ± 2), dump 896 `char[786432]` in `USER`; restart 2 (11.5 s): `[C` **1,413.7 MB**, live 1,455.5 MB (68 % of the heap pinned at start); the next fresh call's names are interned, then `SetAclOp.writeFields` ← `EditsDoubleBuffer$TxnBuffer.writeOp` → `ByteArrayOutputStream.grow` throws `OutOfMemoryError: Java heap space` (`Error: write op failed for (journal …)`, `… for too many journals`, `Could not sync enough journals to persistent storage … Unsynced transactions: 1`, `Exiting with status 1`); dump 952 = 896 + 56 `char[786432]` (the last call interned, not logged); probe 120/222 (fails while the NameNode is down) |
| rse-2 | RS-E (repeat, N5) | 2 GiB | as rse-1 | restart 1 up; endpoint at cumulative **k = 17**; restart 2 up (S1), first new fresh call → `FSEditLogAsync` OOM, **exit status 1** | `[C` 1,149.47 → **1,148.99 MB** after restart 1 (7.3 s); calls 14–16 OK, 17 OOM (caught); restart 2 (8.6 s): `[C` 1,413.1 MB, live 1,457.9 MB; `Could not sync enough journals` → `Exiting with status 1`; dumps 896 and 952 `char[786432]` |
| rse-3 | RS-E (repeat, N5) | 2 GiB | as rse-1 | same as rse-2 | `[C` 1,149.47 → **1,148.66 MB** after restart 1 (7.2 s); call 17 OOM (cumulative k = 17); restart 2 (7.7 s): `[C` 1,413.1 MB, live 1,454.5 MB; next fresh call → exit status 1; dumps 896 and 952 `char[786432]` |
| rsi-1 | **RS-I** restart from an fsimage | 2 GiB | 13 fresh; `removeAcl` + `delete -r`; `saveNamespace`; restart | none (by design) | before: `[C` 1,149.47 MB (names of a removed ACL on a deleted directory); fsimage **572,532,754 B** (≥ 56 × 13 × L = 572,522,496: every dead name written); loading it: live 1,112 MiB after a full GC during the load (the whole string table in the loader), peak 1,381 MiB; after start `[C` **4.42 MB**, live 46.8 MB = B: names that no inode references are dropped — the only release path, and it needs a superuser `saveNamespace` (or a checkpointer) plus a restart; probe errors only during the manual safe mode |
| t4g | **T-4G** | 4 GiB | 35 OK + 6 | OOM, same stack, caught; NN up | **k = 36** (predicted [30, 45]); dump 3.41 GB: **1,960 `char[786432]` = 35 × 56**, `USER` 1,960 of 1,964; `[C` 3,087 MB = **91 % of the 3,396 MB in the dump**; end live 3,286.9 MB; probe 659/659 (p99 ≤ 4.6 s, max 11.9 s); STW60 0.43 |
| t8g | **T-8G** | 8 GiB | 72 + 6 | OOM, same stack, caught; NN up | **k = 73** ([63, 92]); end `[C` 6,346 MB (= 72 × 88.08 + 4.4), live 6,601 MB (96 %); probe 780/780 (p99 ≤ 754 ms, max 6.4 s); STW60 0.38 |
| t16g | **T-16G** | 16 GiB | 146 + 6 | OOM, same stack, caught; NN up | **k = 147** ([128, 187]); end `[C` 12,864 MB, live 13,231 MB (97 %); probe 940/940 (p99 ≤ 3.7 s, max 7.6 s); STW60 0.71 |
| tdef-1 | **T-def** shipped heap | 30.0 GiB | 277 + 6 | OOM, same stack, caught; NN up | **k = 278** ([242, 351]); end `[C` 24,403 MB, live 24,993 MB (98 %); before the endpoint the NameNode was in full-GC thrash: **STW60 1.00** (20:32:55–20:33:55; ≥ 90 % criterion met), calls up to 25 s; **second OOM site (O2):** with the attacker's 6 OOMs, a DataNode `sendHeartbeat` handler threw `OutOfMemoryError: GC overhead limit exceeded` (caught); probe 1,166/1,166 (p99 ≤ 5.2 s, max 14.3 s); RSS 32.0 GiB |
| tdef-2 | T-def | 30.0 GiB | 277 + 6 | OOM, same stack, caught; NN up | **k = 278**; end `[C` 24,403 MB, live 24,993 MB; STW60 **0.99**; calls 279–280 failed with `GC overhead limit exceeded` (same decode stack); **second OOM site (O2):** Jetty `CustomRequestLog` (the sampler's JMX request) `GC overhead limit exceeded`, caught; probe 1,169/1,169 (p99 ≤ 5.0 s, max 30.5 s) |
| tdef-3 | T-def | 30.0 GiB | 306 + 6 | OOM, same stack, caught; NN up | **k = 307**; end `[C` 26,957 MB (= 306 × 88.08 + 4.4), live 27,547 MB (a larger old generation than in tdef-1/2: Parallel GC's adaptive sizing); STW60 **1.00** before the endpoint; 6 OOMs, all attacker calls; probe 1,239/1,239 (p99 ≤ 5.2 s, max 10.1 s) |
| a125 | **A125** short names (OC-125 shape) | 2 GiB | 8 threads × own directory, 16-character fresh names: **204,133 calls = 11,431,448 names** accepted in 46 min, then 12 calls timed out (600 s client timeout; the attacker's stop rule) | **full-GC thrash from ≈ 9 M names (≥ 95 % STW for 65 min), then one `OutOfMemoryError: Java heap space` at 22:33 (stderr + heap dump only; no thread or stack logged); NameNode up but serving nothing** | names per minute fell from 5.6 M (first 2 min) to ≈ 0 after 22:05; old generation at 1,398,1xx K of 1,398,272 K (100 %) in every full GC from 21:40; STW 0.95–1.01 in every 5-min bin 21:40–22:45; `USER` table **11,431,508** entries (dump; the 4 base names, the accepted names and 56 of a timed-out call: interned, not logged — `OP_SET_ACL` = 204,133 + 339 probe); dump 2.89 GB: 22.88 M `ConcurrentHashMap$Node`, 11.47 M `char[]`/`String`, 11.43 M `Integer` and 268.7 MB of `Node[]` tables (twice the 134 MB of the live histogram: a table resize in progress when the heap ran out); end live histogram 1,915.8 MB, **≈ 164 B per name** (R0(e): 171), the table **91 %** of it; probe 339/347: every operation timed out (120 s) from 22:04 until the NameNode was stopped at 22:46, 15 min after the attacker had stopped; the NameNode needed `kill -9` (no graceful stop in 5 s); no map-full (`serial number map is full` 0); predicted OOM after 8.1–12.0 M names — **O4 (service loss) from ≈ 9 M, then the OOM at 11.43 M** |

**Per-call slope (U vs K).** `[C` = 4.40 MB + n × 88.08 MB at n = 0, 1, 3 (R0), 11 (CB), 13 (RS), 16 (T-2G), 35 (T-4G), 72
(T-8G), 146 (T-16G) and 277 (T-def) accepted fresh calls: **R = 88.08 MB per call (predicted 88,087,104 B ± 0.1 %)**,
U/W = 2.00. What the controls count stays flat: 32 + 32 entries per stored ACL in every call (`getAclStatus` 28 + 28 named);
names in the table = 56 × calls (≤ 15,512 + 4, 0.09 % of 2²⁴); every request 44.04 MB < 128 MiB (D6); every op
44.04 MB < 50 MiB (D7, all replayed). CA sends the same bytes and logs the same ops and stays at B + E + R; I1 decodes the
same bytes and stays at B.

### 3.2 Deviations from the design and notes

1. **First OOM site.** In every T run the first OOM was site (a) of §2.7, in an IPC handler while decoding the next
   request (the `ByteString` copy of a name), and was caught by `RpcCall.run`; the NameNode stayed up with its heap pinned
   by D1 (83 % of the used heap at 2 GiB, 91 % at 4 GiB, 96–98 % at 8 GiB and above). This is O1, not O8: the transient
   decode is where the last allocation fails, not what holds the heap. Site (b) (`FSEditLogAsync`, NameNode exit) was seen
   only after a restart (RS-E), where the edit buffers had not yet grown (row 2 of the restart arm).
2. **"≥ 75 % of the heap"** (§2.4/§2.7) read as of the used heap (dump or live histogram). Against `-Xmx`, D1 is 66 %
   at 2 GiB, 72 % at 4 GiB, 74–84 % at 8–30 GiB: Parallel GC's young generation is the rest.
3. **Other users kept service at 2–16 GiB.** The probe's small operations (including a short-name `setAcl`) succeeded in
   every T run (p99 ≤ 4.6 s). Only further calls with large fresh names fail. At the **shipped default heap** the
   NameNode passed through full-GC thrash just before the endpoint (STW60 ≥ 0.90 in every T-def run (1.00, 0.99, 1.00)), calls
   took up to 25 s, and a DataNode heartbeat RPC hit `GC overhead limit exceeded` (O2, caught; tdef-1; the Jetty request log in tdef-2).
4. **Restart (RS-E): the table survives and the NameNode dies on the next call.** Edit replay brought back the
   pre-restart table to 0.004 %; the endpoint then came at the same cumulative k = 17. After a restart at the endpoint
   state the NameNode starts (S1, not S2), but with E not yet allocated the very next fresh call fails while the edit
   buffer grows: `FSEditLogAsync` OOM → `terminate(1)`. Since that call was not logged, every restart reloads the same
   1.41 GB, so at 2 GiB the NameNode stays up only until the next such call. Recovery only by a larger heap or a
   superuser `saveNamespace` before the restart (RS-I).
5. **A125 (OC-125 shape): service loss first, then one OOM.** At 2 GiB, 16-character names filled the old generation at
   ≈ 9 M names (within the predicted 8.1–12.0 M); from then the NameNode spent ≥ 95 % of its time in full GC for 65 min, its
   calls took longer than the 600 s client timeout, and every probe operation timed out from 22:04 on (also after the
   attacker stopped). The one `OutOfMemoryError` (22:33, 11.43 M names) appeared only on stderr with the heap dump, with no
   thread or stack in the log; the dump's twice-sized `ConcurrentHashMap` tables point to a table resize. The cap of 2²⁴
   was not reached. A supporting arm only: the verdict rests on the T arms.
6. **Not run / not designed:** the 2²⁴ cap (O9) at ≥ 4 GiB is arithmetic only (§2.4); OC-263 (an op > 50 MiB that cannot
   be replayed) and OC-264 (long claimed owner names) stay separate candidates.
7. **Dumps.** All analysed, then deleted (§2.7); size and sha256 prefix in `logs/deleted-dumps.txt`: R0 `a4c0aec9…`,
   `4e6449a2…`, `62de5eb9…`; T-2G `43e8f009…`, `e8d2899d…`, `82c715f6…`; T-4G `c4e7d961…`; RS-E `f2a975c6…`,
   `0f7a071e…`, A125 `9b969f4f…`; RS-E repeats `8ab90002…`, `8cf5575b…`, `4e6114ef…`, `117651ea…`.

**Left on the node (`pc72`):** see §4 "Node state".

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md); a caught OOM counts, owner
  ruling of 2026-12-06).
- **Protocol status (detail):** `verified-OOM · deployment`. V1: T-2G 3/3 (k = 17, 17, 17) and T-def 3/3 at the shipped
  30.0 GiB heap (k = 278, 278, 307); T-4G, T-8G, T-16G 1/1 each (k = 36, 73, 147), all O1, every k inside its §2.4 band. V2:
  CA 3/3 (identical 44 MB requests and ops, same names: flat at B + E + R) and CB 3/3 (11 calls: flat for 600 s and
  unchanged after `removeAcl` and `delete -r`), no OOM. V3: `char[786432]` count and `[C` bytes (56 per call, 88.08 MB
  per call, reachable only from `SerialNumberManager.USER`) against K (32 + 32 entries per ACL, 44.04 MB per request and
  op, names ≪ 2²⁴). V4: I1 3/3 no OOM (names > 255 characters rejected, short-name ACLs still served); I2 1/1 no OOM at the
  cost of all ACLs. V5: the first error with its thread and stack, and dumps at the first OOM at 2 GiB (3) and 4 GiB
  showing D1 at 83–91 % of the used heap. V6: every capacity constraint at its default in the test arms (`getconf.txt`).
  V7: from 2 GiB (ideal) up to the JVM-default heap (30.0 GiB), the largest budget; no heap boundary was found.
- **Result:** pc72, defaults (`simple` auth): an ordinary directory owner's `setAcl` calls, each with 56 fresh entry names of 786,432 characters (44.04 MB request and op, 32 + 32 entries, inside every limit), leave **R = 88.08 MB per call** in `SerialNumberManager.USER` (no remove, no name-length check; kept after `removeAcl` and delete, re-interned by edit replay) → IPC-handler `OutOfMemoryError: Java heap space` while decoding call **k = 17** 3/3 at 2 GiB, 36 (4 GiB), 73 (8 GiB), 147 (16 GiB), **278 / 278 / 307** 3/3 at the JVM-default 30.0 GiB (all inside the predicted bands), caught: the NameNode stays up with the table at 83–98 % of the used heap and other users' small RPCs are served (at 30 GiB after ≥ 90 % full-GC thrash, operations up to 30 s; second caught sites `GC overhead limit exceeded` in a heartbeat handler and the HTTP request log); **after a restart the edits bring the table back and the next fresh call OOMs the `FSEditLogAsync` thread → NameNode exits with status 1** (RS-E 3/3); only a superuser `saveNamespace` + restart drops the dead names (RS-I); controls CA (same names, same bytes) and CB (11 calls, then `removeAcl` + delete: unchanged) 0/3 OOM; intervention I1 (names > 255 characters rejected) 0/3, I2 (ACLs off) 0/1 at the cost of all ACLs; A125 (16-character names, OC-125): full-GC thrash from ≈ 9 M names, OOM at 11.43 M, NameNode unresponsive to everyone
- **Reason:** a named ACL entry's name is decoded from the request into a `String` with no length check, and storing the
  ACL interns that `String` in the NameNode-wide `SerialNumberManager.USER` table (`SerialNumberMap.t2i`/`i2t`), which
  has no remove. Replacing or removing the ACL or deleting the directory frees the packed ints but never the name
  (CB, R0(c)); edit replay interns every logged name again (RS-E). The only applicable limits count entries per ACL (32 +
  32), bytes per frame (128 MiB) and per op (50 MiB), so one ordinary directory owner can add 88 MB of permanent heap per
  44 MB `setAcl` while every counter stays within its limit. The heap fills linearly (R = 88.08 MB per call, 2 B per
  character on JDK 8) to a caught `OutOfMemoryError` in an IPC handler once (k − 1) R ≈ 0.66–0.84 H (the old generation is full), leaving the NameNode up with
  its heap pinned for its life; at the shipped heap it thrashes in full GC first. After a restart the same table comes
  back, and the next call kills the NameNode through the edit-log thread. The same bytes with repeated names (CA) and a
  255-character name limit (I1) remove the growth, so the endpoint follows fresh names × length. Interpretation:
  unprotected accumulation (retention) — an intern table built for owner/group names (never shrunk) was reused for ACL
  names (HDFS-7454), and nothing bounds a name's length (HDFS-4236).
- **For retry:** not applicable.
- **Owner notes:** (a) the endpoint at every budget is a caught handler OOM with the NameNode up (owner ruling of
  2026-12-06); the exit endpoint was seen only after a restart (RS-E). (b) "≥ 75 % of the heap" was read against the used
  heap (§3.2 note 2). (c) The tdef-1 heartbeat OOM (`GC overhead limit exceeded`) is a second caught site, not a new
  holder. (d) OC-263 and OC-264 (found in stage 1) stay open; OC-265 (C7) is the same holder class on `XATTR`. No new
  holder for the candidate list.
- **Node state:** `pc72` after the last run (2026-12-07 00:17 MST, checked ≈ 00:25): no process of ours (no Hadoop daemon, harness JVM, `jhat`, `jstat` or driver; the driver ended with `BATCH DONE` and removed `/mydata/s4/DRIVER-jingsong-U4.pid`); all 14 heap dumps deleted after analysis; name, data and edit directories of every run deleted. `/mydata/jingsong-oom/U4/` holds ≈ 2.6 GB: `runs/` (25 run folders, logs only, 39 MB), `harness/` (sources, classes, specs), `batch.log`, `summary-all.jsonl`, `deleted-dumps.txt`, `acl-name-cap.diff`, `i1-build.log`, and the copies `hadoop/` (1.1 GB), `hadoop-i1/` (1.1 GB) and `i1-src/` (385 MB), which can be recreated from `/mydata/jingsong-s4/hadoop-base` and `harness/i1/acl-name-cap.diff`. **Pending at filing:** deleting those three copies (leaving ≈ 39 MB) and removing the node lock `/mydata/s4/NODE-LOCK` (owner `jingsong-U4-oom-stage2`); the filing session's commands were blocked by its tool permission check, not by the node.
