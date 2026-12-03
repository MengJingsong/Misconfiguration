# NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous — stage-4 results

> **Case:** [`NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous`](../../stage3-ai-deep-read/cases/NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous.md) (Cassandra extension set, order 235, band C; typed `non-config`, a hard-coded constant)
>
> **Status:** verdict filed (run 1, self-checked; no run 2). Cluster tier re-run 2026-12-03 as **attempt 2** under the owner ruling of 2026-12-03 (amendment AM8), self-checked; cluster attempt 1 kept as recorded and not used for the verdict.
>
> **Outcome class:** **true negative** — unit Confirmed (`does not cap`), cluster attempt 2 Confirmed (`does not cap`); estimate `negative`. Replaces the weak true negative of 2026-12-02 (README: a later run that settles the cluster tier replaces the weak class).
>
> **Agent:** autonomous. "§9a" means B2f/B2g (unit) and B3f/B3g (cluster); feedback goes to the case file's section D.

Stage-4 session: Claude Opus 5.5 (`claude-opus-5-5`), working as Jingsong, 2026-12-02, node `ms0617` (Utah m400, aarch64).
Draft location (outside the repo): `~/writeup-ext/out/o235/` on the repo host; run data `/mydata/jingsong-cass-s4/o235/` on `ms0617`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | As filed: repo commit `fbf13e8c0` (file last changed), repo HEAD `42b34d600`; sha256 `ec3518ae25042d7ee9dd6b23ed394cc9c0edd778734452fbad3ff71eedaa9ffd` (matches `_INDEX.md`), recorded before any reading. **Frozen run version** (after the step-0 amendments of 2026-12-02, before any run reading): `~/writeup-ext/out/o235/case-amended.md`, sha256 `aacacfa868ddfa80f44d468fb8ed6fc5c2beaaffdc6aca0b45af580a39331902` (section D still "none yet"). The unit tier ran on that version. AM7 (cluster only) was added after the unit tier started and before any cluster reading; **cluster-tier frozen version** sha256 `7e240830579f49d9e98e07c179ad3a671d6101765e29220ebf317975ebeb3dc7` (its unit sections are byte-identical to the previous version). Section D was filled after these hashes (the case file with section D: sha256 `f1d14f33bbfb9941be05228f47cdd1ec3f9bff84ba00d39b4fac7548a0607dcb`). |
| **Harness** | Not committed (outside the repo by instruction): `~/writeup-ext/out/o235/harness/` — `NoCompactionLimitProbeTest.java` (B2c test body as written, imports completed), `unit.sh` (B2e), `cluster-arm.sh` (B3e per arm), `quiesce.sh` (AM3), `sampler.sh` (B3d/AM4), `cluster-all.sh` (arm loop, restores line 69), `analyze-arm.sh` (per-arm counts), `unit3.sh` (unit tier, third attempt: second copy, `MockSchema.readerBounds` keyed by token, fragment reassembly), `NoCompactionLimitDiagTest.java` (diagnostic for defect 3). Copies used on the node, with the patched `MockSchema.java.run-copy`, are under `/mydata/jingsong-cass-s4/o235/harness/`. Instrument checks: the first ant run of each tier compiled the instruments; `javap` confirmed the constant before every unit run and every arm; the quiesce regex was checked against `0` and `10` (defect 4). |
| **Tiers and values** | Unit: `NO_COMPACTION_LIMIT` ∈ {5, 25, 100} × S3 ∈ {1, 4, 16 MiB} + the `under` control. Cluster: `NO_COMPACTION_LIMIT` ∈ {25, 5, 50, 1000000}, one node, `sstable_size_in_mb` 1 → 4. |
| **Audit bottom line** | **Ready after amendments** — 2026-12-02 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | The compared quantity is a round count (A2); the design names the resource it can move (disk, stranded L3 bytes) and measures that (B3d), and the bytes added per trigger (B2d). |
| A. Core question | knob varied, ≥ 3 values incl. default | Met | Not settable; varied by patching line 69 and recompiling (A1, B2b, B3b): 3 values unit, 4 cluster, incl. 25. |
| A. Core question | real resource measured, not only the counter | Met | Cluster: `du -sb`, `Space used (live)`, major-compaction floor (B3d). Unit tier names its gap (candidate bytes, not disk; B2d). |
| A. Core question | usage driven to the limit and past it | Met | Unit 200 calls > 101; cluster ≈240 rounds vs N+1 ≤ 51 (B2c, B3c step 4). Positive controls: S3 sweep (B2h), N=1000000 arm and floor F (B3h). |
| B. Logic | each step says what it establishes | Met | B2h, B3h. |
| B. Logic | prediction stated in numbers or a clear relation | Met | B2f exact call indices and bytes; B3f ±5% bands, ≥ +50 MB for the off arm. |
| B. Logic | every plausible outcome has a conclusions row | Partly → amended | B3g lacked a row for finite arms not reaching the drain horizon, and for Q differences that sit in L0/L1 residual (≤ 40 MiB, flush timing) rather than L3. AM5 adds both and the Effect mapping. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Negative claim: trigger evidence is the INFO "Adding high-level" line and `hasL3`; flatness across N with the controls moving (B2g, B3g). |
| B. Logic | alternative explanations and their controls | Met | stale class (grep, now also `javap`, AM2), L3 targeted normally (`to level=3`), layout (P1), tryModify loops (TRACE counter). |
| C. Specific | a human can follow it from the intro and §9a | Met | B1, B2f, B3f. |
| C. Specific | an AI can run §9b–§9e without re-deriving | Met | Test body given; commands given. |
| C. Specific | exact values, commands, sampling, stop conditions | Partly → amended | "wait for 0 pending" had no poll rule or timeout (known to hang); AM3 defines it. Per-level bytes added (AM4). |
| D. Runnable | prerequisites exist or are listed | Partly → amended | Paths (`~/cassandra-5.0.9`, `/mydata/ncl-*`) are not this node's; AM1 uses the node's built copy. |
| D. Runnable | workload arithmetic reaches the limit | Met | ≈1.2 GB written per arm, peak < 2 GB on disk; 34 GB free on `/mydata`; heap 2 GB of 62 GiB. Time ≈ 15 min per arm. |
| D. Runnable | load-bearing citations spot-checked | Met | On the node's copy (md5 = repo): `LeveledManifest.java:69` (constant), `:78,:90` (counter), `:245-292` (score, only caller at `:278`), `:346-353` (increment/reset/TRACE), `:359` (check), `:365-389` (span, containment, INFO line, one sstable added, return); `MockSchema.java:163` signature and `:195` onDiskLength honours size; `Range.contains` inclusive for non-wrapping ranges (`Range.java:73-86`); `CompactionTask.java:274` "to level=" at INFO; `TableStatsPrinter.java:94,96`; `conf/logback.xml` DEBUGLOG has no threshold. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | AM1: host paths, one pre-built copy for both tiers, no `realclean` | applied 2026-12-02 (case-amended.md, not committed) | runnable as written on `ms0617` |
| 2 | AM2: `javap -constants` check of the compiled constant after each patch | applied 2026-12-02 | stale-class pitfall |
| 3 | AM3: quiesce = 3 consecutive quiet polls, 20 min timeout | applied 2026-12-02 | missing stop condition; known hang |
| 4 | AM4: record `SSTable bytes in each level`; nodetool sampling every 30 s | applied 2026-12-02 | direct L3 residual reading; load on an 8-core node |
| 5 | AM5: rows for L0/L1-residual differences and for the drain horizon; Effect mapping | applied 2026-12-02 | unstated outcomes (group B) |
| 6 | AM6: repeat of N=25 only if time allows | applied 2026-12-02 | 3-hour cap |
| 6a | AM7: `no-warmup` on every stress command (stress warms up with 25% of n on the same keys, which would overwrite in phase 1) | applied 2026-12-02, after the unit tier had started and before any cluster reading; it changes no unit section | B3f premise "no overwrites in phase 1" |
| 7 | Stage 3: the unit tier's `getTotalBytes` reading is a candidate-set size, not usage; fine as a mechanism check, but say so in B1 | left for stage 3 | wording |

**Agreement criteria:** run 2 not planned (see §5.2).

### 1.2 Cluster attempt 2 — amendment and freeze (2026-12-03)

**Owner ruling 2026-12-03:** amend the drain design and re-run the cluster tier from the start. The amendment was written after cluster attempt 1's readings (it says so in the case file) and before any attempt-2 reading.

| Field | Content |
|---|---|
| Amendment | AM8a–AM8f in the case copy `~/writeup-ext/out/o235/case-amended-r2.md` (B3c, B3d, B3e, B3f, B3g, B3h). AM8a: ≥ 10 overwrite passes, hard cap 14; drain check after every pass (compaction quiet, then the L3 sstable count); stop when **drained** (L3 ≤ 3) or **stalled** (L3 unchanged over K = 3 passes), else **not drained by the cap**; Q read only after the stop. Arithmetic from attempt 1's ≈ 45 % pull rate and ≈ 37 rounds per pass: N = 50 drains in ≈ 6.6 passes at 0.45, ≈ 9.3 at 0.30. AM8d restates the predictions; AM8e restates the readings table (15 rows: every finite arm drained / stalled / not drained, positive controls, validity). Positive controls kept: the N = 1000000 arm and the floor F. |
| Freeze | **Cluster attempt-2 frozen version** (case with AM8, section D as filed on 2026-12-02): sha256 `a269c0dae2577c81e633a80a0c056ab9536f6fc4bf2ba4fa4a416aae9ab42929`, recorded 2026-12-03 10:22 MST before the driver started (copy: `case-amended-r2.frozen-cluster2.md`). Attempt-1 cluster freeze, for reference: `7e240830579f49d9e98e07c179ad3a671d6101765e29220ebf317975ebeb3dc7`. Base: the repo's filed case (sha256 `f1d14f33…dcb`, last changed in `66628a5bc`). Sections A, B1, B2 are byte-identical to the attempt-1 version. |
| Harness | `~/writeup-ext/out/o235/harness-r2/`: `cluster-arm2.sh` (B3e with the AM8 pass loop and stop rule), `drainwait.sh` (AM8a wait: 2 quiet polls, 300 s timeout), `cluster-all2.sh` (arm order 25, 5, 50, 1000000, then the N = 25 repeat if < 3 h elapsed; restores line 69), `quiesce.sh` (AM3 with the 5.0.9-tolerant regex), `sampler.sh`, `analyze-arm.sh` (+ per-pass lines), `selfcheck.sh` (independent recount). |
| Agreement criteria (N = 25 repeat) | Q within ±5 % of the first N = 25 arm (AM8e row 14); drain state and T equal. |

## 2. Environment

| Field | Value |
|---|---|
| Node | `ms0617` (Utah CloudLab m400), aarch64, 8 cores, 62 GiB RAM, 8 GiB swap (0 used at start), `/mydata` 39 GB (34 GB free) |
| JDK / Ant | OpenJDK 11.0.33 / Ant 1.10.12 |
| Source | `/mydata/s4/cassandra-base` (pre-built `cassandra-5.0.9`, md5 of `LeveledManifest.java` and `MockSchema.java` equal to the repo's `systems/cassandra/source/`), copied with `cp -a` to `/mydata/jingsong-cass-s4/o235/cassandra` |
| Lock | `/mydata/s4/NODE-LOCK` held as `jingsong-c235-stage4` from 2026-12-02 14:43:58 MST; attempt 2: held as `jingsong-c235-cluster2` 2026-12-03 10:21:20 – 12:45 MST, released |
| Attempt-2 copy | 2026-12-03: fresh `cp -a /mydata/s4/cassandra-base /mydata/jingsong-cass-s4/o235-c2/cassandra`; `cassandra.yaml` and `cassandra-env.sh` changed exactly as in attempt 1 (same diff, paths under `o235-c2/cluster/`); `/mydata` 35 GB free |

## 3. Runbook defects

| # | Tier, step | Problem | Fix | §9a changed? |
|---|---|---|---|---|
| 1 | Unit, B2c `setUp()` (first attempt, N=5) | `MockSchema.newCFS()` threw `NullPointerException` at `AbstractCommitLogSegmentManager.getCurrentPosition` (`ColumnFamilyStore.<init>`): `DatabaseDescriptor.daemonInitialization()` does not start the commit log. No `PROBE` line was produced (attempt-1 logs: `/mydata/jingsong-cass-s4/o235/unit/attempt1/`). | `SchemaLoader.prepareServer()` in `setUp()`, as `LeveledCompactionStrategyTest` does; dated amendment in the case file next to the test body (sha256 after it: `2dfb2990618f7fbcc6f446a10a8c7ef929080b1d7300f81bcf30d4f6e8d56cd8`). The unit tier restarted from its beginning (all three N). | No |
| 2 | Unit, B2e collection step | `grep '^PROBE' build/test/output/*…` finds nothing: in 5.0.9 test JVMs `System.out` goes through a logger (`SubstituteLogger.java:222`) that writes each `printf` fragment as its own log line. All 800 rows per N were present as fragments in the ant console log. | Rows reassembled from the fragments of `ant-N<N>.log` (`harness/unit3.sh`). Collection only; the test is unchanged. | No |
| 3 | Unit, B2c fixture (second attempt, 14:48–14:52 MST) | Ran at N = 5, 25, 100 (`javap` confirmed each), but `hasL3` was false on all 600 `over` rows while counter3 = call index (`unit/attempt2/probe-N*.csv`), and no "Adding high-level" line was logged. A diagnostic (`harness/NoCompactionLimitDiagTest.java`, output `unit/attempt2/diag-ant.log`; excerpt `run1/unit-attempt2-diag.txt`) showed L3 size 1, the candidate L1 `[0,50]`, counter3 past 25, the span containing the L3 sstable, and it not compacting. Cause: `MockSchema.readerBounds` gives every bound an empty key, and `DecoratedKey.equals` compares key bytes only (`DecoratedKey.java:68-77`), so the single-partition guard `min.equals(max)` (`LeveledManifest.java:374`) returns the candidates unchanged for every mock span. | In the run copy only, `MockSchema.readerBounds` uses `ByteBufferUtil.bytes(token)` as the key; dated amendment next to the test body (sha256 after it: `a26eda8fdaa7e75b80b25ae53a47ef9d70dac7991cbd81c4886bab3462fef03e`). Unit tier restarted from its beginning in a second copy `/mydata/jingsong-cass-s4/o235/diag` (the cluster tier was patching the first). The second attempt's reading is the B2g row "`hasL3` never true → containment failed; Not confirmed", traced to the fixture, not the mechanism. | No |
| 4 | Cluster, AM3 quiesce (arm 25, after phase 1) | My `quiesce.sh` looked for `pending tasks: 0`; 5.0.9's `compactionstats` prints `pending tasks                    0` (no colon), so the wait could only end at its 20-min timeout. At 15:11 MST, by hand: `pending tasks 0`, no active compaction, and the sampler showed the level layout `[0, 10, 100, 88]` and `Space used (live)` 212,105,505 B unchanged for more than 10 min (`arm-25/disk.csv`). | Regex fixed to `pending tasks[: ]+0( \|$)` (checked against `0` and `10`); the stuck wait was killed (logged in `arm-25/arm.log` as "manual quiesce end"), so arm 25's P1 skipped the 60-s idle. Every later wait used the fixed script. | No |

## 4. Run 1

Unit tier: third attempt (after defects 1 and 3), 2026-12-02 ≈14:57–15:00 MST, copy `/mydata/jingsong-cass-s4/o235/diag`, log `/mydata/jingsong-cass-s4/o235/unit/unit.log`, raw rows `unit/probe-N{5,25,100}.csv` (copies in `run1/`). Cluster tier: `/mydata/jingsong-cass-s4/o235/cluster/arm-N/` (arm order 25, 5, 50, 1000000), copy `/mydata/jingsong-cass-s4/o235/cassandra`.

### 4.1 Readings

**Unit tier (B2d).** `javap` printed the patched value before each run (5, 25, 100; `run1/unit-javap-tests.txt`); each run: `Tests run: 1, Failures: 0, Errors: 0`. 800 rows per N (`run1/unit-summary.txt`):

| N | S3 (B) | first `hasL3=true` call | count before → after | bytes before → after | bytes added | rows off the B2f pattern |
|---|---|---|---|---|---|---|
| 5 | 1,048,576 / 4,194,304 / 16,777,216 | 6 / 6 / 6 | 1 → 2 | 1,153,433 → 2,202,009 / 5,347,737 / 17,930,649 | 1,048,576 / 4,194,304 / 16,777,216 | 0 |
| 25 | same | 26 / 26 / 26 | 1 → 2 | same | same | 0 |
| 100 | same | 101 / 101 / 101 | 1 → 2 | same | same | 0 |

- Every `over` row: target level 2; counter3 = call index (600/600 per N; never reset); after the trigger the candidate is constant (one distinct byte value and one distinct count per N and S3) through call 200.
- `under` (L1 = 9 × 1.1 MiB): all 200 calls return `null`, counter3 = 0, for every N.
- Disallow-branch evidence: the INFO line "Adding high-level (L3) … to candidates" appears 585 / 525 / 300 times in `unit/ant-N{5,25,100}.log` = 3 × (200 − N), once per triggered call.

**Unit tier — conclusion (fixed format).**
- *Validity:* valid on the third attempt. The constant was patched and compiled for each N (`javap`); every N ran the full 200 calls × 4 configurations; the positive control (S3) moved the bytes added exactly; the `under` control returned no candidates. Attempt 2's all-false reading was traced to the mock's empty partition keys (§3 row 3), not to the mechanism, and is not used.
- *Matched rows (B2g):* "Trigger call = N+1 for each N; bytes added = S3 exactly for each N; count added = 1 → Claim confirmed" and "Bytes added tracks S3 while staying flat across N → positive control moved and K1 stayed flat. Claim confirmed." The `under` reading matches B2f (no row of B2g fires for it).
- *Excluded rows:* bytes or count changing with N (0 rows off pattern; one distinct byte value per N and S3); bytes not tracking S3 (they track it to the byte); `hasL3` never true (true from N+1 on); trigger ≠ N+1 (6/26/101 exactly); `under` non-null (all 200 null, counter3 0).
- *Observed vs inferred:* observed — trigger call, bytes and count added, counter3 per call, INFO trigger lines. Inferred — that a compaction of this candidate set would rewrite S3 extra bytes (the unit tier runs no compaction; B2d names this gap).
- *Verdict (unit):* **Confirmed — does not cap.** Changing `NO_COMPACTION_LIMIT` moves the round of the first pull (N+1) and nothing else; each pull adds exactly one sstable whose bytes are that sstable's size.
- *Deviations and gaps:* runbook defects 1–3 (§3); the unit tier ran in a second copy (`diag`) with `MockSchema.readerBounds` keyed by token.

**Cluster tier (B3d).** Four arms, 2026-12-02 14:53–16:03 MST, each on a wiped data dir, `javap` = N in each `arm-N/arm.log`. Each arm: phase 1 200,000 writes, phase 2 5 × 200,000, 0 errors (`arm-N/stress-*.log`); stress ran at ≈4,900 op/s (phase 1 of arm 25: 3,020 op/s). Per-level bytes from `nodetool tablestats` at P1, Q and F (`arm-N/arm.log`); rounds and triggers from `system.log` lines between the ALTER and the end of phase 2; counters from the TRACE lines in `debug.log`. Excerpts: `run1/cluster/arm-N-summary.txt`, `arm-N-disk.csv`, `arm-N-system-compactions.txt.gz`.

| N | P1 (B) | L1→L2 rounds R | `to level=3` | triggers T | first trigger (counter3) | L3 at Q (sstables / B) | L1 at Q (B) | L2 at Q (B) | **Q** (B) | Q_L23 (B) | **F** (B) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 212,104,632 | 186 | 0 | 81 | 6 | 7 / 7,346,178 | 40,155,360 | 207,290,846 | **260,146,470** | 214,637,024 | **211,586,814** |
| 25 | 212,105,505 | 186 | 0 | 72 | **27** | 16 / 16,791,343 | 41,145,776 | 207,296,036 | **270,781,164** | 224,087,379 | **211,581,619** |
| 50 | 212,104,615 | 188 | 0 | 62 | 51 | 26 / 27,285,848 | 40,142,928 | 207,292,329 | **280,540,050** | 234,578,177 | **211,578,820** |
| 1000000 | 212,104,678 | 188 | 0 | 0 | — | 88 / 92,352,094 | 40,686,828 | 207,198,171 | **347,586,017** | 299,550,265 | **211,560,016** |

- P1 layout in every arm: `[0, 10, 100, 88, 0, …]` sstables; L3 at P1 = 92,352,071–92,352,094 B.
- Counter3 in `debug.log`: one line per round, rising 1 → R with no reset or jump in any arm; the TRACE line count equals R, so every selection became a compaction (no `tryModify` loops).
- Each trigger adds one distinct L3 sstable (81 / 72 / 62 distinct `-Data.db` paths in the INFO lines), and the L3 count falls by exactly T (88 − 7 = 81, 88 − 16 = 72, 88 − 26 = 62).
- Trigger hit rate per eligible round, T / (R − N): 81/181 = 0.448, 72/161 = 0.447, 62/138 = 0.449.
- Ratios among finite arms: Q(25)/Q(5) = 1.041, Q(50)/Q(25) = 1.036, Q(50)/Q(5) = **1.078**; Q_L23(50)/Q_L23(5) = 1.093. Q(1000000) − Q(25) = **76.8 MB**.
- Heap (`nodetool info` every 30 s): the same sawtooth in every arm (used ≈ 0.24–1.5 GB of 2 GB); `du` peak during phase 2 0.78–0.81 GB in every arm.

### 4.2 Conclusion and logic

**Unit tier:** above — **Confirmed — does not cap.**

**Cluster tier.**
- *Validity:* valid. The constant was compiled as patched in every arm; P1 and F agree to within 46 KB; `to level=3` = 0 in phase 2 in every arm; the off arm (positive control) moved Q by +76.8 MB, and the floor F shows the reclaimable bytes exist. Deviations: defect 4 (arm 25's P1 wait ended by hand, with the node quiet), AM7 (`no-warmup`). All other waits ended quiet (31–101 s).
- *Readings against B3f:* holds — P1 equal (≈ 212 MB); `to level=3` = 0; one L3 sstable per trigger; T ≤ R − N; off arm keeps all 88 L3 sstables; Q(1000000) ≥ Q(25) + 50 MB; F equal (≈ 211.6 MB) and F ≤ every Q; heap indistinguishable. **Fails** — (a) end L3 count ≈ 0 (≤ 5) for finite N: 7 / 16 / 26; (b) Q(5) ≈ Q(25) ≈ Q(50) within ±5%: the spread is 7.8%, rising steadily with N; (c) first trigger at round N+1: 6 and 51 hold, 25 gave 27.
- *Matched row (B3g):* **none fits as written.**
  - "Confirmed" needs the finite Q values within ±5%; they spread 7.8%.
  - "Refuted" reads "Q rises steadily with N among finite arms (e.g. Q(50) − Q(5) > 10% with every arm's R > N + L3 count)". Q does rise steadily (+10.6 MB, +9.8 MB), and every R > N + 88 (186 > 93, 186 > 113, 188 > 138), but the size is 7.8% (9.3% on Q_L23), under the row's 10% example.
  - AM5's L0/L1 row does not apply: L1 is 40.1–41.1 MB in every finite arm, and the whole difference sits in L3 (7.3 / 16.8 / 27.3 MB).
  - AM5's horizon row does not apply as written: R − N ≥ 88 in every arm.
  - Trigger round ≠ N+1 (arm 25): noted and recounted from TRACE. The patch was active and the counter ran 1, 2, … with no reset, so round 26 found no L3 sstable fully inside its span (A3 step 6), as did about 55% of eligible rounds in every arm.
- *What the readings show (observed):* Each trigger pulls one sstable, as the claim says. But only ≈ 45% of the rounds past the limit find a fully contained L3 sstable, against B3c step 4's "nearly every round past the limit can add one". So no finite arm drained within ≈ 186 rounds. At that horizon the stranded L3 bytes, and Q with them, grow linearly with N: about 0.45 sstable (≈ 0.47 MB) per unit of N, 7.8% of Q from N = 5 to 50.
- *Inferred:* With more rounds, every finite arm would drain toward the floor (B1's "after enough rounds"). The run did not reach that horizon, so B1's second bullet is untested here. No reading shows a byte ceiling set by N: N sets when reclamation starts.
- *Verdict (cluster):* **Not confirmed — effect undetermined.** The disk use followed N at the run's horizon by a margin between the file's Confirmed band (±5%) and its Refuted example (> 10%), and no finite arm reached the drained state the claim speaks of.
- *Deviations and gaps:* defects 1–4 (§3); AM7. Per-key shadowing is not observed directly (inferred from Q − F). The arm 25 run-to-run repeat (AM6) was not run.

## 4A. Cluster tier, attempt 2 (2026-12-03, frozen version `a269c0da…`)

Five arms, 2026-12-03 10:23–12:40 MST, node `ms0617`, each on a wiped data dir, `javap` = N in each `arm-TAG/arm.log`. Phase 1 200,000 writes, then 10 phase-2 passes of 200,000 writes in every arm (the stop rule fired at pass 10 everywhere); 11 stress runs per arm, 0 errors, ≈ 4,300–5,000 op/s. All quiesce waits ended quiet (31–101 s); all drain-check waits ended quiet (31–60 s). Run data `/mydata/jingsong-cass-s4/o235-c2/cluster/arm-TAG/` (logs only; bulk data deleted). Excerpts: `run1/cluster-attempt2/arm-TAG-{summary.txt,passes.txt,disk.csv,system-compactions.txt.gz}`.

### 4A.1 Readings

L3 sstables after each pass (drain check, quiet readings):

| Arm (N) | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | Stop |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 77 | 56 | 30 | 22 | 4 | 0 | 0 | 0 | 0 | 0 | **drained** after pass 10 |
| 25 | 88 | 67 | 41 | 33 | 11 | 0 | 0 | 0 | 0 | 0 | **drained** after pass 10 |
| 50 | 88 | 79 | 53 | 45 | 21 | 3 | 3 | 0 | 0 | 0 | **drained** after pass 10 |
| 1000000 | 88 | 88 | 88 | 88 | 88 | 88 | 88 | 88 | 88 | 88 | **stalled** after pass 10 |
| 25 (repeat) | 88 | 67 | 40 | 33 | 12 | 0 | 0 | 0 | 0 | 0 | **drained** after pass 10 |

| N | P1 (B) | R | `to level=3` | T | first trigger (counter3) | pull rate T / (last trigger round − N) | L3 at Q (sstables / B) | L1 at Q (B) | L2 at Q (B) | **Q** (B) | Q_L23 (B) | **F** (B) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 212,104,716 | 432 | 0 | 88 | 6 | 88/242 = 0.364 | 0 / 0 | 41,947,640 | 207,213,178 | **254,368,738** | 207,213,178 | **211,588,419** |
| 25 | 212,104,635 | 432 | 0 | 88 | **27** | 88/228 = 0.386 | 0 / 0 | 41,947,640 | 207,212,396 | **254,353,775** | 207,212,396 | **211,588,416** |
| 50 | 212,104,627 | 431 | 0 | 88 | 51 | 88/255 = 0.345 | 0 / 0 | 41,947,640 | 207,213,514 | **254,353,192** | 207,213,514 | **211,588,409** |
| 1000000 | 212,104,732 | 432 | 0 | 0 | — | — | 88 / 92,352,123 | 41,947,640 | 207,202,721 | **348,884,307** | 299,554,844 | **211,560,014** |
| 25 (repeat) | 212,104,774 | 432 | 0 | 88 | **27** | 88/226 = 0.389 | 0 / 0 | 41,947,640 | 207,216,437 | **254,377,204** | 207,216,437 | **211,588,414** |

- P1 layout `[0, 10, 100, 88, 0, …]` in every arm; P1 spread 147 B.
- Counter3 in `debug.log`: one TRACE line per round (431–432), contiguous, no reset or jump in any arm; every selection became a compaction.
- Each trigger pulled a distinct L3 sstable (88 distinct `nb-*-big` paths per finite arm), and L3 fell by exactly T (88 → 0).
- Finite arms: Q max / min = **1.00006** (15.5 KB); with the repeat, 1.00009. Q_L23 max / min = 1.000005 (1.1 KB; 4.0 KB with the repeat). N = 25 vs its repeat: Q differs by 23,429 B (0.009 %).
- Off arm: Q(1000000) − Q(25) = **94.5 MB** (= the 88 stranded L3 sstables: 92.35 MB of data bytes plus 2.19 MB of their other components — Q minus the level bytes is 7.38 MB in the off arm, 5.19 MB in arm 25; L1 equal, L2 within 10 KB); no "Adding high-level" line at all.
- F spread across all five arms 28.4 KB (0.013 %); F ≤ every Q.
- Transient: after passes 1–5 the L3 count follows N (pass 5: 4 / 11 / 21), the attempt-1 pattern at its 5-pass horizon; from pass 6 (N = 5, 25) or pass 8 (N = 50) every finite arm is at 0.
- Heap (`nodetool info` every 30 s): the same sawtooth in every arm, used 0.24–0.46 GB min, 1.57–1.88 GB max of 2 GB; `du` peak 0.54–0.61 GB.
- Arm wall time 27.1–27.8 min (AM8a estimated ≈ 21 min for 10 passes; the drain-check wait took ≈ 60 s on every other pass).

### 4A.2 Conclusion and logic

- *Validity:* valid. The constant was compiled as patched in every arm (`javap`); P1 and F agree across arms to 147 B and 28 KB; `to level=3` = 0 in every arm; the off arm kept all 88 L3 sstables and logged no pull (AM8e row 8 excluded); the off arm moved Q by +94.5 MB and F shows the reclaimable bytes exist (positive controls moved). Every stop decision was taken on a quiet reading.
- *Readings against AM8d (predictions):* all hold — P1 ≈ 212.1 MB, layout as predicted; `to level=3` = 0; first trigger 6 / 27 / 51 (N+1 for 5 and 50; 25 gave 27, recounted from TRACE, row 13); one L3 sstable per trigger, L3 falls by exactly T; every finite arm drained by pass 10 (R = 431–432, inside 300–450); off arm stalled at 88 at pass 10, T = 0; Q(finite) 254.35–254.37 MB (inside 245–255) within ±5 % (0.006 %), Q_L23 too; Q(1000000) ≥ Q(25) + 50 MB (+94.5 MB); F ≈ 211.6 MB, equal, F ≤ every Q; heap indistinguishable; repeat within ±5 % (0.009 %). The pull rate measured to the last trigger, 0.345–0.389, is inside the accepted 0.25–0.65 but under attempt 1's 0.45: the last few L3 sstables took longer to fall inside a span (tail), which the ≥ 10-pass floor covered.
- *Matched row (AM8e):* **row 1** — every finite arm drained; Q(5), Q(25), Q(50) within ±5 %; off arm ≥ 80 L3 sstables and Q(1000000) ≥ Q(25) + 50 MB; F equal and ≤ every Q → **Confirmed — does not cap.** Row 13 (first trigger ≠ N+1 for N = 25) is noted, not a failure: counter3 is contiguous and round 26 found no contained L3 sstable, in both N = 25 arms and in attempt 1.
- *Excluded rows:* 2/3 (Q_L23 differs by 0.0005 %, not > 5 %); 4–6 (no finite arm stalled); 7 (no finite arm undrained at the cap); 8 (off arm lost no sstable, no pull line); 9 (Q not flat: the off arm differs by 94.5 MB); 10 (off arm Q − Q(25) = 94.5 MB ≥ 50 MB); 11 (F, P1 equal; F ≤ Q); 12 (`to level=3` = 0); 14 (repeat 0.009 %); 15 (heap same).
- *Observed vs inferred:* observed — per-pass L3 counts, Q, per-level bytes, F, rounds, pulls and counter values. Inferred — that the 94.5 MB off-arm excess is fully shadowed data (supported by F being equal in all arms, not observed per key).
- *Verdict (cluster, attempt 2):* **Confirmed — does not cap.** With enough rounds every finite `NO_COMPACTION_LIMIT` reaches the same quiescent disk use (to 0.006 %), while the mechanism-off arm keeps 94.5 MB of stranded data: the constant sets *when* stranded L3 data starts to be reclaimed, not how much disk the table uses. The attempt-1 spread (7.8 %) was the transient seen here at passes 1–5.
- *Deviations and gaps:* (1) arm wall time ≈ 27 min against AM8a's ≈ 25 min estimate (no criterion depends on it); (2) the ssh call that launched the detached driver did not return (the backgrounded compound held the channel); after the remote driver (PIDs 641745/641746, recorded in `/mydata/s4/DRIVER-jingsong-c235.pid`) was confirmed running, the local ssh was stopped; the driver ran to `ALL-DONE` — no effect on the runs; (3) per-key shadowing still inferred from Q − F.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Checked against (raw file, re-opened) | Holds? | Note |
|---|---|---|---|
| Unit: trigger N+1, bytes = S3, count 1, counter = call | `unit/probe-N{5,25,100}.csv` (re-summarised), `unit/ant-N*.log` INFO count 585/525/300 | holds | 0 rows off the B2f pattern |
| Unit: attempt 2 excluded for a fixture cause, not a reading | `unit/attempt2/diag-ant.log`; `DecoratedKey.java:68-77`; `MockSchema.java:345-348`; `LeveledManifest.java:374` | holds | the diagnostic shows every other condition met; the fix makes keys distinct and changes nothing else |
| Cluster: constant per arm | `arm-N/arm.log` `javap` line (re-grepped) | holds | 5 / 25 / 50 / 1000000 |
| Cluster: Q, per-level bytes, F | `arm-N/arm.log` `== Q` / `== F` blocks (re-read with a separate grep) | holds | figures as tabled |
| Cluster: R, `to level=3`, T | `arm-N/system.log` between the ALTER line and PHASE2-END (re-counted with a separate `sed`) | holds | 186/186/188/188; 0; 81/72/62/0 |
| Cluster: first trigger round, no counter resets | `arm-N/debug.log.gz` (re-read) | holds | 6 / 27 / 51; counter contiguous |
| Cluster: quiescence | `arm-N/arm.log` QUIESCE lines | holds | all quiet; arm-25 P1 by hand (defect 4) |
| Logic: no B3g row fits; Not confirmed rather than Refuted | B3g text, §4.1 ratios | holds | Refuted on the 10% example would overstate it; Confirmed fails its ±5% band. The README's "No §9a row fits" action (amend and re-run) needs a post-reading amendment: left as an owner call (§8) |
| Core question answered | — | holds | Unit: N does not bound bytes (one sstable per pull). Cluster: usage at a finite horizon follows N weakly; no ceiling seen; the "enough rounds" state was not reached |

### 5.2 Run 2?

Not run. Neither tier's conclusion rests on a part the self-check could not settle, and the cluster verdict is already the conservative one. A useful next run is a re-designed cluster tier (longer horizon), not a repeat (§8).

### 5.3 Self-check of cluster attempt 2 — AI

| Part | Checked against (raw file, re-opened) | Holds? | Note |
|---|---|---|---|
| Constant per arm | `arm-TAG/arm.log` `javap` line (re-grepped) | holds | 25 / 5 / 50 / 1000000 / 25 |
| R, `to level=3`, T, distinct pulled sstables | `arm-TAG/system.log` between the ALTER line and PHASE2-END, re-counted with a separate awk (`harness-r2/selfcheck.sh`) | holds | R 432/432/431/432/432; 0 everywhere; T 88/88/88/0/88; 88 distinct paths per finite arm |
| Q, per-level bytes, F, P1 | `arm-TAG/arm.log` `== P1/Q/F` blocks (re-read with a separate awk) | holds | figures as tabled |
| Drain stops | `arm-TAG/arm.log` `PASS` and `DRAIN-STOP` lines | holds | every finite arm ≤ 3 at pass 10 on a quiet reading; off arm 88 at passes 7–10, quiet |
| Counter contiguity, first trigger | `arm-TAG/debug.log.gz` (re-read) | holds | 0 jumps; first trigger 6 / 27 / 51 / — / 27 |
| Matched row | AM8e table, §4A.1 ratios | holds | row 1 is the only row whose conditions all hold; rows 2–12, 14, 15 excluded on the numbers in §4A.2 |
| Attempt 1 not used | §4.1–4.2 unchanged | holds | its 7.8 % spread is the transient at passes 1–5 of attempt 2 (pass-5 L3 4 / 11 / 21 against attempt 1's 7 / 16 / 26) |
| Core question answered | — | holds | unit: one sstable per pull, bytes = that sstable; cluster: drained finite arms give the same disk to 0.006 % with the off arm 94.5 MB higher |

Run 2 of the cluster tier: not needed; the N = 25 repeat inside attempt 2 agrees to 0.009 %.

## 8. Verdict — AI

| Tier | Claim tested (B1) | Verdict | Effect on the constraint | Evidence |
|---|---|---|---|---|
| Unit | Changing `NO_COMPACTION_LIMIT` changes only the round of the first pull, not the bytes (one sstable of its own size) | **Confirmed** | `does not cap` | §4.1 unit table |
| Cluster (attempt 2, 2026-12-03) | Among finite values, the quiescent on-disk size after enough rounds does not depend on N | **Confirmed** | `does not cap` | §4A.1: all finite arms drained (L3 0); Q 254.37 / 254.35 / 254.35 MB (N = 5 / 25 / 50; repeat 254.38), off arm 348.9 MB, F 211.6 MB everywhere |
| Cluster (attempt 1, 2026-12-02; superseded, kept as recorded) | same | Not confirmed | `undetermined` | §4.1: no finite arm drained at 5 passes; finite Q 260.1 / 270.8 / 280.5 MB |

**Stage-3 estimate:** negative. **Outcome class:** **true negative** (2026-12-03). Both tiers settle the effect as `does not cap`: the constant moves the round of the first pull, each pull is one sstable, and once the stranded data is drained every finite value gives the same disk use. This replaces the weak true negative of 2026-12-02 (README: a later run that settles the cluster tier replaces the weak class); the per-tier verdicts of attempt 1 are left as recorded.

**Owner call (2026-12-02)** — resolved by the owner ruling of 2026-12-03 (option 2: amend and re-run; §1.2, §4A). The 2026-12-02 text, kept as recorded:

> (2026-12-02) **Stage-3 estimate:** negative. **Outcome class:** **weak true negative.** The unit tier settles the effect (does not cap: the constant moves the round of the first pull and each pull is one sstable); the cluster tier could not settle it (Not confirmed), so the class comes from the unit tier alone (rule of 2026-10-29). It is not marked "cluster disagrees": the cluster tier is not Refuted.

> **Owner call.** At the cluster run's horizon (≈ 186 rounds, 45% of eligible rounds pulling an sstable), disk use follows N: 7.8% of Q, or 0.47 MB per unit of N, all in undrained L3 sstables. That sits between the file's Confirmed band (±5%) and its Refuted example (> 10%). Two options:
> 1. Accept Not confirmed (filed).
> 2. Amend B3c and B3f after the reading (README "No §9a row fits"): ≥ 10 overwrite passes, a drain criterion read from the L3 count, and a hit-rate premise of ≈ 45% instead of "nearly every round". Then re-run the cluster tier (≈ 25 min per arm on an m400).

**Owner call (2026-12-03).** None needed for the verdict. One point to note: AM8 was written after attempt 1's readings (README "No §9a row fits"), but its prediction and readings table were frozen before any attempt-2 reading, and the matched row (row 1) is the one the original B3g would also have picked (finite Q within ±5 %, off arm higher, F equal).
