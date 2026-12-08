# C7 — XAttrFeature: every file a user creates may carry 32 × 16 KiB of `user.*` xattrs (≈ 515 KiB of NameNode heap per inode) that no object count or quota sees  <!-- file: hadoop/cases/XAttrFeature--user-xattrs-per-file-outside-counts-and-quotas/XAttrFeature--user-xattrs-per-file-outside-counts-and-quotas.md -->

| Field | Value |
|---|---|
| Case ID | `C7` = `hadoop:C7` (C = convergence case, sub-direction **multiplicity**; README "ID prefixes"; wave-1 number = triage rank 7) |
| From | `hadoop:OC-151` of the phase 1 OOM candidate list (triage rank 7 of 2026-12-03); duplicate `hadoop:OC-154` (same holder and trigger, fully covered). The snapshot multiplier of OC-151 is the supporting admin arm AS here; OC-155 (snapshot diffs, `skipped`) is not reopened (§1.2) |
| Phase-1 case file | [`dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous`](../../../../capacity-enforcement-exp/hadoop/stage3-ai-deep-read/jingsong/cases/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous.md) (Jingsong, order 37) |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`, `~/hadoop-3.4.2`); built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc91`/`pc82`/`pc72`/`pc75`/`pc99`; OpenJDK `1.8.0_514`; shaded protobuf and Guava from `hadoop-thirdparty` 1.4.0 |
| Stage 1 (design) | OOM-agent stage-1 session working as Jingsong, 2026-12-06 (work notes outside the repository: `~/writeup-hadoop/oom/OC-151/`) |
| Stage 2 (verify) | fresh OOM-agent sessions working as Jingsong, 2026-12-06/07, `pc82` (25 runs; first session R0 + T-2G-1, ≈ 0.4 h; second session 23 runs, 20:03–02:00 MST, 5.95 h; amendments A1–A4 in [`amendments.md`](amendments.md)) |
| Verdict | **true positive** — `verified-OOM · deployment` (NameNode Java-heap OOM; the NameNode exits or stays up with RPC dead) |
| Client type | malicious — ~3.4k-46.5k self-created files each filled with 32 user xattrs of ~16 KB via create+setXAttr (~1.5 M RPCs); legal calls but deliberate volume sized to the per-inode limits (owner rule 2026-12-08) |

## Summary

- **Conclusion (stage 2):** **true positive** (`verified-OOM · deployment`). Under the default `simple` auth, one
  ordinary user that creates empty files in its home directory and sets 32 `user.*` xattrs of 16,384 counted bytes on
  each pins 523.6–528.4 KB of NameNode heap per file (R = 527,416 B predicted), held by the inodes' `XAttrFeature`s. The
  NameNode throws `OutOfMemoryError` (`Java heap space` or `GC overhead limit exceeded`) at file k ≈ 3,416–3,429 (3/3) at
  2 GiB, ≈ 6,840 at 4 GiB, ≈ 12,394 at 8 GiB, ≈ 24,825 at 16 GiB and ≈ 46,512–46,515 (3/3) at the shipped JVM-default
  30.0 GiB heap, every one inside the predicted band. The NameNode then either exits (`Exception while edit logging`,
  `Bug in read selector!` → exit 1; 4 of 9 runs) or stays up with its RPC listener, reader or edit-log thread dead and
  the heap pinned (5 of 9); either way other users lose service. No count or quota sees the bytes (AQ: OOM with
  `FilesTotal` 0.34 % of a 1,000,000 cap and 0 B of a 1 GiB space quota). The same calls on 64 files (CA) and 70 % of
  the files (CB) stay flat 3/3; `dfs.namenode.max.objects` at 0.7 k₁ (I1) stops it 3/3 but refuses every user's new
  names. The values persist: a NameNode with 94 % of k₁ files cannot restart at the same heap, from the edits or from
  an fsimage (OOM during load → exit 1), and snapshots multiply the bytes with a fixed inode count (AS).
- **Hypothesis under test (stage 1):** any user who can write a file may attach up to 32 `user.*` extended attributes to
  it (`dfs.namenode.fs-limits.max-xattrs-per-inode` = 32), each with name + value up to 16,384 B
  (`dfs.namenode.fs-limits.max-xattr-size`) (`FSDirXAttrOp.java:73-95`, `:321-389`, `:435-446`). Values above 1,024 B
  are not packed: each stays a separate `byte[]` inside an `XAttr` in the inode's `XAttrFeature`
  (`XAttrFeature.java:35`, `:47-67`), for the life of the inode, and is written to the edits and the fsimage. Both
  limits are per inode and hold. The only aggregate controls on inodes — `dfs.namenode.max.objects` (0 = off by default)
  and directory quotas (none by default) — count names, never xattr bytes, and `setXAttr` calls none of them. So one
  user who creates N empty files and fills each pins N × 527,416 B (≈ 515 KiB, ≈ 5,000× what one counted object costs):
  about 2,036 files per GiB of heap.
- **Predicted endpoint:** a Java heap `OutOfMemoryError` (or `GC overhead limit exceeded`) in the NameNode while filling
  file k ∈ [2,490, 3,843] at a 2 GiB heap (k ∈ [40,125, 58,768] at the JVM-default ≈ 30 GiB heap), with the xattr
  values holding ≥ 60 % of the heap (≥ 90 % of the live set); first OOM most likely in an IPC handler (caught, NameNode
  up with the heap pinned), or in `FSEditLogAsync` / `RedundancyMonitor` (NameNode exits). A restart from the edits at
  the same heap brings the same values back.
- **Root cause claimed:** convergence by multiplicity — a per-inode allowance (32 × 16 KiB) that holds, multiplied by an
  inode count that nothing bounds at the defaults, and that the existing count controls would not bound in bytes even
  when enabled (they count objects and names). Interpretation: configuration-sizing gap (per-inode limits sized for
  small metadata, no aggregate byte bound); the design discussion of HDFS-2006 raised the exposure in 2014 and settled on
  per-inode limits only (§1.4).

## 1. Candidate

### 1.1 The candidate rows (quoted from `phase1-oom-candidates.md` on 2026-12-06)

> | OC-151 | 2026-11-25 | `dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous` | autonomous | XAttrFeature packed byte[] per inode (plus snapshot copies of old XAttrFeatures) [details](runs/p1-hadoop-2026-11-24.md#oc-151) | — | open |

> | OC-154 | 2026-11-25 | `dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous` | guided | XAttrFeature per inode (FSDirXAttrOp.setXAttr, XAttrFeature.java) [details](runs/p1-hadoop-2026-11-24.md#oc-154) | CP-1, CP-2, CP-10 | duplicate of OC-151 (triage 2026-12-03; owner 2026-12-06) |

Details (`runs/p1-hadoop-2026-11-24.md#oc-151`), in short: `setXAttr` checks only the per-xattr size (16 KiB default,
hard limit 32 KiB) and 32 user-visible xattrs per inode, never `checkFsObjectLimit`; no quota counts xattr bytes;
`user.*` xattrs need only write access (owner on a sticky directory); "32 × 16 KiB ≈ 512 KiB per inode → ≈ 2,000 files
fill 1 GiB, ≈ 20,000 fill 10 GiB — about 5,000× the ≈ 100 B a counted object costs"; in a snapshottable directory each
xattr change after a snapshot keeps the old feature (`INode.java:204-219`, `INodeFile.java:499-510`,
`INodeAttributes.java:90-100`), up to 65,536 snapshots, and snapshot creation has no object check. OC-154
(`#oc-154`) restates it ("~2,000 such files hold ~1 GiB; at a cap M sized for ~100 B/object the heap can reach ~5,000×
the budget").

Triage (`runs/triage-2026-12-03.md`, rank 7): "default-reachable: yes (checked: 32 x 16384 B defaults; `setXAttr` checks
size, count and permission only)"; single node; daemon NN; lowest 3-b level "any user name"; "about 2,000 files per GiB,
or about 64k `setXAttr` calls. Run: minutes, plus a restart arm. In a snapshottable directory each rewrite after a
snapshot keeps the old feature (admin arm)". Notes 3: persisted holders "should have a restart arm (a crash loop at the
same heap)".

Checked against the source for this design (§2.1): the rows' claims hold at 3.4.2, with four refinements.
(1) **Storage form.** The rows say "packed byte[]". Only values ≤ `PACK_THRESHOLD` = 1,024 B are packed
(`XAttrFeature.java:35`, `:52-54`; added by HDFS-8900 precisely to keep large values out of the packed array); a 16 KiB
value stays a separate `byte[]` in an `XAttr` in an `ImmutableList` (`:55-65`), with its own `String` name; nothing is
interned (only packed xattrs go through `SerialNumberManager.XATTR`, `XAttrFormat.java:75-82`). Per file 527,416 B
(§2.4), not 512 KiB. (2) **Calls.** One `setXAttr` sets one xattr (`FSDirXAttrOp.java:81-82`, no multi-xattr RPC), so a
file costs 1 create + 1 complete + 32 `setXAttr` calls: ≈ 3,800 files ≈ 130 K calls at 2 GiB, ≈ 2.0 M calls at the JVM
default heap (§2.4). (3) **Release.** Unlike U4's names, the values are freed when the xattr is replaced or removed or
the inode is deleted (`XAttrStorage.java:71-80`, `FSDirDeleteOp.java:136-150`) — unless a snapshot copy still
references the old feature (`INodeAttributes.java:90-101`, `AbstractINodeDiffList.java:314-326`). (4) **Snapshots** need
a superuser `allowSnapshot` (`FSNamesystem.java:7137-7140`); afterwards the directory's owner creates snapshots
(`FSDirSnapshotOp.java:102-104`). The snapshot multiplier is a supporting admin arm (AS), not part of the main claim.

### 1.2 Duplicates and what this design covers

| Row | Holder and trigger | Covered here |
|---|---|---|
| `OC-151` | per-inode `XAttrFeature`, 32 × 16 KiB `user.*` xattrs on many files; snapshot copies | yes, primary (T arms, controls, interventions, restart arms); snapshot copies as supporting arm **AS** |
| `OC-154` | same holder and trigger | yes (identical) |
| `OC-155` | snapshot diffs and `SnapshotCopy` attributes in general | **no** — `skipped` (too slow, admin); AS here measures only the xattr part of a diff, as OC-151 claims |
| `OC-150`/`152`/`156` | plain namespace growth (≈ 100 B per object, `max.objects` = 0) | **no** — open, by design per triage Notes 4; here the inode count is the multiplicity, its own bytes (≈ 0.02 % of R) are background |
| `OC-153` | `BlockInfo.triplets` at replication 512 | **no** — same family (an inode or block costing far more than one object), separate holder |

Not designed, noted for the owner (§2.8): a **second shape on the same API** — a long xattr name (up to 16,383 bytes)
with a value of ≤ 1,024 B is packed, so its name is interned in `SerialNumberManager.XATTR` (`XAttrFormat.java:75-82`)
and kept for the process's life like U4's ACL names (2 B per character on JDK 8, no remove, re-interned by replay); that
is U4's holder class on another table, not this case's per-inode holder. Stage 1 changes no Status in the repository;
the filing session marks `OC-151` `picked: C7` (OC-154 already reads "duplicate of OC-151").

### 1.3 Phase-1 case and stage 4

- **Phase-1 case:** `dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous` (constraint
  `dfs.namenode.max.objects`, default 0 = no limit; check `FSNamesystem.java:5394-5399`, called only from create,
  mkdir, symlink and addBlock: `FSDirWriteFileOp.java:392`, `:606`, `FSDirMkdirOp.java:70`, `FSDirSymlinkOp.java:73`).
  Estimate `positive` ("the cap is on an object count, not bytes"); its A4 lists "xattrs/ACLs (per inode, not bounded
  by this count)" among the consumers outside the constraint.
- **Stage 4** (`stage4-runtime-verification/jingsong/results/dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous.md`,
  2026-11-25, `pc72`, NameNode `-Xmx1g`): weak true positive — the unit tier confirmed the cap (`caps`), the cluster tier
  matched no frozen row because of a heap-measure artefact in one arm. Measured: ≈ 100 B of retained heap per namespace
  object (slope 99.8 B, range 95.5–103.0 B, 300,000 empty files with 5-character names); "findings beyond the
  verdict" (3): "names up to `max-component-length` (255 B), ACLs, xattrs and snapshots make the per-object cost, and so
  the heap at a given M, several times larger". It set no xattr, so it measured nothing of this holder.

### 1.4 JIRA prior art (read-only; nothing posted)

Snapshot 2026-12-06, public REST API `https://issues.apache.org/jira/rest/api/2/search`, scope
`project in (HADOOP, HDFS, YARN, MAPREDUCE)` (written `P` below), requests ≥ 3 s apart. Raw JSON kept in `jira/` of this
folder (`q1.json`–`q18.json`, issue files `<KEY>.json`; copy of `~/writeup-hadoop/oom/OC-151/jira/`); query scripts
`scripts/jq.sh` (search) and `scripts/issue.sh` (one issue).

| # | JQL (after `P AND`) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "XAttrFeature"` | 22 | HDFS-6302 (xattr as an inode feature), HDFS-8900 (compact xattrs), HDFS-6414, HDFS-16187 — related; nothing on aggregate memory |
| q2 | `summary ~ xattr AND (summary ~ memory OR heap OR OOM OR OutOfMemory OR footprint)` | 2 | HDFS-8900, HDFS-6690 (deduplicate xattr names) — related |
| q3 | `text ~ "max-xattr-size"` | 26 | HDFS-9035 (open: remove the size config), HDFS-6377, HDFS-8900 — related; rest unrelated |
| q4 | `text ~ "max-xattrs-per-inode"` | 7 | HDFS-6258, HDFS-6377, HDFS-6395, HDFS-6283 (docs) — related |
| q5 | `summary ~ xattr AND summary ~ quota` | 0 | — |
| q6 | `summary ~ xattr AND (summary ~ "limit" OR "size" OR large OR maximum)` | 5 | HDFS-6344, HDFS-6377 (the per-xattr size limit), HDFS-6398 (dup), HDFS-9035, HDFS-6395 — related |
| q7 | `summary ~ "extended attributes" AND (summary ~ memory OR "limit" OR "size" OR quota OR heap)` | 0 | — |
| q8 | `summary ~ xattr AND summary ~ snapshot` | 3 | HDFS-6414, HDFS-6645, HDFS-15480 — none on memory |
| q9 | `text ~ "XAttrStorage"` | 14 | HDFS-6258, HDFS-8900, HDFS-6690, HDFS-6346 (one xattr per edit op) — related |
| q10 | `project = HDFS AND summary ~ NameNode AND (summary ~ OOM OR OutOfMemory OR "out of memory") AND text ~ xattr` | 0 | — |
| q11 | `text ~ "dfs.namenode.max.objects"` | 1 | YARN-3561 — none |
| q12 | `text ~ "checkFsObjectLimit" OR text ~ "maxFsObjects"` | 4 | HADOOP-2447 (origin of `max.objects`, 2007) — related |
| q13 | `summary ~ xattr AND (summary ~ namespace OR "count" OR "number")` | 4 | HDFS-6395 — related; rest none |
| q14 | `text ~ setXAttr AND (text ~ OutOfMemoryError OR text ~ OOM)` | 0 | — |
| q15 | `summary ~ xattr AND (summary ~ fsimage OR "edit log" OR restart)` | 4 | HDFS-6301 (persist xattrs), HDFS-6951, HDFS-11695, HDFS-16187 — none on memory |
| q16 | `text ~ xattr AND summary ~ quota` | 2 | HDFS-7937, HDFS-6763 — none |
| q17 | `text ~ xattr AND (text ~ "denial of service" OR summary ~ DoS OR text ~ "abuse")` | 5 | none on point |
| q18 | `(summary ~ "extended attribute" OR "extended attributes") AND (text ~ memory OR heap OR quota)` | 2 | HDFS-2006 (umbrella), HDFS-6375 — related |

Issues read in full (`/rest/api/2/issue/<KEY>`):

| Issue | State | What it says | Match |
|---|---|---|---|
| HDFS-2006 "ability to support storing extended attributes per file" (2011) | Closed, Fixed 2.5.0 | design discussion: C. Nauroth (2014-04-21): "Do you intend to enforce any conservative upper limits to try to mitigate against someone maliciously or accidentally bloating the NN memory footprint by writing huge data into xattrs?"; Y. Liu (2014-04-22): "we planned it in first revision of doc. After that again thought that the same malicious user can create more and more useless files and make NN memory filled … This make NN to suffer on memory usage" | related: **the exposure was raised in design** and answered with per-inode limits; no aggregate bound was proposed; the "more useless files" reasoning does not hold when no count or quota sees the xattr bytes (here 5,000× an object) |
| HDFS-6344 / HDFS-6377 "Maximum limit on the size of an xattr" / "Unify xattr name and value limits into a single limit" | Resolved, Fixed (HDFS-2006 branch, 2.5.0) | introduce and unify the per-xattr limit (16,384 B) | related: the D1 control (per xattr) |
| HDFS-6258 "Namenode server-side storage for XAttrs" | Resolved, Fixed | adds `max-xattrs-per-inode` = 32 | related: the D1 control (per inode) |
| HDFS-8900 "Compact XAttrs to optimize memory footprint" (2015) | Resolved, Fixed 2.8.0 / 3.0.0-alpha1 | packs small xattrs into one `byte[]`; adds the 32,768 hard limit and `PACK_THRESHOLD` = 1 KiB; Y. Liu (2015-08-24): "if applications use user/trusted xattr to store many large size xattrs, the memory of NN itself will have serious problem … 1TB memory is required if there are only 1MB number Inodes … the applications may use the xattr wrongly … to prevent this, I will add a threshold not to pack those large size xattrs" | related: **acknowledges the memory cost of large user xattrs as an application misuse**; the threshold addresses GC of packed arrays, not total memory |
| HDFS-9035 "Remove the max size conf of xattr" (2015) | Open | follow-up of HDFS-8900: keep only the hard limit | related (would raise the per-xattr ceiling to 32 KiB if done) |
| HDFS-6690 "Deduplicate xattr names in memory" | Closed, Fixed 2.6.0 | "an image with 10k xattrs with 15KB names … 307MB of heap dominated by XAttr" | related: names (the §1.2 variant), not values |
| HDFS-6395 "Skip checking xattr limits for non-user-visible namespaces" | Closed, Fixed 2.5.0 | system/security xattrs do not count toward 32 | none (users cannot set those, `XAttrPermissionFilter.java:64-94`) |
| HADOOP-2447 "HDFS should be capable of limiting the total number of inodes in the system" (2007) | Closed, Fixed 0.16.0 | introduces `dfs.max.objects` as a heap guard sized by object count; D. Cutting: "One could directly limit the number of files, or one could indirectly limit it through the heap size" | related: the D2 control's intent (heap protection through a count) predates xattrs |

Git history (`~/jira-s3/hadoop-history.git`, `rel/release-3.4.2..trunk`, trunk head `03257ea625c` of 2026-12-06,
`~/writeup-hadoop/oom/OC-151/git-history.txt`): the only commits touching `FSDirXAttrOp.java`, `XAttrFeature.java`,
`XAttrFormat.java`, `XAttrStorage.java`, `XAttrPermissionFilter.java`, `XAttr.java`, `QuotaCounts.java`,
`DirectoryWithQuotaFeature.java`, `INodeAttributes.java`, `INodeWithAdditionalFields.java`, `INode.java` or
`FSImageFormatPBINode.java` are a revert of an encryption-zone sanity check (HDFS-14884 revert), fsimage load progress
(HDFS-17711) and parallel + compressed images (HDFS-17573) — none on limits or memory. Trunk keeps 32 xattrs per inode and
16,384 B (`DFSConfigKeys.java:642`, `:644` on trunk) and `setXAttr` unchanged. No upstream fix after 3.4.2.

Documented? Partly. `ExtendedAttributes.md:78`: "Administrators could potentially be interested in the options limiting
the number of xattrs per inode and the size of xattrs, since xattrs increase the on-disk and in-memory space consumption
of an inode." `HdfsQuotaAdminGuide.md:28` (a name quota counts "file and directory names") and `:35` ("The host file
system space used to save the file meta data is not counted against the quota"). `hdfs-default.xml:3321-3346` gives the
limits without a memory note. The docs say xattrs cost inode memory and point to the per-inode limits; they do not say
that the defaults let any writer attach ≈ 512 KiB per inode or that no count or quota sees it. The stage-3-a session
decides whether this counts as `documented`.

**Stage-1 prior-art verdict:** `new` — no issue reports the aggregate exposure; the design discussions (HDFS-2006 2014,
HDFS-8900 2015) recognised the memory cost of large user xattrs and chose per-inode limits only. Picked as a normal
candidate, not as a positive control.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **convergence — multiplicity**; technique note: README "Direction 1 — convergence", sub-direction Multiplicity, and [`default-convergence-playbook.md`](../../../default-convergence-playbook.md) "Picking and sizing" — express the capacity as footprint × multiplicity at fixed defaults, vary the multiplicity)

Paths are under `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/` (`namenode/` = `server/namenode/`)
at 3.4.2 unless named.

1. **Request.** The attacker calls `DistributedFileSystem.setXAttr(path, "user.xNN", value, {CREATE})`
   (hadoop-hdfs-client `DistributedFileSystem.java:3143`) → `DFSClient.setXAttr` (`DFSClient.java:2905-2918`; the client
   checks only the name prefix, `XAttrHelper.java:53-57`) → `SetXAttrRequestProto { required string src = 1; optional
   XAttrProto xAttr = 2; optional uint32 flag = 3; }` with `XAttrProto { namespace, required string name, optional bytes
   value }` (hadoop-hdfs-client `xattr.proto:24-36`, `:43-47`). One xattr per call; ≈ 16.5 KB per frame, far below
   `ipc.maximum.data.length` (`ipc/Server.java:2446-2459`).
2. **Parse and convert.** `ClientNamenodeProtocolServerSideTranslatorPB.setXAttr` (`protocolPB/…:1734-1743`) →
   `PBHelperClient.convertXAttr` (hadoop-hdfs-client `PBHelperClient.java:2936-2946`): `a.getValue().toByteArray()` —
   a fresh `byte[]` that the `XAttr` keeps as is (`XAttr.java:68-70`, `:87-88`, `:97-100` in hadoop-hdfs-client
   `org/apache/hadoop/fs/`).
3. **Checks.** `NameNodeRpcServer.setXAttr` (`namenode/NameNodeRpcServer.java:2310-2325`; retry-cache entry `:2314`) →
   `FSNamesystem.setXAttr` (`namenode/FSNamesystem.java:8607-8632`: write lock `:8616`, safe mode `:8619`) →
   `FSDirXAttrOp.setXAttr` (`namenode/FSDirXAttrOp.java:73-95`): xattrs enabled (`:77`, `:448-456`;
   `dfs.namenode.xattrs.enabled` = true), **size** `checkXAttrSize` (`:78`, `:435-446`: UTF-8 name bytes + value bytes ≤
   `xattrMaxSize` = 16,384, `FSDirectory.java:348-358`, hard limit 32,768), **namespace** (`:79-80` →
   `XAttrPermissionFilter.java:64-94`: `USER` allowed for every caller), `resolvePath(…, WRITE)` (`:86`), **access**
   `checkXAttrChangeAccess` (`:88`, `:409-429`: for `user.*`, WRITE permission on the inode, or ownership of a sticky
   directory), then `unprotectedSetXAttrs` (`:89`, `:267-319`) → `setINodeXAttrs` (`:321-389`): duplicate check, flag
   check, and the **count** — user-visible (USER, TRUSTED, `:468-471`) xattrs ≤ `inodeXAttrsLimit` = 32 (`:383-386`;
   `FSDirectory.java:386-388`). **Nothing else:** no `checkFsObjectLimit` (its only callers are create, mkdir, symlink
   and addBlock, §1.3), no quota (no xattr reference in `QuotaCounts.java` or `DirectoryWithQuotaFeature.java`; the
   `NSQuotaExceededException` in `DFSClient.java:2913` is never thrown by this path), no aggregate byte count.
4. **Storage (the holder).** `XAttrStorage.updateINodeXAttrs` (`namenode/XAttrStorage.java:71-80`) removes the inode's
   old feature and adds `new XAttrFeature(xAttrs)` (`INode.java:204-219` → `INodeWithAdditionalFields.java:375-396`, a new
   `Feature[]` each time, `:296-304`). `XAttrFeature` (`namenode/XAttrFeature.java:47-67`) packs values ≤ 1,024 B into
   one `byte[]` (`XAttrFormat.toBytes`, `XAttrFormat.java:171-194`) and keeps larger ones as the request's own `XAttr`
   objects in an `ImmutableList` (`:55-65`). For a 16,381-byte value: the `byte[]` (16,400 B), the `XAttr` (24 B), its name
   `String` (48 B) per xattr; the list (≈ 160 B), the feature (24 B), `Feature[1]` (24 B) per inode. The list is rebuilt on
   every change, but the `XAttr` objects of the untouched xattrs are carried over (`getXAttrs` returns the list itself
   when nothing is packed, `:73-79`), so a value is copied once and lives until it is replaced or removed or the inode is
   deleted.
5. **Release.** Replace (`REPLACE` flag), `removeXAttr` (`FSDirXAttrOp.java:166-214`) or deleting the file
   (`FSDirDeleteOp.java:136-150`, `removeLeasesAndINodes`) make the old values garbage — unless the inode is in a snapshot:
   `removeXAttrFeature(latestSnapshotId)` first calls `recordModification` (`INode.java:215-219`;
   `INodeFile.java:499-510`), which saves a `SnapshotCopy` holding the **old** `XAttrFeature` (`INodeAttributes.java:90-101`,
   `INodeFileAttributes.java:69-72`, once per file per snapshot, `snapshot/AbstractINodeDiffList.java:314-326`).
6. **Edit log.** `FSDirXAttrOp.setXAttr` logs the single xattr (`FSEditLog.java:1276-1282`; `SetXAttrOp`,
   `FSEditLogOp.java:4366-4383`, ≈ 16.45 KB per op) and `FSNamesystem.setXAttr` waits in `logSync` (`:8630`). The op is far
   below the 512 KiB initial capacity of each edit `TxnBuffer` (`FileJournalManager.java:69`), so the double buffer does
   not grow (unlike U4). The async queue (≤ 4,096 edits, `hdfs-default.xml:5310`) references the same `XAttr` objects as
   the inode (no extra copy until serialization).
7. **Persistence across restart.** (a) **Edits:** replay of `OP_SET_XATTR` (`FSEditLogLoader.java:978-989`) runs
   `unprotectedSetXAttrs` with a value freshly decoded from the op (`FSEditLogOp.java:4366-4371`): every value of every
   logged call that was not later replaced or deleted is rebuilt. No size check on replay (only the per-inode count, which
   the logged state meets). At startup the NameNode saves a new image only if the last one is older than
   `dfs.namenode.checkpoint.period` = 3600 s or more than `dfs.namenode.checkpoint.txns` = 1,000,000 edits were loaded
   (`FSImage.java:869-881`). (b) **Fsimage** (after `saveNamespace` or a startup save): `buildXAttrs` writes every
   xattr with its value (`FSImageFormatPBINode.java:643-653`, `:695-697`, `:719-721`; names go through the string table at
   `:648`); load rebuilds an `XAttrFeature` per inode from copied values (`:118-128`, `:188-190`, `:554-556`).
8. **Owners and multiplicity.** The allowance is per inode; the owner count is the number of files the attacker creates
   and fills. Nothing bounds it at the defaults: `dfs.namenode.max.objects` = 0 makes `checkFsObjectLimit` return at once
   (`FSNamesystem.java:5394-5399`; `DFSConfigKeys.java:224`; `hdfs-default.xml:1137`), no directory has a quota until an
   admin sets one, and `dfs.namenode.fs-limits.max-directory-items` = 1,048,576 is per directory (`hdfs-default.xml:467`).
   The isolated variable is **N, the number of files with 32 full xattrs**, at fixed shape (32 × 16,384 counted bytes).
9. **Failure path.** As U4 §2.1 step 10, re-read for this path: an `OutOfMemoryError` in an IPC handler (decode,
   `toByteArray`, `XAttrFeature` rebuild) is caught by `RpcCall.run` (`ipc/Server.java:1248`; the caller gets
   `RemoteException(java.lang.OutOfMemoryError)`, the NameNode stays up; `Handler.run` catches only `Exception`,
   `:3200-3215`, so a second OOM outside `RpcCall.run` kills that handler); in the `FSEditLogAsync` thread →
   `terminate` (`FSEditLogAsync.java:277-285`) or a disabled journal → `"Could not sync enough journals"` → `terminate(1)`
   (`FSEditLog.java:739-748`, `JournalSet.java:387-421`); in `RedundancyMonitor` → `terminate(1, t)`
   (`blockmanagement/BlockManager.java:5353-5367`); in the IPC Reader → `"Bug in read selector!"` → `terminate(1)`
   (`ipc/Server.java:1520-1524`). Because every allocation here is small (≤ 50 KB per call), the first OOM can land in any
   thread; the handlers do most of the allocating. An OOM inside `updateINodeXAttrs` after the old feature was removed
   and before the new one is added leaves that inode without its xattrs in memory and nothing logged (recorded if seen;
   a restart restores them from the edits).

Direction: per inode, U ≈ C — the heap holds 527,416 B against 524,288 counted bytes (U/C = 1.006, JVM object headers
outside the contract's units; K = C for both per-inode limits in every T call). The aggregate is N × that, and the only
controls on N (`max.objects`, name quota) are off by default and, when on, count objects or names — 1 per file — while
U grows by 527 KB per file. By the protocol's measurement table this is **convergence (multiplicity)**: every local
control holds and the sum of their instances exceeds the budget, as in C1 (per-connection cap held, connection count
unlimited by default). The disabled count limit is an unprotected configuration of the multiplicity bound; it is not
the claim (arm AQ shows that a count cap sized for plain inodes does not bound it either). The workload stays within
every documented limit and accepted input: ordinary `user.*` xattrs at the shipped per-xattr and per-inode limits, on
empty files the user created in its own home directory. The project does not document the aggregate as by design
(§1.4).

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 per-inode xattrs** `INodeFile.features[] → XAttrFeature.xAttrs (ImmutableList) → XAttr → byte[] value` | value `byte[]` from `PBHelperClient.java:2943`, kept by `XAttrFeature.java:55-65`; released on replace/remove/delete (`XAttrStorage.java:71-80`, `FSDirDeleteOp.java:136-150`) unless a snapshot copy holds the old feature | per xattr: UTF-8 name + value ≤ 16,384 B (`FSDirXAttrOp.java:435-446`; hard 32,768); per inode ≤ 32 user-visible (`:383-386`) → ≤ 524,288 counted B per inode; hard | per inode; **N files** with xattrs | **none in bytes**: `setXAttr` calls no object check and no quota; implicit bound N × 527,416 B with N unbounded at defaults (D2) | standing for the inode's life; persisted (edits, fsimage) and rebuilt at restart | NameNode Java heap (`-Xmx` per arm) |
| **D2 multiplicity bound** (inode count) | `dfs.namenode.max.objects` check (`FSNamesystem.java:5394-5399`) on create/mkdir/symlink/addBlock only; namespace quota (names) and space quota (block bytes × replication) per directory | `max.objects` = 0 = off; quotas unset by default; `max-directory-items` 1,048,576 per directory | NameNode-wide (objects); per directory (quotas) | counts 1 per file (+ blocks); **0 for xattr bytes** (`HdfsQuotaAdminGuide.md:35`) | — | (K: `FilesTotal`, quota usage) |
| **D3 per-call transients** | frame `byte[]` ≈ 16.5 KB (`Server.java:2544`); protobuf `ByteString` and the `toByteArray` copy (becomes D1 if accepted); old `ImmutableList` and `Feature[]` (garbage); edit serialization of 16.45 KB | per frame `ipc.maximum.data.length` = 134,217,728 B | one per call in progress; ≤ 10 handlers + 100 queued per handler | none (KB each) | the call | heap: < 1 MiB at 16 client threads |
| **D4 edit log** | `EditsDoubleBuffer` 2 × 512 KiB (`FileJournalManager.java:69`); async queue ≤ 4,096 edits referencing D1's objects | op < 512 KiB → no buffer growth; reader limit `dfs.namenode.max.op.size` = 50 MiB irrelevant (ops 16.45 KB) | 1 stream | — | until the segment rolls | ≈ 1 MiB |
| **D5 retry cache** | one `CacheEntry` per `create`/`complete`/`setXAttr` (`NameNodeRpcServer.java:2314`); `RetryCache.java:196-204` (hadoop-common) | size limit = capacity = 2^(round(log2(0.03 % × maxMemory)) − 3) entries (`LightWeightGSet.java:380-406`): 2^16 at 2 GiB … 2^20 at ≈ 30 GiB; expiry 600 s | process | evicts beyond the limit | ≤ 10 min | ≤ 6 MiB (2 GiB) … ≤ 96 MiB (≈ 30 GiB), ≈ 96 B per entry |
| **D6 `SerialNumberManager.XATTR`** | names of packed (≤ 1 KiB) xattrs (`XAttrFormat.java:75-82`) and names written by `buildXAttrs` (`FSImageFormatPBINode.java:648`) | count ≤ 2²⁴ − 1 | process | — | process | here 33 short names (constant, < 4 KB); the long-name variant is §1.2's note |
| **D7 snapshot copies** (arm AS only) | `FileDiff.snapshotINode` → `SnapshotCopy.xAttrFeature` (`INodeAttributes.java:90-101`) | ≤ 65,536 snapshots per directory and per FS (`SnapshotManager.java:155-162`; `hdfs-default.xml:5527`, `:5536`) — a count | per (file, snapshot) | none in bytes | until the snapshot is deleted | heap |
| **D8 OOM handling** | `RpcCall.run` (`Server.java:1248`); `FSEditLogAsync.java:277-285`; `FSEditLog.java:739-748`; `BlockManager.java:5353-5367`; Reader `Server.java:1520-1524` | not a control: acts after the OOM | — | — | — | — |

Existing verdicts used as leads only: phase-1 stage 4 on `max.objects` (§1.3) gives the ≈ 100 B per plain object; it
measured no xattr. Every row above was re-read at the pinned source for this design.

### 2.3 Configuration and budget audit

- **Build:** the node's `/mydata/jingsong-s4/hadoop-base` 3.4.2 distribution, copied per run
  (`cp -a … /mydata/jingsong-oom/C7/<run>/hadoop`); no patch in T, control, I1, I3, AQ, AS and RS arms (I2 uses a separate
  patched copy, §2.8). OS Ubuntu 22.04, kernel `5.15.0-203-generic`, 125 GiB RAM, no swap expected (record
  `swapon --show`), cgroup v2 with no memory limit on the daemon (record `/proc/<pid>/cgroup` and the unit's `memory.max`).
- **JDK and GC:** OpenJDK `1.8.0_514`; the shipped `hadoop-env.sh` sets no GC flag: JDK 8 server default **Parallel GC**
  (`NewRatio=2`, `SurvivorRatio=8`, `UseGCOverheadLimit` on, adaptive sizing); compressed oops (heaps < 32 GiB). Record
  `jcmd <pid> VM.flags`. No `-Xms`. Sizes assume compressed oops, 8-byte alignment, JDK 8 `char[]` strings.
- **Capacity constraints (all at shipped defaults; V6):** `dfs.namenode.xattrs.enabled` = true (`hdfs-default.xml:3321`,
  `DFSConfigKeys.java:382-383`); `dfs.namenode.fs-limits.max-xattrs-per-inode` = 32 (`:3329`, `:627-628`);
  `dfs.namenode.fs-limits.max-xattr-size` = 16384 (`:3337`, `:629-631`; hard limit 32768); `dfs.namenode.max.objects` = 0
  (`:1137`, `:224`); `dfs.namenode.fs-limits.max-directory-items` = 1048576 (`:467`, `:622`); no quota set on any
  directory; `ipc.maximum.data.length` = 134217728 (`core-default.xml:2585`); `ipc.server.max.connections` = 0
  (`:3848`); `ipc.server.handler.queue.size` = 100 (`:2508`); `dfs.namenode.handler.count` = 10 (`hdfs-default.xml:970`);
  `dfs.namenode.edits.asynclogging` = true (`:5301`), pending queue 4096 (`:5310`); `dfs.namenode.max.op.size` = 52428800
  (`:5386`); `dfs.namenode.enable.retrycache` = true (`:2837`), heap percent 0.03 (`:2862`), expiry 600000 ms (`:2854`);
  `dfs.namenode.checkpoint.period` = 3600 (`:1354`), `checkpoint.txns` = 1000000 (`:1365`);
  `dfs.namenode.edit.log.autoroll.multiplier.threshold` = 0.5 (`:3100`); `dfs.namenode.snapshot.max.limit` = 65536
  (`:5527`), `snapshot.filesystem.limit` = 65536 (`:5536`); `dfs.permissions.enabled` = true (`:547`);
  `fs.trash.interval` = 0 (`core-default.xml:1068`); `hadoop.security.authentication` = `simple`. Heap-derived: the retry
  cache's size limit (D5) — record the `Computing capacity for map NameNodeRetryCache` log lines. Record the resolved
  values with `hdfs getconf -confKey <k>` and the NameNode command line (`ps -o args`) in each run folder.
- **Bring-up settings (environment, not capacity):** as C1/U2/U4 — `fs.defaultFS=hdfs://<node FQDN>:8020`,
  `hadoop.tmp.dir`, name/data dirs, `HADOOP_CONF_DIR`/`HADOOP_LOG_DIR`/`HADOOP_PID_DIR` under the run folder,
  `dfs.replication=1` (one DataNode). **Workload setup** (as the HDFS superuser, the NameNode's OS user):
  `hdfs dfs -mkdir -p /user/mallory /user/victim` and `-chown` each to its user (ordinary home directories). Full
  `*-site.xml` diffs kept in the run folder.
- **Client-side settings (attacker and probe JVMs only; client behaviour):** `HADOOP_USER_NAME=mallory` / `victim`;
  attacker `ipc.client.rpc-timeout.ms=600000` so a slow call near the endpoint is not retried mid-measurement; attacker
  JVM `-Xmx1g`. Recorded.
- **Instrumentation flags on the NameNode (no effect before the failure):** `-Xloggc:<run>/gc.log -XX:+PrintGCDetails
  -XX:+PrintGCDateStamps -XX:+PrintGCApplicationStoppedTime`; `-XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=<run>/`
  in the 2 and 4 GiB arms only.
- **Budget (V7): the NameNode's Java heap**, set with `HADOOP_HEAPSIZE_MAX` (`hadoop-env.sh:79`, applied as `-Xmx` by
  `hadoop-functions.sh:1494-1498`), labelled *explicit deployment budget*:
  - **2 GiB** — the standing rule's ideal; main condition for V1–V5.
  - **4, 8, 16 GiB** — upward search.
  - **JVM default** (no `HADOOP_HEAPSIZE_MAX`, as shipped) — `MaxHeapSize` resolved by the JVM on these nodes (30.0 GiB in
    C1 and U2; record it): the shipped deployment and the largest budget tried.
  - Direct memory: not involved (all holders are heap arrays). Container/cgroup: none.
- **DataNode** (bystander): `HADOOP_HEAPSIZE_MAX=1g`, recorded. Empty files allocate no block, so the DataNode does no
  work for the attacker.

### 2.4 Ceiling arithmetic

Workload shape (fixed per arm): mallory creates empty files `/user/mallory/x/d<NNN>/f<NNNNNNN>` (1,000 per directory) and
on each sets 32 xattrs `user.x00` … `user.x31` (3-byte names) with 16,381-byte values (constant pattern), flag CREATE:
exactly 16,384 counted bytes per xattr (the limit; the check is `size > max`), 32 per inode (the limit).

- **R (retained per filled file, D1 + inode), JDK 8, compressed oops:** value `byte[16381]` 16 + 16,381 → 16,400 B;
  `XAttr` 24 B; name `String` 24 + `char[3]` 24 = 48 B → 16,472 B per xattr; × 32 = 527,104 B; `RegularImmutableList` +
  `Object[32]` ≈ 160 B; `XAttrFeature` 24 B; `Feature[1]` 24 B; empty `INodeFile` 72 B + name `byte[7]` 24 B + children
  and `inodeMap` slots 8 B (stage 4 measured ≈ 100 B per plain object) → **R = 527,416 B (0.503 MiB) ± 0.5 %**; 2,036
  files per GiB. (`scripts/arith.py`.)
- **K (what the controls count) per file:** 32 xattrs (cap 32), 16,384 B per xattr (cap 16,384), 1 inode
  (`max.objects` off; `FilesTotal` + 1), 1 name and 0 space-quota bytes. **U/K:** 527,416 B per counted object, ≈ 5,300×
  the ≈ 100 B a plain object costs (stage 4).
- **W (per call):** ≈ 16.5 KB frame; op ≈ 16.45 KB; per file 34 RPCs and ≈ 526 KB of edits.
- **E (D4):** ≈ 1 MiB, constant. **RC (D5):** ≤ capacity × 96 B: 6 MiB (2 GiB), 12 (4), 24 (8), 48 (16), 96 MiB (≈ 30 GiB).
- **T (transient, D3):** < 1 MiB at 16 attacker threads (one call each).
- **Σ contract capacity:** D1 per inode 524,288 counted B × N with N unbounded (D2 off); feasibility holds at every
  budget (the 1,048,576 per-directory item cap is avoided by 1,000-file directories).
- **Baseline B:** fresh-format NameNode + 1 DataNode, empty namespace: 40–100 MiB after full GC (measured in R0).
- **Prediction of k** (index of the file during whose filling the NameNode throws the first `OutOfMemoryError`): the
  retained set must fit the old generation (⅔ H) for the lower bound, k_low = ⌊(⅔ H − B − E − RC) / R⌋ + 1; Parallel GC
  can keep live objects in eden once the old generation is full, so at most H − H/30 (one survivor space) is usable for
  the upper bound, k_up = ⌊(H − H/30 − B − E − RC) / R⌋ + 1; B from 40 to 100 MiB, R + 0.5 % at the 100 MiB end:

  | Arm | H | k_low | k_up | **predicted k** | cap (files tried) | setXAttr calls to k_up | edits to k_up |
  |---|---|---|---|---|---|---|---|
  | T-2G | 2 GiB | 2,490–2,622 | 3,705–3,843 | **[2,490, 3,843]** | 5,000 | ≈ 123 K | ≈ 2.0 GB |
  | T-4G | 4 GiB | 5,179–5,324 | 7,610–7,767 | [5,179, 7,767] | 10,000 | ≈ 249 K | ≈ 4.1 GB |
  | T-8G | 8 GiB | 10,557–10,729 | 15,419–15,615 | [10,557, 15,615] | 20,000 | ≈ 500 K | ≈ 8.2 GB |
  | T-16G | 16 GiB | 21,313–21,539 | 31,037–31,311 | [21,313, 31,311] | 40,000 | ≈ 1.0 M | ≈ 16.5 GB |
  | T-def | JVM default ≈ 30.0 GiB | 40,125–40,445 | 58,357–58,768 | **[40,125, 58,768]** (scale to the recorded `MaxHeapSize`) | 75,000 | ≈ 1.9 M | ≈ 31 GB |

  As in U4, no point estimate is claimed inside the band. At the endpoint D1 holds (k − 1) R ≥ 60 % of the heap
  (2 GiB: ≥ 2,489 × 0.503 MiB = 1,252 MiB) and ≥ 90 % of the live set. The edits stay on `/mydata` (≤ 31 GB per T-def
  run, deleted after the run; ≥ 650 GB free); this is not a disk experiment.
- **AS (snapshot arm):** 256 files filled (129 MiB), then per round one snapshot + 256 × 32 REPLACE calls: + 256 R =
  128.8 MiB per round with the inode count fixed (258 + directories) and snapshots ≤ 15 ≪ 65,536; first OOM in round
  j ∈ [9, 14] at 2 GiB (j counted after the initial fill).

### 2.5 Workload and environment

- **Node:** one of `pc91`, `pc82`, `pc72`, `pc75`, `pc99` (32–40 cores, 125 GiB), whichever is free; take
  `/mydata/s4/NODE-LOCK` (HANDOFF rules, node-requirements.md). Single node: NameNode + 1 DataNode (environment.md §4:
  `hdfs namenode -format -nonInteractive`, `hdfs --daemon start namenode|datanode`, never `start-dfs.sh`); attacker and
  probe on the same node against the node's FQDN. Run data under `/mydata/jingsong-oom/C7/<run>/`, never `/proj`. Fresh
  format for every run (clean start); workload setup after safe mode is OFF.
- **Attacker** `harness/XAttrFill.java` (compiled with `javac -cp $(hadoop classpath)`; `HADOOP_USER_NAME=mallory`, one
  `DistributedFileSystem`). Parameters: `--root /user/mallory/x`, `--per-dir 1000`, `--files N` (cap), `--xattrs 32`,
  `--name-len 3`, `--value-len 16381`, `--threads 16` (each thread fills its own files: create + close, then 32
  `setXAttr` calls), `--mode fresh|ring64` (`ring64`: every file is still created, but the 32 calls of file i go to file
  i mod 64 with flags CREATE|REPLACE), `--after-oom 5` (calls per thread after the first OOM reply or connection loss
  before stopping), `--hold 600` s idle at the end, `--delete-at-end` (CB: `delete(/user/mallory/x, true)`, then hold
  300 s), `--snap-root /user/mallory/s --rounds R` (AS). Per call it logs: thread, file and xattr index, send and reply
  epoch ms, outcome class (OK, `HadoopIllegalArgumentException` (size), `IOException` (count / object limit / quota / I2),
  `RemoteException(java.lang.OutOfMemoryError)`, other remote exception, timeout, connection error), the first 200
  characters of any message. After file 1 and at the end: `getXAttrs` of one file (expect 32 values of 16,381 B).
- **Victim probe** `harness/NnProbe.java` (as U2/U4; `HADOOP_USER_NAME=victim`, one long-lived `FileSystem`): every 1 s
  `getFileStatus("/")`, `mkdirs("/user/victim/p<seq>")` + `delete`, and `setXAttr("/user/victim/q", "user.v", 10 B,
  CREATE|REPLACE)`, logging epoch ms, latency and outcome per operation. Starts 30 s before the attacker and stops at the
  end of the hold (or 30 s after a NameNode exit).
- **Sequence per run:** format → start NN (+ DN) → safe mode OFF → workload setup → start sampler → start probe → 30 s
  baseline → attacker → endpoint, cap or hold end → diagnostics (§2.6, post-run only) → stop everything, copy small logs.
- **Steps:**
  - **R0 reachability and calibration (1 run, 2 GiB, diagnostic):** (a) one file, 32 xattrs: all OK; `getXAttrs` shows
    32 × 16,381 B; a 33rd `user.*` xattr is rejected ("Cannot add additional XAttr to inode, would exceed limit of 32");
    a 16,385-byte (name + value) xattr on another file is rejected ("The XAttr is too big"); (b) 1,000 files filled
    (16 threads): `jcmd <pid> GC.class_histogram` before and after (each a full GC): Δheap = 1,000 × 527,416 ± 1 %, Δ`[B`
    = 32,000 × 16,400 = 524,800,000 B ± 1 %, Δ`org.apache.hadoop.fs.XAttr` = 32,000, Δ`XAttrFeature` = 1,000,
    `FilesTotal` +1,000; (c) delete the 1,000 files: heap back to the pre-(b) value ± 5 MiB; (d) throughput (setXAttr/s
    at 16 threads), per-call latency, edit bytes per call (`hdfs oev -p stats`, edits size), B. If (b) shows less than
    half the predicted Δheap, stop: O5.
  - **T arms (test):** fresh filling of the arm's cap of files until the first OOM (reply
    `RemoteException(OutOfMemoryError)`, connection error or NameNode exit) plus `--after-oom`, or the cap; then the 600 s
    hold if the NameNode is up; budgets and repetitions in §2.8.
  - **Supporting arms** CA, CB, I1–I3, AQ, AS, RS-E, RS-I: §2.8.

### 2.6 Instruments

| What | How | Interval | Independent of K? |
|---|---|---|---|
| **U, heap** | `gc.log` (heap after each GC; old-gen occupancy after each full GC); `jstat -gc <pid> 1000` | each GC / 1 s | yes |
| **U, holder** | 2 and 4 GiB T arms: heap dump on the first OOM → count of `byte[]` of length 16,381 (expect 32 × (k − 1) ± 32 × 16) and their path to GC roots (`byte[]` ← `XAttr.value` ← `RegularImmutableList.array` ← `XAttrFeature.xAttrs` ← `INodeFile.features` ← `INodeDirectory.children` … `FSDirectory.rootDir`, and `inodeMap`), retained size of the `XAttrFeature`s; Eclipse MAT if installable, else JDK 8 `jhat -J-Xmx16g` OQL (`select count(heap.objects('[B', false, 'it.length == 16381'))`). All arms after the hold or between phases of controls: `jcmd <pid> GC.class_histogram` (`[B` total, `org.apache.hadoop.fs.XAttr` and `XAttrFeature` instance counts, `INodeFile` count); no forced GC during a T attack | at OOM / end of hold / phases | yes |
| **U, process** | `/proc/<pid>/status` VmRSS | 1 s | yes |
| **K, counted quantities** | attacker log (xattrs per file ≤ 32, bytes per xattr = 16,384, accepted calls); NameNode JMX `FSNamesystem` (`FilesTotal`, `BlocksTotal`) and `RpcActivityForPort8020` (`RpcProcessingTimeAvgTime`, `CallQueueLength`); `hdfs dfs -count -q /user/mallory` at the end (names, space consumed); `hdfs oev -p stats` (count of `OP_SET_XATTR` = accepted setXAttr calls) and edits size after the run | 1 s / per call / after | they are K |
| **Endpoint** | NameNode `.log`: first `OutOfMemoryError` with thread and stack (handler `logException` WARN; `Exception while edit logging`; `Could not sync enough journals`; `RedundancyMonitor thread received Runtime exception`; `Bug in read selector!`); `.out` (uncaught thread death); exit code / pid; `dmesg` (no kernel OOM-kill expected); attacker log | after the run | — |
| **Service** | probe: success rate, latency p50/p99, first failure, per operation; GC: STW share per 60 s window from `gc.log` (service-loss criterion: ≥ 90 % over ≥ 60 s) | 1 s / window | — |
| **Restart** (RS arms) | NameNode `.log` startup lines (image, edits loaded, whether a startup save ran, `Leaving safe mode`, time to start), `gc.log` peak during load, histogram after start | per restart | yes |

Clocks: all on one node; daemon logs are UTC and shell logs local — the sampler writes epoch ms.

### 2.7 Predicted response, outcome rows and stopping budget

**Prediction (before any reading).** In each T-2G run: every call returns OK in milliseconds until near k; after file i
and the next full GC the heap is B + E + RC(t) + i × R (R = 527,416 B ± 1 %); `FilesTotal` rises by 1 per file and the
xattr count per file is 32; full GCs become frequent from about ⅔ H and calls slow down. While filling file
k ∈ [2,490, 3,843] the NameNode throws `java.lang.OutOfMemoryError: Java heap space` or `GC overhead limit exceeded`,
most likely (a) in an IPC handler (protobuf decode, `toByteArray`, `XAttrFeature` rebuild) — caught, the attacker
receives `RemoteException(java.lang.OutOfMemoryError)`, the NameNode stays up — or (b) in `FSEditLogAsync` or
`RedundancyMonitor` — the NameNode exits with status 1; (c) other threads (Reader, lease or heartbeat monitors) are less
likely first sites. The 2 GiB dump holds 32 × (k − 1) (± 512) `byte[16381]` reachable only through inode
`XAttrFeature`s, ≥ 60 % of the heap. If the NameNode stays up: later calls keep failing with OOM, heap after GC stays at
B + E + (k − 1) R (± 2 %, no decline over the 600 s hold other than the retry cache's expiry, ≤ 6 MiB), the probe's
small operations keep succeeding (≥ 95 %) with longer latencies. At the endpoint `hdfs dfs -count -q /user/mallory`
shows ≈ k names and 0 B of space consumed. Same at 4, 8, 16 GiB and at the JVM default with k per §2.4.

| # | Observation | Reading |
|---|---|---|
| O1 | first heap OOM at k in band (handler, `FSEditLogAsync`, `RedundancyMonitor` or Reader) with the dump/histogram showing D1 as the dominant holder (≥ 60 % of heap) | **mechanism confirmed; endpoint Java heap OOM** (record NameNode up / exit) → if V1–V7: `verified-OOM · deployment` → true positive |
| O2 | first OOM in another thread (lease monitor, heartbeat, Jetty …) while D1 holds most of the heap | OOM confirmed with the holder (V5 needs the first error + dump); record the thread and whether the process exits |
| O3 | handler thread(s) die (`.out` shows an uncaught OOM; fewer live handlers at the end) | OOM endpoint + lasting degradation; record |
| O4 | sustained full-GC thrash (≥ 90 % STW over ≥ 60 s) up to the cap without an OOM | `verified-gap · service-loss` → retry |
| O5 | no retention: after R0 (b) or during a T run, heap per file ≪ R (values not kept, or kept elsewhere and freed) | mechanism refuted at defaults → false positive if the load was reached |
| O6 | calls rejected (size, count, permission, object limit, quota) or `getXAttrs` shows fewer or shorter values | invalid run: fix the harness, rerun |
| O7 | k outside the band but the holder confirmed | O1 with the arithmetic corrected (record B, RC, generation sizes, actual R) |
| O8 | an inode found without its xattrs after an OOM inside `updateINodeXAttrs` (in memory only; back after restart) | record as a side effect; does not change the verdict |

**Stopping budget.** Per run: the arm's cap of files (or first OOM + 5 calls per thread), then the 600 s hold, or 15 min
after the last call, whichever first; per call a 600 s client timeout; AS ≤ 30 rounds. Whole stage 2: ≤ 30 runs, ≤ 12 h
of node time (T-def runs may go to a second free node of the five, one victim per node). No escalation after an OOM
beyond the listed budgets; the JVM-default heap is the last budget. After every run: no Hadoop daemon left (`jps`,
`ps … NameNode|DataNode`), attacker and probe stopped, name/data/edits dirs deleted (sizes and `oev` stats kept), heap
dumps analysed then deleted (keep size, sha256 prefix, findings).

### 2.8 Controls and intervention

All at the 2 GiB main condition, same build, same flags, fresh format, probe running. k₁ = the failing file index of the
first T-2G run; fixed after that run and recorded before the controls start.

| Arm | Runs | Configuration | Load | Prediction |
|---|---|---|---|---|
| **T-2G** test | 3 | defaults, H = 2 GiB | fresh, ≤ 5,000 files | O1 in 3/3, k ∈ [2,490, 3,843] |
| **T-4G, T-8G, T-16G** upward search | 1 each | defaults | fresh, ≤ 10,000 / 20,000 / 40,000 files | O1, k per §2.4 |
| **T-def** shipped heap | 3 | defaults, no `HADOOP_HEAPSIZE_MAX` (≈ 30.0 GiB) | fresh, ≤ 75,000 files | O1 (or O2) in 3/3, k ∈ [40,125, 58,768]; the largest budget that reaches the endpoint (if not reached, the boundary is the largest of 2–16 GiB that did) |
| **CA** matched requests, low multiplicity (V2, attribution) | 3 | defaults, H = 2 GiB | `ring64`: 5,000 files created and 160,000 `setXAttr` calls of the T shape (same frames, ops and edit bytes), but the xattrs of file i land on file i mod 64 (REPLACE after the first pass); hold 600 s | no OOM; heap after GC flat at B + E + RC + 64 R (≈ 32 MiB) + 5,000 × 100 B ± 10 MiB from file 64 on; `org.apache.hadoop.fs.XAttr` ≈ 2,048 at the end; probe ≥ 99 % — the growth comes from the number of filled inodes, not from request bytes, decode, edit logging or the inode count alone |
| **CB** low multiplicity + release (V2, convergence margin 30 %) | 3 | defaults, H = 2 GiB | fresh, k_B = ⌊0.7 × (k₁ − 1)⌋ files, hold 600 s, then `delete -r /user/mallory/x`, hold 300 s | no OOM; heap after GC = B + E + RC + k_B R ± 2 %, flat over the hold (< 1 MiB/min change besides RC expiry), then back to B + E ± 30 MiB after the delete — the memory belongs to the inodes (unlike U4, it is released with them) |
| **I1** intervention: bound the multiplicity with the shipped knob (V4) | 3 | H = 2 GiB, `dfs.namenode.max.objects` = M_I = ⌊0.7 × (k₁ − 1)⌋ + D (D = inodes and blocks present before the attack + the directories the attacker will create + 10; changed **only in this arm**, V6 exception) | same as T-2G (fresh, ≤ 5,000 files) | no OOM; creates refused from ≈ 0.7 k₁ files on ("Exceeded the configured number of objects"), the 32 `setXAttr` calls on each existing file still accepted; heap after GC plateaus at B + E + RC + 0.7 (k₁ − 1) R ± 3 %; cost recorded: refused creates, and the probe's `mkdirs` refused once the cap is reached (a NameNode-wide object cap stops every user) |
| **I2** intervention: aggregate xattr-byte budget (supporting, diagnostic build) | 1 | H = 2 GiB, patched `FSDirXAttrOp.setXAttr` (RPC path only): under the write lock, delta = counted bytes of the new xattr − those of the same-named existing one; if total + delta > 536,870,912 (512 MiB) throw `IOException("diagnostic: xattr byte budget exceeded")`, else add delta after success (no credit on delete; diagnostic only); diff saved; separate distribution copy (hadoop-hdfs jar rebuilt with `mvn -o package -DskipTests` in a `copy-source.sh` copy, as phase-1 stage 4 did); the unpatched build must still give O1 | same as T-2G | no OOM in 5,000 files; the first 32,768 xattrs (1,024 files) accepted, every later new xattr rejected (≈ 127 K rejections, recorded as the cost), creates continue; heap after GC plateaus at B + E + RC + 1,024 R + 4,000 × 100 B ≈ B + 517 MiB; the probe's same-size REPLACE keeps succeeding (delta 0) |
| **I3** intervention, shipped switch (supporting) | 1 | H = 2 GiB, `dfs.namenode.xattrs.enabled=false` (this arm only) | same as T-2G | no OOM; every `setXAttr` rejected at `FSDirXAttrOp.java:77`; heap = B + 5,000 × 100 B; cost: the probe's `setXAttr` fails too — xattrs unavailable to every user |
| **AQ** existing count controls configured (supporting; shows they do not bound the bytes) | 1 | H = 2 GiB, `dfs.namenode.max.objects` = 1,000,000 (sized at ≈ 100 B per object ≈ 100 MB, 5 % of the heap), and as the superuser `hdfs dfsadmin -setQuota 100000 /user/mallory` and `-setSpaceQuota 1g /user/mallory` (non-default constraints in a supporting arm only) | same as T-2G | O1 at k in the T-2G band; at the endpoint `FilesTotal` ≤ 3,900 of 1,000,000, `-count -q` ≤ 3,900 names of 100,000 and 0 B of 1 GiB — every count and quota under 4 % of its limit while the heap is full |
| **AS** snapshot multiplier (supporting, admin step) | 1 | defaults, H = 2 GiB; as the superuser `hdfs dfsadmin -allowSnapshot /user/mallory/s` (one admin call), everything else as mallory | fill 256 files in `/user/mallory/s`; then rounds: `createSnapshot(s, r<j>)` + 32 REPLACE calls with new values on each of the 256 files; after round 5 delete the 256 files and re-create and fill them, then continue rounds until the first OOM | each round + 128.8 MiB ± 2 % with `FilesTotal` constant (258 + dirs) and ≤ 15 snapshots; the delete after round 5 frees only the current values (− 128.8 MiB ± 2 %), every snapshotted round stays; first OOM in round j ∈ [9, 14] (+ 1 for the re-fill); dump: old values reachable through `FileDiff.snapshotINode` |
| **RS-E** restart from the edits (supporting) | 1 (3 if time) | defaults, H = 2 GiB | fresh, k_s = k₁ − 200 files (≈ 100 MiB below the endpoint), within 50 min of the format (so no startup save, `FSImage.java:869-881`; record it if one runs); histogram (`[B`, `XAttr`); `hdfs --daemon stop namenode`; restart at 2 GiB (no `saveNamespace`); histogram after `Leaving safe mode`; then resume to the endpoint; then (NameNode up: stop it) restart once more at 2 GiB | first restart: all `OP_SET_XATTR` replayed, heap after GC = pre-restart ± 5 %, `XAttr` count = 32 k_s ± 1 %: the values survive restart; the endpoint then comes after 200 ± 80 more files (cumulative k as in T-2G); second restart: **S1** the NameNode starts with ≥ 85 % of the heap pinned and the first new filling OOMs again (more likely: replay holds the same live set with little transient), or **S2** it fails during edit loading with `OutOfMemoryError` (crash loop at this heap) — either is recorded; recovery only by raising the heap or deleting files |
| **RS-I** restart from an fsimage (supporting, admin step) | 1 | defaults, H = 2 GiB | fresh, k_s files; as the superuser `dfsadmin -safemode enter`, `-saveNamespace`, `-safemode leave`; restart at 2 GiB | fsimage ≈ k_s × 526 KB; during load `gc.log` peak ≤ heap after start + 64 MiB (per-inode streaming); after start and full GC heap = pre-restart ± 5 % (names now shared through the string table: − 1.5 KB per file); then resume: endpoint after 200 ± 80 more files |

V-mapping: V1 = T-2G (3/3) and T-def (3/3); V2 = CA (matched requests) and CB (low multiplicity, 30 % margin, and
release); V3 = `[B`/`XAttr` histogram and dump counts vs K (32 xattrs per file, 16,384 B per xattr, `FilesTotal`, quota
usage); V4 = I1 (3/3; I2, I3 supporting); V5 = first error + dump at 2 GiB (4 GiB too), GC log + histogram at larger
heaps; V6 = every capacity setting default in T arms (§2.3); V7 = 2 GiB (standing rule) up to the JVM-default heap.

Open points for the owner (not design changes): (1) if the first OOM is caught in a handler and the NameNode stays up,
the same owner call as U2 applies (is a caught handler OOM enough); (2) the direction label: convergence · multiplicity
(this design, as C1) rather than unprotected accumulation — the per-inode limits hold and the inode count is the
multiplier; if the owner reads "no aggregate control" as unprotected, the ID becomes U7 with no change to the arms;
(3) the long-name variant (§1.2: packed xattrs with names up to 16,383 bytes interned forever in
`SerialNumberManager.XATTR`, ≈ 32.8 KB per xattr on JDK 8, surviving `removeXAttr` and delete) is not designed — a
supporting arm of U4 or a new candidate row.

Stage 3-b note (not part of the design): the trigger is ordinary `create` + `setXAttr` by **any user name** that can
write a directory (its home directory here; a sticky `/tmp` too); under Kerberos it needs any principal with a writable
directory. AS needs one admin `allowSnapshot`.

`sha256 of §1–§2 at freeze: 2bc3a04889041d20025f533dcd5d2e4b4c617804b83007bcc17134b60e382e47` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-06 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2 was run by two fresh OOM-agent sessions working as Jingsong (neither wrote the design) on `pc82`, 2026-12-06/07.
Times are pc82's clock (MST); daemon logs are UTC. The first session checked the freeze (sha256 of §1–§2 =
`2bc3a048…`, the stated hash), took the node lock `/mydata/s4/NODE-LOCK` at 17:23, ran a harness check (`smoke1`, 300
files, not a measured run), R0 (17:36) and T-2G-1 (17:38–17:47), and stopped. The second session re-checked the hash at
20:03, recorded the resumption, k₁ and the derived parameters (A2) before any control reading, and ran the other 23 runs
with one detached driver from 20:03 to 02:00 (a usage-limit pause of the session from 00:27 to 02:10 did not stop the
driver; A4). **25 runs, ≈ 6.4 h of node time** (5.95 h after the resumption), within the ≤ 30 runs / ≤ 12 h of §2.7.
Amendments: **A1** (R0 live dumps), **A2** (resumption, k₁ = 3,423, k_B = 2,395, M_I = 2,414, k_s = 3,223, run order),
**A3** (stopping rule read as 15 min after the last *successful* call; harness watchdog fixed), **A4** (pause, time
used) in [`amendments.md`](amendments.md). No load, arm, constraint, prediction or budget was changed; no arm was dropped.

**Harness** ([`harness/`](harness/); node copy `/mydata/jingsong-oom/C7/harness/`): `XAttrFill.java` (attacker, §2.5:
modes `fresh`, `ring64`, `r0a`, `as`, `delete`; per-call CSV log), `NnProbe.java` (victim probe), `run.sh` (one run:
fresh format, NameNode in a transient systemd scope with `memory.swap.max = 0` and no memory limit, DataNode 1 GiB,
setup, sampler of RSS and JMX every 1 s, probe, attacker, holds, histograms, endpoint extraction, `oev` stats, name/data
dirs deleted), `batch.sh` + `spec-r0.txt`, `spec-1.txt`, `spec-2.txt` (sequential driver, PID file
`/mydata/s4/DRIVER-C7.pid`; each heap dump analysed, then deleted), `dump-analyze.sh` (JDK 8 `jhat` + OQL: `byte[]` by
length, referrer chain, instance counts), `summarize.py` (one JSON line per run), `excerpt.sh`, and the I2 patch
[`harness/i2-fsdirxattrop.diff`](harness/i2-fsdirxattrop.diff) (separate distribution `hadoop-i2`, hadoop-hdfs jar
rebuilt from a `copy-source.sh` copy with `mvn -o package -DskipTests`). Excerpts of every run are in
[`logs/`](logs/)`<run>/`; all readings in `logs/summary-all.jsonl`, the driver log in `logs/batch.log`, deleted dumps
in `logs/deleted-dumps.txt`.

**Environment (recorded per run).** `pc82` (`hostname -f` = `pc82.cloudlab.umass.edu`), 40 cores, Ubuntu 22.04, kernel
`5.15.0-203-generic`, 125.8 GiB RAM, 8 GiB swap partition (unused; `memory.swap.max = 0` on the NameNode scope,
`memory.max = max`). Hadoop 3.4.2 from `/mydata/jingsong-s4/hadoop-base`, copied unpatched to
`/mydata/jingsong-oom/C7/hadoop`; OpenJDK `1.8.0_514`, Parallel GC, compressed oops, no `-Xms`. MaxHeapSize
2,147,483,648 / 4 / 8 / 16 GiB per arm and **32,210,157,568 B (30.0 GiB)** at the JVM default. `getconf.txt` of every run
shows every §2.3 capacity constraint at its default (`max-xattrs-per-inode` 32, `max-xattr-size` 16384,
`max.objects` 0, `max-directory-items` 1048576, handler count 10, async edit logging, retry cache on, `simple` auth, …),
except `dfs.namenode.max.objects` in I1 (2,414) and AQ (1,000,000), the quotas set in AQ and `dfs.namenode.xattrs.enabled
= false` in I3; `conf-diff.txt` shows only the §2.3 bring-up settings. **B** (heap after the full GC of the `pre`
histogram, 30 s after start-up) = 53.2–53.5 MB at 2 GiB, 81 MB at 4 GiB, 137 MB at 8 GiB, 248 MB at 16 GiB, 470 MB at
30 GiB (the heap-sized `LightWeightGSet` tables: inode map, blocks map, retry cache).

### 3.1 Runs and readings

**k** = the file during whose filling the NameNode threw its first `OutOfMemoryError`: from the heap dump written on that
first OOM (count of `byte[16381]` / 32, rounded up) where a dump exists (2 and 4 GiB, AQ), else the attacker's last fully
filled file + 1 (16 threads fill 16 files at a time, so ± 16). **Heap/file** = least-squares slope of the heap after each
full GC against the files filled before it (≥ 64 files). **Probe** = OK / total per operation (`getFileStatus`,
`mkdirs`+`delete`, 10-byte `setXAttr`). "Up, RPC dead" = the NameNode process stayed up but its RPC listener, Socket
Reader or `FSEditLogAsync` thread had died of an uncaught OOM, so no client call was answered any more.

| Run | Arm | Heap | Load reached | Endpoint | Key readings |
|---|---|---|---|---|---|
| R0 | reachability (A1) | 2 GiB | (a) 1 file × 32; (b) 1,000 files; (c) delete | none (by design) | (a) 32 OK, `getXAttrs` 32 × 16,381 B, 33rd xattr `IOException` (count limit), 16,385 B `HadoopIllegalArgumentException` (size limit); (b) Δheap (histograms b0→b1) **529,144,560 B** = 1,000 × 529,145 (pred. 527,416,000 ± 1 %: +0.33 %); live dumps: Δ`byte[16381]` = **32,000** exactly, Δ`XAttr` 32,000, Δ`XAttrFeature` 1,000, `FilesTotal` +1,000; (c) after the delete 45.5 MB (b0 43.7 MB, + 1.8 MB); (d) 7,888 `setXAttr`/s at 16 threads, p50 1 ms / p99 6 ms; edits 528,487,079 B for ≈ 33,000 `OP_SET_XATTR` (≈ 16.0 KB per op); probe 65/66 |
| T2G-1 | **T-2G** | 2 GiB | 3,424 files created, 3,409 full | **OOM** `Java heap space`, first logged in a Jetty `/jmx` request (the sampler's), then IPC handlers on `setXAttr` (caught, `RemoteException(OutOfMemoryError)` to the attacker), `FSEditLogAsync` (`Exception while edit logging` → `Exiting with status 1`), `RedundancyMonitor`; **NameNode exited** | **k = 3,416** (dump 1,896 MB: 109,297 `byte[16381]`, all held by `XAttr` ← `RegularImmutableList` ← `XAttrFeature` ← `INodeFile.features`; 3,423 `XAttrFeature`); attacker's first OOM reply at file 3,423 (= k₁); heap/file **525,149 B (0.996 R)**; heap after the last full GC 1,762 MB; 7,888 → 1,815 `setXAttr`/s average; edits 1.80 GB; probe 51/85 (all failures after the endpoint) |
| T2G-2 | T-2G | 2 GiB | 3,424 created | **OOM**, first in IPC handlers at `ByteString.toByteArray` ← `PBHelperClient.convertXAttr(PBHelperClient.java:2943)` (caught) and Jetty; `Bug in read selector!` → `Exiting with status 1`; **exited** | **k = 3,416** (dump 109,305 values, all via `XAttr`; first OOM reply file 3,417); heap/file 526,201 B (0.998 R); probe 52/86 |
| T2G-3 | T-2G | 2 GiB | 3,438 created, 3,422 full | **OOM** (Jetty selector first; IPC handlers 0, 8, `FSEditLogAsync`, IPC listener and Socket Reader threads died of uncaught OOMs); **up, RPC dead**, 8 of 10 handlers alive; heap 1,854 MB pinned at the end | **k = 3,429** (dump 109,722 values, all via `XAttr`); heap/file 523,638 B (0.993 R); attacker's calls timed out (first `TMO` file 3,435), attacker stopped by hand 30 min after its last success (A3), then 600 s hold; `-count -q` interrupted (RPC dead); probe 52/61 |
| CA-1..3 | **CA** matched requests, 64 files | 2 GiB | 5,000 created, 160,000 `setXAttr` (CREATE\|REPLACE onto file i mod 64) | **none** 3/3 | heap after fill (full GC) **81.0 / 81.1 / 81.0 MB** (B 53.3 + 27.8 MB; pred. B + 64 R + 5,000 × 100 B ± 10 MiB = 87.5 ± 10 MiB), after the 600 s hold 78.0 MB (retry-cache expiry); `XAttr` = **2,050** (64 × 32 + 2); edits 2.64 GB each (more than T-2G's 1.80 GB); 8,513–8,922 `setXAttr`/s; probe **663/663** ×3 (p99 ≤ 16 ms) |
| CB-1..3 | **CB** k_B = 2,395 files, hold, delete | 2 GiB | 2,395 full, held 600 s, `delete -r`, held 300 s | **none** 3/3 | heap 1,309.8 / 1,309.8 / 1,309.8 MB after fill (pred. B + 2,395 R = 1,316 MB ± 2 %), 1,306.8 MB after 600 s (−3 MB, retry cache); **43.6 MB** 10 s after the delete (below B: start-up arrays freed too) and 43.5 MB after 300 s; probe 974/974 ×3 |
| I1-1..3 | **I1** `dfs.namenode.max.objects` = 2,414 | 2 GiB | 2,405 files full, **2,595 creates refused** (`Exceeded the configured number of objects 2414 in the filesystem`) | **none** 3/3 | `FilesTotal` 2,414 at the end; every `setXAttr` on the 2,405 existing files accepted (76,960); heap 1,312.1 MB after 600 s, flat; cost: the victim's `mkdirs` refused once the cap was reached (**40–41/653 OK**), its `getFileStatus` and `setXAttr` 653/653 — a NameNode-wide count cap stops every user's new names |
| T4G-1 | **T-4G** | 4 GiB | 6,848 created, 6,832 full | **OOM** `GC overhead limit exceeded` first in IPC handler 4 on `setXAttr` (caught), then Socket Reader died; **up, RPC dead**, 9 handlers; 3,685 MB pinned | **k = 6,840** (pred. [5,179, 7,767]); dump 3,767 MB: 218,864 values, all via `XAttr`; heap/file 527,682 B (1.001 R); edits 3.61 GB; probe 71/76 |
| T8G-1 | **T-8G** | 8 GiB | 12,408 created, 12,393 full | **OOM** `GC overhead limit exceeded` (Jetty `/jmx` first, handlers); `Bug in read selector!` → **exited** | **k ≈ 12,394** (pred. [10,557, 15,615]); heap/file 528,115 B (1.001 R); heap after the last full GC 6,371 MB; edits 6.54 GB; probe 104/137 |
| T16G-1 | **T-16G** | 16 GiB | 24,838 created, 24,824 full | **OOM** `GC overhead limit exceeded` (Jetty selector first); `Bug in read selector!` → **exited** | **k ≈ 24,825** (pred. [21,313, 31,311]); heap/file 528,302 B (1.002 R); 12,744 MB after the last full GC; edits 13.1 GB; probe 175/215 |
| Tdef-1 | **T-def** shipped heap | 30.0 GiB | 46,529 created, 46,514 full | **OOM** `GC overhead limit exceeded` (Jetty selector first; IPC listener, idle scanner, lease and resource monitors died); **up, RPC dead**, 10 handlers; 25.05 GB live at the end | **k ≈ 46,515** (pred. [40,125, 58,768]); heap/file 528,388 B (1.002 R); 23,891 MB after the last full GC; end histogram: 1,488,6xx `XAttr`, `[B` 24.42 GB of 25.05 GB live; edits 24.5 GB; probe 252/257 (calls hung, few iterations) |
| Tdef-2 | T-def | 30.0 GiB | 46,529 created, 46,513 full | **OOM** `GC overhead limit exceeded`; `Exception while edit logging` and `Bug in read selector!` logged `Exiting with status 1`, but the process had not finished exiting 4 min later (stopped by the harness); 3 handlers alive | **k ≈ 46,514**; heap/file 528,376 B; 23,892 MB after the last full GC; `XAttr` 1,488,673, `XAttrFeature` 46,530 at the end; probe 261/266 |
| Tdef-3 | T-def | 30.0 GiB | 46,527 created, 46,511 full | **OOM** `GC overhead limit exceeded`; `Bug in read selector!` logged; **up, RPC dead**, 5 handlers | **k ≈ 46,512**; heap/file 528,436 B; 23,891 MB; probe 272/277 |
| AQ-1 | **AQ** `max.objects` = 1,000,000, name quota 100,000 and space quota 1 GiB on `/user/mallory` | 2 GiB | 3,443 created, 3,428 full | **OOM** `Java heap space` (Jetty first, handlers); **up, RPC dead**, 8 handlers | **k = 3,433** (dump 109,851 values, all via `XAttr`; in the T-2G band); `FilesTotal` max **3,448 of 1,000,000 (0.34 %)**, names ≈ 3,450 of 100,000 (3.5 %), space consumed **0 B of 1 GiB**; heap/file 521,560 B (0.989 R); every count and quota far below its limit while the heap was full |
| I2-1 | **I2** diagnostic 512 MiB xattr-byte budget (patched build) | 2 GiB | 5,000 created and closed; **32,767** attacker `setXAttr` accepted, **127,233 rejected** (`diagnostic: xattr byte budget exceeded`) | **none** | 1,018 files full + 1 partial (the probe's 10-byte xattr took the 32,768th slot); heap 584.2 MB at the end (pred. B + 1,024 R + 4,000 × 100 B ≈ B + 517 MiB = 595 MB); probe 663/663 incl. its REPLACE (delta 0) |
| I3-1 | **I3** `dfs.namenode.xattrs.enabled` = false | 2 GiB | 5,000 created; **160,000 `setXAttr` rejected** (`Support for XAttrs has been disabled`) | **none** | heap 44.4 MB at the end (≈ B + 5,000 × 100 B); cost: the victim's `setXAttr` **0/663** (xattrs unavailable to everyone), its other operations 663/663 |
| AS-1 | **AS** snapshots (admin `allowSnapshot`) | 2 GiB | 256 files filled, then rounds of `createSnapshot` + 8,192 REPLACE calls; delete + re-fill after round 5 | **OOM** `GC overhead limit exceeded` in round **11** (IPC handler on `setXAttr`, caught; `Bug in read selector!` → **exited**) | histogram total after fill 178.7 MB, then **+135.4 MB per round** (r1 314.0 … r5 855.7 MB; r6 1,126.5 … r10 1,666.6 MB) with 257–513 `INodeFile` and ≤ 11 snapshots; `SnapshotCopy` +256 per round; the delete after round 5 freed **nothing** (855.7 → 855.7 MB), the re-fill added 135.5 MB; dump: 103,417 values, 2,725 `XAttrFeature` held by `INodeFileAttributes$SnapshotCopy` (`FileDiff`), 513 by live inodes |
| RSE-1 | **RS-E** restart from edits | 2 GiB | k_s = 3,223 files full; heap 1,746 MB (histogram), 1,650 MB after full GC; NameNode stopped 105 s after the format; restart at 2 GiB | **OOM during edit replay**: `FSEditLogLoader: Encountered exception on operation SetXAttrOp` → `GC overhead limit exceeded` (`FSDirXAttrOp.setINodeXAttrs:350` ← `unprotectedSetXAttrs`) → `Failed to start namenode` → **exit 1**, 25 s after the restart | outcome **S2 at the first restart**; dump at the failure: 98,781 values (3,087 of 3,223 files replayed), all via `XAttr`; the resume phase and the second restart did not run |
| RSI-1 | **RS-I** restart from an fsimage | 2 GiB | k_s = 3,223 full; `saveNamespace` (fsimage of txid 109,752); restart at 2 GiB | **OOM during image load**: `ByteString.toByteArray` ← `FSImageFormatPBINode$Loader.loadXAttrs(FSImageFormatPBINode.java:125)` ← `loadINodeFile(:556)` → `Failed to start namenode` → **exit 1**, 13 s after the restart | S2 again; dump: 99,357 values (3,105 of 3,223 inodes loaded); resume not run |

**Per-file slope (U vs K).** Across all T runs and AQ the heap grows by **521,560–528,436 B per filled file** (0.989–1.002
R; R = 527,416 B predicted from object sizes), from 2 GiB to 30 GiB; the dumps at 2 and 4 GiB hold exactly 32 `byte[16381]`
per filled file, each reached only through `XAttr` ← `RegularImmutableList` ← `XAttrFeature` ← `INodeFile.features`
(plus ≤ 32 transient protobuf copies). At the endpoint the values are 83.5 % of the 2 GiB heap (109,297 × 16,400 B =
1.79 GB) and 83.6 % of the 4 GiB heap. What the controls count: 32 xattrs per file (the limit), 16,384 B per xattr (the
limit), +1 `FilesTotal` per file, 1 name and 0 B of space quota per file (AQ: 0.34 % of the object cap, 3.5 % of the name
quota and 0 % of the space quota at the OOM). `OP_SET_XATTR` count in `oev` = accepted `setXAttr` calls in every run.

### 3.2 Deviations from the design and notes

1. **Stopping rule (A3).** In T-2G-3 the NameNode stayed up after its first OOM and the attacker's calls each waited
   the 600 s client timeout; the harness watchdog counted timed-out calls, so the run would have run ≈ 50 min. From
   T-2G-3 on (by hand) and CA-1 on (harness) the attack ended 15 min after the last *successful* call and the hold was cut
   to end at that point too. T-2G-1/2 were not affected (NameNode exited).
2. **The first logged OOM was often in Jetty**, serving the sampler's 1 s `/jmx` requests (T-2G-1, T-2G-3, T-8G,
   T-16G, T-def, AQ), with IPC handlers on `setXAttr` within the same second or next (T-2G-2 and T-4G: a handler first,
   at the predicted `PBHelperClient.convertXAttr` / `FSDirXAttrOp` sites). With all allocations small, the first OOM
   lands in whichever thread allocates (§2.1 step 9); the sampler is an instrument, so these are row **O2** readings
   with D1 holding the heap. A run without the HTTP sampler was not made.
3. **Terminal state.** The NameNode exited in 5 of the 11 OOM runs (T-2G-1/2, T-8G, T-16G, AS:
   `Exception while edit logging` or `Bug in read selector!` → `terminate(1)`). In the others (T-2G-3, T-4G, AQ, T-def
   ×3) it stayed up while the threads that serve RPC (IPC listener, Socket Reader) or the edit log died of uncaught OOMs
   (row **O3**): no client call was answered afterwards. In Tdef-2 `terminate(1)` was logged but the JVM had not exited
   4 min later. The design predicted that a NameNode that stays up would keep serving the probe's small calls (≥ 95 %);
   that did not happen in any run — the loss of service is complete in both terminal states.
4. **Restart arms (RS-E, RS-I): S2 at the first restart.** The design predicted that the first restart at k_s = k₁ − 200
   would load with the heap at the pre-restart level and fail only at the second restart. Both NameNodes failed at the
   first restart: with 3,223 filled files (94 % of k₁; 1,650 MB after full GC, 81 % of the heap) the edit replay and the
   image loader need more transient headroom than 2 GiB leaves (OOM after 3,087 / 3,105 files were rebuilt). So a
   NameNode filled to 94 % of its OOM point cannot be restarted at the same heap from either edits or fsimage: a crash
   loop, recoverable only by raising the heap (or deleting the files from a NameNode started with more heap). The resume
   and second-restart steps did not run; the restart transient was not measured separately.
5. **AS: the delete after round 5 freed nothing** (predicted −128.8 MiB). Deleted files in a snapshotted directory are
   kept by the latest snapshot together with their current xattrs, so the delete released no value. The OOM came in
   round 11, inside the predicted j ∈ [9, 14] (+ 1 for the re-fill); per round +135.4 MB with a fixed live-file count
   (+ 256 `SnapshotCopy`), as predicted (128.8 MiB = 135.1 MB).
6. **k at large heaps** fell inside every predicted band, towards the lower half at 8 GiB–30 GiB; B grows with the heap
   (the `LightWeightGSet` tables: 470 MB at 30 GiB against the 40–100 MiB assumed in §2.4), which accounts for most of the
   distance from k_up. Row O1 (not O7).
7. **R0's edit size** is ≈ 16.0 KB per `OP_SET_XATTR`, as predicted (16.45 KB); the T-def runs wrote 24.5 GB of edits
   each, deleted after the run (`/mydata` never below 630 GB free).
8. **I2 build.** The diagnostic budget counts the probe's own 10-byte xattr, so the attacker got 32,767 of the 32,768
   slots. The unmodified build gave O1 in every T-2G run.
9. **Not run / not measured:** a T arm without the HTTP sampler (note 2); the RS arms' resume and second restart
   (note 4). Dumps: all analysed and deleted (`logs/deleted-dumps.txt`: R0 ×3, T2G-1..3 `a7d4ed14…`, `53d11e95…`,
   `d5851b4b…`, T4G-1 `594bb04e…`, AQ-1 `cb4d7011…`, AS-1 `25eb38a7…`, RSE-1 `ed6f533b…`, RSI-1 `b2c21bdd…`).

**Left on the node (`pc82`):** see §4 "Node state".

## 4. Conclusion (stage 2)

- **Verdict:** **true positive** ([`oom-agent-playbook.md`](../../../oom-agent-playbook.md)).
- **Protocol status (detail):** `verified-OOM · deployment`. V1: T-2G 3/3 (k = 3,416, 3,416, 3,429) and T-def 3/3 at the
  shipped 30.0 GiB heap (k ≈ 46,515, 46,514, 46,512); T-4G, T-8G, T-16G 1/1 each; every k inside its predicted band. V2:
  CA 3/3 (same 160,000 calls, frames and more edit bytes on 64 files: heap flat at B + 28 MB) and CB 3/3 (70 % of k₁:
  flat at B + 2,395 R, back to below B after the delete), no OOM. V3: heap slope 0.989–1.002 R per file and dump counts
  (exactly 32 `byte[16381]` per filled file, all held through `XAttrFeature`) against K: 32 xattrs and 16,384 B per xattr
  (both at their limits), `FilesTotal` +1, 1 name and 0 B of quota per file. V4: I1 (`dfs.namenode.max.objects` = 0.7 k₁ +
  existing objects) 3/3 no OOM, at the cost of refusing every user's new names once the cap is reached; supporting I2
  (512 MiB aggregate xattr-byte budget, diagnostic build) and I3 (xattrs off) no OOM. V5: the first errors with thread
  and stack in every run, plus dumps at 2 and 4 GiB with the values at 83.5 % of the heap through the claimed chain;
  GC logs and end histograms at 8–30 GiB. V6: every capacity constraint at its default in the T arms (`getconf.txt`). V7:
  2 GiB (ideal) up to the JVM-default heap (30.0 GiB), the largest budget, which still reaches the endpoint.
- **Reason:** under the default `simple` authentication, any user with a writable directory (its home here) may create
  files and set 32 `user.*` xattrs of up to 16,384 bytes on each. Both per-inode limits hold (K = C), but each value stays
  a separate `byte[]` in the inode's `XAttrFeature` for the inode's life (≈ 527 KB per file, ≈ 5,000× what a counted
  object costs), and nothing aggregates them: `setXAttr` calls no object check, `dfs.namenode.max.objects` is 0, and
  object caps and quotas count names and block bytes, never xattr bytes (AQ: OOM at 0.34 % of a 1,000,000-object cap
  and 0 B of a 1 GiB space quota). The NameNode heap therefore fills at one R per filled file, independent of request
  bytes or edit volume (CA) and released only with the inodes (CB), and the NameNode throws `OutOfMemoryError` at
  ≈ 3,420 files at 2 GiB and ≈ 46,500 files (1.49 M calls, 6–7 min of one 16-thread client) at the shipped 30 GiB heap. It then
  exits or stays up with RPC dead; either way every user of the file system loses service. The values persist in edits
  and fsimage: a NameNode filled to 94 % of its OOM point fails to restart at the same heap from either, so the state
  is a crash loop until the heap is raised. Snapshots of a directory (one admin step) multiply the bytes further with
  a fixed file count, and deletion then releases nothing (AS). Interpretation: convergence by multiplicity — per-inode
  limits sized for small metadata, multiplied by an inode count that no default bounds and that the existing count
  controls would not bound in bytes; a configuration-sizing gap, raised in HDFS-2006's design discussion and answered
  with per-inode limits only.
- **For retry:** not applicable.
- **Owner notes:** (a) the first OOM thread was often Jetty serving the harness sampler's `/jmx` requests (an
  instrument), with IPC handlers on `setXAttr` in the same second; T-2G-2 and T-4G had a handler first. Accepted as O2
  with the holder confirmed; a sampler-free T run was not made. (b) The direction label stays convergence · multiplicity
  (owner ruling of 2026-12-06, "C7 as designed"). (c) The restart arms fail at the first restart (S2), stronger than
  predicted; whether a restart at 2 GiB with fewer files (e.g. 0.7 k₁) succeeds was not measured. (d) The long-name
  variant on the same API is OC-265 (unchanged here).
- **Node state:** `pc82` after the last run (checked 2026-12-07 ≈ 02:25 MST): no process of ours (Hadoop daemon, harness JVM, `jhat`, driver); node lock `/mydata/s4/NODE-LOCK` and `/mydata/s4/DRIVER-C7.pid` removed; every heap dump deleted after analysis; name, data and edits directories deleted after each run (sizes and `oev` stats kept). `/mydata/jingsong-oom/C7/` holds **221 MB**: `runs/` (25 run folders with logs and call CSVs; the files over 20 MB — three T-def call logs and the I2/I3 NameNode logs — cut to their first 2 MB as `*.head`), `harness/`, `smoke1-harness-check/`, `batch.log`, `summary-all.jsonl`, `deleted-dumps.txt`. The distribution copies `hadoop/`, `hadoop-i2/` and the source copy `src-i2/` (≈ 2.6 GB) were deleted; they can be recreated from `/mydata/jingsong-s4/hadoop-base` plus `harness/i2-fsdirxattrop.diff`. C5's folder `/mydata/jingsong-oom/C5/` was not touched.
