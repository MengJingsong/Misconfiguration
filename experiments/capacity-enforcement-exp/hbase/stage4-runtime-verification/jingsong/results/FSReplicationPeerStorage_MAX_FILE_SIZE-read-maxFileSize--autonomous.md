# FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous — stage-4 results  <!-- file: results/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md -->

> **Case:** [`FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous.md)
>
> **Status:** verdict filed (2026-12-08): audited and frozen 04:15:13 EST; unit tier 04:15:15–04:15:39 EST; cluster tier
> attempt 1 stopped by runbook defect 1 (A9) at 04:20 EST, attempt 2 04:20:49–04:32:59 EST; self-checked; no run 2.
> Clocks: session node `pc63` EST; node `pc99` MST = EST − 2 h; HBase, surefire and Maven logs UTC = EST + 5 h; probe, case
> windows and JFR event times are Unix epoch milliseconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps. A header-only peer file
> with length L made `RotateFile.read` allocate exactly align8(L+16) bytes when L ≤ M and nothing of that size when L > M, with the
> exact `Invalid file length L, … M` rejection, at M = 1/16/64 MiB (unit) and with the stock 16 MiB, a 64 MiB and an unbounded
> `hbase-replication` jar in a standalone HMaster (cluster: JFR events at `RotateFile.java:80` of 16,777,232 / 16,777,240 /
> 50,331,664 B under the caps that admit them, none for the rejected L; the unbounded control allocated 536,870,928 B twice).
>
> **Agent:** autonomous (the suffix of the case-file stem). In this file, "§9a" means each tier's predictions and conclusions table:
> B2f and B2g for the unit tier, B3f and B3g for the cluster tier, as amended by A3/A4 and A6–A8. "§9b–§9e" means B2a–B2e or
> B3a–B3e, and the case file's feedback section is its section D, not §10. There is one results file per case file.

**Layout.** This is HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`, and the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`. Other locations:
- Harness: [`../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous/`](../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous/).
- Raw excerpts: `FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous/run1/` (`unit/`, `cluster/`, `cluster/out/<jar>/`, `cluster/attempt1/`).
- Protocol: [`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).
- Node: [`../environment.md`](../environment.md).
- Companion case (same `RotateFile`, write side): order 17, `FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous`, run independently on `pc75`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, committed in `e66a5b3e4`; repository HEAD `0b7ee56ac` at the freeze. sha256 as filed: `da51ce0cc35b2c53a2d6659aa2005cd76ebfaf8b6d6631b2c5ba3c0d9f77269f`. After the audit's amendments A1–A8 the whole-file sha256 is **`9e1d1dbd1cf96724343f28b2f73d35a5d8cce7d9c88033ad9e8dc428c499a114`**, frozen **2026-12-08 04:15:13 EST** (09:15:13 UTC) before any reading (read-only copy `run1/case-amended.FROZEN.md`, `run1/FREEZE.txt`). Only two things ran before the freeze: a `test-compile` of both probe classes (`run1/unit/precheck-test-compile.log`, BUILD SUCCESS) and the cluster script's `precheck` mode (distribution copy, conf, `javac` of the probe and the JFR reader; no daemon; `run1/cluster/cluster-run-precheck.log`). One runbook-only amendment followed during the cluster tier, before any cluster reading was used: A9 (sha256 `e67408b3f7cc55e5d373c560ac826c84fe211df884171dca76bfec5841a5c2c5`, `run1/amendment-sha256.txt`); predictions and conclusions tables unchanged. Section D was added after the verdict, so the final file's hash differs. |
| **Harness** | [`../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous/`](../harness/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous/). Unit tier: `TestRotateFileCapProbe.java` (hbase-client), `TestFSPeerStorageCapProbe.java` (hbase-replication), `unit-run.sh`. Cluster tier: `cluster-run.sh` (precheck / variants / run), `PeerProbe.java` (client), `JfrExtract.java` (JFR reader). Both: `analyze.py` (the frozen bands of A4 and A7), `amend.py` (writes A1–A8 into the case copy). md5 sums at the freeze: `run1/FREEZE.txt`; `cluster-run.sh` changed once by A9 (`run1/harness-md5-after-A9.txt`). The harness was uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): `RotateFile` with M ∈ {1, 16, 64} MiB and header-only files L ∈ {M−1, M, M+1, 4·M, 2³¹−1}; control M = `Long.MAX_VALUE`, L = 256 MiB; write/read boundary D ∈ {M−12, M−11, M, M+1} at M = 16 MiB; the real `FSReplicationPeerStorage` (16 MiB) with L ∈ {16,777,215; 16,777,217; 1 GiB} and a peer of D ∈ [M−11, M] bytes. Cluster (B3): HBase 2.6.7 standalone, `hbase.replication.peer.storage.impl=filesystem`, three `hbase-replication` jars — stock (16 MiB), A (64 MiB), control U (`Long.MAX_VALUE`) — each with a baseline add and crafted headers L ∈ {16,777,215; 16,777,217; 48 MiB; 512 MiB}; optional `addbig` + restart (stock, recorded only). |
| **Audit bottom line** | **Ready after amendments**, 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the heap `byte[length]` that one read of a peer file allocates (`RotateFile.java:80`), `length` being the file's 4-byte header compared at `:76`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | A hard-coded constant (A1). Unit: the same check through the public constructor at 1/16/64 MiB plus ∞; cluster: rebuilt `hbase-replication` jars at 16 MiB (stock), 64 MiB and ∞ (B3a/B3b). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Bytes the reading thread allocates (`ThreadMXBean`, unit) and JFR allocation events with the exact size and the allocating frame (cluster), not the header value. Gap named in B2d (per-thread total, not per object); A3 sizes it. |
| A. Core question | usage driven to the limit and past it | Met | A 4-byte file reaches any L by construction; M−1, M, M+1 at every M; 2³¹−1. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows; controls B2h/B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | "≈ L", "≈ 3·D", "none ≥ 1 MiB" had no stated instrument resolution or allowance. **Amended** (A3, A4, A7): exact align8(L+16) sizes, 1 MiB (unit) / 64 B (JFR) allowances, recorded-only items named. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words; the probe outcome and secondary rows had no stated weight. **Amended** (A4, A7, A8). |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: the exact `Invalid file length <L>, … <M>` message (unit: exception; cluster: master log), with no allocation of that size from `RotateFile`. |
| B. Logic | alternative explanations and their controls | Met | ∞ control in both tiers; Δ₀ / baseline add; stack filter on `RotateFile.read(Path)` line 80; fresh directory / peer id per case; `javap` on every jar. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3 and B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | The filed runbook used `mvn install` (would overwrite the shared `~/.m2`), a full cluster build, JDK 11 runtime with JDK 11 GC-log flags, `/mydata/<user>/…` paths, and an unbounded "wait ≤ 10 s" before remove. **Amended** (A1, A5, A6). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met | No warm-up before the first allocation reading (orders 7/14 lesson); per-case JFR window undefined; U run only at 512 MiB; two reads per accepted add (`FSReplicationPeerStorage.java:99,231`) not counted. **Amended** (A2, A6). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | JDK 8 `1.8.0_514` with JFR and `jfr`, Maven 3.6.3, `~/.m2` 2.6.7 artifacts and the built distribution on `pc99`; harness listed in B2a/B3a, written in step 1. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Largest allocation 256 MiB (unit, 2.2 GB heap) and 2 × 512 MiB (U, 2 GiB heap); files are 4 bytes (peer of 16 MiB once); ≈ 25 min. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `RotateFile.java:64-69,71-92,114-133,137-150,162-178`; `FSReplicationPeerStorage.java:81-84,93-115,117-130,163-187,199-218,220-233`; `ReplicationStorageFactory.java:33-38,43-54`; `ReplicationPeerManager.java:113-127,184-192,428-442`; `ModifyPeerProcedure.java:295-302`; `ProcedureUtil.java:341-352`; `ReplicationPeerConfigUtil.java:393-396`; `VerifyWALEntriesReplicationEndpoint` extends `BaseReplicationEndpoint`. All as cited. Not in the file: `addPeer` reads the existing directory twice (`:99` and `write()`'s `read()` at `:231`), and `removePeer` fails when the peer directory is already gone (`:124-126`) — the latter became runbook defect 1. |

**Retained copies and noise counted before the freeze (A3, A6 (5), A7).** A header-only `read()` holds one `byte[L]` (align8(L+16)
bytes with the 16-byte array header); everything else in the window is small (two `fs.open` with 4 KiB-scale buffers, an
`EOFException` and a `FileNotFoundException` with stack traces, log objects): allowance 1 MiB. A successful `read()` of a D-byte
payload holds three D-sized arrays (`byte[D+12]`, the protobuf parse copy, `toByteArray()`), expected 3·D + 72 B + small
(recorded; band the filed [D, 4·D]). In the daemon, an accepted add reads the crafted file twice (existence check and `write()`'s
initialising read), so two `byte[L]` per add are expected (recorded; the claim needs ≥ 1). The RegionServer's refresh reads the new,
small peer file. JFR records the exact object size of every outside-TLAB / new-TLAB allocation: allowance 64 B. Warm-up arm built
into both probe classes, finalization + GC before every measured call (A2).

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Node paths; `copy-source.sh` copy; no `mvn install` (unit) and `mvn package` only for the variant jars; SmallTests tag; one looping `@Test`; JDK 8 runtime with JDK 8 GC-log flags and JFR repository in the run folder; distribution copy; `start-hbase.sh`/`stop-hbase.sh` with pid wait | Applied 2026-12-08, uncommitted (frozen sha256 above) | Filed builds would overwrite the shared `~/.m2`; the node's HBase JDK is 8 (`-Xlog:gc*` is JDK 9+) |
| R2 (A2) | Discarded warm-up arm; GC + finalization before each measured call; Δ₀ ×3; own directory/root per case | Applied 2026-12-08 | Orders 7/14 lesson (first-baseline noise); a crafted directory must not fail a later case |
| R3 (A3, A4) | Exact align8(L+16) bands with a 1 MiB allowance; source count of the three copies on a successful read; verdict words; secondary rows named | Applied 2026-12-08 | Last-batch lesson (count every copy; state the allowance); order-3 lesson (band only what the claim needs) |
| R4 (A6, A7, A8) | Fresh data per jar; U at all four L; JFR window and stack filter; two reads per accepted add; exact log line; probe outcome and `addbig` recorded only | Applied 2026-12-08 | Group B/C: exact observables and stop conditions; the RegionServer refresh also reads a big peer, so the filed "add returns OK" for `addbig` is not certain from source |
| R5 (A9) | Unblock (`rm -rf`) only an add that did not return OK | Applied 2026-12-08 during the cluster tier (runbook defect 1) | Removing an accepted peer's directory makes `removePeer` fail for ever |
| R6 | State in the file that `RotateFile` is shared with the write side (the companion case, order 17) and that the cap is per read, so the per-add total is 2 × L (accepted) — and that the RegionServer reads the file too | Left for stage 3 | Not needed for the verdict |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08. Session node `pc63` EST; node clock MST = EST − 2 h; HBase/surefire/Maven logs UTC = EST + 5 h; probe results, case windows and JFR events in Unix epoch ms. |
| Node (CloudLab name and type) | `pc99` (`node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o18 throughout (`jingsong-hbase-s4 o18 …`, checked by every script run). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`, JFR backport with `bin/jfr`) for build, tests, daemon, probe and JFR reader; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc99:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at repository commit `0b7ee56ac`; only the two probe classes added (`git status`: two untracked files, `run1/unit/unit-run-precheck.log`); the variant edits of `FSReplicationPeerStorage.java:221` were restored and the module cleaned (`run1/cluster/cluster-run-variants.log`) |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-07) at `$B/cluster/hbase`; `HBase 2.6.7`; `lib/hbase-replication-2.6.7.jar` is the only jar with `FSReplicationPeerStorage` (`run1/cluster/cluster-run-precheck.log`). Jars by `javap`: stock `MAX_FILE_SIZE = 16777216` (md5 `c5e9e25a…`), A `67108864` (`9b6b9c37…`), U `9223372036854775807` (`85d80973…`); the stock jar was put back at the end |
| Case-file commit / harness commit | case file `e66a5b3e4`; harness uncommitted at run time (md5 in `run1/FREEZE.txt`; `cluster-run.sh` after A9 and `analyze.py` after the §3 defect-2 fix in `run1/harness-md5-after-A9.txt`) |
| JVMs | Unit: surefire fork `-Xmx2200m -Xms1000m`, Parallel GC (`PS Scavenge;PS MarkSweep`), max heap 2,051,014,656 B, `LocalFileSystem` (`ENV` lines, `run1/unit/lines-*.txt`). Cluster: standalone master JVM `-Xmx2g -XX:+UseConcMarkSweepGC` (`MaxHeapSize=2147483648`), JFR recording `cap` (profile settings), initialised in 19 s for each jar (`run1/cluster/cluster-run-run.log`) |
| Storage for node data | `/mydata` (local LVM, 753 GB, 688 GB free); unit files under `$B/src/<module>/target/test-data`; cluster `hbase.rootdir=file://$B/cluster/hb-run/root` |
| Full logs (path, outside the repo) | `pc99:/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1/` (`unit/`: surefire output and reports; `cluster/out/<jar>/`: master logs, GC logs, `cap-exit.jfr`, JFR extracts, `jstat`; `cluster/attempt1/`), trimmed after the run to 37 MB (§8) |

`$B` = `/mydata/jingsong-s4-hbase/FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize-run1`.

## 3. Runbook defects

| # | Run | Step (§9b–§9e) | Problem | Fix | Decision (date) | Case-file commit with the fix |
|---|---|---|---|---|---|---|
| 1 | run 1, cluster, attempt 1 (09:18:36–09:20 UTC) | B3c step 4 | The filed step 4 removes `peers/pL` in every case. In the first accepted case (stock, L = 16,777,215) the add had already replaced the crafted file with the real peer (`peer_config-0` 102 B + `disabled`); after the `rm -rf`, `removePeer` threw `Can not delete …/peers/p16777215` (`FSReplicationPeerStorage.java:124-126`) and the `RemovePeerProcedure` retried with backoff (14 retries in 60 s), so the remove never finished (`run1/cluster/attempt1/hbase-…master….log`, `run1/cluster/attempt1/cluster-run-run.log`) | Unblock only an add that did not return `OK`. Amendment A9; `cluster-run.sh` changed accordingly | B3f/B3g unchanged; attempt 1 stopped cleanly (`stop-hbase.sh`, JVM gone), cluster tier restarted from its beginning with fresh data (2026-12-08 04:20 EST) | uncommitted; case copy sha256 after A9 `e67408b3…` (`run1/amendment-sha256.txt`) |
| 2 | run 1, cluster, analysis (after the readings) | `analyze.py` (A7 bands) | The frozen script counted every `CASE` line of the run log, but `cluster-run.sh` re-prints all `CASE` lines in its closing summary, so it saw 30 cases instead of 15 and its guard `len(cases) == 15` printed `VERDICT cluster -> Not confirmed` although all 30 (= 15 distinct) case checks were `PASS` (`run1/cluster/analyze-cluster-frozen-script.txt`) | Count each distinct `CASE` line once (`dict.fromkeys`); bands and checks unchanged; output `run1/cluster/analyze-cluster.txt` (`cases=15 claimMisses=0`). The frozen script is kept as `run1/analyze.py.frozen` | Parse fix after the readings; the A7 text has no case-count condition and every distinct case is in band either way. Listed as an owner call (§8) | none (harness only) |

Attempt 1's files are kept as evidence only; no reading from it enters §4 (its one completed accepted case, stock L = 16,777,215,
is consistent with attempt 2: `run1/cluster/attempt1/out/stock/jfr-p0.txt` baseline only).

## 4. Run 1

**Scope:** both tiers as amended. Unit: `RotateFile` at M = 1/16/64 MiB and ∞, boundary D at 16 MiB, real
`FSReplicationPeerStorage` header and big-peer cases. Cluster (attempt 2): jars stock, A, U, each with a baseline add and
L ∈ {16,777,215; 16,777,217; 50,331,648; 536,870,912}; `addbig` + restart with the stock jar (recorded only). **Command logs:**
`run1/unit/unit-run-run.log`, `run1/cluster/cluster-run-run.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/lines-TestRotateFileCapProbe.txt`, `run1/unit/lines-TestFSPeerStorageCapProbe.txt`; bands by `analyze.py`,
`run1/unit/analyze-unit.txt`; surefire `Tests run: 1, Failures: 0, Errors: 0, Skipped: 0` for each class,
`run1/unit/*CapProbe.txt`; warm-up arm printed `WARMUP done` before the first row)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Baseline Δ₀ (empty dir, M = 16 MiB, ×3) | 233,064 / 233,064 / 233,040 B (band < 1 MiB) | `lines-TestRotateFileCapProbe.txt` (`BASE`) |
| M = 1 MiB, L = M−1 / M | `null`, Δ = 1,330,656 B each (band [1,048,592, 2,097,168)) | `… (ROW HDR M=1048576)` |
| M = 1 MiB, L = M+1 / 4 MiB / 2³¹−1 | `IOException: Invalid file length 1048577 / 4194304 / 2147483647, either less than 0 or greater then max allowed size 1048576`; Δ = 97,464 / 97,464 / 97,488 B | same |
| M = 16 MiB, L = M−1 / M | `null`, Δ = 17,059,296 B each (band [16,777,232, 17,825,808)) | `… (ROW HDR M=16777216)` |
| M = 16 MiB, L = M+1 / 64 MiB / 2³¹−1 | `Invalid file length 16777217 / 67108864 / 2147483647, … 16777216`; Δ = 97,480 / 97,480 / 97,488 B | same |
| M = 64 MiB, L = M−1 / M | `null`, Δ = 67,390,944 B each (band [67,108,880, 68,157,456)) | `… (ROW HDR M=67108864)` |
| M = 64 MiB, L = M+1 / 256 MiB / 2³¹−1 | `Invalid file length 67108865 / 268435456 / 2147483647, … 67108864`; Δ = 97,480 / 98,328 / 97,488 B | same |
| Control M = `Long.MAX_VALUE`, L = 256 MiB | `null`, Δ = 268,717,824 B (band ≥ 268,435,472) | `… (ROW CTRL)` |
| Non-array overhead of an accepted read | Δ − align8(L+16) = 282,064 B at every M (constant) | `analyze-unit.txt` |
| Boundary D = 16,777,204 (secondary) | write OK, `-0` length 16,777,224 (D+20), read returns 16,777,204 zero bytes, Δ = 50,544,720 B (band [D, 4·D]); source count of three arrays 50,331,680 B, remainder 213,040 B | `… (ROW BND)`, `analyze-unit.txt` |
| Boundary D = 16,777,205 / 16,777,216 (secondary) | write OK, length 16,777,225 / 16,777,236; read `Invalid file length 16777217 / 16777228, … 16777216`; Δ = 97,552 / 98,400 B | `… (ROW BND)` |
| Boundary D = 16,777,217 (secondary) | write `IOException: Data size 16777217 is greater than max allowed size 16777216`, no file | `… (ROW BND)` |
| Peer storage (16 MiB), L = 16,777,215 | `listPeerIds()` = `[]`, Δ = 17,148,520 B (band [16,777,232, 17,825,808)) | `lines-TestFSPeerStorageCapProbe.txt` (`PSHDR`) |
| Peer storage, L = 16,777,217 / 1 GiB | `ReplicationException: Cannot get the list of peers` ← `IOException: Invalid file length 16777217 / 1073741824, … 16777216`; Δ = 181,856 / 182,992 B | same |
| Big peer (secondary) | `toByteArray(cfg)` D = 16,777,210 (window [16,777,205, 16,777,216]); `addPeer` OK; `peer_config-0` 16,777,230 B; `listPeerIds()` → `Cannot get the list of peers` ← `Invalid file length 16777222`; `getPeerConfig("big")` → `Error getting configuration for peer with id=big` ← same; Δ(list) = 182,088 B | `… (PSBIG-SIZE, PSBIG)` |

**Cluster tier** (attempt 2; per case: `CASE` line in `run1/cluster/cluster-run-run.log`, JFR extract `run1/cluster/out/<jar>/jfr-<id>.txt`,
master log `run1/cluster/out/<jar>/hbase-…master….log` (stock: `master-log-nostack-cut500.txt`); bands by `analyze.py`,
`run1/cluster/analyze-cluster.txt`). "line-80 events" = JFR allocation events whose top frame is `RotateFile.read(Path)` line 80.

| Capacity value | Run | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| stock 16 MiB | baseline p0 | `RotateFile` allocations ≥ 1 MiB | none (largest `RotateFile`-stack event 296 B); add OK | `out/stock/jfr-p0.txt` |
| stock | L = 16,777,215 | line-80 events | 2 × 16,777,232 B (`ObjectAllocationOutsideTLAB`, thread `PEWorker-10`; stacks via `FSReplicationPeerStorage.addPeer:99` and `write:231`); add OK; no `Invalid file length` line | `out/stock/jfr-p16777215.txt` |
| stock | L = 16,777,217 | `RotateFile` max; exact log line | max 424 B, no line-80 event; 16 × `Invalid file length 16777217, either less than 0 or greater then max allowed size 16777216`, 16 × `update peer storage for peer p16777217 failed`; add `TIMEOUT` (68.6 s); after unblock, remove OK | `out/stock/jfr-p16777217.txt`, `cluster-run-run.log` |
| stock | L = 50,331,648 | same | max 4,112 B (`BufferedInputStream` of `fs.open`); 16 exact lines; `TIMEOUT` | `out/stock/jfr-p50331648.txt` |
| stock | L = 536,870,912 | same | max 4,112 B; 16 exact lines; `TIMEOUT` | `out/stock/jfr-p536870912.txt` |
| A 64 MiB | baseline p0 | as above | none (max 296 B); add OK | `out/A/jfr-p0.txt` |
| A | L = 16,777,215 / 16,777,217 / 50,331,648 | line-80 events | 2 × 16,777,232 / 2 × 16,777,240 / 2 × 50,331,664 B; add OK each; no `Invalid file length` line except for L = 536,870,912 | `out/A/jfr-p*.txt`, `analyze-cluster.txt` |
| A | L = 536,870,912 | `RotateFile` max; exact log line | max 16,400 B (`BufferedReader` in the eventual `write`), no line-80 event; 16 × `Invalid file length 536870912, … 67108864`; `TIMEOUT` | `out/A/jfr-p536870912.txt` |
| U ∞ (control) | baseline p0 | as above | none (max 200 B) | `out/U/jfr-p0.txt` |
| U | L = 16,777,215 / 16,777,217 / 50,331,648 / 536,870,912 | line-80 events | 2 × 16,777,232 / 2 × 16,777,240 / 2 × 50,331,664 / **2 × 536,870,928 B**; add OK each; 0 `Invalid file length` lines | `out/U/jfr-p*.txt` |
| recorded | U L = 512 MiB | `jstat`, GC log | eden 533,310 KB used at the first sample, old gen 0 → 25,469 KB; two ParNew collections (597,568 K → 54,959 K and 592,013 K → 33,748 K, young capacity 618,688 K): the arrays went to eden, not old gen | `out/U/jstat-p536870912.txt`, `out/U/gc.log` |
| recorded | stock `addbig` | probe, stored file, RS refresh | D = 16,777,210; add `TIMEOUT` (69.5 s); `peers/big/peer_config-0` 16,777,230 B (D+20) + `disabled`; 446 × `RefreshPeerCallable … peerId=big` failing with `Error getting configuration for peer with id=big` ← `Invalid file length 16777222, … 16777216`; no line-80 event | `cluster-run-run.log` (`ADDBIG`), `out/stock/master-log-nostack-cut500.txt`, `out/stock/jfr-big.txt` |
| recorded | stock restart on the same data | master start | `Failed to become active master` ← `ReplicationException: Cannot get the list of peers` ← `Invalid file length 16777222`; `***** ABORTING master …`; the standalone JVM stayed alive until `stop-hbase.sh` timed out (120 s) and `TERM` stopped it | `out/stock-restart/hbase-…master….log`, `cluster-run-run.log` |

### 4.2 Conclusion and logic

1. **Validity.** Unit: both classes ran in surefire forks with the stated heap and GC [observed: `run1/unit/lines-*.txt` `ENV`], after
   the warm-up arm [observed: `WARMUP done`], 0 failures [observed: `run1/unit/*CapProbe.txt`]; the limit was reached and passed at
   every M (M−1, M, M+1) [observed: `lines-TestRotateFileCapProbe.txt`]. Cluster: storage impl `filesystem` is in effect (the add path
   read `peers/pL/peer_config-0`: line-80 stacks through `FSReplicationPeerStorage.addPeer:99` [observed: `out/stock/jfr-p16777215.txt`]);
   each jar's constant checked with `javap` before start [observed: `cluster-run-run.log`]; data wiped per jar, 19 s start each,
   2 GiB heap [observed: same]. Valid.
2. **Readings.** No gaps. The accepted-row overhead is 282,064 B at every M and the rejected rows 97–98 KB [observed: `analyze-unit.txt`],
   so the 1 MiB allowance was not close. The U control's arrays went to eden, not old gen [observed: `out/U/jstat-p536870912.txt`,
   `out/U/gc.log`]; this contradicts the filed expectation "old-gen jump ≈ 512 MiB", which A7 made recorded-only, so it carries no weight.
   `addbig`'s add did not return OK (RegionServer refresh fails) [observed: `out/stock/master-log-nostack-cut500.txt`], as A6 (6) allowed.
3. **Matched row.** Unit B2g row 1, "Δ ≈ L for L ≤ M and Δ < 1 MiB for L > M, at all three M; the threshold moves with M — Claim
   confirmed", with the control row "Control (M = ∞) shows Δ ≥ 256 MiB" [observed: `analyze-unit.txt`, every claim row `PASS`;
   CTRL Δ = 268,717,824]. Disallow evidence: the exact `Invalid file length <L>, … <M>` message in every rejected row [observed:
   `lines-TestRotateFileCapProbe.txt`]. Cluster B3g row 1, "Allocations ≈ L for L ≤ cap, none for L > cap, for both stock and 64 MiB
   jars; threshold moves with the jar — Claim confirmed in the real daemon", with "Control jar U: 512 MiB allocation observed"
   [observed: `analyze-cluster.txt`, 15/15 cases `PASS`]: 16,777,217 and 48 MiB rejected under stock, admitted under A; 512 MiB
   rejected under A, admitted under U; disallow evidence = 16 exact master-log lines per rejected case [observed: `cluster-run-run.log`].
4. **Excluded rows.** Unit "Δ ≥ L for some L > M" (Refuted): largest rejected Δ 98,400 B [observed: `analyze-unit.txt`]. "Control Δ <
   256 MiB": 268,717,824. "L ≤ M rows also Δ < 1 MiB": accepted rows ≥ 1,330,656. "D = M−11 readable": it threw `Invalid file length
   16777217` [observed: `ROW BND`]. Cluster "allocation ≥ L with L > cap" (Refuted): largest `RotateFile` allocation in any rejected
   case 16,400 B [observed: `out/A/jfr-p536870912.txt`]. "Control U: no large allocation": 2 × 536,870,928. "Stock L > cap: no
   `Invalid file length` line and add OK": 16 lines and `TIMEOUT` each [observed: `cluster-run-run.log`].
5. **Observed vs. inferred.** The verdict rests on observed values only. Inferred: (a) the unit Δ above align8(L+16) is non-buffer
   overhead and not a second L-sized array [inferred: it is the same 282,064 B at L = 1, 16 and 64 MiB, so it does not scale with L];
   (b) in the cluster, a ≥ 16 MiB array cannot have been allocated inside an existing TLAB and escaped JFR [inferred: every admitted
   case shows its two arrays as `ObjectAllocationOutsideTLAB` events at exactly align8(L+16), so the instrument sees arrays of this size].
6. **Deviations and gaps.** Cluster attempt 1 stopped by defect 1 (A9; no reading used). `analyze.py`'s case count fixed after the
   readings (§3 defect 2). JDK 8 runtime instead of JDK 11 (A5). U control run at all four L (A6). The per-add allocation is 2 × L, not
   L (two reads, A6 (5)): the cap is per read, which is what B1 claims. Not tested: hbck/`copyreppeers`/`VerifyReplication` readers, and
   HDFS as the root FS (local FS only; `RotateFile` is FS-independent above `fs.open`).
7. **Core question.** Usage follows the constraint: one read of a peer file allocates exactly the header's length when it is ≤ the
   constant and nothing of that size when it is larger, and the threshold moves with the constant at 1/16/64 MiB (unit, parts 1, 3)
   and with the rebuilt jar at 16 MiB / 64 MiB / ∞ in the daemon (cluster, parts 1, 3), with the rejection logged at line 76's message
   (part 3) and the unbounded control allocating 256 MiB / 2 × 512 MiB from the same files (part 4). `MAX_FILE_SIZE` caps the heap
   buffer a peer-file read allocates. It caps per read: an add reads twice and a successful read holds about 3 × the payload (part 6).

**Conclusion (one line):** B2g row 1 and B3g row 1 — confirmed (caps), both tiers.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `run1/unit/lines-*.txt` (`ENV`: `-Xmx2200m -Xms1000m`, `PS Scavenge;PS MarkSweep`, `LocalFileSystem`, `WARMUP done` before the first `ROW`), `run1/unit/*CapProbe.txt` (1/0/0/0 each), `run1/cluster/cluster-run-run.log` (`javap` 16777216 / 67108864 / 9223372036854775807 before each start; `START … initialised after 19 s`; `cmdline: -Xmx2g`, CMS, JFR). |
| 2. Readings | yes | Re-read `analyze-unit.txt` (overhead 282,064 B constant; rejected 97,464–98,400 B), `out/U/jstat-p536870912.txt` (first rows `EU 533310.7`, `OU 0.0` → `25468.6`), `out/U/gc.log` (two ParNew lines at 57.296 and 57.847 s). |
| 3. Matched row | yes | Re-read every `CLAIM … PASS` line in `analyze-unit.txt` and `analyze-cluster.txt`, and the line-80 `ALLOC` lines in `out/stock/jfr-p16777215.txt` and `out/U/jfr-p536870912.txt` (top frame `RotateFile.read(Lorg/apache/hadoop/fs/Path;)…:80`, stacks through `addPeer:99` and `write:231`). Counted the exact `Invalid file length L, … cap` lines in the master logs: 16 / 16 / 16 (stock), 16 (A, `… 67108864`), 0 in U. |
| 4. Excluded rows | yes | Largest rejected-case `RotateFile` allocation re-read in `out/A/jfr-p536870912.txt` (16,400 B `BufferedReader` in `RotateFile.write:145`, i.e. the real write after the unblock). Its window starts at 1796722203985, the event at 1796722206674 is inside it. |
| 5. Observed vs. inferred | yes | (a) overhead identical at three M (`analyze-unit.txt`); (b) every admitted cluster case has exactly two `OutsideTLAB` events of the predicted size. |
| 6. Deviations and gaps | yes | Defect 1: `attempt1/hbase-…master….log` shows `Could not remove peer with id=p16777215` / `Can not delete …` (14 retries). Defect 2: `analyze-cluster-frozen-script.txt` ends `cases=30 claimMisses=0 … Not confirmed`; every distinct case line there is `PASS`. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows the knob at three values in each tier plus an unbounded control, and the disallow branch is shown directly (message with the exact L and cap). This is the B1 claim (per read). |

### 5.2 Run 2?

**No** — 2026-12-08. Every part of §5.1 is settled from run 1's raw files; the conclusion rests on exact observed sizes and messages,
and the result neither refutes the case nor confirms a bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` in both tiers (unit and
cluster Confirmed).

**Claim tested (B1):** "For a filesystem-backed replication peer storage, the heap buffer allocated by one read of a peer file is
bounded by `MAX_FILE_SIZE`: a file whose length header L ≤ M causes an allocation of ≈ L bytes in the reading JVM, and a header L > M
causes no allocation of that size (the read fails with "Invalid file length L"). The claim is wrong if a ≥ L-byte allocation from
`RotateFile.read` is observed for any L > M." "Confirmed" below always means this claim held.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g row 1 (+ control row) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | Confirmed — B3g row 1 (+ control U row) | caps | run 1 (attempt 2) + self-check | 2026-12-08 |

**Owner call.** `analyze.py`'s case count was fixed after the readings (§3 defect 2). Reading 1 (filed): the A7 text, which is the
frozen rule, has no case-count condition, and all 15 distinct cases are in band → cluster Confirmed, **true positive**. Reading 2
(strict, the frozen script's printed line): cluster Not confirmed → **weak true positive** (unit tier alone).

**Findings beyond the verdict (upstream / doc candidates; check JIRA first).**
- The write and read checks disagree by the 12 framing bytes: `Admin.addReplicationPeer` with a peer config whose serialized size D is
  in [M−11, M] (D = 16,777,210 here) is stored (`peer_config-0` = D+20 B), but every read fails with `Invalid file length D+12`: the
  RegionServer refresh of the add fails and retries (446 times in 70 s), the add never completes, and the next master start fails
  (`Failed to become active master` ← `Cannot get the list of peers`). In standalone mode the JVM stays up after the abort. Reachable
  through the public Admin API (request limit 256 MiB). The unit tier shows the same with the real `FSReplicationPeerStorage`.
- `FSReplicationPeerStorage.removePeer` is not idempotent: if the peer directory is already gone, it throws `Can not delete <peerDir>`
  (`FSReplicationPeerStorage.java:124-126`) and the `RemovePeerProcedure` retries for ever (defect 1). A master that dies after the
  directory delete and before the procedure step is persisted would hit this on replay [inferred from source, not run].
- The cap is per read: an add over an existing (crafted or stale) directory reads the file twice (`:99`, `:231`), allocating 2 × L,
  and a successful read holds about 3 × the payload (unit: 50,544,720 B for a 16,777,204-byte payload).

**Feedback filed:** the case file's section D "Stage-4 feedback" written in `case-amended.md` (the coordinator files it into the case
file); amendments A1–A9 in that copy. Node: no process left (java 0, HBase ports 0, no helper process), run folder trimmed to 37 MB
(source copy, distribution copy, data dirs, jars and JFR repositories deleted; logs, conf, harness, JFR extracts and the three
`cap-exit.jfr` kept).
