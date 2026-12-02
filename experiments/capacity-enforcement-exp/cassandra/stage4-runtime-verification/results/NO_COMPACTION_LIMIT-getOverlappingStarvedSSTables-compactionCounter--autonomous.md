# NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous — stage-4 results

> **Case:** [`NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous`](../../stage3-ai-deep-read/cases/NO_COMPACTION_LIMIT-getOverlappingStarvedSSTables-compactionCounter--autonomous.md) (Cassandra extension set, order 235, band C; typed `non-config`, a hard-coded constant)
>
> **Status:** verdict filed (run 1, self-checked; no run 2)
>
> **Outcome class:** weak true negative — unit Confirmed (`does not cap`), cluster Not confirmed (`undetermined`); estimate `negative`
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

## 2. Environment

| Field | Value |
|---|---|
| Node | `ms0617` (Utah CloudLab m400), aarch64, 8 cores, 62 GiB RAM, 8 GiB swap (0 used at start), `/mydata` 39 GB (34 GB free) |
| JDK / Ant | OpenJDK 11.0.33 / Ant 1.10.12 |
| Source | `/mydata/s4/cassandra-base` (pre-built `cassandra-5.0.9`, md5 of `LeveledManifest.java` and `MockSchema.java` equal to the repo's `systems/cassandra/source/`), copied with `cp -a` to `/mydata/jingsong-cass-s4/o235/cassandra` |
| Lock | `/mydata/s4/NODE-LOCK` held as `jingsong-c235-stage4` from 2026-12-02 14:43:58 MST |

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

## 8. Verdict — AI

| Tier | Claim tested (B1) | Verdict | Effect on the constraint | Evidence |
|---|---|---|---|---|
| Unit | Changing `NO_COMPACTION_LIMIT` changes only the round of the first pull, not the bytes (one sstable of its own size) | **Confirmed** | `does not cap` | §4.1 unit table |
| Cluster | Among finite values, the quiescent on-disk size after enough rounds does not depend on N | **Not confirmed** | `undetermined` | §4.1 cluster table: finite Q 260.1 / 270.8 / 280.5 MB (+7.8%, all in L3 residual), off arm 347.6 MB, F 211.6 MB everywhere |

**Stage-3 estimate:** negative. **Outcome class:** **weak true negative.** The unit tier settles the effect (does not cap: the constant moves the round of the first pull and each pull is one sstable); the cluster tier could not settle it (Not confirmed), so the class comes from the unit tier alone (rule of 2026-10-29). It is not marked "cluster disagrees": the cluster tier is not Refuted.

**Owner call.** At the cluster run's horizon (≈ 186 rounds, 45% of eligible rounds pulling an sstable), disk use follows N: 7.8% of Q, or 0.47 MB per unit of N, all in undrained L3 sstables. That sits between the file's Confirmed band (±5%) and its Refuted example (> 10%). Two options:
1. Accept Not confirmed (filed).
2. Amend B3c and B3f after the reading (README "No §9a row fits"): ≥ 10 overwrite passes, a drain criterion read from the L3 count, and a hit-rate premise of ≈ 45% instead of "nearly every round". Then re-run the cluster tier (≈ 25 min per arm on an m400).
