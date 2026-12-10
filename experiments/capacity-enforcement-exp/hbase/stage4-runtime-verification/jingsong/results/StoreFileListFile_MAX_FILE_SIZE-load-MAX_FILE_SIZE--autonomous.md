# StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous — stage-4 results  <!-- file: results/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous.md -->

> **Case:** [`StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous.md)
>
> **Status:** verdict filed (2026-12-10 EST): audited and frozen 2026-12-10 03:29:38 EST (08:29:38 UTC, node 01:29 MST);
> unit run 1 08:29:39–08:30:17 UTC; cluster run 1 08:30:17–08:42:27 UTC (node clock MST; HBase logs, surefire and JFR in
> UTC); self-checked; no run 2.
>
> **Outcome class:** **true positive** — estimate `positive`; unit **Confirmed — caps** (per-read allocation = L + 86–88 KB
> for L ≤ 16,777,216, < 177 KB and "Invalid file length L" for every L above it, incl. 1.5 GiB and `Integer.MAX_VALUE`;
> unguarded copy allocates 256 MiB / OOMs at 1.5 GiB) and cluster **Confirmed — caps** (JFR: one `byte[]` of exactly L + 16 B
> at `StoreFileListFile.java:117` for L = 8 MiB and 16 MiB, none for 16 MiB + 1 and 1.5 GiB; C-patch build allocates
> 33,554,448 B at 32 MiB and is OOM-killed at 1.5 GiB; 17/17 bands + validity).
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" below means each tier's predictions and conclusions
> table: B2f/B2g as amended by A3/A4 (unit) and B3f/B3g as amended by A7 (cluster); "§9b–§9e" means B2a–B2e or B3a–B3e as
> amended by A1, A2, A5, A6, A8; the case file's feedback section is its section D. One results file per case file.

**Layout.** HBase, Jingsong's share: this file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file
is in `hbase/stage3-ai-deep-read/jingsong/cases/`; the harness is in
[`../harness/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/`](../harness/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/);
raw excerpts are in [`StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/run1/`](StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/run1/)
(below, `run1/<file>` means that folder); the protocol is
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol);
the node is described in [`../environment.md`](../environment.md).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed in commit `463ee7d55` (stage 3 batch 11), sha256 `3f9f9898507c8dabe4c81cc1e62179d026fcf48ad86ade14d772799f59bd5d30`. Amended copy with A1–A8 (2026-12-10), **frozen sha256 `b734f537489977672d3768db1837c51170aa437a55f004377b553d63fde4ddc5`** at 2026-12-10 03:29:38 EST (08:29:38 UTC), before any reading of a frozen arm ([`run1/case-amended.FROZEN.md`](StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/run1/case-amended.FROZEN.md), [`run1/freeze.txt`](StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/run1/freeze.txt)). Before the freeze only the instrument checks ran: unit `instcheck` (I1–I8, other L values) and two cluster `instcheck` runs (table `sftchk`, L = 4 MiB, 20 MiB, patched 24 MiB and 1.25 GiB); the first cluster instcheck found two harness defects (below), fixed before the freeze. |
| **Harness** | [`../harness/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/`](../harness/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous/): `TestStoreFileListFileMaxSize.java` (unit test, A2), `run-unit.sh` (A1), `check-unit.py` (A3/A4), `build-patched.sh` (C-patch jar, A6), `run-cluster.sh` (A5–A7), `jfr-loads.py` (JFR parser, A7), `check-cluster.py` (A7), `chain.sh`, `known-answer/`, `measure-lib.version`. Run 1 used these files unchanged (sha256 below and in `run1/freeze.txt`). Commit: filed by the coordinator. |
| **Tiers and values** | Unit (B2): crafted files L = 1,048,576; 8,388,608; 16,777,215; 16,777,216; 16,777,217; 33,554,432 (payload present); header-only 16,777,216; 1,610,612,736; 2,147,483,647; 0; −1; production path N = 399,457 / 399,458 / 450,000 entries; unguarded control 268,435,456 and 1,610,612,736; heap 768 MiB. Cluster (B3): standalone HBase 2.6.7, JDK 8, 1 GiB heap, FILE tracker on table `sftcap` (1000 rows, one store file); crafted newest tracker file L = 8,388,608; 16,777,216; 16,777,217; 1,610,612,736; C-patch (constant = `Integer.MAX_VALUE`) L = 33,554,432 and 1,610,612,736. |
| **Audit bottom line** | **Ready after amendments** (A1–A8), 2026-12-10. |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: heap bytes of the one `new byte[length]` per tracker-file read (`StoreFileListFile.java:117`). |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | Hard-coded constant (A1): the usage-side operand L is swept below/at/above the cap (B2b, B3b), plus a patched build (C-patch) as the "constraint removed" arm. |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Unit: thread-allocated bytes (exact); cluster: JFR allocation events with stacks (exact object size). Retention not measured (named in B2d). |
| A. Core question | usage driven to the limit and past it | Met | L up to `Integer.MAX_VALUE`; production list one entry past the cap. |
| B. Logic | each step says what it establishes | Met | B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after A3/A7 | Filed Δ bands lacked the allocation audit and the cluster "one event ≈ L+16" was approximate and TLAB-dependent; A3/A7 give exact bands with stated allowances. |
| B. Logic | every plausible outcome has a conclusions row | Partly → Met after A4/A7 | Partial/Invalid rows and Effect mapping added; secondary (write-side) claim scoped. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Δ / JFR size follows L up to the cap; "Invalid file length L" message/log line is the disallow evidence. |
| B. Logic | alternative explanations and their controls | Partly → Met after A6 | The filed C-patch was optional and only an OOM end; A6 runs it and adds a 32 MiB patched trial so the same JFR instrument is shown to see an above-cap allocation. |
| C. Specific | a human can follow it from the intro and §9a | Met | Header, A1–A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met after A1/A5 | Filed commands used `mvn install`, a source build, JDK 11, `-Dsurefire.Xmx=768m` alone (fork would not start: pom `surefire.Xms=1000m`). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after A2/A5 | Trial order, windows (90 s), recovery and restart rule made exact. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met after A1/A5 | pc72 base build and distribution (environment.md §3–4); per-case copies; JDK 11 `jfr`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | 42 B/entry + 9 B verified by the I6 header (42,009 B at N = 1000); 768 MiB test heap holds 450k entries; < 100 MB disk. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `StoreFileListFile.java:90, 108-140, 158-187, 213-257, 261-272`, `FileBasedStoreFileTracker.java:73-101`, `StoreEngine.java:361-369`, `StoreFileListFilePrettyPrinter.java:153-211`, `StoreFileTracker.proto`, `bin/hbase:604-605, 894-897`, `pom.xml:728-743` checked in `~/hbase-2.6.7` (rel/2.6.7). Every other `.load()` caller (split/merge/snapshot/MOB/bulk-load marker) is off the measured path. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| A1 | B2a: no `mvn install`; per-case copy; `-Dsurefire.Xms=768m` with `-Dsurefire.Xmx=768m`; heap printed by the test | applied 2026-12-10 (before freeze) | shared `~/.m2`; fork cannot start with Xms > Xmx |
| A2 | B2e: one ordered test with a discarded warm-up arm, GC + finalization before each call, readings file, no in-test assertions | applied | runbook exactness; warm-up lesson (o7) |
| A3 | B2f: allocation audit of `load(fs,path)`; bands with a 1 MiB allowance; recorded-only items; validity | applied | count every copy; instrument allowance |
| A4 | B2g: verdict mapping incl. Partial/Invalid, Effect; secondary W reported, not verdict-changing | applied | tier rule |
| A5 | B3a–B3e: node distribution copy, JDK 8 + JFR via jcmd, JDK 11 `jfr print --json`, explicit 1 GiB heap, scripted trials, recovery/restart rule, measure-lib | applied | runnable on these nodes |
| A6 | C-patch as a run step; added 32 MiB patched trial | applied | positive control on the same instrument |
| A7 | B3f/B3g: JFR events OutsideTLAB + InNewTLAB, size exactly L + 16, ≥ 1 event; OOM witness = heap-dump file; verdict mapping | applied (OOM witness after the first instcheck, before freeze) | exactness; `.out` overwritten by hbase-daemon.sh |
| A8 | B4: paths, cleanup | applied | safety rules |
| R1 | Stage 3: B3e step 2 expects a `.crc` sidecar, but HBase's local rootdir writes none for tracker files | left for stage 3 | no effect on the claim |

**Analysis scripts at freeze** (sha256; same files used in run 1):

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `check-unit.py` | `94e23f625cef7fb1909a6044d2efabebbd4095270c9a6ec5c0aee27729f924ef` | real unit instcheck → Confirmed / Confirmed; synthetic: pass → Confirmed; C5 allocates → Refuted — does not cap; C4 rejected → Refuted (boundary); P2 no OOM → Not confirmed; C2 high → Partial; malformed line, missing DONE → Invalid; W update throws → Confirmed + "write side … refuted" — all as expected (`known-answer/unit-synthetic.out`) |
| `check-cluster.py` | `f8cda73bae79ad86fac96f49208052cbf1b7dd64a4a93466bfadd0fd8714a3ca` | real cluster instcheck 2 → Confirmed / Confirmed (11/11 PASS + validity); synthetic: pass → Confirmed; above-cap event → Refuted; below no event → Not confirmed (trigger); patched alive → Not confirmed (control); count 999 → Partial; missing trial, unreadable JFR → Invalid — all as expected (`known-answer/cluster-synthetic.out`) |
| `jfr-loads.py` | `70078a931e04f8a154e1104f58d04e243b5ee884401f33d0680ef4558ddd4e5e` | real I4M recording → `load_big_sizes=4194320` line 117 (expected 4,194,304 + 16); unreadable JSON → `jfr_ok=0` |
| `run-cluster.sh` / `run-unit.sh` / test class | `5f765db2…` / `9de467b2…` / `477625de…` | end-to-end instchecks (above) |

Pre-freeze harness defects found by the first cluster instcheck (no frozen arm had run): (1) the readiness wait after a
restart matched an older "Master has completed initialization" line in the appended log (fixed: search only from the log
offset at start); (2) the patched daemon's OOM text was missing from its `.out` (hbase-daemon.sh's wrapper rewrites it from
offset 0 when the JVM dies) — fixed by the heap-dump witness (A7); (3) the `javap` read-back of the patched constant
printed nothing (fixed: extract the class first). The second instcheck ran end to end with all fixes.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-10 |
| Node | `pc72` (CloudLab `node2` of `jason92-326665`, 40 cores, 125 GiB) |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK 1.8.0_514 (build, tests, HBase); JDK 11.0.33 `jfr` for printing recordings |
| Maven | 3.6.3 (online, `-Dhadoop.profile=3.0`) |
| Local source copy | `copy-source.sh` of `systems/hbase/source/` (rel/2.6.7) to `<run>/src` (unit) and `<run>/src-patched` (C-patch jar); repo HEAD at freeze `3636f2d5f` (case file from `463ee7d55`; session start `150a98274`) |
| measure-lib | `jvm.py 79051862…`, `JmxAttach.java 1a1f993c…`, `systems.json 1c1b295a…` (wait-exit, direct, live-heap, leftovers) |
| Storage for node data | `/mydata` local disk |
| Full logs (outside the repo) | `pc72:/mydata/jingsong-s4-hbase/StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE-run1/` (unit-run/, cluster-run/ with logs, JFR recordings, trial windows; instcheck folders) |

## 3. Runbook defects

None during run 1. (Pre-freeze harness defects are listed in §1.)

## 4. Run 1

**Scope:** both tiers, every value of §1. **Command log:** `run1/chain.out`, `run1/unit/run-unit.log`, `run1/cluster/run-cluster.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/readings.txt`, bands `run1/unit/check-unit.out`; surefire `Tests run: 1, Failures: 0, Errors: 0`, heap `maxMemory=771751936`, Parallel GC)

| Case | L / N | Outcome | Δ (B) | Band |
|---|---|---|---|---|
| C1 | 1,048,576 | InvalidProtocolBufferException (zero tag) | 1,136,744 | PASS |
| C2 | 8,388,608 | InvalidProtocolBufferException | 8,476,776 | PASS |
| C3 | 16,777,215 | InvalidProtocolBufferException | 16,863,592 | PASS |
| C4 | 16,777,216 | InvalidProtocolBufferException | 16,863,488 | PASS |
| C5 | 16,777,217 | IOException: Invalid file length 16777217 | 86,968 | PASS |
| C6 | 33,554,432 | IOException: Invalid file length 33554432 | 86,968 | PASS |
| T1 | 16,777,216 header only | EOFException | 16,863,392 | PASS |
| T2 | 1,610,612,736 | Invalid file length; no OOM | 86,520 | PASS |
| T3 | 2,147,483,647 | Invalid file length; no OOM | 86,360 | PASS |
| T4 / T5 | 0 / −1 | Invalid file length 0 / −1 | 86,288 / 86,296 | PASS |
| B1 update / load | N = 399,457 | file 16,777,211 B, header 16,777,203 / OK 399,457 entries | 123,050,712 (rec.) / 89,663,264 | PASS |
| B2 update / load | N = 399,458 | file 16,777,253 B, header 16,777,245 / Invalid file length 16777245 | 123,048,952 (rec.) / 176,792 | PASS |
| W update / load | N = 450,000 | file 18,900,017 B, header 18,900,009 / Invalid file length 18900009 | 138,542,176 / 177,464 (rec.) | PASS |
| P1 (unguarded) | 268,435,456 | EOFException | 268,521,632 | PASS |
| P2 (unguarded) | 1,610,612,736 | OutOfMemoryError: Java heap space | 85,456 | PASS |

**Cluster tier** (`run1/cluster/trials.tsv`, bands `run1/cluster/check-cluster.out`; HMaster flags `run1/cluster/daemon-flags-base.txt`: 1 GiB, CMS/ParNew)

| L | Run | Observable | Reading | Evidence |
|---|---|---|---|---|
| 8,388,608 | A (unpatched) | JFR load events ≥ 1 MiB / log / count / sft | 1 event, 8,388,624 B, line 117, thread StoreOpener; 0 "Invalid" lines; 1000 rows; sft EOFException | `trials/L8M/jfr-loads.txt`, `count.txt`, `sft-excerpt.txt` |
| 16,777,216 | A | same | 1 event, 16,777,232 B, line 117; 0 lines; 1000 rows; EOFException | `trials/L16M/*` |
| 16,777,217 | B (unpatched) | same | 0 events ≥ 1 MiB; 40 "Invalid file length 16777217" lines (20 open attempts × exception + cause) in 90 s; HMaster alive; sft "Invalid file length 16777217"; region reopened after file removal (2nd poll) | `trials/L16Mp1/*` |
| 1,610,612,736 | B | same | 0 events ≥ 1 MiB (one 200-B event at line 114: the message string); 40 lines; alive; sft rejected | `trials/L1536M/*` |
| 33,554,432 | C-patch | same | 1 event, 33,554,448 B, line 117; region opens, 1000 rows; sft EOFException | `trials/CP32M/*`, `patched-const.txt` (`MAX_FILE_SIZE = 2147483647`) |
| 1,610,612,736 | C-patch | OOM witness / sft | HMaster dead; `java_pid2030567.hprof` (82,719,899 B) written; sft (256 MiB, patched jar) OOM-killed, exit 137 | `trials/CP1536M/oom-dir.txt`, `sft-excerpt.txt` |
| all | recorded only | live heap after trial | 49.1–55.4 MB | `trials/*/live-heap.json` |

### 4.2 Conclusion and logic

1. **Validity** — Unit: the test ran once without error, heap 771,751,936 B (< 1.5 GiB, so P2 is meaningful), thread
   allocation measurement on [observed: `run1/unit/check-unit.out`, `run1/unit/surefire.txt`]. Cluster: 1000 rows visible
   before the trials, every trial line present, every JFR recording readable [observed: `run1/cluster/check-cluster.out`,
   `count-before.txt`]. The crafted file was the newest group in `.filelist` [observed: `trials/L8M/filelist.txt`]. Valid.
2. **Readings** — nothing unusual: the fixed overhead per read is 86–88 KB (stream/checksum buffers and the exception)
   [observed: readings.txt]; the unguarded P2 call allocated only 85 KB because the 1.5 GiB array never fit [observed].
3. **Matched row** — B2g row 1 "C1-C4 and T1 Δ ≈ L; C5, C6, T2-T5 and B2 Δ < 1 MiB with 'Invalid file length'" plus
   "P1 Δ ≈ L and P2 OOM" and "W writes > 16,777,224 bytes and the reload fails" [observed: check-unit.out]. B3g row 1
   "≤ cap: one JFR byte[] event ≈ L; > cap: no event, log line, daemon alive" plus "C-patch: HMaster killed or OOM at 1.5 GiB"
   [observed: check-cluster.out, trials.tsv].
4. **Excluded rows** — Refuted (any L > cap with Δ ≥ L or OOM): every above-cap Δ ≤ 177 KB and no OOM in T2/T3 [observed].
   Boundary rows: C4 and B1 accepted, C5 and B2 rejected [observed]. Control-did-not-move rows: P1 Δ = L + 86 KB, P2 OOM,
   CP32M event, CP1536M killed [observed]. Cluster refuted (event ≈ L above cap, OOM, HMaster dead unpatched): none
   [observed]. Cluster "≤ cap: no event": both below-cap trials had one [observed]. W "update throws": W wrote 18,900,017 B [observed].
5. **Observed vs. inferred** — [inferred: the 86–88 KB fixed part of Δ is the stream/checksum buffers and the exception,
   not part of the payload buffer] — it is identical for rejected and accepted reads (86,968 B for C5 vs. C4 − L = 86,272 B),
   so the L-proportional part is exactly the payload array. [inferred: in the rejected cluster trials no payload allocation
   happened in any of the 20 retries] — JFR recorded every non-TLAB and new-TLAB allocation in the window, and the C-patch
   trial shows the same recording catches a 32 MiB array.
6. **Deviations and gaps** — HBase ran on JDK 8 rather than the filed JDK 11 (A5); JFR events cover allocations outside or
   opening a TLAB — a ≥ 1 MiB array always falls in one of the two. Retention of the array after a read is not measured
   (named in B2d). The write-side update allocates ~7.3 × the list size (123 MB for a 16.8 MB list), recorded only.
7. **Core question** — usage follows the operand up to the constant and stops there: below and at 16,777,216 B every read
   allocates exactly L (unit Δ − 86 KB = L; cluster event = L + 16 B), and above it no payload buffer is allocated and the read
   fails with "Invalid file length" (parts 3–4). With the check removed the same input allocates 32 MiB or OOMs (part 4).
   The constant caps the per-read heap allocation.

**Conclusion (one line):** B2g row 1 and B3g row 1 — confirmed (caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `run1/unit/surefire.txt` (Tests run 1/0/0), `readings.txt` ENV line; `run1/cluster/count-before.txt` "1000 row(s)"; `trials/L8M/filelist.txt` shows `f1.9999999999999` (4 B) beside `f1.1796891467771`. |
| 2. Readings | yes | `readings.txt` Δ values re-read; `trials/L1536M/jfr-loads.txt` small 200-B event at line 114 only. |
| 3. Matched row | yes | `check-unit.out` 19 PASS + validity; `check-cluster.out` 17 PASS + validity; values re-read in `trials.tsv`. |
| 4. Excluded rows | yes | `trials/L16Mp1/master-log-excerpt.txt` "Invalid file length 16777217"; `trials/CP1536M/oom-dir.txt` hprof for pid 2030567 = the patched master pid (`run-cluster.log`). |
| 5. Observed vs. inferred | yes | C4 Δ − L = 86,272 vs. C5 Δ = 86,968: the fixed part is the same size on both sides of the cap. |
| 6. Deviations and gaps | yes | none affects the matched rows. |
| 7. Core question | yes | follows B1 → B2g/B3g as audited. |

### 5.2 Run 2?

**No** (2026-12-10): both tiers match their row directly from exact instruments; no inferred statement is load-bearing
beyond part 5, which the readings settle.

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps).

**Claim tested:** (B1) each read of a tracker list file allocates a heap buffer equal to the header-declared length when it is
≤ 16,777,216 and, above that, allocates no payload buffer and throws `IOException("Invalid file length …")`, so the per-read
heap use follows the 16 MiB cap even for a header declaring up to 2 GiB; secondary: the cap does not stop a > 16 MiB list
from being written. "Confirmed" below always means this claim held.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1 + controls; secondary: write side not capped, confirmed) | caps | run 1 + self-check | 2026-12-10 |
| Cluster | **Confirmed — caps** (B3g row 1 + C-patch moved) | caps | run 1 + self-check | 2026-12-10 |

**Feedback filed:** the case file's section D (in `case-amended.md`, to be filed by the coordinator) — amendments A1–A8 and
the verdicts. No retry row (HBase phase 1 frozen; nothing unresolved).

**Findings beyond the verdict.** (1) The write side has no check: one `update()` of a 450,000-entry list wrote an
18,900,017-B tracker file, after which every open of that store fails; in a real daemon a rejected tracker file makes the
master retry the open about every 4.5 s indefinitely (20 attempts in 90 s) and the region stays unavailable until the file is
fixed — the sibling `RotateFile` checks both sides. (2) `update()` allocates ~7.3 × the serialized list per call
(123 MB for a 16.8 MB list), unbounded by this constant. (3) `FileBasedStoreFileTracker.doLoadStoreFiles` dereferences the list
before its null check when TRACE logging is on (`FileBasedStoreFileTracker.java:75-79`; source reading, not run).
