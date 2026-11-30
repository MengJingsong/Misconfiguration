# SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota--autonomous — stage-4 results  <!-- file: results/SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota--autonomous.md -->

> **Case:** [`SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota--autonomous.md) (Jingsong's queue order 39; `DirectorySnapshottableFeature.java:188`, `if (n + 1 > snapshotQuota)`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — unit **Confirmed**, cluster **Confirmed** — does not cap (2026-11-25)
>
> **Outcome class:** **true negative** (estimate negative, effect does not cap; both tiers Confirmed with positive controls that bound)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Written outside the repository (`~/writeup-hadoop/out/o39/`); paths below are relative to that folder. The amended case file is `case-amended.md` (frozen copy `run1/case-frozen.md`); the harness is `harness/`; run evidence is `run1/`. The stage-3 copy in this folder (`SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota--autonomous.md`) is byte-identical to the repository file (checked with `diff`).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` (repo HEAD `4619e4a1c`), filed sha256 `2eab5a3a8a6effe18a189b584a6e8581bab99d23ba6cac6b2e3b367804b6baca`. After the audit's amendments S4-A1…S4-A11 (all dated 2026-11-25, written before any reading): sha256 **`206bc6833463ffb6ddfc1242f6784b4a5676f25984b98db13080aa25b376326c`**. Frozen blocks (first 16 hex of sha256, `harness/freeze-hashes.sh`): B2f `7a7d8835cd6fa360`, B2g `10f80635afb5eda1`, B3f `86c801868a14f563`, B3g `ea2240a9979c9548`. Frozen 2026-11-25 16:53:09 EST (21:53:09 UTC, 14:53 MST on the node) — `run1/freeze-hashes.txt`; no run had started (the node lock was taken at 14:48:53 MST, nothing else ran). |
| **Harness** | `harness/` (outside the repo; not committed — the task forbids repo edits). Destination if adopted: `hadoop/stage4-runtime-verification/jingsong/harness/<stem>/`. |
| **Tiers and values** | Unit: T1 q = 4, 16, 65,536 (count to the cap); T2 (q, S) = (4, 1 MiB), (4, 8 MiB), (16, 1 MiB), F = 4, rounds 1..q+2, with release control; no-snapshot control; C1 (space quota 40 MiB); T3 N = 1,000, 10,000 at n = 1; C2 (namespace quota 502). Cluster: q = 65,536 (stock): P1 S = 64 / 256 MiB (F = 4, 4 rounds); C1 (space quota 1 GiB); no-snapshot control; release; P2 to the cap with G = 1 / 4 GiB; P3 N = 50,000 / 100,000; C2 (namespace quota 20,002); Q16 arm (patched NameNode, q = 16, S = 64 / 256 MiB, rounds 1..18). |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met (as a count, which is the claim) | A2/B1: the operand is a snapshot count; the claim is that the NameNode heap (retained inodes, blocks) and DataNode disk (block replicas) pinned by snapshots do not follow it. The bytes are what the design measures (B2d, B3d). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met (unit) / Partly → Met after amendment (cluster) | Unit: q = 4, 16, 65,536 via `setSnapshotQuota` (B2b). Cluster: the constant is not settable (A1); the design varies the data per snapshot (S, G, N) at q = 65,536, and offered an optional patched build. Amended (S4-A9): Q16 arm on a patched NameNode, so the cluster tier sees two values of the constant. |
| A. Core question | real resource measured, not only the counter | Met (gap named) | DataNode block files and bytes (unit `FileUtils.sizeOfDirectory`; cluster `du -sb dn/current`), SPACE_CONSUMED, `BlocksTotal`, `FilesTotal`; NameNode heap by class histogram (B3d; unit amended S4-A3). The exact bytes per retained object are not observable (named in B2d/B3d). |
| A. Core question | usage driven to the limit and past it | Met | T1 to q+1 at three q; T2 rounds q+1, q+2 refused; P2 to 65,537; Q16 to 18. |
| A. Core question | positive control (negative estimate) | Partly → Met after amendment | C1 (storage-space quota) binds on bytes with the same workload (B2h, B3h). The inode/heap observable (T3, P3) had no control: added C2 (namespace quota) in both tiers (S4-A5, S4-A11). |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; controls B2h/B3h (no-snapshot, release, quota read-back). |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f/B3f: exact counts and messages, plateaus q × 4 × S, ratios 8× / 4×, N + 1. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | Confirmed (bytes follow S, inodes follow N at fixed count), Refuted (plateau set by q, refusal on put/rm), not captured (ordering error), control did not bind, wrong limit fired. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | For this negative claim: refusal message from line 188 (T1, P2, Q16) and bytes moving with S / G / N at a fixed count. |
| B. Logic | alternative explanations and their controls | Met | No-snapshot control (deletes free space when nothing pins it), release control (retention attributable to the snapshots), C1/C2 (instruments see a binding cap). |
| C. Specific | a human can follow it from the intro and B1 | Met | Estimate, Ground and B1. |
| C. Specific | an AI can run B2e/B3e without re-deriving the code path | Met | Quota setter, observables and their methods exist as cited (checked, below). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after amendment | (i) the "two equal readings" settle rule can be met before the DataNode receives the invalidation (redundancy monitor + heartbeat), so a freed block could read as retained: S4-A2 / S4-A8 settle on block-file count = `BlocksTotal`; (ii) T3's baseline was undefined (S4-A4); (iii) T1's histogram counts must be per-q deltas in one JVM (S4-A3); (iv) C1 cluster boundary: by `Quota.java:61-64` round 1 reaches exactly 1 GiB and completes; the first put of round 2 fails (S4-A10; B3h said the 4th put of round 1). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met after amendment | B2a's `install` would overwrite the shared `~/.m2` artifacts and the module's 900 s surefire fork timeout (`hadoop-project/pom.xml:204`) is too short for T1 at 65,536: S4-A1 (offline `test` in a `copy-source.sh` copy, `-Dsurefire.fork.timeout=3600`). B3a's full `-Pdist` build replaced by the node's prebuilt distribution; `--daemon` start and RPC-port wait (S4-A6). 65,535 curl processes replaced by one keep-alive HTTP client (S4-A7). The Q16 restart needs a `saveNamespace` first (S4-A9): line 188 has no image-loading exemption, so replaying 65,536 `OP_CREATE_SNAPSHOT` edits under q = 16 would throw. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 300 MB; cluster ≤ ~10 GiB of blocks at once (P2 4 GiB + Q16 5 GiB) on 658 GB free; NN 1 GiB heap ample; 65,535 HTTP calls a few minutes. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | Against `systems/hadoop/source` (clean) at repo `4619e4a1c`: `DirectorySnapshottableFeature.java:62` (`1 << 16`), `:71`, `:76-78`, `:156-162` (`setSnapshotQuota`), `:181-225` (check at 188, message, then `checkPerDirectorySnapshotLimit` at 193); `SnapshotManager.java:155-162` (limits read), `:185-191` (max ≤ fs limit), `:254-256`, `:448-471`, `:473-496` (limit messages, image-loading branch); `FSDirSnapshotOp.java:115-125` (edit logged after `createSnapshot`); `FSDirDeleteOp.java:257-260` (`cleanSubtree` when in the latest snapshot); `FSDirectory.java:123-124` (root quota 0); `INodeDirectory.java:277-279`; `FSNamesystem.java:5409-5413` (`FilesTotal` = inode-map size), `:1815-1830` (`writeLock`/`writeUnlock`); `FSDirStatAndListingOp.java:559-597`; `Quota.java:61-64`; `MiniDFSCluster.getInstanceStorageDir`, `triggerHeartbeats`; `DFSTestUtil.createFile(FileSystem, Path, long, short, long)`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Environment as run: `copy-source.sh` copy, offline `mvn -o test` (no `install`), fork timeout 3600 s, fast heartbeat/redundancy interval | Applied — S4-A1, S4-A6 (2026-11-25, before run 1) | Shared-build safety; T1 at 65,536 must not be killed by the 900 s fork timeout. |
| 2 | Settle on block-file count = `BlocksTotal` plus two equal readings | Applied — S4-A2, S4-A8 | A premature "stable" reading would make a freed block look retained (false support for retention, false failure of the no-snapshot control). |
| 3 | Histogram deltas per q in T1; supporting histograms in T2/T3 | Applied — S4-A3 | One cluster holds all T1 snapshots. |
| 4 | T3 baseline defined; "≈" = ±5 | Applied — S4-A4 | Unstated baseline. |
| 5 | Inode positive control (namespace quota) in both tiers | Applied — S4-A5, S4-A11, B2g/B3g rows added | README group A: a negative claim needs a control that binds on the same resource; C1 binds only on bytes. |
| 6 | One HTTP client with keep-alive for P2 | Applied — S4-A7 | Same operation; 65,535 curl processes waste ~10–20 min of the 3 h cap. |
| 7 | Q16 arm on a patched NameNode (with `saveNamespace` before the restart) | Applied — S4-A9, B3f/B3g rows added | Group A asks for the knob varied in the cluster tier; the file offered the patched build. |
| 8 | C1 cluster boundary: first put of round 2 fails, not the 4th of round 1 | Applied — S4-A10 | `Quota.isViolated` (`usage > quota − delta`) allows exactly 1 GiB; a reading-independent arithmetic fix; C1's meaning unchanged. |
| 9 | Stage 3: say that under steady churn the retained level is q × (bytes per interval), i.e. the count does cap retained bytes for a fixed per-interval size, and state the claim as "no byte bound per snapshot" | Left for stage 3 | The Ground line says this already; the rows test "bytes follow S/G/N at a fixed count", which is the claim. |
| 10 | Stage 3: the replay path (A3.4) does throw at line 188 if a NameNode with a lower constant replays edits of more snapshots | Left for stage 3 (avoided in the run by `saveNamespace`, S4-A9) | Not reachable with the stock constant. |

**Agreement criteria** — only if run 2 is chosen (§5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25, 14:48:53–15:38:02 MST on the node (16:48–17:38 EST session clock; daemon and surefire logs in UTC = MST + 7 h) |
| Node | `pc82` (`node1.jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held 14:48:53–15:38:02 MST |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, unit and daemons |
| Build tool | Maven 3.6.3, offline (`-o`) against the `~/.m2` 3.4.2 artifacts (nothing installed). Distribution: the node's prebuilt `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (2026-11-24), copied to `<run>/hadoop`; stock `hadoop-hdfs-3.4.2.jar` sha256 `63a3d162…` |
| Local source copy | `copy-source.sh <run>/src` from `systems/hadoop/source` at repo `4619e4a1c` (source clean) — `run1/unit-attempt1/unit-run.log` |
| Patched jar (Q16) | `hadoop-hdfs-3.4.2.jar` built in `<run>/src` with line 62 `1 << 4` (`mvn -o package -DskipTests`, not installed); `javap -constants`: `SNAPSHOT_QUOTA_DEFAULT = 16` (`run1/cluster/cluster-run.log.gz`, 15:23:44); source restored by `git checkout` |
| Case-file commit / harness commit | `cd9e1cded` + amendments (frozen sha256 `206bc683…`) / not committed (outside the repo) |
| Storage | Unit: MiniDFSCluster under the copy's `target/test/data` (deleted after). Cluster: `<run>/{nn,dn,tmp,logs,pids}` on local `/mydata`; NameNode `-Xms1g -Xmx1g -XX:+UseG1GC`, DataNode `-Xmx512m` (`cluster-run.log.gz`, "NameNode args") |
| Full logs | `run1/unit/`, `run1/cluster/` here; node copy `<run>/unit/`, `<run>/cluster/`, `<run>/logs/` (gzipped daemon logs) |

`<run>` = `/mydata/jingsong-s4/SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota-run1`.

## 3. Runbook defects and deviations

| # | Run | Step | Problem | Fix | Decision (date) | Case-file change |
|---|---|---|---|---|---|---|
| D1 | unit attempt 1 (14:55–14:59 MST) | B2h C1 (harness) | `DFSTestUtil.createFile` surfaced the quota refusal as `IllegalArgumentException: Self-suppression not permitted` (cause `DSQuotaExceededException`); the harness caught only `IOException`, so `testRetainedBytes` ended at C1 round 2 (surefire 3 run, 1 error) | catch `Exception`, record the `QuotaExceededException` in the cause chain | 2026-11-25 14:59 MST; unit tier restarted from its beginning; attempt kept at `run1/unit-attempt1/`, not evidence | none (harness only) |
| D2 | unit attempt 2 (14:59–15:02 MST) | B2d DN walk (harness) | `FileUtils.sizeOfDirectory` raced with the DataNode's asynchronous block deletion (`NoSuchFileException`), ending `testRetainedBytes` after arm (4, 8 MiB) | retry the walk (up to 50 × 100 ms) | 2026-11-25 15:02 MST; unit tier restarted from its beginning; attempt kept at `run1/unit-attempt2/`, not evidence | none (harness only) |
| D3 | cluster, Q16 arm attempt 1 (15:23–15:29 MST) | S4-A9 jar swap (harness) | The jar was swapped under the running DataNode, which runs from the same `hadoop-hdfs` jar: it died with `ClassNotFoundException … FsDatasetImpl$1` (`run1/cluster/dn-classnotfound-excerpt.txt`); the restarted NameNode stayed in safe mode and the script waited | `recover-d3.sh`: stopped the driver, stopped the NameNode, restored the stock jar (sha256 checked), started NameNode + DataNode (state as before the arm, `recover-d3.log`); `cluster-run.sh` now stops and restarts the DataNode around each swap; **the Q16 arm restarted from its beginning** (`STEP=q16`: `saveNamespace`, swap, start). No Q16 reading had been taken in attempt 1. | 2026-11-25 15:29 MST | none (harness only; S4-A9 unchanged) |
| D4 | both tiers | — | Unit attempts 2–3 ran while the cluster tier ran on the same node (separate JVMs and directories; MiniDFSCluster uses ephemeral ports) | none needed: neither tier measures time, and their readings are per-JVM / per-directory | 2026-11-25 | none |

The harness in `harness/` is the final version; D1–D3 are the only changes after the freeze, all harness-only, made before the affected tier's (or arm's) restart.

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log.gz` (attempt-1 part up to D3 also in `cluster-run-attempt1-upto-D3.log.gz`). Self-check script: `harness/selfcheck.py` → `run1/selfcheck.txt`.

### 4.1 Readings

**Unit tier** (attempt 3, 15:02:36–15:05:59 MST; surefire `Tests run: 3, Failures: 0, Errors: 0` — `run1/unit/summary.txt`; readings `run1/unit/readings.txt`, refused-round continuation lines `run1/unit/refused-rounds.txt`, full output `run1/unit/output.txt.gz`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| T1 quota read back (feature and listing) | 4/4, 16/16, 65,536/65,536 | `readings.txt` (`CHECK ok … quota read back`) |
| T1 accepted count, refusal | q = 4: 4; q = 16: 16; q = 65,536: 65,536 (38.4 s); each next call `SnapshotException` "Failed to add snapshot: there are already q snapshot(s) and the snapshot quota is q" | `readings.txt` (`T1 q=… accepted=`) |
| T1 Δ `Snapshot` / `Snapshot$Root` instances | 4/4, 16/16, 65,536/65,536 (= q) | `readings.txt` (`CHECK ok … delta`) |
| T2 (q = 4, S = 1 MiB), rounds 1–4 | spaceConsumed 4, 8, 12, **16 MiB** (16,777,216); blocksTotal 4/8/12/16; DN bytes over baseline 16,908,400 (+0.78 %) | `readings.txt` |
| T2 (q = 4, S = 8 MiB), rounds 1–4 | 32, 64, 96, **128 MiB** (134,217,728); blocksTotal 32/64/96/128; DN +135,267,200 (+0.78 %) | `readings.txt` |
| T2 (q = 16, S = 1 MiB), rounds 1–16 | r × 4 MiB up to **64 MiB** (67,108,864); blocksTotal 64; DN +67,633,600 | `readings.txt` |
| T2 rounds q+1, q+2 | snapshot refused "…already q snapshot(s) and the snapshot quota is q", throw frame `DirectorySnapshottableFeature.addSnapshot(DirectorySnapshottableFeature.java:189)`; after the deletes spaceConsumed, blocksTotal, DN bytes identical to round q (data freed) | `refused-rounds.txt` |
| Same q = 4, n = 4: S = 8 MiB vs 1 MiB | **8.000×** (134,217,728 / 16,777,216) | `selfcheck.txt` |
| Release control (delete s1..sq) | every arm back to spaceConsumed 0, blocksTotal 0, DN bytes 1,162 (baseline) | `readings.txt` (`T2rel`) |
| No-snapshot control (`/t2_plain`, 6 rounds × 4 × 8 MiB) | 0 / 0 / 1,162 after every round | `readings.txt` (`T2plain`) |
| C1 space quota 40 MiB, q = 4, S = 8 MiB | round 1: 4 files, 32 MiB retained by `s1`; round 2: file 1 written (40 MiB = 41,943,040), file 2 `DSQuotaExceededException` "quota = 41943040 B … consumed = 42991616 B"; rounds 3–6: first file refused; spaceConsumed and DN bytes stay at 40 MiB (DN 42,272,162) | `readings.txt` (`C1`) |
| T3 (q = 4, n = 1), N = 1,000 / 10,000 | ΔfilesTotal after the delete **1,001 / 10,001** (= N + 1); `INodeFile` instances 1,000 before the snapshot and 1,000 after the delete (N = 10,000: 11,000 / 11,000) | `readings.txt` (`T3`) |
| C2 namespace quota 502 | 500 files created, the 501st `NSQuotaExceededException` "quota=502 file count=503"; ΔfilesTotal 502 after create and after snapshot + delete | `readings.txt` (`C2`) |

**Cluster tier** (14:59:28–15:37:29 MST; Q16 arm restarted at 15:30:21, §3 D3; 0 `UNSETTLED` readings). Raw: `run1/cluster/phases.txt` (one line per reading: content summary of the directory, live `FSNamesystemState` JMX, DataNode block files and `du -sb`), histograms `histo-*.txt.gz`, refusals `curl-*.json`, `lsSnapshottableDir-*.txt`.

| Capacity value | Run | Observable | Reading | Evidence |
|---|---|---|---|---|
| 65,536 (stock) | P1 `/r64` (S = 64 MiB, 4 × 4 rounds) | SPACE_CONSUMED after r = 1..4 | 256, 512, 768 MiB, **1 GiB** (1,073,741,824); 4 snapshots; DN +1,082,138,736 B (+0.78 %); no refusal | `phases.txt` `P1-S64-r*` |
| 65,536 | P1 `/r256` (S = 256 MiB) | SPACE_CONSUMED | 1, 2, 3, **4 GiB** (4,294,967,296); 4 snapshots; DN +4,328,521,952 B; **4.000×** `/r64` at the same count | `P1-S256-r*` |
| 65,536 | C1 `/ctl`, space quota 1 GiB, S = 256 MiB | SPACE_CONSUMED, put result | round 1 completed at exactly 1,073,741,824 (as S4-A10); round 2 and 3 first put refused "The DiskSpace quota of /ctl is exceeded: quota = 1073741824 B = 1 GB but diskspace consumed = 1207959552 B"; stays at 1 GiB, DN unchanged | `C1-r*`, `PUT … rc=1` |
| 65,536 | no-snapshot `/plain` | DN bytes after put + rm | unchanged from before (6,492,816,292) after both rounds: freed | `plain-r*` |
| 65,536 | release (delete all P1/C1 snapshots) | BlocksTotal / DN | 0 blocks, DN 33,308 B (baseline 25,116 + metadata) | `release` |
| 65,536 | P2 `/cap` count to the cap | HTTP codes | 65,535 × 200 (four chunks, ~30 s each); `s065536` 200; `s065537` **403** `SnapshotException` "Failed to add snapshot: there are already 65536 snapshot(s) and the snapshot quota is 65536" (twice, G = 1 and G = 4 GiB) | `P2DRIVE`, `WSNAP`, `curl-s06553*-G*.json` |
| 65,536 | P2 snapshot objects | histogram | `Snapshot` / `Snapshot$Root` / `DirectoryDiff` = 16,384 → 32,768 → 49,152 → 65,535 → **65,536**, unchanged after the refusal; live heap 32,243,256 B (n = 0) → 45,238,528 B (n = 65,536): **+12.995 MB, 198 B per snapshot** | `HISTO P2-*` |
| 65,536 | P2 G = 1 GiB under the last snapshot | DN bytes | +1,082,130,488 over n = 0 after the `rm`; the uncaptured 1 GiB put/rm at the cap freed (DN unchanged) | `P2-G1-*` |
| 65,536 | P2 G = 4 GiB | DN bytes | `DELETESNAPSHOT s065536` freed G1 (DN back to 33,320); after 4 × 1 GiB, `s065536`, rm: +4,328,521,952 (**4.000×** G1) at count 65,536 | `P2-G4-*` |
| 65,536 | P3 N = 50,000 at count 1 | FilesTotal, `INodeFile` | 22 → 50,022 → **50,022** after snapshot + `rm -r`; `INodeFile` 5 → 50,005 → **50,005**; live heap +12,310,488 B (empty → after delete) | `P3-N50000-*`, `HISTO P3-N50000-*` |
| 65,536 | P3 N = 100,000 at count 1 | FilesTotal, `INodeFile` | 50,043 → 150,043 → **150,043**; `INodeFile` 50,005 → 150,005 → **150,005**; live heap +8,593,152 B | `P3-N100000-*` |
| 65,536 | C2 `/nsq`, namespace quota 20,002 | FilesTotal, touchz | batches 0–3 ok, batch 4: 5,000 × "The NameSpace quota … of directory /nsq is exceeded: quota=20002 file count=20003"; FilesTotal 150,043 → 170,045 (+20,002), unchanged after snapshot + `rm -r` | `C2-*`, `cluster-run.log.gz` (`touchz nsq`), `touchz-nsq-4.head` |
| 16 (patched) | Q16 restart | `lsSnapshottableDir` | every snapshottable dir reports quota 16, `/cap` with **65,536 snapshots** (fsimage load does not check) | `lsSnapshottableDir-Q16-start.txt` |
| 16 | Q16 `/q16a` (S = 64 MiB, F = 1) | snapshots, SPACE_CONSUMED | s1–s16 created; s17, s18 refused "createSnapshot: Failed to add snapshot: there are already 16 snapshot(s) and the snapshot quota is 16"; **1 GiB** at count 16, DN +1,082,130,544; rounds 17–18 data freed | `Q16-S64-r*`, `SNAP /q16a` |
| 16 | Q16 `/q16b` (S = 256 MiB) | same | s17, s18 refused (same message); **4 GiB** at count 16 (**4.000×**), DN +4,328,530,144; rounds 17–18 freed | `Q16-S256-r*`, `SNAP /q16b` |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity.** The limit was reached and passed at every q (T1 to q+1; T2 rounds q+1, q+2) [observed: `readings.txt`, `refused-rounds.txt`]. Hold-fixed settings: the configured limits did not fire (every refusal carries the "snapshot quota is q" message, none "per directory" / "file system"), quota read back = q, replication 1 and 1 MiB blocks (blocksTotal = 4 × S / 1 MiB per round) [observed]. All T2 readings settled (no `UNSETTLED`) [observed: `readings.txt`]. Surefire 3 tests, 0 failures, 0 errors [observed: `summary.txt`]. Valid.
2. **Readings.** Nothing unusual. Two earlier attempts ended on harness defects (D1, D2) and are not used. DN bytes carry the 0.78 % `.meta` overhead the file predicted [observed].
3. **Matched row.** B2g "T2 retained bytes scale with S (≈8×) at the same n=q=4; T3 retained inodes scale with N at n=1 (positive control C1 stops growth) → **Claim confirmed**": 128 MiB vs 16 MiB at q = n = 4 (8.000×), DN bytes the same ratio [observed: `selfcheck.txt`]; T3 ΔfilesTotal 1,001 / 10,001 at n = 1, `INodeFile` kept after the delete [observed: `T3`]; C1 stopped at 40 MiB with `DSQuotaExceededException` [observed: `C1`]; C2 (S4-A5) stopped at 500 files [observed: `C2`]. Also matched: "T1 accepted = q, refusal message names 'snapshot quota is q' → the check works as traced" (4 / 16 / 65,536, throw frame line 189 inside the `if` at 188) [observed].
4. **Excluded rows.** "T1 refused earlier with per-directory / file-system message": no such message [observed]. "T2 plateau the same for S = 1 and 8 MiB / moves with q, not S": plateaus 16 vs 128 MiB at q = 4 [observed]; "a write/delete refused with the snapshot-quota message": every put/delete succeeded, only `createSnapshot` was refused [observed]; "T3 inodes released at n = 1": not released [observed] — the **Refuted** row is excluded on all three counts. "Retained bytes back to baseline while snapshots exist": not (released only by the release control) [observed]. "C1 does not stop growth": it stopped [observed]. "C2 does not stop at 500" (S4-A5): stopped at 500 [observed].
5. **Observed vs. inferred.** Heap is represented by instance counts (`INodeFile`, `BlockInfoContiguous`, snapshot classes) and `filesTotal`/`blocksTotal`, not by bytes — the file named this gap (B2d). The step from "inodes retained" to "NameNode heap retained" is [inferred: each retained `INodeFile` is a live NameNode object, histogram after full GC].
6. **Deviations and gaps.** D1, D2 (harness, tier restarted); D4 (concurrent with the cluster tier). The q = 16 arm plateau (64 MiB) is also q × 4 × S: as B2f states, under steady churn the retained level is q × (bytes per interval) — set by the churn size per interval, which is what the 8× at fixed q shows.
7. **Core question.** The check caps the number of snapshots exactly at q (part 3) and fired its own disallow branch (line 188/189), but at a fixed count the retained DataNode bytes followed the data per snapshot (8× for 8× S) and the retained inodes followed N at a count of 1 (parts 3–4); a byte cap (C1) and an inode cap (C2) on the same workload and instruments did stop growth. So usage does not follow the constraint, and the constraint does not cap memory or disk usage.

**Conclusion (one line):** B2g "T2 retained bytes scale with S … T3 retained inodes scale with N" — **confirmed** (does not cap).

**Cluster tier**

1. **Validity.** The limit was reached and passed on the real client path: 65,537th WebHDFS `CREATESNAPSHOT` refused at q = 65,536, 17th and 18th `hdfs dfs -createSnapshot` refused at q = 16 [observed: `curl-*.json`, `phases.txt` `SNAP /q16*`]. Hold-fixed: limits 200,000 read at start ("maxSnapshotFSLimit: 200000", `nn-log-excerpt.txt`) and no other limit message; NameNode `-Xms1g -Xmx1g`; replication 1; all 70+ readings settled [observed: `phases.txt`, `cluster-run.log.gz`]. Patched constant verified by `javap` (16) and by `lsSnapshottableDir` (quota 16) [observed]. Valid.
2. **Readings.** (i) B3f's P3 heap sub-prediction ("used heap after GC … differs ≈2× between the N values") was **not met**: live heap +12.31 MB (N = 50,000) vs +8.59 MB (N = 100,000). The histograms show the NameNode `RetryCache` at its 32,768-entry bound with `HdfsNamedFileStatus` payloads (≈ 5.5 MB) from the N = 50,000 creates onward [observed: `histo-P3-*.txt.gz`], which inflates the first delta and not the second [inferred]. No B3g row reads total heap, so this reading is **Not confirmed (no matching row)**; the row-deciding P3 observable (`INodeFile`, `FilesTotal`) is exact. (ii) C1's boundary landed as amended in S4-A10 (round 1 complete at exactly 1 GiB, round 2's first put refused) [observed].
3. **Matched row.** B3g "P1/P2: retained DN bytes and SPACE_CONSUMED scale with S or G (4×) at the same snapshot count; P3 retained `INodeFile`s scale with N at count 1; while C1 stops growth at its space quota → **Claim confirmed**": P1 1 GiB vs 4 GiB at count 4 (4.000×, DN the same) [observed]; P2 1 GiB vs 4 GiB under the last snapshot at count 65,536 (4.000×) [observed]; P3 `INodeFile` +50,000 / +100,000 kept at count 1 [observed]; C1 stopped at 1 GiB [observed]. Also matched: "P2: 65,537th refused with the 'snapshot quota is 65536' message; snapshot-object counts plateau at 65,536 → the check binds as traced, on the count" (403 body; histogram counts 65,536 before and after the refusal) [observed]; S4-A9 "Q16: refused at the 17th … retained 1 GiB vs 4 GiB at count 16 → count cap follows the constant while bytes follow S" [observed]; C2 (S4-A11) stopped at 20,000 files [observed].
4. **Excluded rows.** "Retained bytes equal for S = 64 / 256 MiB or G = 1 / 4 GiB, or the snapshot-quota message on a put/rm, or retained heap stops at a level set by the count rather than N" (**Refuted**): 4.000× in P1, P2 and Q16; no put/rm carried the snapshot-quota message (the only put refusals were C1's `DSQuotaExceeded` and C2's namespace quota); `INodeFile` and live heap kept growing with N at count 1 [observed] — excluded. "Q16 retained equal / set by 16" (Refuted, S4-A9): 1 vs 4 GiB [observed]. "DN bytes return to baseline after `-rm` while snapshots exist": they did not (only uncaptured data was freed) [observed]. "C1 does not stop at 1 GiB" / "C2 does not stop at 20,000": both stopped [observed]. "65,537th refused with file-system / per-directory message": the quota message [observed]. "Q16: no refusal at 17 or another message": refusal at 17 with the quota message [observed].
5. **Observed vs. inferred.** (i) The RetryCache explanation of the P3 total-heap miss (part 2) is inferred from the histogram; the conclusion does not depend on it. (ii) "Snapshot-retained `INodeFile`s are NameNode heap" — direct (histogram after full GC), not inferred.
6. **Deviations and gaps.** D3: the Q16 arm's first attempt lost its DataNode on the jar swap and the arm was restarted from its beginning after a recovery to the pre-arm state; no Q16 reading came from attempt 1. P2 used one keep-alive HTTP client instead of curl (S4-A7). Content summary was read over WebHDFS `GETCONTENTSUMMARY` (the same NameNode computation as `hdfs dfs -count`/`-du`) to avoid one JVM per reading. The P3 total-heap ratio is not met (part 2).
7. **Core question.** On a real NameNode the constant caps the snapshot count exactly (65,536 stock, 16 patched; 403 / rc 1 with line 188's message; snapshot objects stop at 65,536, ~198 B of heap each), but at any fixed count the DataNode disk and NameNode objects held by the snapshots follow the data captured — 4× for 4× the data at counts 4, 16 and 65,536, and +N `INodeFile`s at count 1 — while a space quota and a namespace quota on the same workload did stop growth. Usage does not follow the constraint; it does not cap memory or disk.

**Conclusion (one line):** B3g "P1/P2 … scale with S or G (4×) at the same snapshot count; P3 … scale with N; C1 stops growth" — **confirmed** (does not cap); one unmatched supporting reading (P3 total heap not 2×: Not confirmed, no matching row).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

Re-opened after writing §4.2 (2026-11-25 ~17:45 EST): `run1/unit/readings.txt`, `refused-rounds.txt`, `summary.txt`, `output.txt.gz`; `run1/cluster/phases.txt`, `curl-s065537-G1.json`, `curl-s065537-G4.json`, `lsSnapshottableDir-Q16-start.txt`, `histo-P3-*.txt.gz`, `nn-log-excerpt.txt`, `dn-classnotfound-excerpt.txt`, `recover-d3.log`. Numbers recomputed from the raw files by `harness/selfcheck.py` (`run1/selfcheck.txt`), independently of the harness's own checks.

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Every refusal message is the quota message (`selfcheck.txt`: refused-at-189 True for all six refused T2 rounds; both 403 bodies and four Q16 refusals quote "snapshot quota is"); "UNSETTLED count: 0"; `summary.txt` 0 failures / 0 errors; NN log "maxSnapshotFSLimit: 200000". |
| 2. Readings | yes | P3 live-heap totals 45,277,240 → 57,587,728 and 57,587,880 → 66,181,032 B re-read in `phases.txt` HISTO lines; `RetryCache$CacheEntryWithPayload` 32,768 in `histo-P3-N50000-before-snapshot` and later, 115+64 entries before. |
| 3. Matched row | yes | Ratios recomputed: unit 8.000×; cluster P1 4.000×, P2 4.000×, Q16 4.000×; T3 1,001 / 10,001; P3 `INodeFile` 50,005 / 150,005 kept; C1 1,073,741,824 at r1–r3; C2 +20,002. |
| 4. Excluded rows | yes | Every B2g (7 rows incl. S4-A5) and B3g (10 rows incl. S4-A9/A11) row addressed; the Refuted rows in both tiers are excluded by readings, not by absence. |
| 5. Observed vs. inferred | yes | Only the RetryCache attribution is inferred; dropping it leaves the matched rows unchanged. |
| 6. Deviations and gaps | yes | D1–D3 restarted the affected tier/arm from its beginning; `recover-d3.log` shows the stock jar restored (`63a3d162…` both) and both daemons up before the Q16 restart. |
| 7. Core question | yes | For this negative claim: direct disallow evidence (line 188/189 message, 403, rc 1) on the count, bytes/inodes following S/G/N at fixed counts at three values of the constant in the unit tier and two in the cluster tier, and positive controls (C1, C2) that moved usage to a binding cap on the same instruments — the README's requirement for a "does not cap" Confirmed. |

### 5.2 Run 2?

**No** — 2026-11-25. The deciding readings are exact counts and byte totals read directly (block files, `du -sb`, content summary, histogram counts), both tiers agree, the result confirms the case's own estimate, and no self-check part is unsettled. The one unmatched reading (P3 total heap) is supporting and has no row.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap) — both tiers Confirmed, effect `does not cap`.

**Claim tested (B1):** the check at `DirectorySnapshottableFeature.java:188` refuses the (q+1)-th snapshot of a directory whose quota is q, but the NameNode heap and DataNode disk held by that directory's snapshots do not follow q: with the snapshot count at or below q, retained heap (inodes/blocks) and retained disk (block replicas) grow in proportion to the data deleted under the snapshots, with no refusal from this check.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — "T2 retained bytes scale with S (≈8×) at the same n=q=4; T3 retained inodes scale with N at n=1 (C1 stops growth)"; count cap exact at q = 4 / 16 / 65,536 | does not cap | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — "retained DN bytes and SPACE_CONSUMED scale with S or G (4×) at the same snapshot count; P3 `INodeFile`s scale with N; C1 stops growth"; count cap exact at 65,536 (stock) and 16 (patched); one supporting reading unmatched (P3 total heap not 2×) | does not cap | run 1 + self-check | 2026-11-25 |

**Positive control:** C1 (storage-space quota, same put/snapshot/rm workload, same instruments): unit 40 MiB — growth stopped at exactly 41,943,040 B with `DSQuotaExceededException`; cluster 1 GiB — stopped at exactly 1,073,741,824 B, the next put refused. C2 (namespace quota) for the inode observable: unit 500 files (+502), cluster 20,000 files (+20,002), then `NSQuotaExceededException`.

**Deciding numbers:** at a fixed snapshot count the retained bytes follow the data, not the quota — unit q = n = 4: 16 MiB vs 128 MiB (8.000×); cluster count 4: 1 GiB vs 4 GiB, count 65,536 (at the cap, 65,537th → HTTP 403 "snapshot quota is 65536"): 1 GiB vs 4 GiB, patched count 16 (17th refused): 1 GiB vs 4 GiB (each 4.000×, DN +0.78 %); count 1: `INodeFile` +50,000 / +100,000 retained; the count itself bounds only ~198 B of heap per snapshot (12.995 MB at 65,536).

**Feedback filed:** `case-amended.md` section D filled (outside the repository; frozen version `run1/case-frozen.md`, sha256 of the file with section D `15e5da4f…6196`, frozen blocks unchanged). Not committed (task: no repo edits).

**Findings beyond the verdict** (no new bug):
- **Memory holders worth an OOM look:** one snapshot can pin unbounded NameNode heap and DataNode disk — every file deleted under it keeps its `INodeFile` (72 B + name `byte[]` + `BlockInfoContiguous` per block) and its replicas; with a single snapshot 100,000 deleted files kept 100,000 `INodeFile`s (10.8 MB of `INodeFile` alone for 150,005). The per-directory snapshot list itself costs ~198 B per snapshot (65,536 × (`Snapshot` 24 B + `Snapshot$Root` 64 B + `DirectoryDiff` 40 B + `ChildrenDiff` 24 B + names/slots)).
- **Load-path bypass (patched build):** the fsimage loader re-creates the quota from the constant and does not check the snapshot count — a NameNode with the constant at 16 loaded `/cap` with 65,536 snapshots (`lsSnapshottableDir`: "65536 16 /cap"). Conversely edit-log replay *does* go through line 188 without an image-loading exemption (A3.4), so a NameNode whose constant is lowered would fail to replay `OP_CREATE_SNAPSHOT` edits beyond it; the run avoided this with `saveNamespace`. Neither is reachable with the stock constant.
- The quota is not persisted: after the restart back on the stock jar every directory reported 65,536 again (`recover-d3.log`).
- `NameNode RetryCache` holds up to 32,768 `HdfsNamedFileStatus` payloads (~5.5 MB) after a burst of creates — a confound for heap deltas in other NameNode cases (bounded, not a leak).
- Harness lessons (for `case-notes.md`): a jar swapped under a running DataNode kills it (`ClassNotFoundException`) — stop every daemon that uses the jar; `DFSTestUtil.createFile` can surface a quota refusal as `IllegalArgumentException` ("Self-suppression not permitted"); walking a DataNode directory while it deletes blocks needs a retry; settle disk readings on "block files = `BlocksTotal`", not on two equal readings; read live counts from the `FSNamesystemState` bean (not the cached metrics bean).

## 9. What stays on the node

`pc82:/mydata/jingsong-s4/SNAPSHOT_QUOTA_DEFAULT-addSnapshot-snapshotQuota-run1/` (7.9 MB): `harness/`, `conf/`, `unit/` (logs, surefire output gz, readings), `unit-attempt1/`, `unit-attempt2/` (defect attempts, not evidence), `cluster/` (`phases.txt`, command logs gz, histograms gz, refusal JSON, `lsSnapshottableDir`, excerpts, `recover-d3.log`), `logs/` (NameNode/DataNode logs gzipped), `*-nohup*.out`. Deleted: source copy, distribution copy, patched and original jars, NameNode/DataNode data (9.1 GB of blocks), source files `src64/src256/src1g`, `tmp`, `pids`. No process runs (checked with `ps` and `ss` at 15:38 MST: no NameNode/DataNode/surefire/driver, ports 9000/9870/9864/9866/9867 free); driver PID files removed; node lock released 15:38:02 MST.
