# FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous — stage-4 results  <!-- file: results/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md -->

> **Case:** [`FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous.md)
>
> **Status:** verdict filed (2026-12-08 EST): audited and frozen 04:20:55 EST (09:20:55 UTC; node 02:20:55 MST); unit run 1
> 04:20:59–04:21:29 EST (node 02:20:59–02:21:29 MST); cluster run 1, cluster AD 04:21:38–04:32:58 EST, cluster E 04:33:14–04:38:35 EST
> (node clock 02:21–02:38 MST; HBase daemon log4j lines in UTC, 09:21–09:38); self-checked; no run 2
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** and cluster **Confirmed — caps**: no rotate file
> ever exceeded L + o + 8 (16,777,236 B at the shipped 16 MiB); payloads over the limit (unit L+1, 2L; S3, S4; the over-limit update of
> peer 1) left no file and no change, across 17–22 master retries and a master restart; the cut-off followed the operand at
> L = 1024 / 1 MiB / 16 MiB.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions table:
> B2f and B2g (unit), B3f and B3g (cluster), as amended by A3/A4 and A8/A9; "§9b–§9e" means B2a–B2e or B3a–B3e; and the case
> file's feedback section is its section D, not §10. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/`](../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/);
raw excerpts are in [`FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/run1/`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/run1/);
the protocol is [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file as filed (last changed in `e66a5b3e4`; repository HEAD `0b7ee56ac` at the start, the freeze and the filing; file unchanged in the repository), sha256 `46344d9be306404b17de9a5eb723f8a768f4ef96ec1bb4a3b3cd160b82641e42`. After the audit's amendments A1–A11 (dated 2026-12-08, frozen 04:20:55 EST = 09:20:55 UTC = node 02:20:55 MST, before any reading; only the source copy, `prep.sh` compile checks, the instrument-check arm X with a 2048-byte peer and the checkers' known-answer test had run), whole-file sha256 **`b85ae2b507b4e5e6577f490b6ff136385a2a3290c01cb1e9ac07012ae760bd41`** (read-only copy: [`run1/case-amended.FROZEN.md`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/run1/case-amended.FROZEN.md); freeze record with harness md5s: [`run1/FREEZE.txt`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/run1/FREEZE.txt)). No amendment after the freeze; the filed file adds only section D. The frozen hash goes in `_INDEX.md`. |
| **Harness** | [`../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/`](../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/): `TestRotateFileCapProbe.java`, `TestFSPeerStorageCapProbe.java` (B2c + A1/A2), `unit-run.sh` (B2e + A1), `check-unit.py` (A4 criteria); `prep.sh` (distribution copy, compile checks; A5, A10), `PeerSizeProbe.java` (B3c + A6), `cluster-run.sh` (B3e + A7; arm X = A10 instrument check), `hbase-site.xml`, `hbase-env.append.sh` (B3a + A5), `check-cluster.py` (A9 criteria), `synth-check.py` (A10 known-answer test of both checkers). All written before the freeze and unchanged since (md5s in `FREEZE.txt`, identical on the node). Uncommitted at run time (the coordinator files them). Instrument checks before the freeze: `prep.sh` (`run1/prep.out`): `mvn -pl hbase-client,hbase-replication test-compile` BUILD SUCCESS, `javap` of the copied distribution shows `long 16777216l` ×3 in `FSReplicationPeerStorage`, `PeerSizeProbe` compiled against `lib/*`; arm X (`run1/cX/`): 2048-byte peer → `OK`, `x1/peer_config-0` = 2066 B (known answer 2048 + 8 + 10), no `.crc`, `list` and `procs` parsed; `synth-check.py` (`run1/synth-check.out`): Confirmed / Refuted / Partial / Not confirmed as built, "ALL OK". |
| **Tiers and values** | Unit (B2 + A1–A4): `RotateFile` with L ∈ {1024, 1048576, 16777216 (shipped)} and n ∈ {L/2, L−o, L−o+1, L, L+1, 2L}; `FSReplicationPeerStorage` (constant 16777216) with S1 1048576, S2 16776192, S3 16778240, S4 33554432, S5 16777210, then the update of peer 1 to S3. Cluster (B3 + A5–A9): standalone HBase 2.6.7 (`hbase.replication.peer.storage.impl=filesystem`, HMaster `-Xmx2g`, CMS, ports 22181/26000–26030, retry back-off cap 30 s); cluster AD: runs A (S1, S2), B (S3, S4, +120 s), C (update 1 → S3), D (restart); cluster E (fresh): S5 + restart. The constant itself cannot be varied in a cluster (hard-coded; B3b); the unit tier varies the operand three orders of magnitude. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | B1/A2: disk bytes of each `peer_config-N` rotate file under `<rootdir>/peers/<id>/`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Hard-coded constant (A1). Unit: the `RotateFile` operand at L ∈ {1024, 1 MiB, 16 MiB (default)} (B2b); real constant driven with S1–S5. Cluster: payload swept across the fixed constant (B3b, reason given). |
| A. Core question | real resource measured, not only the counter (gap named) | Partly → Met | File sizes on disk (`getLen`, `stat`). B3d's `du -sb` counts directories (4096 B each), so the B3f relation could not be read from it — **A6/A8**: regular-file byte sums; `MasterData` is not banded (**A8**). |
| A. Core question | usage driven to the limit and past it | Met | n up to 2L; S4 = 2× the constant; S3 1 KiB over; boundary rows L−o, L−o+1, L, L+1. |
| B. Logic | each step says what it establishes | Met | B2h, B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | Exact sizes (B2f, B3f); **A3** lists every predicted size and every retained on-disk copy, adds the `get 3/4` and restart (slot flip) predictions; **A8** fixes the `.crc` claim (none in the cluster, `HFileSystem.java:90-94`). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g give meanings without verdict names — **A4/A9** add criteria U0–U3, C0–C5, GLOBAL, G and the four verdict rows. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow: `Data size N is greater than max allowed size L` (unit outcome; master log); ceiling: largest file L + o + 8 at three L. |
| B. Logic | alternative explanations and their controls | Met | Positive controls S1/S2 and n ≤ L; the storage-failure WARN shows the rejection is at UPDATE_PEER_STORAGE, not PRE_PEER_MODIFICATION; storage key checked by `peers/` appearing; fresh directories per case and per cluster. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate row, B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Met | Full recipe. |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | Output formats unspecified (**A2**); `list_procedures` prints each procedure's `stateMessage` with 16–32 MiB peer configs (**A6**: `PeerSizeProbe procs`); restart and stop handling (**A7**). |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly → Met | B2a `mvn … install` and B3a `mvn clean install` + assembly would write the shared `~/.m2` — **A1/A5**: per-case copy, `-pl … test` online, copy of the node's distribution. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 32 MiB payloads in a 2200 MiB surefire heap and a 2 GiB HMaster; < 1 GB of data; about 10 + 5 min of cluster time. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RotateFile.java:64-69, 71-92, 94-133, 137-150, 162-178`; `FSReplicationPeerStorage.java:93-115, 152-161, 163-187, 199-240` (constant at `:221`); `ReplicationPeerManager.java:113-128, 183-193, 231-245, 391-415, 431-443`; `ModifyPeerProcedure.java:260-303`; `ProcedureUtil.java:341-370`; `AddPeerProcedure.java:111-123`; `RefreshPeerProcedure.java:116-119`; `HFileSystem.java:90-94`; `list_procedures.rb:35-40`; `bin/hbase:853, 894`. All as cited (`~/hbase-2.6.7`, rel/2.6.7), after three line corrections made before the freeze (A6 ModifyPeerProcedure 294-302 / 282, A7 ReplicationPeerManager 433-439). |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| 1 | Per-case copy, no `mvn install`, online `-pl … test`, surefire counts, keep test data for `stat` | A1, 2026-12-08 (uncommitted; coordinator files) | shared `~/.m2`; runbook defect |
| 2 | Exact output formats; explicit ids for `get`; disabled peers | A2 | unspecified observables |
| 3 | Every predicted size, every retained on-disk copy, `get 3/4` predictions, 0-B resolution, claim vs secondary G | A3 | lessons of the last Hadoop batch and order 3 |
| 4 | Unit criteria U0–U3, GLOBAL, G and verdict rows | A4 | B2g had no verdict mapping |
| 5 | No build; distribution copy; per-cluster folders; client classpath with log4j | A5 | shared `~/.m2`; environment lessons |
| 6 | `PeerSizeProbe list/procs` instead of the shell; file-byte sums instead of `du -sb`; exact log patterns | A6 | 16–32 MiB shell lines; directory sizes in `du` |
| 7 | Scripted order; restart re-writes each peer (slot flip); forced stop of a master that never became active | A7 | exact runbook; `ReplicationPeerManager.java:433-439` |
| 8 | No `.crc` in the cluster; `MasterData` not banded; every sample bounded | A8 | `HFileSystem.java:90-94`; band only what B1 needs |
| 9 | Cluster criteria C0–C5, GLOBAL, G and verdict rows | A9 | B3g had no verdict mapping |
| 10 | Instrument checks: arm X known answer, checker known-answer test | A10 | lesson of order 15 |
| 11 | Cleanup and trimming | A11 | stage-4 rules |
| 12 | Stage 3: B2a/B3a should not prescribe `mvn install`; `list_procedures` is unusable with multi-MiB peer configs | left for stage 3 | method feedback, no verdict weight |

**Agreement criteria** — not filled (no run 2).
## 2. Environment

| Field | Run 1 | Run 2 (fresh AI session, if done) |
|---|---|---|
| Date | 2026-12-08, 04:07–04:50 EST (node 02:07–02:50 MST) | not done |
| Node (CloudLab name and type) | `pc75` (`node3.jason92-326665…`, 40 cores, 125 GiB RAM); session node `pc63` | |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` | |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for tests, daemons and the client | |
| Ant (`ant -version`) | n/a (Maven 3.6.3, online) | |
| Local source copy (from `systems/hbase/source/` at repository commit …) | `copy-source.sh pc75:<run>/src` at HEAD `0b7ee56ac` (rel/2.6.7 baseline; [`run1/copy-source.out`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/run1/copy-source.out)); distribution: a copy of the node's `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07 with `-Dhadoop.profile=3.0`; `hbase-replication-2.6.7.jar` md5 `c5e9e25a…`, constant `16777216` by `javap`) | |
| Case-file commit / harness commit | case `e66a5b3e4` (unchanged at HEAD `0b7ee56ac`); harness uncommitted at run time | |
| Storage for node data | `/mydata` local disk on pc75 (`LocalFileSystem` rootdir; unit test data under the copy's `target/test-data`) | |
| Full logs (path, outside the repo) | `pc75:/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2-run1/` (`prep.out`, `unit/`, `cX/`, `cAD/`, `cE/` with `logs/`); trimmed to 5.6 MB (5614355 B) (source, distribution, data dirs and `target/` deleted, A11) | |

Clocks: pc63 EST, node shells MST, HBase daemon log4j lines UTC. Heap/GC confirmed in run: surefire JVM max heap 2051014656 B
(`-Xmx2200m`), `PS Scavenge;PS MarkSweep`, `LocalFileSystem`, timestamp varint 6 B (`RF-ENV`,
[`run1/unit/rows-TestRotateFileCapProbe.txt`](FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous/run1/unit/rows-TestRotateFileCapProbe.txt));
HMaster `-Xmx2g -XX:+UseConcMarkSweepGC`, `MaxHeapSize=2147483648` in both clusters (`FLAGS`/`MAXHEAP`, `run1/cAD/readings.txt`, `run1/cE/readings.txt`).

## 3. Runbook defects

None during run 1 (no step failed to run as written; no amendment after the freeze). Defects found in the audit and fixed before
the freeze are A1, A5 (`mvn install` in B2a/B3a), A6 (`list_procedures`, `du -sb`) and A7 (restart reading of "files unchanged").

Instrument notes found after the readings (no effect on any criterion; recorded, not fixed, because the harness is frozen):
- `cluster-run.sh`'s `mpid()` (an `awk` over `ps`) also matches its own `awk` command line, so the `masterAlive` field of a sample
  reads `yes` even when no master runs (`D-stopped`, `E-stopped`). While a master runs, `head -1` returns the master (lower pid; the
  INIT/STOP pids agree with it). The C0 item "master alive at every AD sample" is therefore backed by other readings: every stage's
  `list`/`procs` call succeeded right after its sample, and the master log kept growing (`masterLog` 83363 → 237482 B before D)
  [observed: `run1/cAD/readings.txt`, `run1/cAD/list-*.out`, `run1/cAD/procs-*.out`].
- The checkers print their verdict labels as "(A5)" / "(A10)"; the criteria are amendments **A4** and **A9** of this file (a label
  slip in the frozen scripts; the logic is as written in A4/A9).
- `PeerSizeProbe`'s `PAD` field `predFile` is L + 20, informational only (not read by any criterion; the A3/A8 sizes are used).
- `run1/synth-check.out` was regenerated after the freeze with the identical `synth-check.py` (md5 in `FREEZE.txt`) to keep its
  output; the pre-freeze run printed the same "ALL OK".

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command log:** `…/run1/unit/unit-run.out`, `…/run1/cAD/cluster-run.out`,
`…/run1/cE/cluster-run.out`; criteria applied in `…/run1/unit/unit-check.txt` (142 items) and `…/run1/cluster-check.txt` (83 items).

### 4.1 Readings

**Unit tier** (`run1/unit/unit-check.txt` applies A4 to `run1/unit/rows-*.txt` and `run1/unit/stat-rotate.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U0 surefire | `TestRotateFileCapProbe`, `TestFSPeerStorageCapProbe`: Tests run 1, Failures 0, Errors 0 | `run1/unit/unit-run.out`, `mvn-*.log` |
| U0 environment | `tsVarint=6`, max heap 2051014656, Parallel GC, `LocalFileSystem`; 18 RF rows, 12 PEER rows; every L = target; 15 rotate files by `stat` | `rows-TestRotateFileCapProbe.txt`, `rows-TestFSPeerStorageCapProbe.txt`, `stat-rotate.txt` |
| U1 write disallow (6 rows) | n = L+1 and 2L at every L: `IOException:Data size n is greater than max allowed size L`, no `f-*` file, read-back `null` (e.g. `Data size 33554432 is greater than max allowed size 16777216`) | `rows-TestRotateFileCapProbe.txt` |
| U2 size follows n up to the cap (12 rows) | one `f-0` of exactly the A3 size: 530 / 1032 / 1033 / 1042 (L=1024); 524307 / 1048584 / 1048585 / 1048595 (1 MiB); 8388628 / 16777224 / 16777225 / 16777236 (16 MiB); measured o = 10 / 11 / 12; largest per L = L + o + 8 | same, `stat-rotate.txt` |
| U3 constant wired | S1, S2, S5 `ok`: `disabled=0` + `peer_config-0` = 1048595 / 16776212 / 16777230; S3, S4 `ReplicationException:Could not add peer with id=3 (4)…` ← `IOException:Data size 16778240 (33554432) is greater than max allowed size 16777216`, directory only `disabled=0`; update 1 → S3: `…save changes to the replication peer 1` ← `Data size 16778240 …`, peer 1 still `peer_config-0` = 1048595; `get 1` = `ok padLen=1048530 L=1048576`; `get 2` ok L=16776192; `get 3/4` "…shouldn't be empty, peerId=3/4" | `rows-TestFSPeerStorageCapProbe.txt` |
| GLOBAL | no rotate file above L + o + 8 in any row or `stat` line; no `f-*` for n > L; no `peer_config-*` for peers 3, 4 | `unit-check.txt` |
| G (secondary, 12 items) | read-back ok for L/2 and L−o; `Invalid file length n+o′` for L−o+1 and L (1025/1034, 1048577/1048587, 16777217/16777228); `get 5` and `listPeerIds()` fail with `Invalid file length 16777222` | both rows files |
| INFO | `.crc` sidecars exist in the unit tier (`raw=`: `.peer_config-0.crc` 8204 B at 1 MiB, 131076 B at S2, 131084 B at S5; `.disabled.crc` 8 B); hidden from `listStatus`, not banded (A3) | `rows-TestFSPeerStorageCapProbe.txt`, `stat-all.txt` |

**Cluster tier** (`run1/cluster-check.txt` applies A9 to `run1/cAD/readings.txt`, `run1/cE/readings.txt`)

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 16777216 | start (AD) | init / flags / `peers/` | initialized 18 s; `-Xmx2g -XX:+UseConcMarkSweepGC`, MaxHeapSize 2147483648; `peers/` absent | `cAD/readings.txt` |
| L = 1048576 (S1) | A (control) | client / files / list | OK 1.4 s / `1/disabled`=0, `1/peer_config-0`=1048595 / listed `enabled=false`, L 1048576 | `cAD/readings.txt` |
| L = 16776192 (S2) | A (control) | same | OK 3.4 s / `2/peer_config-0`=16776212 / listed, L 16776192 | same |
| L = 16778240 (S3) | B (over) | client / files post, +120 s / log | `TIMEOUT … procedure 13 is still running` (129.2 s) / only `3/disabled`=0 at both samples / `Data size 16778240 is greater than max allowed size 16777216` and `AddPeerProcedure update peer storage for peer 3 failed` 9 → 17 (back-off 1, 2, 4, 8, 16, 30 s) | `cAD/readings.txt`, `cAD/cAD-master-excerpt.txt` |
| L = 33554432 (S4) | B (over) | same | TIMEOUT (129.3 s) / only `4/disabled`=0 / `Data size 33554432 …` and storage-failure WARN for peer 4 9 → 13 | same |
| — | B | procs / list / pre-check | `AddPeerProcedure` pid 13, 14 `WAITING_TIMEOUT`; list = {1, 2}; `pre check is failed` 0 | `cAD/readings.txt`, `cAD/procs-B.out` |
| L = 16778240 (update 1) | C (over) | client / files / log / list | TIMEOUT (129.2 s) / peer 1 still `peer_config-0`=1048595 / `UpdatePeerConfigProcedure update peer storage for peer 1 failed` ×9, `Data size 16778240` 17 → 31 / list peer 1 L 1048576; `UpdatePeerConfigProcedure` pid 15 `WAITING_TIMEOUT` | `cAD/readings.txt`, `cAD/cAD-master-excerpt.txt` |
| — | D (restart) | init / files / log / list | initialized 15 s; `peersNoCrc` 17824807 before and after; peers 1, 2 now `peer_config-1` = 1048595 / 16776212 (slot flip, A7), peers 3, 4 only `disabled`; after restart storage-failure WARN for 3, 4 and update-1 ×6 each, `Data size 16778240` ×12, `33554432` ×6; list {1: S1, 2: S2}; pids 13–15 `WAITING_TIMEOUT` | `cAD/readings.txt` |
| every AD sample | GLOBAL | max `peer_config` / `peersNoCrc` | ≤ 16776212 / ≤ 17824807 (final 17824807 = 1048595 + 16776212); `peersCrc` 0 everywhere | `cluster-check.txt` |
| L = 16777210 (S5) | E (fresh cluster) | client / files | TIMEOUT (129.5 s, procedure 9 still running) / `5/peer_config-0`=16777230 (≤ 16777236) | `cE/readings.txt` |
| — | E (G, secondary) | log / restart | `Invalid file length 16777222 …` and `Refresh peer 5 for ADD … failed` ×816 in ~2 min (master log 3.9 MB); restart: `Failed to become active master` ← `Cannot get the list of peers` ← `Invalid file length 16777222` after 8 s, no `completed initialization`; JVM stayed alive and was killed | `cE/readings.txt`, `cE/cE-master-excerpt.txt`, `cE/cluster-run.out` |
| INFO (A8, not banded) | A–E | `MasterData` `du -sb` | 0.1 MB → 8.5 MB (S1) → 160.6 MB (S2) → 210.9 MB (S3 rejected) → 219.3 MB (S4 rejected) → 270.7 MB (update rejected) → 86.1 MB after the restart; E: 88.4 MB after S5 | `cAD/readings.txt`, `cE/readings.txt` |

### 4.2 Conclusion and logic

1. **Validity** — Unit: both classes ran (Tests run 1, Failures 0, Errors 0), every expected row printed, `tsVarint` 6 so o = 10/11/12
   as frozen, and `stat` saw the 15 predicted rotate files [observed: `run1/unit/unit-run.out`, `unit-check.txt` U0]. Cluster: both
   clusters initialized with `-Xmx2g`; `peers/` appeared under the rootdir with peer 1, so the storage is `filesystem`; every payload hit
   its target L; S1/S2 were stored; and both over-limit payloads reached the storage step with the line-163 message (`Caused by:
   java.io.IOException: Data size 16778240 / 33554432 is greater than max allowed size 16777216`) [observed: `cAD/readings.txt`,
   `cAD/cAD-master-excerpt.txt`, `cluster-check.txt` C0]. No OOM. Both tiers are valid.
2. **Readings** — Unusual: (a) the `masterAlive` field is unreliable while the master is down (§3); C0's liveness item rests on the
   successful `list`/`procs` calls and log growth instead [observed: `cAD/list-*.out`, `cAD/procs-*.out`]. (b) `MasterData` fell from
   288.5 MB to 86.1 MB across the restart [observed: `cAD/readings.txt`] — local-region recovery and WAL cleanup [inferred], outside
   every criterion. (c) `PROC-COUNT` includes procedures the script filters out (claim-queue children after the restart); the criteria
   count only `AddPeerProcedure`/`UpdatePeerConfigProcedure` [observed: `cAD/procs-D.out`]. (d) The client's 120 s timeout returned
   after ~129 s (connection set-up and the 16–32 MiB RPC) [observed: `RESULT ms=`].
3. **Matched row** — Unit, A4 "**Confirmed — caps**: U0–U3 and GLOBAL all hold, no refuting reading": 142 of 142 items PASS, 0 REF
   [observed: `unit-check.txt`]. Cluster, A9 "**Confirmed — caps**: C0–C5 and GLOBAL hold, no refuting reading": 83 of 83 PASS, 0 REF
   [observed: `cluster-check.txt`]. Secondary claim G held in both tiers.
4. **Excluded rows** — **Refuted — does not cap** (B2g rows 2–3, B3g rows 2–3): no rotate file above L + o + 8 in any unit row or
   `stat` line; no `f-*` for any n > L; no `peer_config-*` for S3/S4 in either tier at any sample (only `disabled`=0), including after
   17 and 13 retries and after the restart; the over-limit update left peer 1's single 1,048,595-B file in place in both tiers and
   `get`/`list` still returned S1; no over-limit call returned OK; `peersNoCrc` never exceeded 17,824,807 [observed: `unit-check.txt`,
   `cluster-check.txt`]. **Partial**: needs an item of U1–U3/GLOBAL or C1–C5/GLOBAL to miss — none did. **Not confirmed**: needs U0 or
   C0 to miss (including "S3/S4 time out but no Data size lines" and "S1/S2 fail to store") — none did.
5. **Observed vs. inferred** — The verdicts rest only on observed criterion results. Inferred: part 2 (b) (cause of the
   `MasterData` drop), which enters no criterion.
6. **Deviations and gaps** — None from the frozen runbook. Instrument notes in §3 (liveness field, label slip) do not change any
   criterion result. The constant itself could not be varied in the cluster (hard-coded; as filed, B3b); the operand sweep is the
   unit tier's. The cluster used `LocalFileSystem`, not HDFS (as filed, B3a).
7. **Core question** — Usage follows the constraint and stops at it. Every accepted payload produced exactly one rotate file of
   n + 8 + o′ bytes, so the largest file tracks the operand (1042 / 1048595 / 16777236 at L = 1024 / 1 MiB / 16 MiB), and every payload
   above it was refused at `RotateFile.java:163` before any byte was written (parts 3, 4) — in the unit tier and in a real HMaster, where
   the refused `AddPeerProcedure`/`UpdatePeerConfigProcedure` retried indefinitely (also after a restart) without ever writing a file.
   The constant caps the stored peer-config bytes per file at 16 MiB + 20 B; it does not cap the master's procedure store, which grew by
   about 270 MB over runs A–C, rejected payloads included (§8 findings).

**Conclusion (one line):** Unit: A4 "Confirmed — caps" — confirmed. Cluster: A9 "Confirmed — caps" — confirmed. Secondary claim G
(12-byte write/read gap) held in both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit/unit-run.out` (two "Tests run: 1, Failures: 0, Errors: 0", 15 `STAT` lines, no java left), `unit/rows-TestRotateFileCapProbe.txt` line 1 (`tsVarint=6`), `cAD/readings.txt` (`INIT start ok 18s`, `FLAGS -Xmx2g`, `A-1-post … 1/peer_config-0=1048595`), `cAD/cAD-master-excerpt.txt` (`Caused by: java.io.IOException: Data size 16778240 / 33554432 is greater than max allowed size 16777216`, lines 581, 792). |
| 2. Readings | yes | `cAD/readings.txt` `D-stopped … masterAlive=yes` after `STOP ok 88826` (the self-match, §3); `D-post MasterDataDu=86131071`; `RESULT ms=129227/129336/129238`, `cE` 129479. |
| 3. Matched row | yes | `unit-check.txt` "142 items: PASS 142, MISS 0, REF 0", `VERDICT … Confirmed — caps`; `cluster-check.txt` "83 items: PASS 83, MISS 0, REF 0". Hand check against raw rows: unit `L=16777216 n=16777216` → `f-0=16777236`, read `Invalid file length 16777228`; cluster `C-post files=…1/peer_config-0=1048595,3/disabled=0,4/disabled=0`; `D-post …1/peer_config-1=1048595…`; `E-post 5/peer_config-0=16777230`. Verdict rows as in `run1/case-amended.FROZEN.md` A4/A9. |
| 4. Excluded rows | yes | No `REF` line in either check file; every rejected RF row shows `nFiles=0 maxFile=-1`; `B-post120` files show only `3/disabled=0,4/disabled=0` for peers 3, 4. |
| 5. Observed vs. inferred | yes | Verdicts use criterion results only; the one inferred statement is labelled and carries no criterion. |
| 6. Deviations and gaps | yes | `FREEZE.txt` md5s equal the files the run used (`unit-run.out` prints the test md5s `45346995…`, `597234bd…`; harness md5s on the node identical). The liveness-field defect was checked against `list-*.out`/`procs-*.out`, which exist for every AD stage (A, B, C, D) and parsed. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the operand at three L; direct disallow evidence (exception text naming n and L, the storage-failure WARN at UPDATE_PEER_STORAGE) for every over-limit case; positive controls (S1, S2, n ≤ L) produced files of the predicted sizes. The uncapped procedure store is reported as a finding, not used against B1, which is about `peers/`. |

### 5.2 Run 2?

**No** — 2026-12-08. Every criterion holds with exact, deterministic readings (file sizes to the byte, exception texts), the
conclusion rests on no inferred statement, and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — both tiers Confirmed — caps (estimate `positive`, effect `caps`).

**Claim tested (B1):** With `hbase.replication.peer.storage.impl=filesystem`, a replication peer config whose serialized size
`data.length` is at most 16,777,216 bytes is stored as a single `peer_config-N` file of size `data.length + 19..20`; a config with
`data.length > 16,777,216` creates no `peer_config-N` file and leaves an existing one unchanged; so the bytes stored per peer config
file never exceed 16,777,236. "Confirmed" below always means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (A4: U0–U3 and GLOBAL hold, 142/142 items, no refuting reading; secondary G held) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (A9: C0–C5 and GLOBAL hold, 83/83 items, no refuting reading, through retries and a restart; secondary G held incl. the failed restart in run E) | caps | run 1 + self-check | 2026-12-08 |

**Retry:** none (strong class; no unresolved doubt; no verdict item hinged on a design defect — the liveness-field defect in §3 is
backed by other observed readings and enters no deciding item alone).

**Findings beyond the verdict.**
- **The 12-byte write/read gap is a real availability bug** (also found by the sibling case `…-write-maxFileSize--autonomous`). A peer
  config of 16,777,205…16,777,216 serialized bytes is accepted and stored (`peer_config-0` = 16,777,230 B for S5), but every read
  fails, because `RotateFile` compares the payload length on write and the protobuf length (payload + 12) on read. In a live master the
  RegionServer refresh then fails in a tight loop (816 `Refresh peer 5 for ADD … failed` in ~2 min, master log 3.9 MB), the client's
  `addReplicationPeer` never completes, and **the next master start aborts** (`Failed to become active master` ← `Cannot get the list of
  peers` ← `Invalid file length 16777222`), with the aborted standalone JVM left alive until killed. Upstream candidate: compare the same
  length on both sides.
- **The master procedure store is not capped by this constant**: `MasterData` grew from 0.1 MB to 270.7 MB over two accepted and three
  rejected peer operations (S2 alone +152 MB, ≈ 9 × L; the rejected S3 +50 MB, ≈ 3 × L), and each rejected procedure retries forever
  (back-off capped at 10 min by default) and resumes after a restart.
- **A restart re-writes every peer's config file** (`ReplicationPeerManager.create`, `ReplicationPeerManager.java:433-439`): the rotate
  slot flips (`peer_config-0` → `peer_config-1`) at each master start [observed: `D-post`].

**Feedback filed:** the case file's section D (in `case-amended.md`; the coordinator files it with the amendments A1–A11).
