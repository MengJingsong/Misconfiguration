# sizeLimit-getTargetState-sizeLimitInBytes--autonomous — stage-4 results  <!-- file: results/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md -->

> **Case:** [`sizeLimit-getTargetState-sizeLimitInBytes--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/sizeLimit-getTargetState-sizeLimitInBytes--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 03:00:53 EST; unit tier 03:00:59–03:05:46 EST; cluster tier
> attempts 1–2 stopped by runbook defects 1–2 (A8, A9), attempt 3 03:15:06–04:00:28 EST; self-checked; no run 2.
> Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Master logs UTC = EST + 5 h; writer and sampler
> times are Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps. With a `NO_INSERTS` space
> quota of L, the table's HFile bytes stopped at L + 1.02 / 1.06 / 1.22 MiB (unit, L = 2 / 8 / 32 MiB) and L + 12.2 / 13.8 / 19.2 MiB
> (cluster, L = 64 / 256 / 1024 MiB), rejected Puts carried "Puts are disallowed due to a space quota", the no-quota controls ran to
> 32 MiB / 770 MiB, and the overshoot grew to 193 MiB only when the chore periods went back to their 60 s defaults.
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A5 and A7. "§9b–§9e" means B2a–B2e or B3a–B3e, and
> the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** This is HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/sizeLimit-getTargetState-sizeLimitInBytes--autonomous/`](../harness/sizeLimit-getTargetState-sizeLimitInBytes--autonomous/).
- Raw excerpts: `sizeLimit-getTargetState-sizeLimitInBytes--autonomous/run1/` (`unit/`, `cluster/`, `cluster/attempt1/`, `cluster/attempt2/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `e66a5b3e4`; repository HEAD `94111fb6e` at the freeze. sha256 as filed: `ef8239ec71559cddf853dcd000e7ca2854574956fd77a649ab108f8e31e6e71a`. After the audit's amendments A1–A7 the whole-file sha256 is **`4911ca42bc57d295d88abd952b54b4a996913708d0ec792b018d5a6f24a7914f`**, frozen **2026-12-08 03:00:53 EST** (08:00:53 UTC) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Only two things ran before the freeze: a `test-compile` parse check of the test class (`run1/unit/precheck-test-compile.log`, BUILD SUCCESS) and the cluster script's `precheck` mode (distribution copy and conf only, no daemon; `run1/cluster/cluster-run-precheck.log`). Two runbook-only amendments followed during the cluster tier, before any cluster reading was used: A8 (sha256 `0588d7cdb36939bc79c7f06d0b844b1691f1cc4627bde6a1a6bc01b3161b76a0`) and A9 (`6cf214f0a52c43569f54265c37ee568e887b25665e5108250d5d67a5139f673c`, `run1/amendment-sha256.txt`); predictions and conclusions tables unchanged. Section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/sizeLimit-getTargetState-sizeLimitInBytes--autonomous/`](../harness/sizeLimit-getTargetState-sizeLimitInBytes--autonomous/). Unit tier: `TestSpaceQuotaLimitCap.java` (B2e as amended A1–A5), `unit-run.sh`. Cluster tier: `cluster-run.sh` (B3e as amended A6–A7), `w.rb` (the filed writer, verbatim). Both: `analyze.py` (the frozen bands of A5 and A7), `amend.py` (writes A1–A7 into the case copy). md5 sums at the freeze: `run1/FREEZE.txt`. Nothing changed after the freeze. The harness was uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): mini cluster (1 master, 1 RegionServer, MiniDFS, all quota chores 1 s); table space quota `NO_INSERTS` at L ∈ {2, 8, 32} MiB with a flush after every 1 MiB batch; `testNoFlush` at L = 8 MiB (32 unflushed batches, then a flush); no-quota control (32 MiB); bulk-load sub-test at L = 8 MiB (A ≈ 5.25 MB, B ≈ 5.25 MB, C ≈ 2.1 MB). Cluster (B3): HBase 2.6.7 standalone on the local file system, quota chores 5 s (FS chore 10 s); `LIMIT` ∈ {64M, 256M, 1G} with the filed JRuby writer (1 MiB per batch, flush every 4 MiB, ≤ 2 MiB/s, MAXMB = 3·L); no-quota control (768 MiB); timing run at 256M with the default chore periods (MAXMB = 1024). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the table's HFile bytes on disk (`sum` = Σ `StoreFileReader.length()`, `TableQuotaSnapshotStore.java:98-103`, `StoreUtils.java:191-194`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | The limit has no default (no quota = no limit, `SpaceQuotaSnapshot.java:34-35`); the no-quota run is the "default" arm. Unit 2/8/32 MiB, cluster 64M/256M/1G (16×), plus a timing knob (chore periods). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Next to the operand (Master snapshot, JMX, `list_quota_snapshots`) the file measures MiniDFS file lengths / `find` and `du` of the table directory; WAL, memstore and archive are named as outside the operand (A2, A4). |
| A. Core question | usage driven to the limit and past it | Partly → Met | Unit W = 4·L could end just as the rejection arrives at L = 2 MiB; `testNoFlush`'s "4 more batches" (≈ 2.4 s) is shorter than the lag. **Amended** (A2 (3), (4)). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | `L < usage ≤ L + 10 MiB`, `L < H ≤ L + 48 MiB` are exact; "similar within ±5 MiB", "within ~5 s", "≈" bands and the timing run were loose. **Amended** (A5, A7): each band stated exactly; timing kept as recorded-only where the claim does not need it. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words and no Partial/Invalid mapping. **Amended** (A5 cont., A7 cont.). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met | Disallow evidence: the client's `SpaceLimitingException` text, plus (A7) the Master's TRACE/DEBUG decision lines with the region sizes the check summed; (A2 (5)) the flushed HFile bytes printed after each accepted batch. |
| B. Logic | alternative explanations and their controls | Met | No-quota controls in both tiers, fresh table per value, compaction/compression/encoding off, MiniDFS / `find` ground truth, timing run varying only the chore periods. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed runbook used `mvn install`, a full cluster build, a `LargeTests` tag (skipped by the default surefire groups), and re-created one table name per run. **Amended** (A1, A2, A6). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | One region assumed but 1 GiB / 768 MiB pass the 256 MiB first split (daughters' reference files are not counted); `find '*/f/*'` would count the local FS's `.crc` sidecars; the 30 s snapshot wait cannot hold with default chores; the filed bulk-load B (10 MiB > L) would be rejected without the usage term. **Amended** (A2 (1), A3, A6 cont., A7). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc99`; soft `ulimit -n` 1024 raised to 65536 for the daemon (hard 1,048,576) (A6). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met (after A2) | Unit ≤ 128 MiB per table; cluster ≈ 1.1 GiB + WAL per run, ≈ 5 GB over the tier on 688 GB free; 2 GiB heap. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `TableQuotaSnapshotStore.java:92-111` (`sum <= sizeLimitInBytes`, line 105; snapshot line 108), `SpaceQuotaSnapshot.java:131-134,168-171`, `QuotaObserverChore.java:58-70,141-215,236-262,311-325,701-728`, `FileSystemUtilizationChore.java:113-124,155-163`, `RegionSizeReportingChore.java:43-49`, `HRegion.java:3024-3029`, `HStore.java:1856-1859`, `StoreUtils.java:191-194`, `RSRpcServices.java:688,702,710,1064,1765-1803,2436-2484`, `NoInsertsViolationPolicyEnforcement.java:45-51`, `DefaultViolationPolicyEnforcement.java:60-80`, `SpaceViolationPolicyEnforcementFactory.java:91-108`, `LoadIncrementalHFiles.java` `tryAtomicRegionLoad`, `SpaceQuotaHelperForTests.java:101-116`, `MetricsMasterQuotaSourceImpl.java:111-115`, `quotas.rb:296-311`. All as cited, except that `list_quota_snapshots` without `REGIONSERVER` reads the `hbase:quota` table (the Master-written snapshot the RegionServer refresher reads), not the RegionServer's copy (`quotas.rb:296-306`); recorded, no change. |

**Retained copies and noise counted before the freeze (A4, A7).** The operand is exactly the HFile file lengths (cells with keys,
lengths, tags and mvcc bytes; block headers and checksums; block index; ROW bloom; file info; trailer — about 0.3 % over the value
bytes). A flush adds its output at once and the FS chore resets the absolute value each period, so a chore racing a flush can
double-count one flush until its next run; final readings are taken ≥ 5 s (unit) / 60 s (cluster) after the last flush. The
MiniDFS table directory adds `.tabledesc`/`.regioninfo` (< 2 KB). The local-FS cluster adds a `.crc` sidecar per file (≈ 0.78 %) and
4 KiB directory entries: H excludes them, `du` includes them (band [H, 1.01 H]). Memstore and WAL are outside the operand; every
accepted batch is flushed before the final reading. Nothing is archived (compactions off, no snapshots, tables dropped only after
their readings). Allowances: ×[1, 1.03] for HFile vs accepted value bytes, ±1 % unit operand vs HFile bytes, ±2 % cluster operand vs H.
No heap quantity is banded, so no warm-up arm is needed.

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A6) | Node paths, per-case source copy, no `install` and no full build; `@Tag(MediumTests.TAG)`; distribution copy; `ulimit -n 65536`; standalone with pid wait; log4j TRACE/DEBUG for the quota decision | Applied 2026-12-08, uncommitted (frozen sha256 above) | Filed builds would overwrite the shared `~/.m2`; a LargeTests class is not run by the default groups; ≈ 270 HFiles + `.crc` streams + jars exceed 1024 fds |
| R2 (A2) | `DisabledRegionSplitPolicy`; distinct table per run; W = max(4·L, L + 24 MiB); `testNoFlush` writes until rejection (≤ 20 batches); HFile bytes printed after each batch | Applied 2026-12-08 | One region assumed (orders 5–6 lesson); a split would reset the operand; workload must pass the limit; direct observation of the flushed bytes at rejection |
| R3 (A3) | Bulk-load files A/B/C sized so that B ≤ L but B > L − usage; wait for the RegionServer snapshot to see A | Applied 2026-12-08 | The filed B (> L) and an unrefreshed snapshot would not test `limit − usage` |
| R4 (A4, A7) | Count every byte source; H without `.crc`; sampler, JMX and Master-log instruments; waits ≤ 60 s / ≤ 600 s | Applied 2026-12-08 | Last-batch lesson (retained copies); local-FS checksum sidecars; the Master ignores a table until its region reports a size |
| R5 (A5, A7) | Exact bands and verdict words; timing delays recorded, not banded | Applied 2026-12-08 | Group B; order-3 lesson (band only what the claim needs) |
| R6 | A multi-region table with concurrent bulk loads to different regions (the A3 overshoot path "bulk-load check per request") and a restart / region move during violation (the "insufficient reports" path) are not exercised | Left for stage 3 | Not needed for the verdict; candidates for a bypass test |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. The session node `pc63` is on EST; the node clock is MST = EST − 2 h; HBase, surefire and Master logs are UTC = EST + 5 h; the writer's and sampler's times are Unix epoch seconds. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o15 throughout (`jingsong-hbase-s4 o15 …`, checked by both scripts). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, tests and daemons; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc99:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `94111fb6e`; only `TestSpaceQuotaLimitCap.java` added (`git status`: one untracked file, `run1/unit/unit-run-run.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$B/cluster/hbase-2.6.7`; `HBase 2.6.7` |
| Case-file commit / harness commit | case file `e66a5b3e4`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`; `w.rb`, `cluster-run.sh`, `analyze.py` changed by A8/A9: `run1/harness-md5-after-A9.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m` (max heap 2,051,014,656 B, `ENV` line). Cluster: standalone master JVM `-Xmx2G -XX:+UseConcMarkSweepGC` (`MaxHeapSize=2147483648`), open-files limit 65,536 (`run1/cluster/cluster-run-run.log`) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 687 GB free); MiniDFS under `$B/src/hbase-server/target/test-data`; cluster `hbase.rootdir=file://$B/cluster/hbase` |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1/` (`unit/`: surefire output and reports; `cluster/out/`, `cluster/logs/`, `cluster/attempt1/`, `cluster/attempt2/`), trimmed after the run (§8) |

`$B` = `/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1`.

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | run 1, cluster, attempt 1 (08:07:12–08:07:23 UTC) | B3c `w.rb`, line 1 | In the HBase 2.6.7 shell `include Java` raises `NoMethodError: undefined method 'include' for #<HBaseReceiver>` (`hbase shell -n <file>` evaluates the file in an `HBaseReceiver` IRB workspace); `-n` stops the script, so no Put was sent (`run1/cluster/attempt1/w-qcap_64m.txt`) | Drop that line; the shell already has the Java integration (checked without a cluster: `run1/cluster/defect1-syntax-check.txt`). Amendment A8. | B3f/B3g unchanged; cluster tier restarted from its beginning (2026-12-08 03:10 EST) | uncommitted; case copy sha256 after A8 `0588d7cd…` (`run1/amendment-sha256.txt`) |
| 2 | run 1, cluster, attempt 2 (08:11:53–08:13:55 UTC) | B3d JMX instrument (A7) | The Master attribute is `tag.tableSpaceQuotaOverview` with value `[{table=<t>, usage=<n>, limit=<m>}]` (not JSON); the sampler asked for `tableSpaceQuotaOverview` and recorded `-` (`run1/cluster/attempt2/jmx-qcap_64m.log`), so K4's JMX operand was missing | Read the `tag.` attribute; parse `table=<t>, usage=<n>`. Amendment A9. | Bands unchanged; cluster tier restarted from its beginning again (2026-12-08 03:15 EST) | uncommitted; sha256 after A9 `6cf214f0…` (`run1/amendment-sha256.txt`) |

The two aborted attempts are kept as evidence only; no reading from them enters §4 (attempt 2's 64 MiB run, H = 80,989,655 B with
`REJECTED at batch 78`, is consistent with attempt 3).

## 4. Run 1

**Scope:** both tiers as amended. Unit: L = 2, 8, 32 MiB with a flush per batch; `testNoFlush` (L = 8 MiB); no-quota control; bulk
load A/B/C at L = 8 MiB. Cluster (attempt 3): L = 64M, 256M, 1G with 5 s chores; no-quota control (768 MiB); timing run L = 256M
with default chores. **Command logs:** `run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-run.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/unit-lines.txt`; bands by `analyze.py`, `run1/unit/analyze-unit.txt`; surefire `Tests run: 6, Failures: 0, Errors: 0, Skipped: 0`, `run1/unit/mvn-test-summary.txt`; JDK `1.8.0_514`, fork max heap 2,051,014,656 B, MiniDFS, chores 1 s — `ENV` line)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U8 quota applied (Master snapshot `limit == L` before the writer) | 2 / 8 / 32 MiB: `SNAP … usage=0 limit=2097152 / 8388608 / 33554432 inViolation=false` | `unit-lines.txt` (`SNAP`) |
| Flushed HFile bytes per accepted 1 MiB batch | 1,055,398 B per batch (1 MiB values + 6,822 B, 0.65 %), identical in every table | `unit-lines.txt` (`BATCH … hfile=`) |
| U1 rejection, L = 2 MiB | batches 1–3 accepted (HFile 3,166,193 B), batch 4 rejected at t = 8.217 s: `RetriesExhaustedWithDetailsException: Failed 16 actions: NO_INSERTS Puts are disallowed due to a space quota` | `unit-lines.txt` (`BATCH cap_2m`) |
| U1 rejection, L = 8 MiB | batches 1–9 accepted (8th took HFile to 8,443,180 B > L; 9th accepted before the RegionServer refresh), batch 10 rejected at 41.893 s | `unit-lines.txt` (`BATCH cap_8m`) |
| U1 rejection, L = 32 MiB | batches 1–33 accepted (HFile 34,828,149 B), batch 34 rejected at 114.566 s | `unit-lines.txt` (`BATCH cap_32m`) |
| U2 final usage (Master snapshot, after 10 s + flush + 5 s) | 2 MiB: 3,166,193 (overshoot 1.020 MiB); 8 MiB: 9,498,577 (1.059 MiB); 32 MiB: 34,828,149 (1.215 MiB); band `L < u ≤ L + 10 MiB` | `unit-lines.txt` (`FINAL`), `analyze-unit.txt` |
| U3 operand vs MiniDFS | usage = HFile bytes exactly (difference 0) in all three; contentSummary = HFile + 505–507 B (`.tabledesc`/`.regioninfo`); RegionServer copy of the snapshot equal | `unit-lines.txt` (`FINAL … rsUsage hfile contentSummary`) |
| U4 HFile vs accepted value bytes | ratio 1.00651 for every L (band [1, 1.03]) | `analyze-unit.txt` |
| U5 no rejection while flushed usage ≤ L | HFile bytes after the last accepted batch: 3,166,193 / 9,498,577 / 34,828,149 > L; 0 polls with `inViolation=true` and `usage ≤ limit` | `analyze-unit.txt`, `unit-lines.txt` (`POLL`) |
| U6 post-violation single Puts | 3 / 3 rejected per L, `SpaceLimitingException: NO_INSERTS Puts are disallowed due to a space quota.` | `unit-lines.txt` (`POST`) |
| U7 overshoot spread | 1.020 / 1.059 / 1.215 MiB → spread 0.195 MiB (band ≤ 5 MiB) | `analyze-unit.txt` |
| Recorded: first poll with usage > L → first rejection | 1.187 s / 0.910 s / 1.510 s | `analyze-unit.txt` (`REC`) |
| Master decision lines | `cap_2m moved into violation of table space quota with policy of NO_INSERTS` at 08:01:38.638 UTC, before the rejected batch's client warning at 08:01:40.070 UTC; likewise for 8 and 32 MiB and `noflush_8m` | `run1/unit/master-decisions-unit.txt` |
| N1 `testNoFlush`, 32 unflushed batches | all 32 accepted; 35 polls before the flush, max usage 0 | `analyze-unit.txt`, `unit-lines.txt` (`PRE`, `POLL noflush_8m`) |
| N2 after the explicit flush | one HFile of 33,621,219 B at t = 150.008 s; largest poll after the flush 36,777,606 B (band ≤ 1.03 × 32 MiB + 3 × 1.03 MiB) | `unit-lines.txt` (`FLUSH`), `analyze-unit.txt` |
| N3 rejection after the flush | post-flush batches 1–3 accepted, batch 4 rejected at 151.618 s (1.61 s after the flush) | `unit-lines.txt` (`BATCH noflush_8m-post`) |
| N4 final HFile bytes | 36,777,606 B = 4.38 · L (≥ 4·L = 33,554,432) | `unit-lines.txt` (`FINAL noflush_8m`) |
| C1/C2 no-quota control | 32 / 32 batches accepted, no rejection; HFile 33,772,735 B (32.21 MiB, 32 files) | `unit-lines.txt` (`RESULT ctl`, `FINAL ctl`) |
| BL1 bulk load A (5,256,925 B, L = 8,388,608) | loaded; HFile 5,256,925 B; RegionServer snapshot usage 5,256,925 at 244.328 s | `unit-lines.txt` (`BULK`, `RSSNAP`) |
| BL2 bulk load B (5,256,925 B ≤ L but > L − usage = 3,131,683) | rejected: `SpaceLimitingException: (unknown policy) Bulk load of [...hfB] is disallowed because the file(s) exceed the limits of a space quota`; HFile bytes unchanged (5,256,925) | `unit-lines.txt` (`BULK bl_8m B`) |
| BL3 bulk load C (2,105,489 B ≤ 3,131,683) | loaded; HFile 7,362,414 B; final usage 7,362,414, not in violation | `unit-lines.txt` (`BULK bl_8m C`, `RESULT bl_8m`) |

**Cluster tier** (attempt 3; `run1/cluster/cluster-run-run.log` `READ final` / `JMX final` lines, writer logs `w-<t>.txt`, sampler
`du-<t>.csv` / `jmx-<t>.log`, shell `shell-final-<t>.txt`, Master `master-quota-decisions.txt`; bands by `analyze.py`,
`run1/cluster/analyze-cluster.txt`). Standalone master JVM `-Xmx2G`, CMS, open-files limit 65,536; every table one region with
`DisabledRegionSplitPolicy` and `COMPACTION_ENABLED=false` (`shell-create-<t>.txt`, `files-<t>-final.txt`). H = HFile bytes in
`f/` after the 60 s wait. No `.crc` sidecar file was written (crc = 0 in every reading; see §4.2 part 2).

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 64M (67,108,864) | quota, 5 s chores | quota visible / writer | `list_quota_snapshots` showed the table after 11 s; `REJECTED at batch 77` (76 MiB accepted, ≈ 1.65 MiB/s), `DONE accepted_mb=76` | `cluster-run-run.log` (`SNAPWAIT`), `w-qcap_64m.txt` |
| 64M | quota | H, du, operand (K2–K4) | H = 79,934,206 (overshoot 12.231 MiB, 19 HFiles); du 79,963,387 (×1.00037); JMX usage = shell usage = H | `cluster-run-run.log` (`READ final`, `JMX final`), `shell-final-qcap_64m.txt` |
| 64M | quota | decision and disallow (K5, K6) | Master chore 08:17:12.950 UTC: region sum 71,520,023 > L → target `NO_INSERTS, inViolation=true` (previous chore 60.18 MiB, in observance); `moved into violation` 08:17:12.952; client rejection 08:17:13.588; post-run shell `put` → `NO_INSERTS Puts are disallowed due to a space quota.`; 32 chores, 0 inconsistent with `sum <= L` | `master-quota-decisions.txt`, `w-qcap_64m.txt`, `shell-final-qcap_64m.txt`, `analyze-cluster.txt` |
| 256M (268,435,456) | quota, 5 s chores | writer / H / du / operand | `REJECTED at batch 270` (269 MiB accepted); H = 282,933,614 (overshoot 13.827 MiB, 68 HFiles); du ×1.00010; JMX = shell = H | `w-qcap_256m.txt`, `cluster-run-run.log`, `shell-final-qcap_256m.txt` |
| 256M | quota | decision and disallow | chore 08:22:12.619: sum 273,463,773 > L (previous 252.77 MiB); rejection 08:22:13.898; post-run put rejected; 55 chores, 0 inconsistent | `master-quota-decisions.txt`, `analyze-cluster.txt` |
| 1G (1,073,741,824) | quota, 5 s chores | writer / H / du / operand | `REJECTED at batch 1041` (1040 MiB accepted); H = 1,093,865,461 (overshoot 19.191 MiB, 260 HFiles); du ×1.00004; JMX = shell = H; master JVM held 1,014 open files | `w-qcap_1g.txt`, `cluster-run-run.log`, `shell-final-qcap_1g.txt` |
| 1G | quota | decision and disallow | chore 08:34:57.594: sum 1,081,243,897 > L (previous 1023.13 MiB); rejection 08:34:59.232; post-run put rejected; 147 chores, 0 inconsistent | `master-quota-decisions.txt`, `analyze-cluster.txt` |
| none | control (`qctl`) | writer / H | `DONE accepted_mb=768`, no rejection line; H = 807,776,667 (770.356 MiB, 192 HFiles; ×1.0031 of 768 MiB) | `w-qctl.txt`, `cluster-run-run.log` |
| 256M | timing run, default chores | quota visible | `list_quota_snapshots` showed the table only after 408 s (no writes meanwhile) | `cluster-run-run.log` (`SNAPWAIT qtime_256m`) |
| 256M | timing run | writer / H / decision | Master chores 60 s apart: 08:56:53 in observance, 08:57:53.013 target in violation at 272.83 MiB (previous chore 172.53 MiB); rejection 08:58:47.896 (55 s after the decision: RegionServer refresher period); `REJECTED at batch 449`, 448 MiB accepted; H = 471,201,616 (overshoot **193.373 MiB**, vs 13.827 MiB with 5 s chores); post-run put rejected; shell usage = H | `master-quota-decisions.txt`, `w-qtime_256m.txt`, `cluster-run-run.log`, `shell-final-qtime_256m.txt` |
| all | recorded only | WAL / oldWALs / archive | WALs up to 629 MB and oldWALs up to 1.28 GB alongside the tables (not counted by the quota); archive held the dropped 64M table's 80 MB until the cleaner removed it | `du-<t>.csv`, `cluster-run-run.log` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: the quota was applied before every writer (U8: `SNAP … limit == L`) [observed: `unit-lines.txt`]; surefire
   ran the 6 methods with 0 failures/errors [observed: `mvn-test-summary.txt`]; compression and encoding NONE, compactions off and
   one region per table [observed: `TABLE` lines]; the operand equals the MiniDFS HFile bytes [observed: `FINAL`]. Cluster: the
   chore settings and `hbase.quota.enabled` are in the logged `hbase-site.xml`, the heap 2 GiB and the open-files limit 65,536
   [observed: `cluster-run-run.log`]; each table had one region, `DisabledRegionSplitPolicy`, no compaction [observed:
   `shell-create-<t>.txt`, `files-<t>-final.txt`]; every quota appeared before its writer [observed: `SNAPWAIT` lines]. The limit
   was passed in every quota run and the controls ran to their W [observed: writer logs]. Valid.
2. **Readings.** (a) A7 counted a `.crc` sidecar per file for the local file system, but HBase wrote none (crc = 0 in every
   reading) [observed: `cluster-run-run.log`]; du still sat in [H, 1.01 H] (×1.00004–1.00037), so no band was affected.
   (b) The analysis script's first pass marked KC1 FAIL because the shell echoes the writer's source, whose `STDOUT.puts` line
   contains the word `REJECTED`; the control's writer printed no `REJECTED at batch N` line [observed: `w-qctl.txt` (filtered to
   printed lines), `analyze-cluster-before-KC1-parse-fix.txt`]. The parse was fixed to the printed form; the band is unchanged
   (§4.2 part 6). (c) In the timing run the JMX tag lagged the quota table at the final reading (391,265,041 vs 471,201,616) and
   caught up in the next samples [observed: `cluster-run-run.log` `JMX final qtime_256m`, `jmx-qtime_256m.log`]; K4 is not
   banded for that run. (d) The Master logs `moved into observance` at each usage change while in observance (168 lines), a log
   wording quirk [observed: `master-quota-decisions.txt`].
3. **Matched row.** B2g row 1: "Rejections start after `usage > L`; `L < usage_final ≤ L + 10 MiB` for all `L`; control reaches
   32 MiB" — rejections after flushed HFile bytes of 3,166,193 / 9,498,577 / 34,828,149 > L, final usage L + 1.02–1.22 MiB,
   control 33,772,735 B [observed: `analyze-unit.txt`], with N1–N4 and BL1–BL3 also met → **Confirmed — caps** (A5 cont.).
   B3g row 1: "`L < H ≤ L + 48 MiB` for all `L`, overshoot ~constant, control reaches ~3·L" — overshoot 12.2 / 13.8 / 19.2 MiB,
   control 770.4 MiB = 3.0·256 MiB, K3–K6 and KT1–KT4 met [observed: `analyze-cluster.txt`] → **Confirmed — caps** (A7 cont.).
4. **Excluded rows.** Unit row 2 (never rejected): every quota run was rejected (U1). Row 3 (overshoot grows with L or ≈ 3L):
   1.02 / 1.06 / 1.22 MiB at 2 / 8 / 32 MiB, spread 0.195 MiB. Row 4 (violation with usage ≤ L): 0 such polls (U5). Row 5
   (operand ≠ disk > 5 %): difference 0. Row 6 (noFlush rejects before the flush): 32/32 accepted, usage 0. Row 7 (control stops
   near L): 32/32 accepted. Row 8 (limit never applied): U8 met. Bulk-load row: B was rejected. Cluster row 2 (no rejection): all
   three rejected. Row 3 (proportional overshoot): 19.2 MiB at 1 GiB < 0.1·L. Row 4 (rejection while usage ≤ L): every
   violating chore summed > L, 0 inconsistent chores of 234 (K6). Row 5 (du ≫ usage): ≤ +0.04 %. Row 6 (default-period
   overshoot not larger): 193.4 vs 13.8 MiB. Row 7: control reached 768 MiB and every quota appeared [all observed:
   `analyze-unit.txt`, `analyze-cluster.txt` and the files they cite].
5. **Observed vs. inferred.** The ceiling, the rejections, the decision lines and the operand values are observed. Inferred:
   (i) that the overshoot is the write rate × detection lag [inferred: at ≈ 1.65 MiB/s the 5 s runs' 12–19 MiB is 7–12 s of
   writes, which matches report + observer + refresher periods; the default-period run's Master decision → rejection gap was
   55 s, observed]; (ii) that the operand excludes memstore data [inferred from N1: 32 MiB written and usage stayed 0 until the
   flush, observed].
6. **Deviations and gaps.** Two runbook defects stopped cluster attempts 1 and 2 before any cluster reading was used (A8, A9;
   §3). The analysis script's KC1 parse was corrected after the readings (2 b); the frozen band text ("no `REJECTED`") and every
   value are unchanged, and the raw writer log has no rejection line. The `.crc` assumption of A7 was wrong (no sidecars), with
   no effect on any band. `list_quota_snapshots` without `REGIONSERVER` reads the `hbase:quota` table, not the RegionServer's
   copy (audit). Not exercised: multi-region tables, concurrent bulk loads into several regions, and the "insufficient reports"
   path after a restart (recommendation R6).
7. **Core question.** Usage followed the constraint: across a 16× (unit) and 16× (cluster) range of L the final HFile bytes sat
   just above L with an overshoot that did not grow with L (parts 3, 4), the Master decided `sum > L` from the reported region
   sizes and the RegionServer then refused every Put with `SpaceLimitingException` (part 3, K6, U5), and without a quota the
   same writer ran to 3–4·L (controls). The limit caps the table's flushed HFile bytes as a soft cap: the slack is write rate ×
   detection lag (13.8 → 193.4 MiB when the chores go from 5 s to 60 s) plus whatever sits unflushed (N4: 4.38·L after a
   32 MiB unflushed backlog), and bulk loads are checked against `limit − usage` (B rejected, C accepted).

**Conclusion (one line):** unit B2g row 1 — confirmed (caps); cluster B3g row 1 — confirmed (caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit-lines.txt` `ENV`/`TABLE`/`SNAP`, `mvn-test-summary.txt` (`Tests run: 6, Failures: 0, Errors: 0, Skipped: 0`), `cluster-run-run.log` (conf, `MaxHeapSize=2147483648`, open files 65,536, `SNAPWAIT` ok=1 ×4), `shell-create-qctl.txt` (descriptor with `SPLIT_POLICY`, `COMPACTION_ENABLED=false`), `files-*-final.txt` (one region directory each). |
| 2. Readings | yes | `cluster-run-run.log` `READ final` lines show crc=0 for all five tables; `w-qctl.txt` has 48 `accepted_mb` lines and `DONE accepted_mb=768`, no `REJECTED at batch` line; `w-qctl.raw` on the node has 0 matches of `REJECTED at batch [0-9]` and one echoed source line. |
| 3. Matched row | yes | `analyze-unit.txt` (all U/N/C/BL PASS) and `analyze-cluster.txt` (all K/KC/KT PASS) re-checked against `FINAL`/`RESULT` and `READ final`/`JMX final`/`shell-final-*` values by hand: e.g. 1,093,865,461 − 1,073,741,824 = 20,123,637 B = 19.19 MiB ≤ 48 MiB; 34,828,149 − 33,554,432 = 1,273,717 B. |
| 4. Excluded rows | yes | Each excluded row's reading is in the same two files; K6's 0 inconsistent chores re-read in `master-quota-decisions.txt` for the first violating chore of each table (sums 71,520,023 / 273,463,773 / 1,081,243,897 after previous chores at 60.18 / 252.77 / 1023.13 MiB). |
| 5. Observed vs. inferred | yes | The two inferences rest on observed values (`w-*.txt` timestamps give ≈ 9.7 s per 16 MiB; the 55 s gap 08:57:53.013 → 08:58:47.896 in `master-quota-decisions.txt` / `w-qtime_256m.txt`; N1 in `analyze-unit.txt`); neither is needed for the matched rows. |
| 6. Deviations and gaps | yes | The KC1 parse fix changes no value: `analyze-cluster-before-KC1-parse-fix.txt` differs from `analyze-cluster.txt` only in that line and the summary. The attempts' outputs are in `cluster/attempt1/`, `cluster/attempt2/`, outside §4.1. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows L (U2/K2 at three values each), direct disallow (client `SpaceLimitingException`, Master decision lines with the summed sizes), controls move past L, and the timing knob moves the overshoot as B1 says. |

### 5.2 Run 2?

**No** (2026-12-08). Every matched-row element is observed in run 1's raw files; the only post-reading change is a parse fix of the
analysis script whose raw evidence is unambiguous; the result confirms the case and no bypass row was matched.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — the estimate `positive` against the effect `caps` in both
tiers (unit and cluster Confirmed, so both settle and agree; tier rule of 2026-12-07).

**Claim tested:** (B1) "With a table space quota of `L` bytes and policy `NO_INSERTS`, a writer that keeps inserting is rejected once
the table's flushed HFile bytes exceed `L`, so the table's HFile bytes on disk stop at `L` plus a bounded overshoot that depends on
write rate × detection lag (and flush granularity), not on how much the writer attempts. Without the quota the same writer drives the
table far past `L`." "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1 with A5: U1–U8 at 2/8/32 MiB, N1–N4, C1–C2, BL1–BL3) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1 with A7: K1–K6 at 64M/256M/1G, KC1–KC2, KT1–KT4) | caps | run 1 (attempt 3, after A8/A9) + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); the no-quota controls ran to 32 MiB (unit) and 768 MiB (cluster).

**Retry list:** not listed (strong class; no verdict hinged on a design defect — A8/A9 were runbook defects fixed before any cluster
reading was used, and the KC1 parse fix changes no value).

**Calls for the owner (no verdict waits on them).**
1. KC1 parse: the frozen `analyze.py` flagged the control because the shell echo of `w.rb` contains the word `REJECTED`; the writer
   printed no rejection (`w-qctl.txt`). Reading 1 (applied): KC1 holds, cluster Confirmed, class true positive. Reading 2 (literal
   evaluator output): KC1 fails → cluster Partial → **weak true positive**.
2. Effect wording: unflushed memstore data is invisible to the quota (N1: 32 MiB = 4·L accepted with usage 0; N4 final 4.38·L) and is
   bounded only by the flush size per region. Reading 1 (applied, B1 names flush granularity as part of the soft cap): `caps`.
   Reading 2: the memstore is a bypass path → `caps only on some paths (bypass)`. The class is true positive either way.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first).**
- With the shipped chore periods (60 s report, observer and refresher; FS chore 300 s) a 256 MiB quota was overshot by 193 MiB (75 % of
  L) at only ≈ 1.6 MiB/s; the RegionServer refresher alone took 55 s after the Master's decision. The slack is rate × up to ~3 minutes.
- A table whose quota is new is not checked until its region has a size report: with default chores `list_quota_snapshots` showed the
  table only after 408 s.
- Data accepted into the memstore is not counted at all: 32 MiB was accepted into an 8 MiB-quota table without a rejection.
- A bulk-load rejection reaches the client as `SpaceLimitingException: (unknown policy) Bulk load of [...] is disallowed because the
  file(s) exceed the limits of a space quota`: the server-side policy name `BulkLoadVerifying` is not a `SpaceViolationPolicy`, so the
  client-side reconstruction (`SpaceLimitingException.java:35-48,90`) loses it.
- The Master JMX tag `tableSpaceQuotaOverview` keeps listing tables whose quota was removed and which were dropped (`jmx-qcap_1g.log`
  still lists `qcap_64m`, `qcap_256m`).
- `QuotaObserverChore` logs `moved into observance` at every usage change of a table in observance (168 lines), not only on a transition.

**Feedback filed:** the case file's section D "Stage-4 feedback" written in the case copy (`case-amended.md`, amendments A1–A9
inline); the coordinator files it with this results file — uncommitted at the time of writing.

**Left on the node (2026-12-08 04:04 EST):** `pc99:/mydata/jingsong-s4-hbase/sizeLimit-getTargetState-sizeLimitInBytes-run1/`, 12 MB after
trimming (source copy, distribution copy, HBase root dir, ZooKeeper and tmp data and `target/` removed; kept: `unit/` surefire output and
reports, `cluster/out`, `cluster/logs` incl. the full Master log, `cluster/attempt1`, `cluster/attempt2`, `harness/`). Nothing running: no
java process, nothing listening on 2181/16000/16010/16020/16030, no helper process of this run; the node lock (owner o15) was left for
the coordinator.
