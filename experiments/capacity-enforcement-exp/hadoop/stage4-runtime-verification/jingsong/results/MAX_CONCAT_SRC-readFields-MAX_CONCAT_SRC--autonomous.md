# MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous — stage-4 results  <!-- file: results/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous.md -->

> **Case:** [`MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous.md) (Jingsong's queue, order 36; `FSEditLogOp.java:1328`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — 2026-11-25
>
> **Outcome class:** true positive — estimate `positive`, effect `caps` on both tiers (unit Confirmed, cluster Confirmed)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Written outside the repository (`~/writeup-hadoop/out/o36/`); paths below are relative to that folder. The amended case file is `case-amended.md`; the harness is `harness/`; run evidence is `run1/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` holds the file as filed (repo HEAD `4619e4a1c`); filed sha256 `edba9bf59e74c214d6f69e780558fa6510ec04c470533ad2e711b822d074efba` (identical to the stage-3 copy in this folder). After the audit's amendments A1–A8 (all made before any run; both tiers frozen at this version): `case-amended.md` sha256 **`3972df65417e73dcfb5cf9cc5a1f949840076d23a54b7801cd135eca822f47b7`**. Section hashes (sha256 of the text from the section's bold heading to the next one, amendments included; `harness/freeze-hashes.sh`, `run1/freeze-hashes.txt`, 2026-11-25 16:25:00 EST = 14:25:00 MST, before any reading): B2f `feaed3e93c0cfaea…`, B2g `5937ae9a67e5481c…`, B3f `66cf9f646ee84fb8…`, B3g `32b80a27535198e3…`. A first freeze at 14:23:34 MST (A1–A7, `run1/freeze-hashes-superseded-1.txt`) was superseded 86 s later by A8, also before anything ran. |
| **Harness** | `harness/` (outside the repo; not committed — the task forbids repo edits). Destination if adopted: `hadoop/stage4-runtime-verification/jingsong/harness/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous/`. |
| **Tiers and values** | Unit: count-only N ∈ {−1, 0, 3, 1,048,575, 1,048,576, 1,048,577, 2,097,152, 2·10^8, 2·10^9, 2^31−1}; full op N ∈ {3, 1,048,575, 1,048,576, 1,048,577}; framed N ∈ {1,048,576, 1,048,577} × maxOpSize {50 MiB, 1 MiB}; r ∈ {4, 8}; heaps 2048m / 256m; no-check copy count-only at 2048m and 256m. Cluster: NameNode replay (JDK 11, 1 GiB, G1, JFR) of base N = 3; count-only 1,048,576, 1,048,577, 2·10^8, 2·10^9; full op 1,048,576, 1,048,577; no-check count-only 2·10^8, 2·10^9. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: heap bytes of the `String[] srcs` sized from the stored count (16 + r·N B) and the strings decoded into it; a count with a derivable byte size. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | A1: hard-coded constant, not settable. B2b/B3b sweep the operand (the stored count) across the cap (cap−1, cap, cap+1, 2·cap, 2·10^8, 2·10^9, 2^31−1) and add arms that differ only in the check (stock vs the no-check copy, B2h/B3h). |
| A. Core question | real resource measured, not only the counter | Met | B2d thread-allocated bytes (`getThreadAllocatedBytes`, exact on JDK 8); B3d JFR outside-TLAB events with exact sizes and stacks, GC log. Gap named (B2d: ΔA includes exception and strings; B3d: retention of strings). |
| A. Core question | usage driven to the limit and past it | Met | N = cap and cap+1 up to 2^31−1; the huge N exceed the test heap (256 MiB) and the NameNode heap (1 GiB). |
| B. Logic | each step says what it establishes | Met | B2h/B3h say what each control rules out (instrument r = 4/8, counterfactual, N = 3 decode, base replay, `cmp`/`oev`). |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met after amendment | B2f/B3f give exact sizes and messages, but the framed 50 MiB row predicted ΔA ≈ 0 for N = cap+1 and missed the reader's mark-buffer growth (`EditLogFileInputStream.java:154-159`, `FSEditLogOp.java:5229-5266`), which is independent of the cap. Amended (A3, source-derived, before any reading). |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g: confirmed; allocation ∝ N / OOM above cap (refuted); off-by-one; instrument blind; forgery broken; JFR blind; counterfactual moved / did not move; maxOpSize binds first. "Flat across values" is the confirming shape above the cap; "counter capped but real resource grows" = B2g row 2 / B3g row 2. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Ceiling: ΔA = 16 + r·N up to the cap, flat above it; disallow evidence: the "can have at most 1048576" message (only thrown at `FSEditLogOp.java:1328-1331`); the no-check arms show the same input allocates without it. |
| B. Logic | alternative explanations and their controls | Met | Malformed bytes (full op N = 3, base replay), instrument blindness (r = 4 vs 8, at-cap JFR event), `maxOpSize` (framed 1 MiB, op sizes < 50 MiB), CRC (forger recomputes; `oev`). |
| C. Specific | a human can follow it from the intro and B1 | Met | Estimate row, B1. |
| C. Specific | an AI can run B2–B3 without re-deriving the code path | Partly → Met after amendment | `-am install` into the shared `~/.m2` (A1), `start-dfs.sh` needs SSH to localhost (A4), unit runs per step not enumerated (A2). |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after amendment | `cmp` "exactly 8 bytes" cannot hold for every N (A5); JFR sizes printed rounded and `ObjectAllocationSample` absent on JDK 11 (A6); case order and wait loop (A7). |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | Test class and `forge-count.py` given (B2e, B3c) as step-1 work; JDK 8 + 11 (`jfr`, `jcmd`), Maven, built distribution on `pc91`. |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit: largest stock allocation 8 MiB + full op ~100 MB in 2 GiB; no-check 800 MB in 2 GiB. Cluster: 800 MB counterfactual array in a 1 GiB NameNode; full-op XML ~40 MB, oev at 4 GiB; `/mydata` 703 GB free, 125 GiB RAM. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `systems/hadoop/source` (clean): `FSEditLogOp.java:1250, 1273-1280, 1288-1303, 1306-1346` (check at 1324-1332, allocation 1333, message uses `length - 3`), `1384-1401` (`fromXml` sets `srcs` directly), `4978-4997` (frame: length = 4 + 8 + fields, CRC over opcode..fields), `5011-5031`, `5064-5091` (Throwable → "got unexpected exception"), `5193-5272`; `FSEditLogLoader.java:240-296, 591-613, 1060-1075, 1341-1356`; `FSImage.java:715-728`; `FSImageSerialization.java:347-351`; `EditLogFileInputStream.java:85-88, 154-159, 530-533`; `EditLogFileOutputStream.java:76, 102, 123-145, 164` (truncate on close); `LayoutFlags.java:56-58`; `NameNodeLayoutVersion.java:82`; `DFSConfigKeys.java:1251-1252`; `hdfs-default.xml:5386-5391`; `Concat.java:37-44`; `FSDirConcatOp.java:70-76`; `FSEditLog.java:1015-1022`; `hadoop-project/pom.xml:187, 2469`. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | B2a: per-case copies via `copy-source.sh`, `mvn -o` against `~/.m2`, no-check jar via `package` (never `install`) | Applied, A1 (2026-11-25, before run 1) | Shared `~/.m2`; environment rules. |
| 2 | B2e: enumerate the surefire runs per step; soft assertions so the no-check arms run every N | Applied, A2 | Unambiguous run; predictions unchanged. |
| 3 | B2f framed 50 MiB: account for the reader's mark-buffer growth (≤ 4 × opLength, same for both N) and state the cap's effect as the ΔA difference | Applied, A3 (source fact, before any reading) | The filed "≈ 0" for N = cap+1 could not hold for any implementation of the cap. |
| 4 | B3a/B3c: `--daemon` start/stop, copy of the built distribution, no-check jar swap, per-case JFR file name, run-folder paths | Applied, A4 | No SSH to localhost; JDK 11 lacks `%p`. |
| 5 | B3c `cmp` check: changed bytes inside the count and CRC fields (≤ 8) | Applied, A5 | A new count can share bytes with the old one. |
| 6 | B3d: exact JFR reading (JSON, class names, sizes); heap-during-load gap when no GC runs | Applied, A6 | `jfr print` rounds sizes; JDK 11 has no allocation-sample event. |
| 7 | B3e: case order, DataNode stopped before forging, wait loop | Applied, A7 | Exactness. |
| 7a | B2f relation: evaluate the ±1 KiB slope between same-path count-only arms (ΔA(N) − ΔA(0)); keep < 64 KiB above the full-op floor per row | Applied, A8 (before any reading) | Floor and count-only arms differ in exception cost. |
| 8 | B2f r = 8 sizes: the `String[]` header is 24 B without compressed oops (8,388,632 B at the cap, not 8,388,624) | Left for stage 3 (noted in A3) | Inside the stated tolerances. |
| 9 | A3: the "-3 sources" message bug and the write-side ordering (`unprotectedConcat` before `setSources`) are upstream candidates | Left for stage 3 | Not part of the claim. |

**Agreement criteria** — not applicable unless run 2 is chosen.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25; node lock held 14:18:58–14:41:47 MST (session clock EST = MST + 2 h; daemon log lines UTC = MST + 7 h). Freeze 14:25:00 MST; unit 14:28:48–14:32:10; cluster 14:32:38–14:40:28; teardown 14:41:42 |
| Node | `pc91` (`node0.jason92-326665.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM; nothing else running (`ps`, ports 9000/9870/9864/9866/9867 free) |
| OS and kernel | Ubuntu 22.04, `5.15.0-203-generic` |
| JDK | Unit (build + surefire): OpenJDK `1.8.0_514` (`run1/unit/readings-*.txt` ENV lines: `java=1.8.0_514`, `PS Scavenge`). Cluster (NameNode, DataNode, clients, `oev`, `jfr`): OpenJDK `11.0.33` (`run1/cluster/cluster-run.log`), as B3a specifies |
| Build tool | Maven 3.6.3, offline against the node's `~/.m2` 3.4.2 artifacts (nothing installed) |
| Local source copies | `copy-source.sh` from `systems/hadoop/source` (clean, repository HEAD `4619e4a1c`) → `.../MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC-run1/src` and `src-nocheck` (no-check patch: `run1/unit/nocheck.diff`, 4 lines deleted) |
| Distributions | stock: `cp -a` of `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24); no-check: same with `hadoop-hdfs-3.4.2.jar` from `mvn -o package` of `src-nocheck` (only `FSEditLogOp*` classes differ, 57 of 71, line-number shift; `run1/jar-diff.txt`; `javap`: "can have at most" 0 vs 1, `run1/unit/unit-run.log`) |
| Case-file commit / harness | `cd9e1cded` (as filed) + amendments A1–A8 in `case-amended.md`; harness `harness/` (outside the repo) |
| Storage | `/mydata` (local, 703 GB free); nothing on `/proj` |
| Full logs | `run1/` here (≈ 1 MB); on the node `/mydata/jingsong-s4/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC-run1/` keeps only `logs/` (4.6 MB; the 14 MB full-op NameNode log was cut to 400 chars per line first), `harness/`, `cluster/conf`, `cluster/pids` — 4.9 MB in all. Source copies, distribution copies, name/data/tmp dirs and JFR recordings were deleted |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| 1 | Run 1, unit, before the build | B2a (no-check copy) | "lines 1328–1331 replaced by `}`" leaves one brace too many (line 1332 already closes the `if`). | The patch deletes lines 1328–1331, as B2a's own parenthetical says ("delete the `else if` branch"); `run1/unit/nocheck.diff`, compiled (BUILD SUCCESS). | Not a deviation from the stated intent; no tier restart (found before anything ran) — 2026-11-25 | none needed (frozen version) |
| 2 | Run 1, cluster, harness | B3d / A6 (reader) | The harness's `jfr-read.py` matched class names in dot form; `jfr print --json` spells them with `/` (`[Ljava/lang/String;`). The ≥ 1 MiB listing and the stack test were unaffected (the at-cap 4,194,320 B event was listed with `readFields=True` during the run), only the per-case `strArr_readFields` count read 0. | Reader normalises `/` to `.`; all nine recordings re-read before teardown (`harness/rejfr.sh`; `run1/cluster/*/jfr-arrays.txt` are the re-read versions). | Instrument (reader) fix on unchanged raw recordings; no rerun needed, B3f/B3g unchanged — 2026-11-25 | none (harness only) |

No step of the frozen runbook failed.

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/unit/unit-run.log`, `run1/unit/drv-unit.out`; `run1/cluster/cluster-run.log` (= `run1/cluster/drv-cluster.out`).

### 4.1 Readings

**Unit tier** — medians of 5 reps after 3 warm-ups; every rep of a value gave the same ΔA (re-checked, §5). Floor = full op N = 3: 960 B (r = 4), 1,192 B (r = 8). Evidence `run1/unit/readings-<run>.txt` (`MEDIAN`/`CHECK` lines).

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| count-only N = −1 (stock, all three runs) | IOException "cannot have a negative number of data sources", ΔA 1,520 / 2,024 B (r = 4 / 8) | `readings-stock-a…`, `-b…`, `-c…` |
| count-only N = 0, 3 | EOFException; ΔA 1,536 / 1,552 B (r = 4), 2,048 / 2,072 B (r = 8) | same |
| count-only N = 1,048,575 | EOFException after the check; ΔA 4,195,840 B (r = 4), 8,390,648 B (r = 8); ΔA − ΔA(0) = 4,194,304 / 8,388,600 = r·N ± 4 B | same |
| count-only N = 1,048,576 (cap) | EOFException after the check; ΔA 4,195,840 B (r = 4), 8,390,656 B (r = 8); ΔA − ΔA(0) = 4,194,304 / 8,388,608 = r·N exactly. Instrument control r = 8 − r = 4: 4,194,816 B | same |
| count-only N ∈ {1,048,577, 2,097,152, 2·10^8, 2·10^9, 2^31−1} | IOException "ConcatDeleteOp can have at most 1048576 sources, but we tried to have -3 sources."; ΔA 2,440 B (r = 4) / 2,992 B (r = 8) for every N, also at `-Xmx256m`; no OOM | same; `readings-stock-c-256-oops4.txt` |
| full op N = 3 | success, len 3 (format control) | `readings-stock-a…`, `-b…` |
| full op N = 1,048,575 / 1,048,576 | success, len = N; ΔA 138,412,464 / 138,412,592 B (r = 4), 176,161,288 / 176,161,456 B (r = 8); op bytes 13,631,513 / 13,631,526 | same |
| full op N = 1,048,577 | cap IOException before any source string; ΔA 1,768 B (r = 4) / 2,288 B (r = 8) | same |
| framed, maxOpSize 50 MiB, N = 1,048,576 | `readOp` returns the op, len = N; ΔA 171,964,280 B (opLength 13,631,543) | `readings-stock-a-2048-oops4.txt` |
| framed, maxOpSize 50 MiB, N = 1,048,577 | cap IOException; ΔA 33,553,456 B ≤ 4 × opLength + 64 KiB = 54,591,760 (A3); ΔA(cap) − ΔA(cap+1) = 138,410,824 ≥ 46,137,360 | same |
| framed, maxOpSize 1 MiB, both N | IOException "Op 16 has size 13631543 / 13631556, but maxOpSize = 1048576"; ΔA 14,816 B | same |
| soft assertions (55 checks in the three stock runs) | 0 FAIL; surefire `Tests run: 1, Failures: 0, Errors: 0` in all five runs | `run1/unit/unit-run.log` |
| **no-check copy, `-Xmx2048m`** | N = 1,048,577: EOF, ΔA 4,195,848; 2,097,152: 8,390,144; **2·10^8: EOF after ΔA 800,001,536 B**; 2·10^9: `OutOfMemoryError: Java heap space`; 2^31−1: `OutOfMemoryError: Requested array size exceeds VM limit` | `readings-nocheck-2048-oops4.txt` |
| **no-check copy, `-Xmx256m`** | 2·10^8, 2·10^9: `OutOfMemoryError: Java heap space`; 2^31−1: "Requested array size exceeds VM limit"; ≤ 2,097,152 as at 2048m | `readings-nocheck-256-oops4.txt` |

**Cluster tier** — NameNode replay, JDK 11, `-Xms1g -Xmx1g`, G1 1 MiB regions. Evidence under `run1/cluster/<case>/`: `nn-key-lines.txt`, `nn-replay-log-cut400.txt`, `jfr-arrays.txt` (outside-TLAB `String[]`/`INodeFile[]` and every event ≥ 1 MiB), `nn-gc.log`, `forge.txt`, `cmp.txt`, `oev-stats-head.txt`; summary `run1/cluster-keylines-all.txt`.

| Capacity value | Run | Observable (B3d) | Reading | Evidence (file) |
|---|---|---|---|---|
| N = 3 | base (unforged) | outcome; `/c` | NameNode up ("NameNode RPC up at: localhost/127.0.0.1:9000"), still running at 120 s; `/c/f1` 4,194,304 B; no `String[]` event | `base/nn-key-lines.txt`, `cluster-run.log`, `base/jfr-arrays.txt` |
| count-only 1,048,576 | A (instrument check) | outcome; JFR | fails, cause `java.io.EOFException` ("Error replaying edit log at offset 1944. Expected transaction ID was 27"); no cap message; **one `String[]` of 4,194,320 B, top frame `FSEditLogOp$ConcatDeleteOp.readFields:1333`** | `count-1048576/` |
| count-only 1,048,577 | B | outcome; JFR; GC | fails: "IOException: Incorrect data format. ConcatDeleteOp can have at most 1048576 sources, but we tried to have -3 sources."; no `String[]` event; no full GC, heap ≤ 129 MB as base (121 MB) | `count-1048577/` |
| count-only 2·10^8 | B | same | same cap message; no `String[]`; no full GC, no humongous-allocation GC; heap ≤ 124 MB | `count-200000000/` |
| count-only 2·10^9 | B | same | same cap message; no `String[]`; no GC during load | `count-2000000000/` |
| full op 1,048,576 | C | outcome; JFR | decode succeeds; fails at apply: "Encountered exception on operation ConcatDeleteOp [length=0, trg=/c/f1, srcs=[/c/x0000001, …" with `NullPointerException`; JFR: `String[]` 4,194,320 B at `readFields:1333`, `String[]` 4,194,320 B at `FSEditLogLoader.applyEditLogOp:594`, `INodeFile[]` 4,194,320 B at `applyEditLogOp:600`; reader mark buffer `byte[]` 1+2+4+8+16 MiB; the failure log path 15 `byte[]`/`char[]` ≥ 1 MiB, 213,781,104 B | `full-1048576/` |
| full op 1,048,577 | C | outcome; JFR; GC | fails with the cap message before any source string; no `String[]`; only the mark-buffer `byte[]` (1–16 MiB, 32,505,936 B); heap ≤ 123 MB | `full-1048577/` |
| no-check 2·10^8 | counterfactual | outcome; JFR; GC | **`String[]` of 800,000,016 B at `readFields:1329`** (the no-check line), then `EOFException`; GC "Pause Young (Concurrent Start) (G1 Humongous Allocation)", heap 803–815 MB at Remark/Cleanup | `cf-count-200000000/` |
| no-check 2·10^9 | counterfactual | outcome; GC | "IOException: got unexpected exception Java heap space", "Caused by: java.lang.OutOfMemoryError: Java heap space"; two "Pause Full (G1 Humongous Allocation)" | `cf-count-2000000000/` |
| forgery checks | all forged cases | `cmp`, `oev -p stats` | `cmp -l` 6 or 8 bytes, all inside the count/CRC fields the forger reported; stock `oev` reproduces the outcome (cap message for every N > cap, incl. both no-check cases' segments; EOF at the cap; full op cap+1 cap message; full op cap and base `OP_CONCAT_DELETE ( 16): 1`) | `*/cmp.txt`, `*/forge.txt`, `*/oev-stats-head.txt`, `cluster-run.log` |

### 4.2 Conclusion and logic

1. **Validity.** Both tiers reached the limit and passed it: unit N from cap − 1 to 2^31−1, cluster N = cap, cap + 1, 2·10^8, 2·10^9 [observed: `run1/unit/readings-*.txt`, `run1/cluster/*/forge.txt`]. Held fixed: JDK 8 / r confirmed per run (ENV lines `r=4`/`r=8`, max heap 2,024,275,968 or 257,425,408 B) [observed: `readings-*.txt`]; cluster 1 GiB heap, compressed oops, JFR on (`cluster-run.log` "replay NN pid … args: -Xms1g -Xmx1g -XX:+UseCompressedOops -XX:StartFlightRecording…") and G1 1 MiB regions [observed: `*/nn-gc.log`]; every forged case changed only the count and CRC bytes [observed: `*/cmp.txt`, `cluster-run.log` "SANITY cmp … outside_count_crc=0"]; one NameNode at a time, fresh format per case [observed: `cluster-run.log`]. Valid.
2. **Readings.** Nothing contradicts another. Every rep of a value gave the identical ΔA (§5 re-check). The framed cap + 1 reading (33,553,456 B) is the mark-buffer growth A3 derived from source before the run [observed: `readings-stock-a…`; inferred: `BufferedInputStream` doubling to 16 MiB ≈ 32 MiB total, matching the cluster's JFR 1–16 MiB `byte[]` from `BufferedInputStream.fill`, `full-1048577/jfr-arrays.txt`]. The GC log could not isolate the full-op cap case's "tens of MiB" (its only load-window GC ran 28 ms into the load) — A6's "no occupancy reading"; JFR carries the heap observable there [observed: `full-1048576/nn-gc.log`].
3. **Matched rows.** Unit — B2g row 1: "N ≤ 1,048,576 decodes past the check and ΔA tracks 16 + r·N; every N > 1,048,576 throws 'can have at most' with ΔA ≈ 0 (framed 50 MiB: within the A3 bound, A3 relation holding) → Claim confirmed: the cap bounds the allocation." ΔA − ΔA(0) = r·N exactly at 1,048,575 / 1,048,576 for r = 4 and 8; every N > cap: cap IOException and a constant ΔA 1,480 B (r = 4) / 1,800 B (r = 8) above the floor (< 64 KiB); framed within the A3 bound with the difference ≥ 46 MiB [observed: `readings-stock-*.txt`]. Also row "Message says '-3 sources'" (confirms the traced message bug and the current-layout branch) [observed: same]. Controls: instrument (r = 8 − r = 4 at the cap = 4,194,816 B ≈ 4 MiB) and counterfactual (B2h: 800,001,536 B at 2·10^8 with `-Xmx2048m`; OOM at 2·10^9 / 2^31−1 with `-Xmx256m`) [observed: `readings-stock-a/-b…`, `readings-nocheck-*.txt`]. Row "framed 1 MiB rejects both at maxOpSize" also observed (informational). Cluster — B3g row 1: "N ≤ cap: JFR shows a 4,194,320 B `String[]` from `readFields`; N > cap: 'can have at most' and no such allocation, heap flat for 2·10^8 / 2·10^9 → Claim confirmed on a real NameNode" [observed: `count-1048576/jfr-arrays.txt`, `count-1048577/`, `count-200000000/`, `count-2000000000/`, `full-1048577/` key lines, JFR and GC], and B3g row 5: "Counterfactual N = 2·10^8 shows ~800 MB `String[]` and heap jump; N = 2·10^9 gives OOM wrapped as 'got unexpected exception' → positive control moved" [observed: `cf-count-200000000/jfr-arrays.txt`, `nn-gc.log` 803–815 MB; `cf-count-2000000000/nn-key-lines.txt`]. Every B3f cell matched, including base (`/c/f1` 4 MiB) and full op at the cap (decode succeeds, NPE at apply, the three 4 MiB arrays).
4. **Excluded rows.** Unit row 2 (ΔA ∝ N / OOM / failure after allocation above the cap — the **Refuted** row): every N > cap had the same ΔA and the cap message, no OOM even at 256 MiB. Row 3 (off-by-one): N = 1,048,576 passed the check (EOF / success). Row 4 (instrument blind): at-cap ΔA = 4 MiB / 8 MiB. Cluster row 2 (**Refuted**: `String[]` of 16 + 4·N or ~800 MB jump or OOM for N > cap on the stock daemon): none — no `String[]` event, no full or humongous-cause GC, max heap 124–129 MB as base. Row 3 (forgery broken: CRC / maxOpSize): outcomes are the cap message / EOF, never `ChecksumException` or maxOpSize. Row 4 (JFR blind): the at-cap event was recorded. Row 6 (counterfactual did not move): it moved.
5. **Observed vs. inferred.** The conclusion rests on observed readings. Inferred: (a) that ΔA (thread-allocated bytes) is the heap allocation of the decode — supported by the exact r·N slope and the r = 4/8 control; (b) that a `String[]` ≥ 4 MiB is always allocated outside a TLAB and so cannot hide from JFR on the stock N > cap cases — supported by the at-cap and counterfactual events being recorded and by G1's humongous threshold (0.5 MiB at 1 MiB regions); (c) that the stock cluster's flat heap is not an artefact of missing GCs — supported by JFR (no array) and by the no-check case showing the jump with the same GC logging.
6. **Deviations and gaps.** Runbook notes 1–2 (§3), neither touching a frozen row. The GC log gives no occupancy reading for the full-op cap case's string volume (A6 gap); the unit full-op ΔA (≈ 132 MiB above the array at r = 4) shows it. `jdk.ObjectAllocationSample` is not on JDK 11 (A6). No run 2.
7. **Core question.** Usage followed the constraint: below and at the cap the decode allocates exactly 16 + r·N bytes for the source array (slope r per entry, both r) and the strings after it; above the cap the allocation is a constant ~2–3 KB whatever the stored count (1,048,577 to 2^31−1), with the disallow branch's message as direct evidence (parts 3, 1). With the branch removed, the same input allocated 800 MB or exhausted the heap on both tiers (part 3, controls), so the flat line is caused by `FSEditLogOp.java:1328`. `MAX_CONCAT_SRC` caps the decode-time `String[]` at 4,194,320 B (compressed oops) on the unit path and on a real NameNode's edit replay.

**Conclusion (one line):** unit B2g row 1 — confirmed; cluster B3g rows 1 and 5 — confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read ENV lines (`r=4`/`r=8`, heaps) in `run1/unit/readings-*.txt`; `cluster-run.log` NN args line and "SANITY cmp … outside_count_crc=0" for all six count forgeries; `*/nn-gc.log` "Heap region size: 1M", "Using G1". |
| 2. Readings | yes | Per-rep spread re-computed from the `READING` lines of all five runs: min = max for every shape and value (e.g. stock a N = 1,048,576: 4,195,840; N = 1,048,577: 2,440; stock b: 8,390,656 / 2,992; stock c same as a). Full-op cap GC: only load-window GC at 14:38:27.113 MST vs load start 21:38:27,085 UTC (= 14:38:27.085 MST), error at 27.517 — confirms the A6 gap statement. |
| 3. Matched row | yes | `grep CHECK` over the three stock runs: 55 checks, 0 FAIL; the A8 slope lines read 4,194,304 vs 4,194,300/4,194,304 (r = 4) and 8,388,600/8,388,608 (r = 8). JFR re-read (`*/jfr-arrays.txt`): `String[]` events only in count-1048576 (4,194,320, `readFields:1333`), full-1048576 (three 4,194,320 arrays), cf-count-200000000 (800,000,016, `readFields:1329`). Key lines re-read in `run1/cluster-keylines-all.txt`. |
| 4. Excluded rows | yes | GC re-check per case: `Pause Full` and "Humongous Allocation)" lines are 0 in all six stock forged cases, 4/8 lines (2 full GCs) in cf-2·10^9 and 2 lines in cf-2·10^8; max heap-before 121–135 MB stock vs 815 MB cf-2·10^8. No `ChecksumException`/maxOpSize in any NN log excerpt. |
| 5. Observed vs. inferred | yes | (a) slope exact to the byte at the cap for both r; (b) at-cap and cf events present, region size 1 MiB; (c) cf-2·10^8 jump visible with identical logging. None of the three is load-bearing alone: the cap message plus constant ΔA on the unit tier and the NN log outcome on the cluster carry the verdict. |
| 6. Deviations and gaps | yes | §3 rows re-checked against `run1/unit/nocheck.diff` and `harness/jfr-read.py` (cname fix); frozen section hashes unchanged after section D (`run1/freeze-hashes-after-D.txt`). |
| 7. Core question | yes | The steps follow B1 → B2f/B3f relations → B2g/B3g row 1 → counterfactual controls; the answer ("caps the decode `String[]` at 4,194,320 B") is the claim of B1. |

### 5.2 Run 2?

**No** — 2026-11-25. The conclusion rests on observed readings (exception messages, byte-exact allocation counts, JFR events with stack frames) that agree across both tiers, both reference sizes, two heaps and the counterfactual; it confirms the file's claim and records no bypass.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — estimate `positive`, effect `caps` on both tiers.

**Claim tested:** "When an edit-log `OP_CONCAT_DELETE` is decoded, the `String[]` of sources (and the decoded source strings) is allocated only if its count is ≤ 1,048,576: a count of 1,048,577 or more is rejected with `IOException` 'can have at most 1048576 sources' and no array proportional to the count is allocated, so the decode allocation stays ≤ 16 + r·1,048,576 bytes however large the stored count is." (B1)

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — B2g row 1 (with the "-3 sources" row; instrument and counterfactual controls moved) | caps | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — B3g row 1 and row 5 (positive control moved) | caps | run 1 + self-check | 2026-11-25 |

Deciding numbers: count-only ΔA − ΔA(0) = 4,194,304 B (r = 4) / 8,388,608 B (r = 8) at N = 1,048,576; ΔA constant 2,440 / 2,992 B with the cap message for N = 1,048,577 … 2^31−1; NameNode: one 4,194,320 B `String[]` from `readFields:1333` at the cap, none above it; no-check: 800,000,016 B `String[]` / OOM.

**Findings beyond the verdict** (upstream or doc candidates; check JIRA first):
- The cap's message prints `length - 3`, which is 0 − 3 on every current layout: "…but we tried to have -3 sources." on both tiers (`FSEditLogOp.java:1331`).
- A decodable `OP_CONCAT_DELETE` whose apply fails is logged whole: `FSEditLogLoader.java:296` renders `op.toString()` of 1,048,576 sources — a 13.6 MB log line, and 15 transient `byte[]`/`char[]` ≥ 1 MiB totalling 213,781,104 B (`Arrays.toString`, `StringBuilder` growth, log4j) for a 13.6 MB op (`run1/cluster/full-1048576/jfr-arrays.txt`). A memory holder on the failure path worth an OOM look: [inferred, not run] with an op near the 50 MiB `maxOpSize` default the same path would need roughly 15 × 50 MiB of transient arrays in a NameNode that is already failing to start.
- Below the cap the array is sized before any string is read, so a 74-byte op with a forged count of 1,048,576 makes the NameNode allocate 4 MiB before failing (expected by the design; bounded by the cap).
- The edit reader's mark buffer grows to the op size (`BufferedInputStream` 1–16 MiB, ≈ 32 MiB per 13.6 MB op, both tiers) independent of `MAX_CONCAT_SRC`; it is bounded by `dfs.namenode.max.op.size`.

**Feedback filed:** `case-amended.md` section D filled (2026-11-25), amendments A1–A8 dated in the file; nothing committed (the task forbids repo edits). For `_INDEX.md` §4: frozen sha256 `3972df65417e73dcfb5cf9cc5a1f949840076d23a54b7801cd135eca822f47b7`; the file with section D filled: `58425b8de734496b676234beefc4a729baee4eb2b9ca9674db1e8f092ef121e5` (B2f–B3g section hashes unchanged).

**Left on the node (`pc91`):** `/mydata/jingsong-s4/MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC-run1/` — `logs/` (4.6 MB: unit and cluster logs, GC logs, 2 KB original segments, JFR readouts; no recordings), `harness/`, `cluster/conf`, `cluster/pids` (4.9 MB in all). No process running; node lock released 14:41:47 MST; driver PID file removed.
