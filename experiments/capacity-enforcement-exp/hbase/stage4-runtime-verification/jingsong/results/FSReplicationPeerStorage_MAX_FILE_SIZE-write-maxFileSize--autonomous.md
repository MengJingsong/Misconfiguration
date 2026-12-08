# FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous — stage-4 results  <!-- file: results/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md -->

> **Case:** [`FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 03:46:02 EST (08:46:02 UTC; node 01:46:02 MST); unit run 1
> 03:46:07–03:46:38 EST (node 01:46:07–01:46:38 MST); cluster run 1 arm `c16` 03:46:47–03:58:08 EST, arm `c4` 03:58:28–04:03:50 EST
> (node clock 01:46–02:03 MST; HBase daemon log4j lines in UTC, 08:46–09:03); self-checked; no run 2
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** and cluster **Confirmed — caps**: no rotate
> file ever exceeded C + o + 8 (16777236 B at the shipped 16 MiB), payloads over the constant left no `peer_config-*` file and no
> growth across 16–25 retries, and the cut-off moved with the constant (1024 / 1 MiB / 16 MiB unit; 4 MiB / 16 MiB cluster).
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table:
> B2f and B2g (unit), B3f and B3g (cluster), as amended by A3/A5 and A10; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/`](../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/);
raw excerpts are in [`FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/run1/`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed (last changed in `e66a5b3e4`; repository HEAD `1b06574d4` at the start and the freeze, `0b7ee56ac` at filing, file unchanged), sha256 `731175c5d4297042bade83a09c04f2eff374af1d7c136a289bf00fd3137e715e`. After the audit's amendments A1–A11 (dated 2026-12-08, frozen 03:46:02 EST = 08:46:02 UTC, before any reading; only copies, a package-only build of the patched jar, `test-compile` and `javac` had run), whole-file sha256 **`4c709e582ecfd47725b8cc105683fea08179ba6177432d3c32646dd3bc283f96`** (read-only copy: [`run1/case-amended.FROZEN.md`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/run1/case-amended.FROZEN.md); freeze record with harness md5s: [`run1/FREEZE.txt`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/run1/FREEZE.txt)). No amendment after the freeze; the filed file adds only section D. The frozen hash goes in `_INDEX.md`. |
| **Harness** | [`../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/`](../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/): `TestRotateFileCap.java`, `TestFSPeerStorageCap.java` (B2c listings + A2/A4), `unit-run.sh`, `check-unit.py` (A5 criteria); `prep.sh` (distribution copies, 4 MiB patched jar, compile checks; A6), `PeerPad.java` (B3c + A7), `cluster-run.sh` (B3e + A8/A9), `hbase-site.xml`, `hbase-env.append.sh`, `check-cluster.py` (A10 criteria). All written before the freeze and unchanged since (md5s in `FREEZE.txt`). Uncommitted at run time (the coordinator files them). Instrument checks before the freeze ([`run1/prep.out`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/run1/prep.out)): `mvn -pl hbase-client,hbase-replication test-compile` BUILD SUCCESS; `javac PeerPad` against `lib/*`; `javap` of both distributions' `FSReplicationPeerStorage` (`long 16777216l` ×3 / `long 4194304l` ×3); `check-cluster.py` run on a synthetic readings file (58 PASS). |
| **Tiers and values** | Unit (B2 + A1–A5): `RotateFile` with C ∈ {1024, 1048576, 16777216 (shipped)}; per C, L ∈ {C/2, C−o, C−o+1, C, C+1, 2C} written five times, read-side headers H ∈ {C−o, C+1, 2^31−1}; `FSReplicationPeerStorage` (C fixed 16777216) with L ∈ {8388608, 16777204, 16777216, 16777217, 33554432}; one discarded warm-up arm per class. Cluster (B3 + A6–A10): standalone HBase 2.6.7, `hbase.replication.peer.storage.impl=filesystem`, HMaster `-Xmx4G` (CMS); arm `c16` (shipped constant) p1 8388608, p2 16777204, p4 16777217, p5 33554432, p3 16777216 (gap) + restart; arm `c4` (constant patched to 4194304) q1 2097152, q2 4194292, q4 4194305, q5 8388608. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: disk bytes of each `peer_config-*` rotate file under `${hbase.rootdir}/peers/<id>/`; heap of the one `byte[length]` a read allocates. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly → Met | Hard-coded constant (A1). Unit: its only consumer, `RotateFile(…, maxFileSize)`, is driven at C ∈ {1024, 1 MiB, 16 MiB (default)} (B2b). Cluster: L is swept across the fixed boundary; the 4 MiB patched-constant arm was optional — **A6** makes it mandatory. |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | Real file sizes and thread-allocated bytes. B3d's `du -sb` counts directory inode sizes (4096 B), so the "≈ 0 (≤ 1 KiB)" band could never be read from it — **A8** (regular-file byte sums); `MasterData` alone can shrink when the local-region WAL is archived to `oldWALs` — **A8** (`nonPeerRoot`). |
| A. Core question | usage driven to the limit and past it | Met | L up to 2C (unit), 2× the constant (cluster, both arms); H up to 2^31−1. |
| B. Logic | each step says what it establishes | Met | B2g/B2h, B3g/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Met | Exact sizes L+o+8 and messages (B2f, B3f); **A3** re-derives o(C) (timestamp varint 6 B) and lists every predicted size and every retained on-disk copy. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g rows had no verdict names, Partial or Not-confirmed mapping — **A5/A10** add criteria U0–U5, C0–C5, G and the verdict rows. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow: `Data size … greater than max allowed size C` / `Invalid file length …` (unit outcome; cluster master log); ceiling follows C: largest file C+o+8 at three C (unit), cut-off at 16777216 vs 4194304 (cluster). |
| B. Logic | alternative explanations and their controls | Met | Positive controls L ≤ C and H ≤ C; `nonPeerRoot` growth shows the rejected bytes reached the master; storage-impl check (`peers/` appears with p1); fresh peer id / directory per case. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate row, B1, B2g, B3g. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Full workload recipe. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Output formats unspecified (**A2**); `list_peers`/`list_procedures` would print 8–32 MiB strings / ~100 MiB JSON (**A7**); sampling points and log patterns fixed (**A8/A9**). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met | B2a/B3a use `mvn install` / a full build in `~/hbase-2.6.7` — forbidden; **A1/A6**: per-case copy, `-pl … test`, no install, copies of the node's distribution, package-only patched jar. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 32 MiB payloads in a 2200 MiB surefire heap and a 4 GiB HMaster; < 600 MB of data per arm; ~11 and ~5 min per arm. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RotateFile.java:64-69, 71-92, 114-133, 137-150, 162-178`; `FSReplicationPeerStorage.java:93-115, 199-240` (constant at `:221`); `ReplicationStorageFactory.java:33-54`; `ReplicationPeerManager.java:114-128, 183-193, 282-330, 391-415, 428-441`; `ModifyPeerProcedure.java:260-303`; `ProcedureUtil.java:341-370`; `AddPeerProcedure.java:85-115`; `RefreshPeerProcedure.java:114-122`; `ServerRemoteProcedure.java:91-150`; `ReplicationPeerConfig.java:345-366` (no configuration map in `toString`, so the pad never reaches the log); `HRegion.java:4107-4114`; `MasterRegionFactory.java:55-125`; `MasterRegionWALRoller.java:71-79`; `pom.xml:728-743`. All as cited (`~/hbase-2.6.7`, rel/2.6.7). |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Per-case copy, no `mvn install`, online `-pl … test`, surefire counts, CAP-ENV heap/GC line | A1, 2026-12-08 (uncommitted; coordinator files) | shared `~/.m2`; runbook defect |
| 2 | Exact output formats of the two test classes | A2 | unspecified observables |
| 3 | o(C) re-derived, every predicted size listed, every retained on-disk copy counted | A3 | lesson of the last Hadoop batch |
| 4 | Discarded warm-up arm; stated noise allowance for the read-side bounds | A4 | first-use allocations |
| 5 | Unit criteria U0–U5, G and verdict rows | A5 | B2g had no verdict mapping |
| 6 | No build; two distribution copies; 4 MiB patched-constant arm mandatory (package only) | A6 | group A in the cluster tier; shared `~/.m2` |
| 7 | `PeerPad` against `lib/*`, ZK-port argument, `list` mode replacing the shell | A7 | 8–32 MiB strings in shell output |
| 8 | File-byte sums instead of `du -sb`; `nonPeerRoot` instead of `MasterData`; exact log patterns | A8 | instrument defect (directory sizes); WAL archiving |
| 9 | Scripted order; restart step run, not optional | A9 | exact runbook |
| 10 | Cluster criteria C0–C5, G and verdict rows | A10 | B3g had no verdict mapping |
| 11 | Cleanup and trimming | A11 | stage-4 rules |
| 12 | Stage 3: the `.crc` sidecar predictions are moot here (see §4.2 part 2) | left for stage 3 | found by run 1, no verdict weight |

**Agreement criteria** — not filled (no run 2).

## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08, 03:46–04:04 EST (node 01:46–02:04 MST) | not done |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665…`, 40 cores, 125 GiB RAM) | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for tests, daemons and the client | |
| Ant (`ant -version`) | n/a (Maven 3.6.3) | |
| Local source copy (from `systems/hbase/source/` at repository commit …) | `copy-source.sh pc75:<run>/src` at HEAD `1b06574d4` (rel/2.6.7 baseline); distribution: two copies of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07, `-Dhadoop.profile=3.0`), one with `lib/hbase-replication-2.6.7.jar` replaced by the 4 MiB build (md5 `36b84275…` vs shipped `c5e9e25a…`) | |
| Case-file commit / harness commit | case `e66a5b3e4` (unchanged at HEAD `0b7ee56ac`); harness uncommitted at run time | |
| Storage for node data | `/mydata` local disk on pc75 (`LocalFileSystem` rootdir) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-run1/` (`unit/`, `c16/`, `c4/` with `logs/`, `prep.out`); trimmed to 4.4 MB (source, distributions, data dirs and `target/` deleted, A11) | |

Heap/GC confirmed in run: surefire JVM max heap 2051014656 B (`-Xmx2200m`), `PS Scavenge;PS MarkSweep`, thread-allocation counter on,
timestamp varint 6 B (`CAP-ENV`, [`run1/unit/rows-TestRotateFileCap.txt`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous/run1/unit/rows-TestRotateFileCap.txt));
HMaster `-Xmx4G -XX:+UseConcMarkSweepGC` in both arms (`HMASTER-FLAGS`, `run1/c16/readings.txt`, `run1/c4/readings.txt`).

## 3. Runbook defects

None during run 1. Defects found in the audit and fixed before the freeze are A1, A6, A7 and A8 (§1.1).

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command log:** `…/run1/unit/unit-run.out`, `…/run1/c16/cluster-run.out`,
`…/run1/c4/cluster-run.out`; criteria applied in `…/run1/unit/unit-check.txt` (49 items) and `…/run1/cluster-check.txt` (59 items).

### 4.1 Readings

**Unit tier** (`run1/unit/unit-check.txt` applies A5 to `run1/unit/rows-*.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U0 surefire | `TestRotateFileCap` and `TestFSPeerStorageCap`: Tests run 1, Failures 0, Errors 0 | `run1/unit/unit-run.out`, `mvn-*.log` |
| U0 environment | `tsVarint=6`, `allocEnabled=true`; `CAP-O` 10 / 11 / 12; 18 write5, 18 readback, 9 readH, 5 PEER rows; every PEER L = target | `rows-TestRotateFileCap.txt`, `rows-TestFSPeerStorageCap.txt` |
| U1 write disallow (6 rows) | L = C+1 and 2C at every C: `IOException:Data size L is greater than max allowed size C`, `written=0`, no file, read-back `null` (e.g. 33554432 at 16777216) | `rows-TestRotateFileCap.txt` |
| U2 size follows L under the cap (12 rows) | one file of exactly L+o+8, protoLen L+o after 5 writes: 530 / 1032 / 1033 / 1042 (C=1024); 524307 / 1048584 / 1048585 / 1048595 (1 MiB); 8388628 / 16777224 / 16777225 / 16777236 (16 MiB). Largest file per C = C+o+8 | same |
| U3 read disallow (6 rows) | H = C+1 and 2^31−1: `Invalid file length H, …`, alloc 101640–104120 B (bounds 262144 at C=1 MiB H=C+1, else 1048576) | same |
| U4 read positive control (3 rows) | H = C−o: `null`, alloc 273504 (C=1024, H=1014), **1323000** (H=1048565), **17051984** (H=16777204) | same |
| U5 constant wired (4 rows) | PEER 8388608 / 16777204: `add=ok`, one `peer_config-0` = 8388628 / 16777224, protoLen L+12, `get=ok`; PEER 16777217 / 33554432: `ReplicationException … <- IOException:Data size L is greater than max allowed size 16777216`, no peer dir | `rows-TestFSPeerStorageCap.txt` |
| G gap (secondary, 10 rows) | L = C−o reads back; L = C−o+1 and C written (5×) but read-back `Invalid file length L+o` (1025/1034, 1048577/1048587, 16777217/16777228); PEER 16777216: `add=ok`, file 16777236, `get` → `Invalid file length 16777228` | both rows files |
| INFO | `.crc` sidecars not visible to the test (0 B in all 12 rows; `ChecksumFileSystem.listStatus` hides them); read-back alloc of an accepted file ≈ 3 L (25401920 B at L=8388608) | `unit-check.txt` |

**Cluster tier** (`run1/cluster-check.txt` applies A10 to `run1/c16/readings.txt`, `run1/c4/readings.txt`)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| C = 16777216 | base | `peers/`; nonPeerRoot | absent; 35522 B; initialized 18 s | `c16/readings.txt`, `c16/cluster-run.out` |
| C = 16777216, L = 8388608 | p1 (control) | client / files / list | OK 2.0 s / `disabled`=0, `peer_config-0`=8388628 / listed `enabled=false` padLen 8388553 | `c16/readings.txt` |
| C = 16777216, L = 16777204 | p2 (control) | same | OK 3.5 s / `peer_config-0`=16777224 / listed | same |
| C = 16777216, L = 16777217 | p4 (A, over) | client / files post, +60 s / peersNoCrc / log / nonPeerRoot | `TimeoutException: The procedure 13 is still running` (69.3 s) / only `disabled`=0 both times / 25165852 unchanged / 16 `Data size 16777217 is greater than max allowed size 16777216`, 16 retries (sleep 1, 2, 4, 8, then 10 s) / +50332833 B (3.0 L) | same, `c16/c16-master-excerpt.txt` |
| C = 16777216, L = 33554432 | p5 (A, over) | same | Timeout (69.8 s) / only `disabled` / 25165852 unchanged / 16 `Data size 33554432 …` lines, 16 retries / +167796750 B (5.0 L) | same |
| C = 16777216, L = 16777216 | p3 (gap) | client / files / log / list | Timeout (procedure 15 still running) / `peer_config-0`=16777236 / 583 `Invalid file length 16777228` and 583 `Refresh peer p3 for ADD … failed` by +20 s / p3 listed by the master | same |
| C = 16777216 | restart (gap) | master | `Failed to become active master … ReplicationException: Cannot get the list of peers` ← `Invalid file length 16777228` at 08:54:01 UTC; no `completed initialization` in 120 s | `c16/c16-restart-excerpt.txt`, `c16/readings.txt` |
| C = 16777216 | every reading | maxRotate / peersNoCrc | ≤ 16777236; peersNoCrc = sum of written rotate files at all 14 readings with a `peers/` dir (9 in `c4`) (final 41943088 = 8388628 + 16777224 + 16777236) | `cluster-check.txt` C4 |
| C = 4194304 | base | as above | absent; javap `long 4194304l` ×3; initialized 18 s | `c4/readings.txt`, `c4/cluster-run.out` |
| C = 4194304, L = 2097152 / 4194292 | q1, q2 (control) | client / file | OK / 2097172, 4194312 / listed | `c4/readings.txt` |
| C = 4194304, L = 4194305 / 8388608 | q4, q5 (A, over) | client / files / peersNoCrc / log / nonPeerRoot | Timeout / only `disabled` / 6291484 unchanged / `Data size 4194305 (8388608) is greater than max allowed size 4194304` 16 lines each, 16 retries each / +12585036 B, +25166910 B (3.0 L) | `c4/readings.txt`, `c4/c4-master-excerpt.txt` |
| both arms | INFO | `.crc` sidecars under `peers/` | none on disk (peersCrc 0 at every reading) | readings |
| both arms | INFO | nonPeerRoot per accepted add | p1 +67114081 B (8.0 L), p2 +159413759 B (9.5 L), q1 +16782425 B (8.0 L), q2 +33559553 B (8.0 L) | readings |

### 4.2 Conclusion and logic

1. **Validity** — Unit: both classes ran (Tests run 1, Failures 0, Errors 0), every expected row printed, timestamp varint 6 B so
   o = 10/11/12 as frozen, allocation counter on [observed: `run1/unit/unit-run.out`, `unit-check.txt` U0]. Cluster: both arms
   initialized in 18 s with `-Xmx4G`; `peers/` was absent at `base` and appeared with p1/q1, so the storage is `filesystem`; each
   PeerPad payload hit its target L exactly; the constant in each distribution was confirmed by `javap` [observed:
   `c16/cluster-run.out`, `c4/cluster-run.out`, `cluster-check.txt` C0]. Each case over the limit reached the storage step (the
   `Data size` cause in the master log for p4, p5, q4, q5) [observed: `c16/c16-master-excerpt.txt`, `c4/c4-master-excerpt.txt`].
   Both runs are valid.
2. **Readings** — Unusual: (a) no `.crc` sidecars were counted in either tier: in the unit tier `ChecksumFileSystem.listStatus`
   hides them [inferred: Hadoop's default path filter; INFO only]; in the cluster `find` saw none under `peers/` [observed:
   `peersCrc=0`] [inferred: HBase's rootdir filesystem does not write them here]; the A3 sidecar formula therefore had no
   reading, which carries no verdict weight. (b) `nonPeerRoot` fell from 599017028 to 444740731 B across the restart
   (`MasterData` 313737825 → 159461528) [observed: `c16/readings.txt`] — the aborted master's local-region recovery, outside every
   criterion. (c) The client's 60 s timeout returned after 69 s (connection set-up plus the RPC) [observed: `RESULT ms=`].
3. **Matched row** — Unit, A5 "**Confirmed — caps**: U0–U5 all hold and no Refuted reading": 49 of 49 items PASS, 0 REF
   [observed: `unit-check.txt`]. Cluster, A10 "**Confirmed — caps**: C0–C5 all hold and no Refuted reading": 59 of 59 PASS, 0 REF
   [observed: `cluster-check.txt`]. Secondary claim G held in both tiers.
4. **Excluded rows** — **Refuted — does not cap**: no non-crc file above C+o+8 in any unit row; no file for any L > C (unit
   `totalWithCrc=0`; cluster only `disabled`=0 for p4, p5, q4, q5 at `-post` and `-post60`); one file after five writes in every
   row; H > C allocated ≤ 104120 B against H up to 2^31−1; no OOM; peersNoCrc unchanged across 16–25 retries; no over-limit
   add returned OK [observed: `unit-check.txt`, `cluster-check.txt`]. **Partial**: needs an exact item of U2/U5 (unit) or
   C1/C3/C5 (cluster) to miss — none did. **Not confirmed**: needs U0/U4 (unit) or C0 (cluster) to fail — none did.
5. **Observed vs. inferred** — The verdicts rest only on observed criterion results. Inferred: the two explanations in part 2
   (sidecars, restart shrink); neither enters a criterion.
6. **Deviations and gaps** — None from the frozen runbook. The read-side heap claim is covered by the unit tier only (as
   filed, B3d). The cluster used `LocalFileSystem`, not HDFS (as filed, B3a).
7. **Core question** — Usage follows the constraint and stops at it. Every accepted payload produced one rotate file of exactly
   L + o + 8 bytes, so the largest file tracks the constant (1042 / 1048595 / 16777236 in the unit tier; in the cluster the accepted/refused boundary sits at 4194304 in the
   patched arm and at 16777216 in the shipped one), and every payload above the constant was refused at `RotateFile.java:163` with nothing written, in the unit tier
   and in a real master (parts 3, 4). The read check refuses a length prefix above the constant before allocating, while a
   prefix just below it allocates ≥ H (parts 3, 4). The constant caps the peer-storage disk per peer at C + 20 bytes and the
   per-read buffer at C bytes; it does not cap the master's procedure store, which took 3–9.5 L per add (part 2, §8 findings).

**Conclusion (one line):** Unit: A5 "Confirmed — caps" — confirmed. Cluster: A10 "Confirmed — caps" — confirmed. Secondary
claim (12-byte write/read gap) held in both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit-run.out` (two "Tests run: 1, Failures: 0, Errors: 0", no java left), `rows-TestRotateFileCap.txt` line 1 (`tsVarint=6`, `allocEnabled=true`), `c16/cluster-run.out` and `c4/cluster-run.out` (`initialized after 18s`, javap lines, "no HBase port listening"). |
| 2. Readings | yes | `c16/readings.txt` `peersCrc=0` in every SNAP; restart-pre/restart-post lines; `RESULT ms=69334/69752/69359`. |
| 3. Matched row | yes | `unit-check.txt` "49 checked (U0-U5, G), 0 missed … refuting readings 0" and `VERDICT unit (A5): Confirmed — caps`; `cluster-check.txt` "59 checked, 0 missed; refuting readings 0", `VERDICT cluster (A10): Confirmed — caps`. Verdict rows as in `run1/case-amended.FROZEN.md` A5/A10. Hand check of three items against the raw rows: C=16 MiB L=16777216 `f-0=16777236`, protoLen 16777228; p4-post60 `files=…p4/disabled=0,` only; q2 `peer_config-0=4194312`. |
| 4. Excluded rows | yes | No `REF` line in either check file; every rejected row in `rows-TestRotateFileCap.txt` shows `written=0 0 -1 0 0`. |
| 5. Observed vs. inferred | yes | The verdicts use criterion results only; inferred statements are labelled and carry no criterion. |
| 6. Deviations and gaps | yes | `FREEZE.txt` md5s equal the harness used (`unit-run.out` prints the test md5s `457a1f8a…`, `08731222…`). |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob at three unit values and two cluster values; direct disallow evidence (exception text naming L and C) for every over-limit case; positive controls moved (file sizes, alloc ≥ H at 1 MiB and 16 MiB). The uncapped procedure store is reported as a finding, not used against the claim, which is about `peers/` and the read buffer (B1). |

### 5.2 Run 2?

**No** — 2026-12-08. Every criterion holds with exact, deterministic readings (file sizes to the byte, exception texts), the
conclusion rests on no inferred statement, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers Confirmed — caps (estimate `positive`, effect `caps`).

**Claim tested:** With `FSReplicationPeerStorage` (`maxFileSize` = 16777216), a peer config whose serialized size L is greater
than 16777216 bytes is never written to disk (no `peer_config-*` file, no growth on retries); for L ≤ 16777216 the single rotate
file is exactly L + 20 bytes, so peer-storage disk per peer is at most 16777236 bytes; one `RotateFile` read never allocates a
buffer larger than `maxFileSize`. Secondary: L in 16777205..16777216 is written but cannot be read back. "Confirmed" below always
means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A5: U0–U5 all hold, 49/49 items, no refuting reading; secondary G held) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A10: C0–C5 all hold, 59/59 items, no refuting reading, cut-off at 16777216 and at the patched 4194304; secondary G held incl. the restart) | caps | run 1 + self-check | 2026-12-08 |

**Retry:** none (strong class; no unresolved doubt; no verdict item hinged on a design defect).

**Findings beyond the verdict.**
- **The 12-byte write/read gap is a real availability bug.** A peer config of 16777205..16777216 serialized bytes is accepted
  and stored, but every read fails (`RotateFile` compares the payload length on write, the protobuf length = payload + 12 on
  read). In a live master the RegionServer refresh then fails in a tight loop with no back-off (583 `Refresh peer p3 for ADD …
  failed` in ~90 s; master log 222858 → 3013427 B over p3's 96 s), the client's `addReplicationPeer` never completes, and **the next master start aborts**
  (`Failed to become active master … Cannot get the list of peers` ← `Invalid file length 16777228`). Upstream candidate:
  compare the serialized proto length on write, or the payload length on read. The existing `TestRotateFile.testMaxFileSize`
  does not cover it.
- **The master procedure store is not capped by this constant.** Each accepted `addReplicationPeer` grew the master's local
  store by 8–9.5 × L (p1 +67 MB for 8 MiB, p2 +159 MB for 16 MiB); each rejected one by 3–5 × L (p5: +168 MB for 32 MiB), and
  the rejected procedure retries forever (back-off up to 10 min by default) and resumes after restart.
- An aborted standalone master JVM stayed alive after `Failed to become active master`, and `stop-hbase.sh` could not stop it
  (pid file already gone); it needed `kill`.

**Feedback filed:** the case file's section D (in `case-amended.md`; the coordinator files it with the amendments A1–A11).
