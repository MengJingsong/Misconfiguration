# vector_dimensions-VectorType-dimensions--autonomous — stage-4 results (o219-r2)

> **Case:** `cassandra/stage3-ai-deep-read/cases/vector_dimensions-VectorType-dimensions--autonomous.md` (extension set order 219, typed `config`)
>
> **Status:** verdict filed (run 1 done, self-checked; no run 2) — 2026-12-02
>
> **Outcome class:** **false negative** — owner ruling 2026-12-03: the effect is read as `caps only on some paths (bypass)` — the `vector_dimensions` guardrail with a UDF bypass (`CREATE FUNCTION` never checks it), so estimate `negative` vs effect `caps` (with a bypass). Per-tier verdicts unchanged (both Confirmed — does not cap at the UDF-side `VectorType`). As filed 2026-12-02: true negative.
>
> **Agent:** autonomous. "§9a" = B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" = B2a–B2e / B3a–B3e; feedback goes in section D.
>
> Fresh rerun 2026-12-02 on `ms0611`. The stopped attempt of 2026-11-29 (pc99) was not read or used.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repo file at commit `fbf13e8c0` (repo HEAD `1d9e5bd59`), sha256 before amendments `4fec5bea7311d6639ec22b33be910d22bc91dca3fc98d8bcd7f0b8e3f803cc88`. **Frozen version (after the audit's amendments, before any reading):** `~/writeup-ext/out/o219/case-amended.md`, sha256 `b8474ba65862c370b732e762186330e9e1602d51b2109636a096403aac12ea5f` (12 dated amendment marks, all 2026-12-02). The repo file is not edited (owner's instruction); the amendments and section D live in the amended copy. |
| **Harness** | `~/writeup-ext/out/o219/harness/` (outside the repo, not committed): `VectorDimsUdfBypassTest.java` (B2a code + the amended settings and KNOWN check), `unit.sh`, `cluster.sh`, `jfr_alloc.py`. |
| **Tiers and values** | Unit: guardrail (warn, fail) ∈ {(8,16), (500,1000), (−1,−1)} × D ∈ {16, 17, 1,000, 1,000,000, 50,000,000 (codec only)}. Cluster: Runs A (fail 16), C (fail 1000), B (−1) × UDF D ∈ {16, 1M, 50M, 100M}, 10 calls each; positive control tables D = 100,000 / 1,000,000 / 1,000. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | D is a count with a derivable byte size: 4·D bytes per `float` vector buffer (A2, B1). |
| A | knob varied, ≥ 3 values incl. default | Partly → Met after amendment | B2b/B3b had two settings (16, −1). Amendment adds fail = 1000 (unit `f1000`, cluster Run C) and table `pc3` (D = 1,000) so the positive control shows the knob's value. |
| A | real resource measured, not only the counter | Met | Unit: `ThreadMXBean.getThreadAllocatedBytes` (real allocation on the calling thread); cluster: JFR `ObjectAllocationOutsideTLAB` sizes + jstat OU + GC log. Gap named in B2d/B3d: allocation, not live heap (buffers are garbage at once). |
| A | usage driven to the limit and past it | Met | D = 17 … 100,000,000 vs fail 16 (B2c, B3c). |
| A | positive control (negative estimate) | Met | Same-D `CREATE TABLE` as the same ordinary user (B2c step 3; B3c disk on `vd.pc`). It moves disk/accepted-schema, not the UDF heap; that is the known binding path on the same quantity D. |
| B | each step says what it establishes | Met | B2c/B2h, B3c/B3h. |
| B | prediction in numbers or relation | Met | B2f table (exact byte counts), B3f sizes 4·D+16. |
| B | every plausible outcome has a row | Met | B2g/B3g have confirmed, refuted (UDF rejected / capped), control-not-moved, instrument-failure, OOM rows; amendment adds the f1000/Run C rows. |
| B | confirmation needs ceiling-follows-knob + disallow evidence | Met (inverted for negative claim) | Disallow fires on the table path (REJECTED rows) and not on the UDF path. |
| B | alternative explanations + controls | Met | Superuser exemption ruled out by `userClientState`/`alice`; D = 16 baseline; JFR stack filter (B2h, B3h). |
| C | human can follow | Met | Header + B1. |
| C | AI can run without re-deriving | Met | Full test source, commands, yaml. |
| C | exact values, commands, observables | Met | Sampling: jstat 1 s; calls 2 s apart. |
| D | harness/prereqs exist or listed | Partly → Met after amendment | jstat is blocked by `-XX:+PerfDisableSharedMem` (`conf/jvm-server.options:137`): amended to comment it out in the run copy. Paths `~/cassandra-5.0.9`/`/local-scratch` replaced by the node's pre-built copy. `jfr` exists in this JDK 11.0.33. |
| D | workload arithmetic | Met | Unit: largest transient 200 MB in a 1 GiB test heap; cluster: 400 MB in 2 GiB heap; node 62 GiB, 30 GB free disk. |
| D | citations spot-checked | Met | Checked in the repo source (5.0.9): `VectorType.java:34-36`, `VectorCodec.java:90,106`, `CQL3Type.java:727,925` (only `vectorDimensions.guard` call sites, grep), `CreateFunctionStatement.java:110-114` (no `validate`), `Guardrail.java:93-96`, `GuardrailTester.java:113-150, 489-533` (its `execute` calls `validate` + `execute`, not `authorize`, so no function permission is needed in the unit tier), `JavaSourceUDF.txt` imports `java.util.*`, `build.xml:1153` maxmemory 1024m, `Config.java:588,627,646,653,662,924-925`. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Add a third knob value (fail 1000) to both tiers, and `pc3` (D = 1,000) to the cluster positive control | Applied 2026-12-02 (case-amended.md, B2a code, B2b, B2f, B2g, B3b, B3e, B3f, B3g) | Group A needs ≥ 3 values incl. default; predictions derived from the trace, not from readings. |
| 2 | Comment out `-XX:+PerfDisableSharedMem` in the run copy; add `jcmd GC.heap_info` around D blocks | Applied 2026-12-02 (B3a) | jstat (B3d item 2) cannot attach otherwise. |
| 3 | Use the node's pre-built copy; run measured JVMs with swap off (`systemd-run --user --scope -p MemorySwapMax=0`); drive calls with a cqlsh loop | Applied 2026-12-02 (B2a, B3a) | Runnable on this node; swap is on (8 GiB). |
| 4 | Add a known-answer check of the allocation counter (`new byte[4_000_000]`) | Applied 2026-12-02 (B2a, instrument check, no prediction change) | README "check each instrument before run 1". |
| 5 | B2f's D = 16/17 "< 4 KiB" serEmpty may include first-call class loading under the first setting | Left for stage 3 | Not needed for the claim (slope relation and outcomes decide). |

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-02 |
| Node | `ms0611` = `node3.jason92-326377.misconfiguration-pg0.utah.cloudlab.us` (Utah m400, **aarch64**, 8 cores, 62 GiB, 8 GiB swap on but 0 for measured JVMs) |
| OS / kernel | Ubuntu 22.04.1, `5.15.0-191-generic` (aarch64) |
| JDK / Ant | OpenJDK 11.0.33 (2026-10-20), Ant 1.10.12 |
| Local source copy | `cp -a /mydata/s4/cassandra-base` (cassandra-5.0.9, git-clean, built) |
| Case-file / harness | case `fbf13e8c0` + audit amendments (frozen sha256 `b8474ba6…`); after the B2e step-3 defect fix the amended copy's sha256 is `699aecb44fa9291ec85276de4a0a33a1bfcea0b8a96107dbc463a5b2efa71857` (§B2f/B2g/B3f/B3g unchanged); harness outside repo |
| Storage | `/mydata` (local LVM, ext4) — `/mydata/jingsong-cass-s4/o219-r2/` |
| Full logs | node `/mydata/jingsong-cass-s4/o219-r2/`; excerpts `~/writeup-ext/out/o219/run1/` |

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file version with the fix |
|---|---|---|---|---|---|---|
| 1 | run 1, unit attempt 1 | B2e step 3 | `grep RESULT` on the JUnit XML finds no complete line: the forked JVM routes `System.out` through `SubstituteLogger.java:222`, one log line per `printf` fragment (`run1/unit-log-excerpt.txt`, `run1/unit-results-attempt1.txt` reassembled by hand). | Collect by joining the `SubstituteLogger.java:222 - ` fragments of `unit.log` in order (exact command in the amended B2e step 3). | Dated amendment to B2e step 3; §9a unchanged; unit tier restarted from its beginning (attempt 2, `run1/unit-driver-2.log`). Attempt 2's outcomes are identical to attempt 1's. 2026-12-02 | `case-amended.md` sha256 `699aecb4…` |
| 2 | run 1, cluster Run A attempt 0 | B3e step 7 (harness, not the case file) | My driver cut each cqlsh reply at 600 bytes, which dropped the server's error text (the `NoSuchElementException` observable of B3d item 4) behind the Python traceback (`run1/cluster-A0-driver.log`). | Driver now keeps the `code=… message=…` part of each reply. | Harness fix only; Run A restarted from wiped data (`run1/cluster-A-driver.log`). A0's other readings are the same as A's (`run1/cluster/alloc-A0.txt`, `udf-A0.txt`). 2026-12-02 | none (case file unaffected) |

## 4. Run 1

**Scope:** unit tier (3 settings × 5 D) and cluster tier (Runs A, C, B). **Command logs:** `run1/unit-driver.log`, `run1/cluster-<L>-driver.log`.

### 4.1 Readings

**Unit tier** — attempt 2 (after defect 1), `run1/unit-results.txt`; JUnit `Tests run: 1, Failures: 0, Errors: 0` (`run1/unit-log-excerpt-2.txt`); `NO_TEST_JVM_LEFT` (`run1/unit-driver-2.log`). Instrument check: `KNOWN new byte[4000000] alloc=4000016` (expected 4,000,016 ± 64). Values per setting are given as f16 / f1000 / off where they differ.

| D | dims@36 | valueLen | serEmpty (identical in all 3 settings) | serFull (f16 / f1000 / off); serFullLen | deser (f16 / f1000 / off) | table f16 / f1000 / off | udf (all) | udfRetLen / udfArgSize (all) |
|---|---|---|---|---|---|---|---|---|
| 16 | 16 | 64 | 1,080 (f16, first call) / 904 / 904; NoSuchElementException | 1,464 / 552 / 584; 64 | 656 / 632 / 632 | created / created / created | created | 64 / 16 |
| 17 | 17 | 68 | 912; NSEE | 1,432 / 584 / 616; 68 | 592 / 568 / 568 | **REJECTED** / created / created | created | 68 / 17 |
| 1,000 | 1000 | 4000 | 4,840; NSEE | 76,136 / 76,136 / 28,136; 4000 | 33,016 / 32,992 / 32,992 | **REJECTED** / created / created | created | 4000 / 1000 |
| 1,000,000 | 1,000,000 | 4,000,000 | 4,000,840; NSEE | 45,014,232 / 28,049,288 / 28,000,136; 4,000,000 | 32,598,872 / 32,598,848 / 32,598,848 | **REJECTED** / **REJECTED** / created | created | 4,000,000 / 1,000,000 |
| 50,000,000 | 50,000,000 | 200,000,000 | 200,000,840; NSEE | not run | not run | **REJECTED** / **REJECTED** / created | (codec only) | – |

- serEmpty slope 1M → 50M: (200,000,840 − 4,000,840) / 49,000,000 = **4.000 B/dimension** under all three settings; serEmpty − 4·D = 840 B constant for D ≥ 1,000.
- Attempt 1 (`run1/unit-results-attempt1.txt`) has the same dims, valueLen, serEmpty, serFullLen, table, udf, udfRetLen and udfArgSize in every row (checked with `diff` after removing serFull/deser/serEmpty: identical; serEmpty also identical); only serFull/deser differ by JIT/boxing noise.
- Noise: 7 client-side `Could not parse type name vector<float, N>` errors from the test's bundled Java driver (`ControlConnection.refreshSchema` on the client) — not the server; no effect.

**Cluster tier** — node runs A (warn 8 / fail 16), C (500 / 1000), B (−1 / −1), each from wiped data, 2 GiB heap, swap 0 (`run1/cluster-<L>-driver.log`; `nodetool getguardrailsconfig` printed `vector_dimensions_threshold [16, 8]`, `[1000, 500]`, `[-1, -1]`).

| Value | Run | Observable | Reading | Evidence |
|---|---|---|---|---|
| table D = 100,000 / 1,000,000 / 1,000 (`pc`/`pc2`/`pc3`) as `alice` | A | guardrail | all three **rejected**: "Guardrail vector_dimensions violated: Column v has a vector of N dimensions, this exceeds the failure threshold of 16." | `cluster-A-driver.log`, `cluster/guardrail-A.txt` |
| same | C | guardrail | `pc`, `pc2` **rejected** ("… failure threshold of 1000."); `pc3` **created** (WARN logged, D = 1000 > warn 500) | `cluster-C-driver.log`, `cluster/guardrail-C.txt` |
| same | B | guardrail | all three created (rc 0); no guardrail log line | `cluster-B-driver.log`, `cluster/guardrail-B.txt` (empty) |
| `vd.pc` disk | A / C / B | `du -sb` after 20 × `mk100k()` inserts + flush | A: table absent, 0 B; C: absent, 0 B; B: **8,010,477 B**, `count = 20` | driver logs, step 8 |
| UDFs `mk100k`, `mk1m`, `vsize`, `big_16`, `big_1000000`, `big_50000000`, `big_100000000` as `alice` | A / C / B | CREATE FUNCTION | all **created** (rc 0) in every run; `system_schema.functions` lists `vector<float, 100000000>` etc.; no guardrail line for any function (no warning either) | driver logs step 5; `cluster/guardrail-*.txt` |
| `SELECT vd.vsize(vd.mk1m())` | A / C / B | result | `1000000` in every run | driver logs step 6 |
| `big_D()` × 10 per D | A / C / B | client reply | 40 of 40 calls per run: `code=1400 [User Defined Function failure] message="java.util.NoSuchElementException"` | driver logs step 7 |
| D = 1M / 50M / 100M | A | JFR `ObjectAllocationOutsideTLAB`, stack contains `VectorCodec$FixedLength.serialize` | 4,000,016 B × 11; 200,000,016 B × 10; 400,000,016 B × 10 | `cluster/alloc-A.txt` |
| same | C | same | 4,000,016 × 10; 200,000,016 × 10; 400,000,016 × 10 | `cluster/alloc-C.txt` |
| same | B | same | 4,000,016 × 11; 200,000,016 × 10; 400,000,016 × 10; plus 400,016 × 13 (the `mk100k` inserts of step 8) | `cluster/alloc-B.txt` |
| attribution of those events | A / C / B | event thread | UDF threads run in call order: `UserDefinedFunctions:1` = step 6 (`mk1m`, 4,000,016), `:2–:11` = D = 16 (no event), `:12–:21` = D = 1M, `:22–:31` = 50M, `:32–:41` = 100M. A and B: 10/10 D = 1M calls + the `mk1m` event; C: 9/10 (thread `:12` has no event, inferred to be allocated inside a TLAB) + `mk1m`; 50M and 100M: 10/10 in every run | `cluster/udf-A.txt`, `udf-C.txt`, `udf-B.txt` |
| D = 16 | A / C / B | JFR | no `serialize` event on threads `:2–:11` | `cluster/udf-*.txt` |
| D = 50M / 100M | A / C / B | jstat `OU` (1 s) | steps of +196,608 KB (12 × 16 MiB regions ≈ 200,000,016 B) and +393,216 KB (24 regions ≈ 400,000,016 B); counted steps per run: 8 × ~200 MB and 7 × ~400 MB, **the same in A, C and B** (the rest fall in a sample that also holds a GC drop) | `cluster/jstat-{A,C,B}.txt` |
| D = 50M / 100M | A / C / B | GC log, cause `G1 Humongous Allocation` | 5 / 5 / 4 lines per run (B3f predicted ≥ 20) | `cluster/humongous-*.txt` |
| heap | A | `jcmd GC.heap_info` | `region size 16384K` (Cassandra's `-XX:G1HeapRegionSize=16m`, `conf/jvm11-server.options:66`) | `cluster-A-driver.log` |
| cleanup | A0 / A / C / B | process check | `NO_DAEMON_LEFT`, `NO_JSTAT_LEFT` after each run | driver logs |

### 4.2 Conclusion and logic

1. **Validity.** Valid. Settings confirmed per run by `getguardrailsconfig` [observed: `cluster-<L>-driver.log`] and in the unit tier by the per-setting `table` outcomes [observed: `unit-results.txt`]. All statements as the non-superuser (`userClientState` / `alice` under `PasswordAuthenticator` + `CassandraAuthorizer`) [observed: driver logs, yaml diff in each driver log]. D went 17 → 100,000,000 past fail = 16 [observed]. Instrument checks: `KNOWN … alloc=4000016` [observed: `unit-results.txt`]; JFR lists `jdk.ObjectAllocationOutsideTLAB` [observed: `cluster-A0-driver.log`, `jfr summary`].
2. **Readings.** Unusual: (a) humongous-cause GC lines 4–5 per run, below B3f's ≥ 20 [observed: `cluster/humongous-*.txt`]; (b) Run C's JFR missed one of ten 4 MB `big_1000000` allocations [observed: `cluster/udf-C.txt`], inferred to have fit in a TLAB [inferred: 4 MB < the TLAB sizes G1 can hand out on a 1 GiB eden]; (c) the f16 D = 16 serEmpty of 1,080 B vs 904 B elsewhere is the first call [inferred: first-call warm-up]. None contradicts another reading.
3. **Matched rows.** Unit, B2g row 1: "`udf=created`, `dims@36 = D`, `serEmpty ≈ 4·D` for D ≫ 16 under `f16`, and the `f16` numbers equal the `off` numbers" — udf=created for all D under f16 and f1000, dims@36 = D, serEmpty = 4·D + 840 identical in f16/f1000/off [observed: `unit-results.txt`]; with B2g row 2 (table REJECTED for D > 16 under f16, created under off) and the amended f1000 row (created ≤ 1,000, REJECTED ≥ 1,000,000) [observed]. Cluster, B3g row 1: "functions created, JFR shows 4·D+16-byte `serialize` allocations for D = 1M/50M/100M, matching Run B" [observed: `alloc-{A,C,B}.txt`], with row 2 (pc/pc2 rejected and 0 B in A; created and 8,010,477 B in B) and the amended Run C row (pc3 created, pc/pc2 rejected; A: pc3 rejected) [observed].
4. **Excluded rows.** Unit "udf=REJECTED for D > 16 under f16" (Refuted): no — udf=created in every row. Unit "serEmpty/udfRetLen capped at about 4·16" (Refuted): no — udfRetLen = 4,000,000 at D = 1M under f16. "table=created for D > 16 under f16" (Not confirmed): no — REJECTED. "serEmpty ≪ 4·D" (Not confirmed): no — 4,000,840. f1000 "table outcome does not follow threshold": no. Cluster "CREATE FUNCTION … rejected / allocations capped at 64 B" (Refuted): no — created, 400,000,016 B. "Run A: pc created": no. "No serialize events": no — 30–31 per run. "Node OOM at 100M": no — node alive through step 9, clean stop. Run C "pc3 rejected or pc/pc2 created": no.
5. **Observed vs. inferred** the conclusion depends on: (i) the JFR thread-to-call attribution (call order = thread number) [inferred, supported by counts and timing]; it only matters for the D = 1M count, and the sizes alone (4·D + 16 exactly) tie each event to its D; (ii) the unit `udfRetLen`/`udfArgSize` stand in for allocation on the UDF thread (stated gap in B2d), covered at runtime by the cluster JFR events on `UserDefinedFunctions:*` threads [observed].
6. **Deviations and gaps.** Amendments 1–4 (§1). Defects 1–2 (§3), both restarted. B3a's statement that a 2 GiB heap gives 1 MB G1 regions is wrong for Cassandra's options (16 MB, `jvm11-server.options:66`): 4 MB buffers are not humongous, and G1 starts a cycle on a humongous allocation only when occupancy crosses the IHOP, so the "≥ 20 humongous-allocation pauses" sub-prediction of B3f missed (4–5); the claim's observable (JFR sizes) and the jstat OU steps are unaffected. JFR `OutsideTLAB` does not see an allocation that fits in a TLAB (one 4 MB event in C). Node is aarch64 (m400), not the x86 nodes of earlier runs. Unit tier: allocation on the UDF executor thread is not measured (B2d gap), only its result length.
7. **Core question.** Hypothesis (B1): the guardrail does not govern D at the target line. Test: same ordinary user, same D, guardrail at 16 / 1000 / off. The guardrail fired on the table path and followed its value (parts 3, 4); on the UDF path every function was created and every call allocated exactly 4·D + 16 bytes (cluster) or 4·D + 840 bytes per empty serialize (unit), identical across the three settings (part 3). So heap use at `VectorType.java:36` follows D, not the threshold: the constraint does not cap it.

**Conclusion (one line):** Unit B2g row 1 — **Confirmed**; Cluster B3g row 1 — **Confirmed** (both: does not cap).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `getguardrailsconfig` lines and yaml diffs in `cluster-{A,C,B}-driver.log`; `KNOWN` line in `unit-results.txt`; ordinary-user setup: `GuardrailTester` (`userClientState`, non-super) and `alice` (created by `CREATE ROLE … LOGIN`, no SUPERUSER). |
| 2. Readings | yes | Re-counted `humongous-*.txt` (5/5/4), `udf-C.txt` (no `:12`), f16 D = 16 serEmpty 1,080. |
| 3. Matched row | yes | Re-read every `RESULT` line (15) and `alloc-{A,C,B}.txt` SER lines; sizes are exactly 4·D + 16. |
| 4. Excluded rows | yes | Each Refuted/Not-confirmed row checked against a reading above; none fits. |
| 5. Observed vs. inferred | yes | Attribution (i) is not load-bearing: the 50M/100M sizes are unique to their D and appear 10× in each run. |
| 6. Deviations and gaps | yes | The missed GC-count sub-prediction is not a row of B3g; recorded as feedback, verdict not changed. Not tuned: §9a text unchanged after readings (only B2e step 3, a collection command). |
| 7. Core question | yes | The logic follows B1 → B2g/B3g rows: positive control moves with the knob (three values), the UDF-side allocation does not. |

### 5.2 Run 2?

**No** (2026-12-02). Every load-bearing statement is observed in raw files (exact byte counts and exact guardrail texts), the unit and cluster tiers agree, and unit attempts 1 and 2 agree. The result confirms a bypass of the guardrail on the UDF path; a run 2 would be insurance only — left to the owner.

## 6. Run 2

Not done.

## 8. Verdict — AI

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (negative, does not cap).

**Claim tested (B1):** with `vector_dimensions_fail_threshold` = 16 and a non-superuser session, a UDF declaring `vector<float, D>` with D ≫ 16 is still created and each call allocates heap ∝ D (≥ 4·D bytes in `VectorCodec$FixedLength.serialize`), so heap use at the target line follows D and not the guardrail, while the guardrail rejects a table column of the same D for the same user.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — does not cap** (B2g row 1, with row 2 and the f1000 row) | does not cap | run 1 (attempt 2) + self-check | 2026-12-02 |
| Cluster | **Confirmed — does not cap** (B3g row 1, with row 2 and the Run C row) | does not cap | run 1 (Runs A, C, B) + self-check | 2026-12-02 |

**Positive control:** the same ordinary user's `CREATE TABLE` with the same D followed the knob in both tiers: unit — REJECTED for D > 16 at f16, for D ≥ 1,000,000 at f1000, created at off; cluster — `pc3` (D = 1,000) rejected at 16 and created at 1000 and −1, `pc`/`pc2` rejected at 16 and 1000 and created at −1, and `vd.pc` disk 0 B → 8,010,477 B only with the guardrail off.

**Effect field note:** "does not cap" is the effect at the target place (the UDF-side `VectorType` dimension at line 36): no path into it is checked. The guardrail itself does cap the table/UDT column path, a different place (server-side `db.marshal.VectorType`); if the owner reads the case as the guardrail with a UDF bypass, the Effect would be `caps only on some paths (bypass)` and the class **false negative** — owner call.

**Feedback filed:** section D of `case-amended.md` (outside the repo; repo not edited); with section D its sha256 is `5715881b6a693d6e237ed9b0816f64fd8f1873d9678a56ec7311af8ee80d5ac0` (not a new frozen version).

### Node and cleanup

`ms0611` (aarch64). Lock `/mydata/s4/NODE-LOCK` held 14:38–15:09 MST and released; driver PIDs recorded in `/mydata/s4/DRIVER-jingsong-c219.pid` and that file removed after the drivers exited. After the last run: no `CassandraDaemon`, `jstat`, test JVM, ant or driver process; ports 7000/7199/9042/9091 free. Bulk data (`unit/src`, `cluster/src`, data dirs) deleted; `/mydata/jingsong-cass-s4/o219-r2/` keeps 14 MB (logs, JFR recordings, jstat, harness).
