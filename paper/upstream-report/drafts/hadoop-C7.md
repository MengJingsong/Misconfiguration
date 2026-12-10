# Hadoop C7 — NameNode: per-inode xattr limits hold, but nothing bounds `user.*` xattr bytes across inodes  (DRAFT, not sent)

## Notes for the owner (not part of the report)

- **Channel and address / JIRA project:** public Apache JIRA, project **HDFS**, `Bug`, from the account without the real
  name. Not a `security@` case: with Kerberos on, the trigger needs an authenticated principal with one writable directory
  (see P), so the "no credentials with security on" stop rule of `BRIEF-public-1b.md` does not apply.
- **Built from:** `paper/upstream-report/drafts/BRIEF.md`, `BRIEF-public-1b.md`; `paper/upstream-report/README.md` (§2, §3);
  `experiments/OOM-exp/hadoop/cases/_INDEX.md` (C7 row);
  `experiments/OOM-exp/hadoop/cases/XAttrFeature--user-xattrs-per-file-outside-counts-and-quotas/XAttrFeature--user-xattrs-per-file-outside-counts-and-quotas.md`
  (§1–§4) and its `amendments.md` (A1–A4); `experiments/OOM-exp/hadoop/stage3-jira-check/C7.md`;
  `experiments/OOM-exp/hadoop/stage3b-client-trigger/C7.md`; `experiments/OOM-exp/hadoop/kerberos/README.md`. There is
  no `C7-incidents.md` and no `kerberos/C7/` run. Every permalinked line and every quoted doc line was re-read in
  `systems/hadoop/source` (3.4.2).

### Vetting (BRIEF-public-1b step 1)

| Criterion | Finding | Evidence |
|---|---|---|
| **V. Verdict** | **true positive**, `verified-OOM · deployment`; V1–V7 met (§4 "Protocol status"). T-2G 3/3 (k = 3,416, 3,416, 3,429 files); T-4G/8G/16G 1/1 each (k = 6,840, ≈ 12,394, ≈ 24,825); T-def 3/3 at the JVM-default 30.0 GiB (k ≈ 46,515, 46,514, 46,512), all inside the predicted bands. Controls CA 0/3 (same 160,000 calls onto 64 files) and CB 0/3 (70 % of k₁, then delete). 25 runs; amendments A1–A4 change no arm or prediction. | case file §3.1, §4; `_INDEX.md` C7 row |
| **N. Novelty** | stage 3-a **`known-fixed (incomplete)` (partial)**, not `new`. **What the earlier fixes cover:** HDFS-2006 (merged 2.5.0, with HDFS-6258/6344/6377) answered the review question about "someone maliciously or accidentally bloating the NN memory footprint by writing huge data into xattrs" with *per-inode* limits: ≤ 32 user-visible xattrs per inode and ≤ 16,384 B name + value per xattr. HDFS-8900 (2.8.0) added the 32,768 B hard limit per xattr and `PACK_THRESHOLD` = 1,024 B (packs small values to save memory). All are in 3.4.2 and all hold in every run (K = C). **What they miss:** the sum over inodes. Nothing bounds `user.*` xattr bytes across files: `setXAttr` calls no object check and no quota; `dfs.namenode.max.objects` (off by default) and name/space quotas count names and block bytes, never xattr bytes; values > 1 KiB stay unpacked `byte[]`s (≈ 527 KB per filled file, ≈ 5,000× a counted object). In HDFS-2006 the many-files case was waved off as equal to "create more and more useless files"; AQ refutes that (OOM at 0.34 % of a 1,000,000-object cap and 0 B of a 1 GiB space quota). **Same defect?** No issue reports a NameNode OOM from xattr values or a missing aggregate bound (22 queries). HDFS-8900's review states the per-inode × inode-count product ("1TB memory … if there are only 1MB number Inodes") but calls it application misuse and fixes something else; 3-a flags it as arguably exact (owner flag 2). Trunk unchanged on all involved files. | `stage3-jira-check/C7.md` table, Reason, owner flags, "Upstream after 3.4.2"; case file §1.4 |
| **P. Privilege** | **alone · any user name** with one writable directory (its home), **run** under `simple` (claimed non-superuser, writing only in `/user/<name>`). **Kerberos (by code, not run):** nothing in the path depends on the auth method. After RPC authentication, `setXAttr` runs `checkXAttrSize`, `checkPermissionForApi` (`USER` namespace allowed for every caller, `XAttrPermissionFilter.java:70-76`), `checkXAttrChangeAccess` (WRITE on the inode, `FSDirXAttrOp.java:409-429`) and the per-inode count, against the authenticated user. No block token is involved (empty files allocate no block). So under Kerberos: **any authenticated principal with a writable directory, no grant, no group**. The `simple`-only WebHDFS `dr.who` route (given a 1777 `/tmp`, code only) closes under Kerberos (SPNEGO). | `stage3b-client-trigger/C7.md` threat walk, "`simple` auth vs Kerberos"; source as cited |
| **D. Documented bound** | **medium (per inode only).** `ExtendedAttributes.md:78`: "Administrators could potentially be interested in the options limiting the number of xattrs per inode and the size of xattrs, since xattrs increase the on-disk and in-memory space consumption of an inode." `hdfs-default.xml:3329-3345`: "Maximum number of extended attributes per inode." / "The maximum combined size of the name and value of an extended attribute in bytes." `hdfs-default.xml:1137-1142` (`dfs.namenode.max.objects`): "The maximum number of files, directories and blocks dfs supports." `HdfsQuotaAdminGuide.md:35`: "The host file system space used to save the file meta data is not counted against the quota." The docs present the per-inode limits as the memory control; none claims to bound the total, and quotas explicitly exclude metadata. | source docs as quoted; `stage3-jira-check/C7.md` "Documented: partly" |
| **F. Fix** | **I1** `dfs.namenode.max.objects` = 2,414 (0.7 k₁ + existing objects): **0/3 OOM**, but it refuses every user's new names (victim `mkdirs` 40–41/653 OK). **I2** diagnostic 512 MiB NameNode-wide xattr-byte budget in `FSDirXAttrOp.setXAttr`: **0/1 OOM**, heap 584 MB, the probe's same-size REPLACE kept working. **I3** xattrs off: 0/1 OOM, xattrs unavailable to all. No clean tested fix at 3/3; I2 is the suggestion (1 run, diagnostic build, no credit on delete). | case file §2.8, §3.1 I1/I2/I3 rows; `harness/i2-fsdirxattrop.diff` |
| **H. Heap** | **OOMs at the shipped default heap** (JVM default 30.0 GiB, no `HADOOP_HEAPSIZE_MAX`) 3/3, ≈ 46,500 files, 1.49 M calls, 6–7 min of one 16-thread client. The NameNode then exits (4 of 9 T runs) or stays up with RPC dead (5 of 9); service lost for every user in all OOM runs. Restart at the same heap fails from edits and from an fsimage (RS-E, RS-I, 1 run each, 2 GiB only). | case file §3.1 Tdef rows, §3.2 notes 3, 4; `_INDEX.md` |
| **B. By-design risk** | **medium–high.** HDFS-2006's design review consciously accepted the aggregate ("the same malicious user can create more and more useless files and make NN memory filled") and HDFS-8900 called large user xattrs a misuse; developers may answer "works as designed / set quotas or `max.objects`". Answers in the data: each filled file costs ≈ 5,000× a counted object, invisible to every existing count and quota even when configured (AQ); the only shipped knob that stops it (I1) blocks all users; the state survives restart (crash loop at the same heap). Still a design-level gap, not a code bug, so a fix needs a new aggregate limit. | `stage3-jira-check/C7.md` Reason and owner flag 1; case file §3.1 AQ, I1, RS rows |

**Verdict: SECOND WAVE** — strong evidence (OOM at the shipped heap 3/3, crash loop on restart, any ordinary user),
but it is `known-fixed (incomplete)` rather than `new`, the aggregate was knowingly accepted in HDFS-2006's design
review (high by-design risk), and no clean fix was tested 3/3; it fits the first public wave only if the owner wants
one "the per-inode limit is not enough" report.

- **Claims to double-check before sending:**
  - R ≈ 527 KB per file (predicted 527,416 B; measured 521,560–528,436 B); 32 × `byte[16381]` per file in the dumps,
    held via `XAttr` ← `XAttrFeature` ← `INodeFile` — case file §3.1 "Per-file slope", R0 row.
  - k at 2 GiB 3,416/3,416/3,429; at 30.0 GiB ≈ 46,515/46,514/46,512; 1.49 M calls, 6–7 min — §3.1, §4 Reason.
  - Terminal state: exit 4 of 9 T runs (T-2G-1/2, T-8G, T-16G), up with RPC dead 5 of 9 (T-2G-3, T-4G, T-def ×3); §3.2
    note 3 counts "5 of 11 OOM runs" exited because it includes AS (and AQ in the stayed-up group). The draft says
    "exits or stays up with RPC handling dead" without counts.
  - AQ (1 run): `FilesTotal` 3,448 of 1,000,000 (0.34 %), space consumed 0 B of 1 GiB at the OOM — §3.1 AQ row.
  - CA 0/3: 160,000 identical calls onto 64 files, heap flat at ≈ 81 MB — §3.1 CA rows.
  - I2: 1 run, diagnostic patch; 32,767 attacker `setXAttr` accepted, 127,233 rejected, no OOM — §3.1 I2 row.
  - RS-E / RS-I: 1 run each, 2 GiB, 3,223 files (94 % of k₁) → OOM during load, exit 1 — §3.1, §3.2 note 4.
  - The Kerberos sentence is **code reading only** (no `kerberos/C7/`).
  - Machine (40 cores, 125.8 GiB, Ubuntu 22.04, OpenJDK 1.8.0_514, Parallel GC) — §3 "Environment".
- **Open questions for the owner:**
  1. **Verdict.** SECOND WAVE as above, or send now as the one "per-inode limit, unbounded total" report? It is the
     clearest OOM-at-default-heap case among the Hadoop "any user name" ones, but the HDFS-2006 quote invites "by design".
  2. **Novelty label.** 3-a owner flags open: HDFS-8900 arguably *exact*; if both issues are read as design remarks, the
     label is `new`. The draft links HDFS-2006 and HDFS-8900 and says what they cover and miss, which works under either.
  3. **Kerberos.** Not run; the draft states the Kerberos reach as code reading. Run a Kerberos arm first (the kit in
     `experiments/OOM-exp/hadoop/kerberos/` was deleted from its node on 2026-12-09 and would need a rebuild)?
  4. **WebHDFS `dr.who` route** (unauthenticated under `simple` given a 1777 `/tmp`, code only) is left out of the public
     text, as in the U4 draft. Keep it out?
  5. **Restart claim** rests on 1 run each at 2 GiB with 94 % of k₁; the draft says "in our runs at 2 GiB". Keep it?
  6. **Snapshot amplifier (AS, needs an admin `allowSnapshot`)** is left out of the body for length. Add one sentence?
- **Attachments to prepare (private reports only):** none (public JIRA; on request the owner could share scrubbed copies
  of `harness/XAttrFill.java` and `harness/NnProbe.java` from the case folder, not `run.sh` / `batch.sh`).

---

**Project:** HDFS
**Issue type:** Bug
**Component/s:** namenode
**Affects Version/s:** 3.4.2
**Suggested priority:** Major
**Links:** relates to HDFS-2006, HDFS-8900

**Summary:** NameNode: `user.*` xattr values are bounded per inode only; no count, quota or limit bounds their total, so one
user's xattrs exhaust the NameNode heap

**Description:**

`dfs.namenode.fs-limits.max-xattrs-per-inode` and `dfs.namenode.fs-limits.max-xattr-size` are documented as the options
to limit xattrs "since xattrs increase the on-disk and in-memory space consumption of an inode", but they bound one inode
only; the total of xattr bytes across inodes is not bounded by them or by any other limit (`dfs.namenode.max.objects` and
quotas count names and block bytes, not xattr bytes), so a client with an ordinary user account and a writable
directory can make the NameNode run out of heap.

*Environment.* Hadoop 3.4.2, unmodified; one NameNode and one DataNode on a 40-core, 125 GiB Linux node, OpenJDK 8,
default Parallel GC. Every capacity setting at its shipped default. `simple` authentication; by code the same path
applies under Kerberos to any authenticated user with a writable directory (not run). NameNode heap 2, 4, 8, 16 GiB and
the JVM default (30.0 GiB).

*Reproduction.* One non-superuser creates empty files in its home directory and sets 32 `user.*` xattrs of 16,384
bytes (name + value) on each, i.e. exactly at both limits. Each file keeps ≈ 527 KB of heap (32 unpacked value arrays
in its `XAttrFeature`), about 5,000× what a plain inode costs. The NameNode throws `OutOfMemoryError` at ≈ 3,420 files
(3/3) at 2 GiB and at ≈ 46,500 files (3/3, ≈ 1.5 M calls, 6–7 minutes) at the 30 GiB default heap, then exits or stays
up with RPC handling dead; every user loses service. In our runs at 2 GiB the NameNode then failed to restart at the
same heap, from the edits or from an fsimage. With `max.objects` = 1,000,000 and a 1 GiB space quota set, it still
failed at 0.34 % of the object cap and 0 bytes of quota used. Controls: the same 160,000 calls spread over 64 files, and
70 % of the files: no OOM (3/3 each).

*Root cause.*
- Size, namespace, permission and per-inode count checks only, no aggregate: https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirXAttrOp.java#L73-L95
- Per-inode count limit: https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSDirXAttrOp.java#L383-L386
- Values above 1 KiB kept as separate arrays for the inode's life: https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/XAttrFeature.java#L35-L67
- The object limit counts inodes and blocks only (called from create/mkdir/symlink): https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/FSNamesystem.java#L5394-L5399

*Suggested fix.* A NameNode-wide budget on stored xattr bytes, checked in `setXAttr`: a diagnostic patch with a
512 MiB budget prevented the OOM, and ordinary small xattrs kept working (1 run). Counting xattr bytes against quotas
would also help (untested). Setting `max.objects` low enough stops it too, but refuses every user's new files.

*Related.* HDFS-2006 raised NameNode memory bloat by xattrs in its design review and added the per-inode limits; the
many-files case was considered equal to creating plain files, which it is not (≈ 5,000× per inode, invisible to counts
and quotas). HDFS-8900 added the 32 KiB hard limit and packing of values up to 1 KiB; it bounds one xattr, not the total.

A reproduction program is available on request.
