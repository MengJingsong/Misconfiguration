# partition_size_fail_threshold-guardPartitionThreshold-size--autonomous — stage-4 results

> **Case:** `experiments/capacity-enforcement-exp/cassandra/stage3-ai-deep-read/cases/partition_size_fail_threshold-guardPartitionThreshold-size--autonomous.md` (extension set, `writeup-set-ext.csv` order 208, band B; typed `config ×4`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-11-29, Jingsong (AI session). Not filed in the repository: this file, the harness and the amended case file are outside the repo (`~/writeup-ext/out/o208/`).
>
> **Outcome class:** **true negative** — estimate `negative`; unit tier **Confirmed — does not cap**, cluster tier **Confirmed — does not cap**. Per constraint: `partition_size` TN, `collection_size` TN, `items_per_collection` TN (both tiers); `partition_tombstones` **weak TN** (supplementary unit arm added at the audit; no cluster arm).
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit), B3f/B3g (cluster); runbook = B2a–B2e / B3a–B3e; feedback = section D.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Filed version: repository commit `fbf13e8c0` (repo HEAD `035901c47` at the run; file unchanged since), sha256 `d2bb0c6d311eaca4e8b0f80d9ff22a1b90dc7df12c5acbd3c470cdf0a4eecd7c` (= `harness/case-as-filed.md`, = the `_INDEX.md` §4 row). Amended copy `case-amended.md` with S4-A1–A4 made at the audit, before any run: **frozen sha256 `bd9fcfa9964b456e4337ba66799915e892a9b253435b4f91caa7bd9e31a46bde`**. Frozen predictions and labels (B2f, B2g, B3f, B3g, B5 and every dated amendment note) in `harness/freeze-pred.txt`: **sha256 `c33efef349f8940473bedfd3454ddd1147eab624ae2000fa3c730d7330f1126b`**, recorded 2026-11-29 22:35:38 EST before any run. Runbook-defect fixes after that (§3), none touching a prediction or label: S4-A5 → `21a14d57f86fc329c031e2c4f55ac69ea3728bc57755fb9d3d7b635ff5a842a7` (the version unit attempt 2 used); S4-A6 → `60a0a6f43d302fe0e005997059e8253389eb9efaabd2ff0a520c05c9a46dead2` (the version cluster attempt 2 used); S4-A5 completion note + section D → `dcdbd1896072aa0ba301553f4e050f19d4ac27d544f74b46bdba147540006db7` (final). All in `harness/freeze.sha256`. |
| **Harness** | `~/writeup-ext/out/o208/harness/` (outside the repo, not committed): `O208SSTableWriteGuardrailTest.filed.java` (B2a verbatim), `O208SSTableWriteGuardrailTest.java` (+ S4-A2 `c2_loose`, + S4-A3 tombstone arm and `@After` resets), `O208Client.java` (B3a verbatim), `unit.sh` (B2e + S4-A1(a), S4-A5), `reassemble.py` (S4-A5), `cluster.sh` (B3a/B3e + S4-A1(b)(c), S4-A2, S4-A6). Instrument checks: both scripts parse (`bash -n`); `O208Client.java` compiles against the copy's `build/lib/jars` (`run1/cluster/setup/run.log`); the test class compiles in `ant testsome`; the known-answer controls are inside the runs (`pc`, `CC`, `TC`, `RC`). |
| **Tiers and values** | Unit (B2 + B5): `partition_size_fail_threshold` null/8/4/2 MiB on a 10.49 MB partition, plus split 2 × 5 MiB at 8 MiB; collection pair null/(2 MiB, 150)/(1 MiB, 100) on a 200 × 16 KiB list; `partition_tombstones_fail_threshold` −1/4000/1000 on 5000 row tombstones; controls column_value_size 32 KiB, whole-list insert, write CL ONE disallowed. Cluster (B3): one node, R0 disabled, R1 (64 MiB; 4 MiB/256), R2 (16 MiB; 1 MiB/100), RC (R2 + column_value_size 32 KiB) on a 128 MiB partition and an 8 MiB / 512-item list. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-29 (S4-A1–A4). |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | partition / collection bytes in the sstable Data component (A2, B1); item and tombstone counts have a measured byte size (Data bytes) |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Partly → Met | partition size: 4 values unit, 3 cluster (B2b, B3b); collections had 2 values in both tiers — third value added (S4-A2); tombstones had no arm (A1 "noted but not the target") — added as a unit arm (S4-A3) |
| A. Core question | real resource measured, not only the counter (gap named) | Met | `onDiskLength`/`uncompressedLength` of live sstables (B2d); `du`, `ls -l *-Data.db`, tablestats, `sstablepartitions` (B3d); the operand `rowSize` only from the event/log (gap named, B2d/B3d) |
| A. Core question | usage driven to the limit and past it | Met | 10.49 MB vs 8/4/2 MiB; 128 MiB vs 64/16 MiB; 3.28 MB/200 items vs 1–2 MiB/100–150; 8 MiB/512 vs 1–4 MiB/100–256 |
| B. Logic | each step says what it establishes | Met | B2h, B3h |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f, B3f: byte ranges, ±0.1 % / ±0.5 %, exact thresholds in events |
| B. Logic | every plausible outcome has a conclusions row | Met | caps/blocks, not reached, control did not move, mechanism differs, size differs (B2g, B3g); verdict labels and the decision tolerance (±1 %) were missing — added (S4-A4) |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met (negative form) | for a "does not cap" claim: flat size across ≥ 3 knob values, the FAILED event / log proving the check ran with N > T, and a positive control that empties the sstable (B2g row 1, B3g row 1) |
| B. Logic | alternative explanations and their controls | Met | fixed seed, compression off, autocompaction off, fresh dirs, same ordinary user, positive controls (B2h, B3h) |
| C. Specific | a human can follow it from the intro and B1 | Met | |
| C. Specific | an AI can run B2a–B2e / B3a–B3e without re-deriving the code path | Met | full listings; two output-capture defects surfaced at run time (§3) |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly | values and commands exact; seed not moved with `storage_port`; per-run logs deleted by step 2's `rm`; no start-failure or time stop — added (S4-A1) |
| D. Runnable | harness and environment prerequisites exist or are listed | Partly | B2a's `~/cassandra-5.0.9` is absent on the node; the pre-built `/mydata/s4/cassandra-base` used, md5-checked (S4-A1(a)) |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | ≤ 1 GB per cluster run on 695 GB free `/mydata`; 10 MB partitions fit `testsome`'s 1 GiB heap; 150 MB memtable < flush trigger |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `SortedTableWriter.java:190,210,240-245,380-392,393-429`; `Guardrail.java:47-48,93-96,124-141`; `Threshold.java:80-86,101-104,128-149`; `MaxThreshold.java:50-60`; `Guardrails.java:332-387,924,942,982,1000,1108`; `MetadataCollector.java:184,246-252`; `GuardrailTester.java:113-131,494-531`; `CQLTester.java:748-805`; `SSTableReader.java:961,983,1312`; `QueryOptions.java:72-75`; `ModificationStatement.java:497` |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Node paths and copy from `/mydata/s4/cassandra-base` (md5-checked), seed with `storage_port`, `ulimit -n`, per-run logs kept, fail-fast start, retried setup, 20-min stop, logged scripts, `ps … | awk` checks | S4-A1, 2026-11-29 | needed for a valid run on the node; environment.md pitfalls |
| 2 | Third value for the collection knobs (unit 2 MiB/150; cluster R1 4 MiB/256) | S4-A2 | group A: ≥ 3 values |
| 3 | `partition_tombstones` arm (unit), with a binding write-CL control | S4-A3 | the fourth constraint at line 382 had no reading; per-constraint verdicts asked for `config ×4` |
| 4 | Verdict labels, ±1 % decision tolerance, per-constraint verdict mapping | S4-A4 | B2g/B3g are readings, not labels |
| 5 | Stage 3: say how the tombstone constraint is treated in B1; the entry row's "one verdict for the three lines" vs four constraints | left for stage 3 (section D) | scope wording |
| 6 | Stage 3: guardrail logs go through a 10-min `NoSpamLogger`; B2d's JUnit-XML observable does not exist at this tag | left for stage 3 (section D) | found at run time (§3, §4.2 part 6) |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-29, 20:32–20:50 MST on the node (22:32–22:50 EST); analysis to 23:05 EST |
| Node (CloudLab name and type) | `pc99` = `node4.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`, UMass, **x86_64**, 32 cores, 125 GiB RAM; `/mydata` 753 GB (695 GB free) |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK 11.0.33 (2026-10-20) |
| Ant (`ant -version`) | 1.10.12 |
| Local source copy | `/mydata/s4/cassandra-base` (built 2026-11-17), `cp -a` to `/mydata/jingsong-cass-s4/o208/cassandra`; its `src/java`, `test/unit`, `conf` match the repository's `systems/cassandra/source/` (`cassandra-5.0.9`) at repo commit `035901c47` file for file except the build-generated `conf/hotspot_compiler` (`run1/unit/unit.log`, empty `md5-diff.txt`); repo source clean |
| Case-file commit / harness commit | `fbf13e8c0` / not committed (outside the repo) |
| Storage for node data | `/mydata/jingsong-cass-s4/o208/` (local block store); unit data under the copy's `build/test/`, cluster data `node/` |
| Full logs (path, outside the repo) | node: `/mydata/jingsong-cass-s4/o208/run1/` (5.9 MB left, logs and harness only); here: `~/writeup-ext/out/o208/run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| H0 | unit attempt 0 | S4-A1(a) md5 check (harness) | stopped: the copy has the build-generated `conf/hotspot_compiler` | exclude that file (and, on rerun, the harness's own test class) from the diff | harness fix, 2026-11-29 | n/a (harness only) |
| R1 | unit attempt 1 | B2e step 3 | the JUnit XML has no `<system-out>` at this tag (2 KB), so the `O208` lines were not found; the test's stdout is in the ant log, and arrives as one log line per print fragment | read the ant log and join the fragments (`reassemble.py`); unit tier restarted (attempt 2); the fragment join was applied to attempt 2's raw log without a further rerun | 2026-11-29 | S4-A5 (`21a14d57…` / final `dcdbd189…`) |
| R2 | cluster R0 attempt 1 | B3e steps 4–5 | the Java driver logs DEBUG to stdout, `tail -2` kept only DEBUG lines, so `O208CLIENT`/`O208COUNT` were lost | filter each client call with `grep -E '^O208|Exception'`; cluster tier restarted at R0 | 2026-11-29 | S4-A6 (`60a0a6f4…`) |

Attempt 1 of the unit tier and attempt 1 of R0 are kept (`run1/unit-attempt1/`, `run1/cluster/R0-attempt1/`); their readings were not used.

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/unit/unit.log`, `run1/unit/ant-testsome.log.gz`; `run1/cluster/<R>/run.log` and `cluster-<R>-ssh.log`.

### 4.1 Readings

**Unit tier** (`run1/unit/o208-lines.txt`, order mapped to tests by `junit-cases.txt` and the table names in `guardrail-errors.txt`; 14 tests, 0 failures, 0 errors)

| Test | Step | Knob | sstables | Data on disk (B) | Rejected | Readable | FAILED events (value > threshold) |
|---|---|---|---|---|---|---|---|
| `p0_disabled` | flush / compact | null | 1 / 1 | 10,488,792 / 10,488,792 | 0 | 160 | none |
| `p1_8MiB` | flush / compact | 8 MiB | 1 / 1 | 10,488,785 / 10,488,785 | 0 | 160 | partition_size 10,488,785 > 8,388,608 (each step) |
| `p2_4MiB` | flush / compact | 4 MiB | 1 / 1 | 10,488,785 / 10,488,785 | 0 | 160 | partition_size 10,488,785 > 4,194,304 (each step) |
| `p3_2MiB` | flush / compact | 2 MiB | 1 / 1 | 10,488,807 / 10,488,807 | 0 | 160 | partition_size 10,488,807 > 2,097,152 (each step) |
| `p4_split8MiB` | 2 × flush / compact | 8 MiB | 2 / 1 | 10,488,771 / 10,488,787 | 0 | 160 | none at flush; partition_size 10,488,787 > 8,388,608 at compaction |
| `pc_columnValueSize` (control) | flush / compact | 2 MiB + cvs 32 KiB | 0 / 0 | 0 / 0 | 160 | 0 | none (query-time `column_value_size violated … 65536 > 32768` in the log) |
| `c0_disabled` | flush | null/−1 | 1 | 3,281,565 | 0 | 200 | none |
| `c2_loose` | flush | 2 MiB/150 | 1 | 3,281,589 | 0 | 200 | collection_size 3,284,012 > 2,097,152; items_per_collection 200 > 150 |
| `c1_enabled` | flush | 1 MiB/100 | 1 | 3,281,598 | 0 | 200 | collection_size 3,284,012 > 1,048,576; items_per_collection 200 > 100 |
| `cc_wholeInsert` (control) | flush | 1 MiB/100 | 0 | 0 | 1 | 0 | none (query-time `items_per_collection violated … 200 items` in the log) |
| `t0_disabled` | flush / compact | −1 | 1 / 1 | 59,928 / 59,928 | 0 | 5000 | none |
| `t1_4000` | flush / compact | 4000 | 1 / 1 | 59,950 / 59,950 | 0 | 5000 | partition_tombstones 5000 > 4000 (each step) |
| `t2_1000` | flush / compact | 1000 | 1 / 1 | 59,934 / 59,934 | 0 | 5000 | partition_tombstones 5000 > 1000 (each step) |
| `tc_writeCL` (control) | flush / compact | 1000 + CL ONE disallowed | 0 / 0 | 0 / 0 | 5000 | 0 | none (query-time `write_consistency_levels violated` in the log) |

`dataUncompressed` equals `dataOnDisk` in every line (compression off). "Readable" is rows of `k = 1` (P, S), list length (C), sstable `totalRows` (T). The ERROR log lines name the tables (`table_p1_8mib_12`, `table_t2_1000_06`, …) and the sstable file of each flush and compaction (`run1/unit/guardrail-errors.txt`).

**Cluster tier** (`run1/cluster/<R>/run.log`, `system.log`, `guardrailsconfig.txt`)

| Value | Run | Observable | Reading | Evidence |
|---|---|---|---|---|
| disabled | R0 | knobs loaded | all four thresholds null/−1 | `R0/guardrailsconfig.txt` |
| disabled | R0 | `big` Data.db flush / compact | 134,258,160 / 134,258,160 B; `du` 134,320,510 / 134,379,041 | `R0/run.log` |
| disabled | R0 | `coll` Data.db flush / compact | 8,400,915 / 8,400,915 B | `R0/run.log` |
| disabled | R0 | rows, items; client rejects | 2048, 512; 0 / 0 | `R0/run.log` |
| disabled | R0 | violation lines; exceptions | none; 0 | `R0/violations-*.txt`, `R0/system.log` |
| 64 MiB; 4 MiB/256 | R1 | knobs loaded | partition_size 64MiB, collection_size 4MiB, items 256 | `R1/guardrailsconfig.txt` |
| 64 MiB; 4 MiB/256 | R1 | `big` / `coll` Data.db flush and compact | 134,258,090 / 8,400,919 B (both steps) | `R1/run.log` |
| 64 MiB; 4 MiB/256 | R1 | rows, items; client rejects | 2048, 512; 0 / 0 | `R1/run.log` |
| 64 MiB; 4 MiB/256 | R1 | violation lines | flush: partition_size 134,258,090 > 67,108,864 (nb-1), collection_size 8,407,052 > 4,194,304, items 512 > 256; compaction: partition_size 134,258,090 > 67,108,864 (nb-2) | `R1/system.log` |
| 16 MiB; 1 MiB/100 | R2 | knobs loaded | 16MiB, 1MiB, 100 | `R2/guardrailsconfig.txt` |
| 16 MiB; 1 MiB/100 | R2 | `big` / `coll` Data.db flush and compact | 134,257,645 / 8,400,917 B (both steps) | `R2/run.log` |
| 16 MiB; 1 MiB/100 | R2 | rows, items; client rejects | 2048, 512; 0 / 0 | `R2/run.log` |
| 16 MiB; 1 MiB/100 | R2 | violation lines | flush: partition_size 134,257,645 > 16,777,216 (nb-1), collection_size 8,407,052 > 1,048,576, items 512 > 100; compaction: partition_size 134,257,645 > 16,777,216 (nb-2) | `R2/system.log` |
| all | R0–R2 | tablestats after flush/compact | `big` SSTable count 1, Compacted partition maximum bytes 155,469,300 (≥ 134,217,728); `coll` 8,409,007; memtable before flush 134,309,896 / 8,407,081, SSTable count 0 | `R*/run.log` |
| all | R0–R2 | `sstablepartitions` | `big` one partition 128.04 MiB, 2048 rows; `coll` 8.012 MiB, 512 cells | `R*/run.log` |
| R2 + cvs 32 KiB | RC | client | W1 `ok=0 rejected=2048` (`column_value_size violated … 65536 > 32768`); W2 512 ok; whole `rejected=1` (`items_per_collection violated … 128 items > 100`) | `RC/run.log` |
| R2 + cvs 32 KiB | RC | `big` / `coll` after flush and compact | no `big` Data.db, SSTable count 0, Space used 0, rows=0; `coll` 8,400,920 B, 512 items, flush violation lines | `RC/run.log`, `RC/system.log` |

### 4.2 Conclusion and logic

1. **Validity.** Each knob was applied: unit — the FAILED events carry the exact thresholds set (8,388,608; 4,194,304; 2,097,152; 2,097,152/150; 1,048,576/100; 4000; 1000) [observed: `unit/o208-lines.txt`]; cluster — `getguardrailsconfig` shows each run's values [observed: `R*/guardrailsconfig.txt`] and the log lines carry the thresholds [observed: `R1/system.log`, `R2/system.log`]. The limit was passed at every enabled value (operand > threshold in every event/line). Hold-fixed settings: compression off (onDisk = uncompressed) [observed: `unit/o208-lines.txt`; `sstablepartitions` "uncompressed = on disk", `R*/run.log`]; autocompaction off (SSTable count 0 before flush, 1 after) [observed: `R*/run.log`]; fresh data per run (`rm -rf` logged) [observed: `R*/run.log`]; same ordinary user `o208` in every run [observed: `cluster.sh` calls in `R*/run.log`]. The run is valid.
2. **Readings.** Nothing contradicts another. Two oddities: (a) `du` of the `big` directory after compaction was 58.5 KB higher than after flush in R0 and R2 but not R1, while Data.db was byte-identical [observed: `R0/run.log`, `R2/run.log`] — 0.04 %, inside every tolerance, cause not identified (another component); (b) in R1/R2 the collection violation lines appear at flush only, not again at compaction [observed: `R1/system.log`, `R2/system.log`] — guardrail messages go through a 10-minute `NoSpamLogger` (`Guardrail.java:47-48`) and the collection message carries no sstable name, so the identical compaction message is suppressed [inferred: from the source; the partition_size lines, which name the sstable, do appear twice].
3. **Matched row.** Unit B2g row 1: "Enabled runs: same Data size and 160 rows / 200 items as disabled run, FAILED event with N > T; controls show `rejected` = all and 0 bytes" — partition: 10,488,785–10,488,807 vs 10,488,792 B (≤ 0.0002 %), 160 rows, events N > T at all three values; collections: 3,281,589 / 3,281,598 vs 3,281,565 B, 200 items, events; tombstones (B5): 59,934 / 59,950 vs 59,928 B (≤ 0.04 %), 5000 rows, events; controls `pc` 160 rejected / 0 B, `CC` 1 rejected / 0 B, `TC` 5000 rejected / 0 B [observed: `unit/o208-lines.txt`]. Cluster B3g row 1: "R1/R2 disk size and readable rows/items equal R0; violation lines present with size > threshold; RC shows W1 fully rejected and no `big` sstable" — Data.db within 0.0004 % (`big`) and 0.00005 % (`coll`) of R0 after flush and after compaction, 2048 rows / 512 items, lines with 134.26 M > 67.1 M / 16.8 M and 8.41 M > 4.19 M / 1.05 M, 512 > 256 / 100; RC 2048 rejected, no `big` Data.db [observed: `R*/run.log`, `R*/system.log`].
4. **Excluded rows.** *Refuted* (B2g row 2, B3g row 2): no size fell (all within 0.04 % of the disabled run, far from T, which was 0.2–0.8× / 0.125–0.5× of the size), no row or item lost, no flush or compaction exception (14/14 tests pass; 0 `Exception` in each `system.log`) [observed]. *Not reached* (row 3): events / lines present in every enabled run [observed]. *Control did not move* (row 4): every control rejected all its writes and left no sstable [observed]. *S-flushx2 failure* (B2g row 5): no event at the split flushes, event at compaction — the per-sstable claim holds [observed: `p4_split8MiB`]. *Size differs > 1 %* (B3g row 5): no.
5. **Observed vs. inferred.** The conclusion rests on observed readings only. Inferred: the cause of the missing compaction-time collection lines (part 2b) and of the 58 KB `du` difference (part 2a); neither enters the verdict (sizes and items are read from Data.db and the client).
6. **Deviations and gaps.** S4-A1–A6 (§1, §3). The cluster tier does not show the compaction-time collection check firing (NoSpamLogger), only the flush-time one; the unit collection arm has no compaction step by design — so for `collection_size` / `items_per_collection` the "does not cap" reading is established at flush (unit and cluster) and the size after compaction is unchanged (cluster). `rowSize` is read only from the event/log text, as the design says. `partition_tombstones` has no cluster arm (S4-A3, n/a recorded).
7. **Core question.** Usage did not follow any of the four thresholds: with the threshold at 0.125–0.8× of the partition or collection, the written Data size, rows and items equal the disabled run to within 0.04 %, at flush and after compaction (parts 1, 3), while the check demonstrably ran with N > T each time (part 1) and a binding cap on the same workload and instruments drove the sstable to zero (part 3, controls). The thresholds report and do not cap disk usage at sstable write.

**Conclusion (one line):** B2g row 1 and B3g row 1 — **confirmed** (does not cap), for `partition_size`, `collection_size`, `items_per_collection` (both tiers) and `partition_tombstones` (unit, B5).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `unit/o208-lines.txt` thresholds re-read; `R0–RC/guardrailsconfig.txt` re-read (values in the first slot of each pair = the yaml fail values; the log lines confirm "failure threshold of …"); SSTable count 0 before flush in `R*/run.log` |
| 2. Readings | yes | `du` lines re-read in `R0/R1/R2/run.log` (134,320,510→134,379,041; 134,320,440→134,320,444; 134,319,995→134,378,526); `Guardrail.java:47-48` re-read: `NoSpamLogger … 10, TimeUnit.MINUTES` |
| 3. Matched row | yes | every number in part 3 re-read from `unit/o208-lines.txt` and `R*/run.log`; test-to-line mapping re-checked against `junit-cases.txt` order and table names in `guardrail-errors.txt` (`table_p3_2mib_00` … `table_p2_4mib_13`) |
| 4. Excluded rows | yes | `junit-cases.txt` has no `<failure>`/`<error>`; `grep -c Exception R*/system.log` = 0 for R0, R1, R2, RC |
| 5. Observed vs. inferred | yes | the two inferred statements are outside the verdict's evidence chain |
| 6. Deviations and gaps | yes | defects and amendments match `harness/freeze.sha256` and §3; attempt-1 readings not used |
| 7. Core question | yes | flat across ≥ 3 values per constraint (cluster: 3 for partition and collections), check fired, positive control moved — the B2g/B3g row-1 logic |

### 5.2 Run 2?

**No** — 2026-11-29. The conclusion rests on observed readings with margins of 0.04 % against changes the cap would have forced of 1.25–8×; it confirms the file's claim (no refutation, no bypass to confirm).

## 6. Run 2 — fresh AI session (optional)

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap). Per constraint: `partition_size` TN; `collection_size` TN; `items_per_collection` TN; `partition_tombstones` weak TN (unit arm only, added at the audit; cluster n/a).

**Claim tested:** (B1) "With `partition_size_fail_threshold = T` (and, separately, `collection_size_fail_threshold` / `items_per_collection_fail_threshold`), a partition (collection) larger than `T` that reaches flush or compaction is written to disk in full: the sstable's Data size and the readable row/element count are the same as with the threshold disabled, and the only effect is an ERROR log line / FAILED guardrail event." Extended by S4-A3 to `partition_tombstones_fail_threshold`. "Confirmed" means this held.

| Tier | Constraint | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|---|
| Unit | `partition_size` | Confirmed (row 1) | does not cap | run 1 + self-check | 2026-11-29 |
| Unit | `collection_size` | Confirmed (row 1) | does not cap | run 1 + self-check | 2026-11-29 |
| Unit | `items_per_collection` | Confirmed (row 1) | does not cap | run 1 + self-check | 2026-11-29 |
| Unit | `partition_tombstones` (B5) | Confirmed (row 1, S4-A3 reading) | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | `partition_size` | Confirmed (row 1) | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | `collection_size` | Confirmed (row 1) | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | `items_per_collection` | Confirmed (row 1) | does not cap | run 1 + self-check | 2026-11-29 |
| Cluster | `partition_tombstones` | not run: n/a (supplementary unit arm; same line-382 call with a `null` state as `partition_size`) | — | — | 2026-11-29 |

**Positive control:** unit — `column_value_size_fail_threshold` 32 KiB on the same 160 × 64 KiB rows: 160 rejected, no sstable, 0 B; the same 200 × 16 KiB list in one statement: rejected (items_per_collection at query time), 0 B; write CL ONE disallowed on the same 5000 deletions: 5000 rejected, 0 B. Cluster — RC: 2048 × 64 KiB rows rejected by column_value_size 32 KiB, no `big` sstable, rows 0; the 128-item whole-list insert rejected.

**One-line reason for the class:** estimate negative; at every enabled threshold (0.125–0.8× of the object) the written bytes and readable rows/items equal the disabled run while the check fired and the positive controls dropped usage to zero, in both tiers.

**Feedback filed:** section D of `~/writeup-ext/out/o208/case-amended.md` (dated 2026-11-29), with the B5 amendments S4-A1–A6. Nothing committed (outside the repo, as instructed).
