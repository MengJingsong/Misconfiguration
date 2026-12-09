# SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous — stage-4 results  <!-- file: results/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous.md -->

> **Case:** [`SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous.md)
>
> **Status:** verdict filed (2026-12-09): audited and frozen 2026-12-08 23:23:16 EST; unit tier 23:23–23:32 EST; cluster tier
> 23:32 EST – 00:45 EST (2026-12-09); self-checked; no run 2. Clocks: session node `pc63` EST; node `pc85` MST = EST − 2 h; HBase daemon,
> surefire and Master logs UTC (`user.timezone=Etc/UTC`, `run1/cluster/run/tz-5s.txt`) = EST + 5 h; writer and sampler times are
> Unix epoch seconds.
>
> **Outcome class:** **true positive**. The estimate was `positive` and both tiers are Confirmed — caps: with a `NO_INSERTS` namespace space quota of L the namespace's HFile bytes stopped at L + 0.20 / 0.40 / 0.80 MiB (unit, L = 4 / 8 / 16 MiB) and L + 0.58 / 1.16 / 2.32 MiB (cluster, L = 64 / 128 / 256 MiB), every later Put failed with `NO_INSERTS … disallowed due to a space quota`, the no-quota controls ran to 42 / 299 MiB, and the overshoot grew from 16 MiB to 254 MiB only when the chore periods went back to their 60 s defaults.
>
> **Agent:** autonomous (the suffix of the case-file stem). "§9a" means each tier's predictions and conclusions table: B2f/B2g
> (unit), B3f/B3g (cluster), as made exact by A3 and A7; "§9b–§9e" means B2a–B2e or B3a–B3e; the feedback section is section D.

**Layout.** HBase, Jingsong's share. This file is in `hbase/stage4-runtime-verification/jingsong/results/`; the case file is in
`hbase/stage3-ai-deep-read/jingsong/cases/`. Harness:
[`../harness/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous/`](../harness/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous/).
Raw excerpts: `SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes--autonomous/run1/` (`unit/run/`, `unit/instcheck/`,
`cluster/run/`, `cluster/instcheck/`, `FREEZE.txt`, `case-amended.FROZEN.md`). Protocol:
[`../../../../stage4-runtime-verification/README.md`](../../../../stage4-runtime-verification/README.md#the-run-protocol).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Autonomous file, last changed in commit `171a84d3d`; repository HEAD `a6804e394` at the start (2026-12-08 23:01 EST) and `9f84255e6` at the freeze (other people's pushes; the case file did not change). sha256 as filed `bb31d23b05aa4f748d112fb4fe2fe46a47676f72cc493c7ef9e44b42aa3be1db`. After the audit's amendments A1–A7 the whole-file sha256 is **`eabbf81f181608b0925ee249952949e386c154fa85ef758a5ac582c9303d0b9c`**, frozen **2026-12-08 23:23:16 EST** (04:23:16 UTC, epoch 1796790196), before any reading of `probe()` or of the cluster run (`run1/FREEZE.txt`, read-only copy `run1/case-amended.FROZEN.md`). No amendment after the freeze. Section D was added after the verdict, so the final file's hash differs. |
| **Harness** | `TestNamespaceSpaceQuotaCapProbe.java` (B2c sketch as amended A2), `unit-run.sh`, `analyze_unit.py` (A3 bands); `cluster-run.sh` (B3a–B3e as amended A5–A6), `writer.rb` (the filed writer + `RATE_S`), `analyze_cluster.py` (A7 bands); `chain.sh` (unit, then cluster); `amend.py` (writes A1–A7 into the case copy); `measure-lib.version`; `known-answer/` (synthetic inputs and outputs). sha256 at the freeze in `run1/FREEZE.txt`; nothing changed after it. Uncommitted at run time; the coordinator files it. |
| **Tiers and values** | Unit (B2): mini cluster (1 RS, MiniDFS, quota chores 1 s, compaction off, `DisabledRegionSplitPolicy`), namespace space quota `NO_INSERTS` at L = 4, 8, 16 MiB (`capns4/8/16`, two 5-region tables each), control `freens` (no quota, 40 rounds); in-tree boundary test `TestNamespaceQuotaViolationStore`. Cluster (B3): HBase 2.6.7 pseudo-distributed (HQuorumPeer, HMaster, HRegionServer, 1 GiB heap each) on the local file system, WALs in a separate `hbase.wal.dir`; 5 s chores: paced writer (8 MiB per round, 25 s sleep) at L = 64, 128, 256 MiB, control `freens` (37 rounds), rate-held lag run (4 MiB per 2 s round, 200 rounds) at L = 256 MiB; then a restart with the default chore periods and the same lag run. |
| **Audit bottom line** | **Ready after amendments** (A1–A7), 2026-12-08 |

### 1.1 Design audit

| Group | Check | Rating (Met / Partly / Not met) | Note (section checked) |
|---|---|---|---|
| A. Core question | constrained quantity is memory or disk bytes | Met | A2/B1: the namespace's HFile bytes (Σ `HStore.getHFilesSize()` over its regions + snapshot-only bytes), `NamespaceQuotaSnapshotStore.java:85-95`. |
| A. Core question | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | No default (no record = no limit); the no-quota namespace is the default arm. Unit 4/8/16 MiB, cluster 64/128/256 MiB, plus a timing knob (chore periods). |
| A. Core question | real resource measured, not only the counter (gap named) | Met | Next to the operand (Master snapshot, fresh `getTargetState`, JMX) the file measures MiniDFS `getContentSummary` and `find`/`du` on disk; WAL, archive, memstore and replicas are named as outside the operand (A2, A4). |
| A. Core question | usage driven to the limit and past it | Met | 40 rounds ≥ 2.5 × the largest unit L; paced rounds to L/8 + 5; lag runs 800 MiB ≫ L + 364 MiB. |
| B. Logic | each step says what it establishes | Met | B2g/B3g rows, B2h/B3h controls. |
| B. Logic | prediction stated in numbers or a clear relation | Partly → Met | `(L, L + c′]`, k* and the lag bounds were stated with "≈"; **A3/A7** state each band exactly with its instrument resolution and allowance. |
| B. Logic | every plausible outcome has a conclusions row with its evidence | Partly → Met | B2g/B3g had no verdict words, no row for an overshoot between c′ and 2c′ or one extra accepted round, and no Partial/Not confirmed mapping. **A3/A7** map every row. |
| B. Logic | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow: `NO_INSERTS` in every rejected round; the check's own result (fresh `getTargetState`, U3) and the RegionServer's copy; cluster K5 (Master decision line between the crossing round and the first rejected round). |
| B. Logic | alternative explanations and their controls | Met | No-quota controls, three L values, three measurements of one quantity, compaction/split off, WAL dir separate, lag variant varying only the chore periods. |
| C. Specific | a human can follow it from the intro and §9a | Met | Estimate line, A3, B1. |
| C. Specific | an AI can run §9b–§9e without re-deriving the code path | Partly → Met | Filed `mvn install` / full build would overwrite the shared `~/.m2`; `LargeTests` are not in the default groups (and Medium's 6-min timeout is too short); `-DargLine` replaces the surefire argLine; `start-hbase.sh` needs ssh to localhost; `disable_all` asks for `y`; re-creating `capns` can inherit the dropped tables' snapshots. **A1, A5, A6.** |
| C. Specific | knob, values, workload, commands, observables, sampling, stop conditions exact | Met (after A6) | `.crc` sidecars excluded from H; rate-held mode implemented as filed (`RATE_S`); final reading 30 s after the writer. |
| D. Runnable | harness and environment prerequisites exist or are listed | Met | pc85: JDK 8 `1.8.0_514`, Maven 3.6.3, `~/.m2` 2.6.7, built distribution; `ulimit -n` 1024 soft raised to 65,536 for the daemons (A5). |
| D. Runnable | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Unit ≤ 42 MiB per namespace, ≈ 8 min; cluster ≈ 1.9 GB of HFiles + WAL over ≈ 80 min on 705 GB free; 3 × 1 GiB heaps. |
| D. Runnable | load-bearing citations spot-checked against the pinned source | Met | `NamespaceQuotaSnapshotStore.java:58-64,80-96,99-111`; `QuotaObserverChore.java:140-215,276-307,384-456,515-533,701-737`; `HRegion.java:3022-3029`; `HStore.java:1856-1859`; `RegionSizeStoreImpl.java:69-76`; `FileSystemUtilizationChore.java:113-124`; `SpaceQuotaHelperForTests.java:101-116`; `MetricsMasterQuotaSourceImpl.java:105-145`; `FixedFileTrailer.java:172-179`; `HBaseJupiterExtension.java:85-87`; root `pom.xml` surefire groups and `runLargeTests`. All as cited. Not in the file: in violation the observer re-writes every table's snapshot and logs INFO at **every** chore (`:439-453`), see §8 findings. |

**Retained copies and noise counted before the freeze (A3, A7).** The operand is exactly the HFile lengths: per cell a 30-byte
KeyValue frame + 2-byte tags length + mvcc vlong over the 16 KiB value, a 33-byte header and 4 checksum bytes per 16 KiB per 64 KiB
block, and per HFile a 4,096-byte v3 trailer plus file info, root index and ROW bloom. Every round makes 10 HFiles (2 tables × 5
regions). No compaction, split, snapshot or MOB copy exists; WALs are outside `data/<ns>`; memstore data is flushed every round. The one
transient double count in source is the flush/FS-chore race (`HRegion.java:3022-3029`: the flushed size is added after the file is
visible), healed by the next FS chore; every reading is taken after the per-round wait (unit) or 30 s after the last flush (cluster).
Allowances: c′ ≤ 1.08 MiB per 1 MiB round and ≤ 8.15 MiB per 8 MiB round; `fsLen − direct` ∈ [0, 1 %]; `du − H` ∈ [0, 1 MiB];
JMX = H ± 0.1 %; lag bounds ×1.02 (HFile over value bytes) and + 1 s (chore execution, RPCs). No heap quantity is banded.

**Pre-freeze instrument checks and analysis scripts (A4).** Both tiers ran a small real instcheck before the freeze, and each analysis
script ran end to end on it and on synthetic known-answer inputs:
- Unit instcheck (`run1/unit/instcheck/`): `icns2` (L = 2 MiB) accepted rounds 1–2 (1,101,080 B per round), rejected rounds 3–7 with
  `NO_INSERTS`, final 2,202,160 B; `icfree` 5/5 accepted; `analyze_unit.py` → Confirmed. Rerun with the frozen script (which gained the
  U5 boundary-test band after the instcheck): identical output (`analyze-unit-final-script.txt`).
- Cluster instcheck (`run1/cluster/instcheck/`): `icns8` (L = 8 MiB, 2 MiB rounds) crossed at round 4, rounds 5–7 rejected, H = 8,611,688,
  JMX = H, Master decision 04:14:56.436 UTC between round 3's and round 5's end; `icfree` 2 rounds; `iclag8` rate-held, rejected from
  round 9, overshoot 8.43 MiB vs bound 18.27 MiB. **The end-to-end run caught two parser bugs before the freeze** (a format-string crash
  in the KT band label; the Master writes `with policy Optional[NO_INSERTS]`, not `with policy NO_INSERTS`): both fixed, output re-made
  (`analyze-cluster.txt`; the first, empty pass is kept as `analyze-cluster-first-pass-empty.txt`). Its R1 FAIL is the correct answer for
  that input (the 2-round instcheck control is smaller than the 8 MiB quota namespace). A third pre-freeze change: R1 "finals below the
  control" is evaluated only when the control itself is valid (KC), so a stopped control reads Not confirmed, as B3g says.
- The band limits (1.08 MiB, 8.15 MiB, 0.1 %, 1 MiB, 1 %, ×1.02, 18 s, 183 s) were in the scripts before either instcheck ran
  (`analyze_unit.py` md5 `c5ad7278…` in `run1/unit/instcheck/unit-run-instcheck.log`) and were not changed afterwards.

**Analysis scripts at freeze**

| File | sha256 | Known-answer inputs → expected / actual |
|---|---|---|
| `analyze_unit.py` | `81fa1d51eb136d8c9a0a4c1a4d9dc47f2aa645c11ff9e1453b0c17dc956fb7b5` | `ka-pass-instcheck` → Confirmed / Confirmed; `ka-partial-one-extra-round` → Partial / Partial; `ka-fail-extra-rounds` → Refuted / Refuted; `ka-refuted-never-rejected` → Refuted / Refuted; `ka-malformed-missing` (malformed line, unsynced rounds, missing control) → Not confirmed / Not confirmed; `ka-probe-pass` → Confirmed / Confirmed; `ka-probe-boundary-fail` → Refuted / Refuted; `ka-probe-boundary-missing` → Not confirmed / Not confirmed; real instcheck → Confirmed / Confirmed |
| `analyze_cluster.py` | `0c64b69359ec9dc52dc3fdc8871b4dadd441c149c0c9466109d0899b7d73c4a2` | `ka-cl-pass` → Confirmed / Confirmed; `ka-cl-partial-du` → Partial / Partial; `ka-cl-refuted-overshoot` → Refuted / Refuted; `ka-cl-malformed` → Not confirmed / Not confirmed; `ka-cl-missing-jmx` (JMX NA) → Not confirmed / Not confirmed; `ka-cl-run-pass` (run mode, KT2/R4 paths) → Confirmed / Confirmed; `ka-cl-run-refuted-lag-order` → Refuted / Refuted; `ka-cl-run-notconfirmed-control` → Not confirmed / Not confirmed; real instcheck → Refuted (R1, correct for that input; every other band PASS, values checked by hand) |

| # | Recommendation | Applied? (amendment date and commit, or "left for stage 3") | Why |
|---|---|---|---|
| R1 (A1, A5) | Per-case source copy and distribution copy, no `install`/full build; `-PrunLargeTests`; no `-DargLine`; daemons via `hbase-daemon.sh`; `ulimit -n 65536` | Applied 2026-12-08, uncommitted (frozen sha256 above) | Shared `~/.m2`; LargeTests not in default groups (13-min vs 6-min timeout); argLine replaces heap/jacoco; ssh to localhost fails; > 1024 open HFiles |
| R2 (A2) | Import fix, per-action counts, ENV/NSQEND lines, `instcheck()` | Applied 2026-12-08 | `Tag` ambiguity; exact counts; validity evidence; pre-freeze check |
| R3 (A3, A7) | Byte sources counted, exact bands with resolution and allowances, verdict words incl. Partial / Not confirmed | Applied 2026-12-08 | Group B; last-batch lessons (retained copies, resolution, band only what the claim needs) |
| R4 (A6) | A distinct namespace per run; explicit `disable`/`drop`; `.crc` excluded from H; `RATE_S` | Applied 2026-12-08 | Inherited snapshots of re-created tables; `disable_all` prompt; local-FS sidecars; rate-held mode |
| R5 (A4) | Pre-freeze instchecks and known-answer tests of both analysis scripts | Applied 2026-12-08 | Analysis-script freeze rule |
| R6 | The "insufficient reports" bypass (a RegionServer restart / region move during violation; < 95 % of regions reported) and bulk loads into a namespace quota are not exercised | Left for stage 3 | Not needed for B1; candidates for a bypass test |

**Agreement criteria:** not filled (no run 2, §5.2).

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-12-08/09 (clocks: see Status) |
| Node (CloudLab name and type) | `pc85` (`node1.jason92-330682.misconfiguration-pg0.cloudlab.umass.edu`), 32 cores, 125 GiB RAM. Node lock `/mydata/s4/NODE-LOCK` held by the coordinator for o62 throughout (checked by every script). |
| OS and kernel (`uname -r`) | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK (`java -version`) | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, tests and daemons; `hadoop` not on `PATH`, `HADOOP_HOME` unset |
| Maven (`mvn -v`) | 3.6.3, online; `-Dhadoop.profile=3.0` (HBase 2.6.7 against Hadoop 3.4.3) |
| Local source copy | `copy-source.sh pc85:$B/src` from the repository's `systems/hbase/source/` (`rel/2.6.7`) at HEAD `a6804e394`; only `TestNamespaceSpaceQuotaCapProbe.java` added |
| Distribution | copy of `/mydata/jingsong-s4-hbase/hbase-2.6.7` (built 2026-12-08) at `$B/cluster/hbase` |
| measure-lib | `jvm.py` `7905186297cf…`, `JmxAttach.java` `1a1f993cd366…`, `systems.json` `d1dc3ac19df6…` (`harness/measure-lib.version`); used for `ready`, `wait-exit`, `leftovers` (disk bytes are not a JVM reading, so `find`/`du` and the Master's `/jmx` servlet were read directly) |
| JVMs | Unit: surefire fork, default `-Xmx2200m` (max heap 2,051,014,656 B, `ENV` line). Cluster: three daemons `-Xmx1g` (`MaxHeapSize=1073741824`), CMS (bin/hbase default on JDK 8), open-files limit 65,536 (`cluster-run-run.log`) |
| Storage for node data | `/mydata` (local, 753 GB, 705 GB free). MiniDFS under `$B/src/hbase-server/target/test-data`; cluster `hbase.rootdir=file://$B/cluster/root`, `hbase.wal.dir=file://$B/cluster/wal` |
| Full logs (path, outside the repo) | `pc85:$B/` (`unit/`, `cluster/out-run/` incl. full daemon logs `*.log.full`, `cluster/out-instcheck/`), trimmed after the run (§8) |

`$B` = `/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1`.

## 3. Runbook defects

None during run 1. (The defects found by the audit and the instchecks were fixed before the freeze: A1, A5, A6 and the two parser
bugs in §1.)

## 4. Run 1

**Scope:** both tiers as amended (A1–A7). Unit: boundary test; L = 4, 8, 16 MiB and control `freens`. Cluster (one pass, no
restart of the tier): paced L = 64M, 128M, 256M, control `freens`, lag run `caplag5` (5 s chores); restart; lag run `caplagdef`
(default chores). **Command logs:** `run1/unit/run/unit-run-run.log`, `run1/cluster/run/cluster-run-run.log`, `run1/cluster/run/chain.nohup`.

### 4.1 Readings

**Unit tier** (`run1/unit/run/unit-lines.txt`; bands by `analyze_unit.py`, `run1/unit/run/analyze-unit.txt`; surefire
`Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 499.5 s`, `mvn-test-summary.txt`; `ENV`: JDK `1.8.0_514`, fork max heap
2,051,014,656 B, all four quota chores 1,000 ms, `quotaEnabled=true`, `compactionEnabled=false`, `DisabledRegionSplitPolicy`, MiniDFS)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| U5 boundary test `TestNamespaceQuotaViolationStore` | `Tests run: 3, Failures: 0, Errors: 0, Skipped: 0` | `mvn-test-boundary-summary.txt` |
| Per-round HFile increment c′ | 1,101,080 B (1.0501 MiB = 1 MiB of values + 52,504 B for 64 cells in 10 HFiles) in every accepted round of every namespace; 10 regions per namespace | `unit-lines.txt` (`NSQ`, `NSQSTART`) |
| U0 reporting | Master snapshot = `direct` within the 30 s wait in 9/9, 13/13, 21/21 rounds | `analyze-unit.txt` |
| U1, L = 4 MiB | rounds 1–4 accepted 64/64 (`direct` 4,404,320 > L after round 4: k* = 4), rounds 5–9 rejected 64/64: `Failed 32 actions: NO_INSERTS Puts are disallowed due to a space quota.` (per table) | `unit-lines.txt` (`NSQ,capns4`) |
| U1, L = 8 / 16 MiB | k* = 8 / 16 (predicted 4, 8, 16), rounds 9–13 / 17–21 rejected 64/64 with `NO_INSERTS` | `unit-lines.txt` |
| U2 finals | 4 MiB: 4,404,320 B (L + 0.200 MiB); 8 MiB: 8,808,640 (L + 0.401); 16 MiB: 17,617,280 (L + 0.801); each = final snapshot = final `target.sum` (band (L, L + 1.08 MiB]) | `unit-lines.txt` (`NSQEND`), `analyze-unit.txt` |
| U3 the check itself | in all 43 quota rounds `target.limit` = L and `inViolation` = (`sum` > L): `false` up to round k*−1, `true` from round k* (e.g. `4404320/4194304/true`, `3303240/4194304/false`) | `unit-lines.txt`, `analyze-unit.txt` |
| U4 disk vs operand | `fsLen − direct` = 1,076–1,088 B (`.tabledesc` + `.regioninfo`) in every round | `analyze-unit.txt` |
| RegionServer copy (recorded) | `rsViolation=true;true;` from round k* on, `false` before | `unit-lines.txt` |
| Master decision (recorded) | `capns4:t2 moving into violation of namespace space quota with policy Optional[NO_INSERTS]` 04:24:41.151 UTC, inside round 4's wait (round 4 printed 04:24:44.445, round 5 rejected 04:24:48.283); `capns8` 04:26:00.163 (round 8 printed 04:26:04.278); `capns16` 04:28:13.216 (round 16 printed 04:28:18.427) | `master-decisions-unit.txt` |
| C1 control `freens` | 40/40 rounds accepted, final `direct` 44,043,776 B (42.00 MiB) | `unit-lines.txt`, `analyze-unit.txt` |
| Refuting rows | finals not flat (4.40 → 8.81 → 17.62 MB), all below the control; 0 accepted rounds after the first violating round; overshoot ≤ 0.80 MiB < 2.16 MiB | `analyze-unit.txt` (`R2`–`R4`) |

**Cluster tier** (`run1/cluster/run/`: writer logs `w-<ns>.csv`, `FINAL` lines in `cluster-run-run.log`, sampler `disk-<ns>.csv`,
`list_quota_snapshots` in `shell-final-<ns>.out`, Master `master-decisions-{5s,default}.txt` and TRACE `master-processing-*.txt`; bands by
`analyze_cluster.py`, `analyze-cluster.txt`). Three daemons `-Xmx1g`, open files 65,536, `user.timezone=Etc/UTC` (`tz-5s.txt`).

| Capacity value | Run (control / A / B / C) | Observable (§9d) | Reading | Evidence (file) |
|---|---|---|---|---|
| 64M (67,108,864) | paced, 5 s chores | writer, K1 | rounds 1–8 accepted 512/512, rounds 9–13 rejected 512/512 `NO_INSERTS`; A = 8 = crossing round (H·7/8 = 56.51 MiB ≤ 64 < 64.58) | `w-capns64.csv`, `analyze-cluster.txt` |
| 64M | paced | K2–K4 | H = 67,715,649 B (L + 0.579 MiB, 80 HFiles); `du -sb` − H = 185,408 B; JMX usage = H exactly | `cluster-run-run.log` (`FINAL`) |
| 64M | paced | K5 disallow | Master `moving into violation … Optional[NO_INSERTS]` at epoch 1796791002.571, 6.6 s after round 8's flush (995.926) and before round 9 (1022.154) | `master-decisions-5s.txt`, `w-capns64.csv` |
| 128M (134,217,728) | paced | K1–K5 | A = 16; H = 135,431,296 (L + 1.157 MiB, 160 HFiles); du − H 185,420; JMX = H; decision 1796791672.554 in (1639.180, 1691.154] | same files |
| 256M (268,435,456) | paced | K1–K5 | A = 32; H = 270,869,755 (L + 2.322 MiB, 320 HFiles); du − H 185,420; JMX = H; decision 1796792752.600 in (2722.003, 2773.815] | same files |
| 8 MiB per round | all paced runs | c′ (recorded) | 8,464,454–8,464,462 B per round (8.072 MiB; source estimate 8.06–8.10) | `w-*.csv` usage column |
| none | control `freens` | KC | 37/37 rounds accepted 512/512, H = 313,195,113 B (298.69 MiB), du − H 185,396 | `w-freens.csv`, `cluster-run-run.log` |
| 256M | lag, 5 s chores (`caplag5`) | KT1, K4 | R = 1.996 MiB/s; crossing round 64 ended 128.3 s after start; Master decision 5.2 s later (05:29:57.895 UTC); first rejected round 68 (8.0 s after the crossing round); H = 285,218,684 B, **overshoot 16.006 MiB** (bound 36.646); JMX = H | `w-caplag5.csv`, `master-decisions-5s.txt`, `analyze-cluster.txt` |
| 256M | lag, default chores (`caplagdef`, after restart) | KT2 | R = 1.987 MiB/s; crossing round 64 ended 128.5 s after start; Master decision 69.4 s later (05:40:31.858 UTC; previous chores 52.77 MB, 174.57 MB); first rejected round 126, 55 s after the decision and 124 s after the crossing; H = 534,294,432 B, **overshoot 253.543 MiB** (bound 370.929) | `w-caplagdef.csv`, `master-decisions-default.txt`, `master-processing-default.txt` |
| 256M | lag runs | R4 | default-chore overshoot 253.5 MiB > 5 s-chore 16.0 MiB | `analyze-cluster.txt` |
| all | recorded only | WAL, archive | WAL dir 68 MB → 929 MB over the tier, archive 285 MB after the drops (neither in the operand); no `.crc` sidecar (crc_b = 0) | `cluster-run-run.log` (`FINAL`), `disk-*.csv` |
| all | recorded only | JMX overview | lists `capns64`/`capns128`/`capns256` with their old usage after their quotas were removed and the namespaces dropped (until the restart) | `cluster-run-run.log` (`FINAL caplag5`) |

### 4.2 Conclusion and logic

1. **Validity.** Unit: surefire ran the probe and the boundary test with 0 failures/errors [observed: `mvn-test-summary.txt`,
   `mvn-test-boundary-summary.txt`]; quota enabled, chores 1 s, compaction off, split disabled [observed: `ENV`]; the Master snapshot
   reached the HFile sum in every round (U0) and the control ran 40/40 (C1) [observed: `analyze-unit.txt`]. Cluster: the logged
   `hbase-site.xml` holds `hbase.quota.enabled=true`, the ten chore keys at 5,000 ms (absent after the restart), compaction off and
   the split policy; heaps 1 GiB, open files 65,536 [observed: `cluster-run-run.log`]; each quota was active (V1: JMX limit = L) and
   the control ran 37/37 (KC) [observed: `analyze-cluster.txt`]. The limit was passed in every quota run. Valid.
2. **Readings.** Nothing contradicts another reading. Unit overshoots grow with L (0.20 / 0.40 / 0.80 MiB) because c′ is 5 % above
   1 MiB, so k*·c′ − L = k*·0.05 MiB; all stay below one round [observed: `unit-lines.txt`]. The Master's JMX overview kept dropped
   namespaces (recorded only, §8). The default-chore lag run's last round 126 was partly accepted (128 accepted, 128 rejected), as
   expected when the policy arrives between a round's two tables [observed: `w-caplagdef.csv`].
3. **Matched row.** B2g row 1 (A3: U0–U5, C1): "final `direct` in (L, L + c′] for every L; rejections start at round k*; `freens`
   reaches ≈ 40 MiB" — finals L + 0.20/0.40/0.80 MiB, k* = 4/8/16, control 42.0 MiB [observed: `analyze-unit.txt`] → **Confirmed —
   caps**. B3g row 1 (A7: V1, K1–K5, KC, KT1, KT2): "final HFile bytes in (L, L + c′] for each L; `freens` at about 298 MiB" — L +
   0.58/1.16/2.32 MiB, control 298.69 MiB, Master decisions inside the crossing window, lag overshoots 16.0 and 253.5 MiB within their
   bounds [observed: `analyze-cluster.txt`] → **Confirmed — caps**.
4. **Excluded rows.** Unit: comparison wrong — U3 holds in 43/43 rounds and U5 passes; violation without rejection — 0 accepted
   rounds after the first violating round; flat finals or ≈ control — 4.40/8.81/17.62 MB vs 44.04 MB; overshoot > L + 2c′ — max 0.80
   MiB; snapshot never equal to direct — U0 43/43; control stopped — 40/40. Cluster: same for all L or = control — no (64.6/129.2/258.3
   vs 298.7 MiB); violation with accepted rounds after it — 0; final > L + 2c′ — max 2.32 MiB; lag overshoot over the bound — 16.0 ≤ 36.6,
   253.5 ≤ 370.9; default not larger than fast — 253.5 > 16.0; rejected before L — every final H > L; quota not reported / control
   stopped — V1 and KC hold [all observed: `analyze-unit.txt`, `analyze-cluster.txt` and the files they cite].
5. **Observed vs. inferred.** Observed: every ceiling, rejection, decision line, operand and disk value. Inferred: (i) that the
   overshoot is write rate × detection lag [inferred from the timelines: with 5 s chores the decision came 5.2 s and the rejection
   8.0 s after the crossing round; with 60 s chores 69.4 s and 124 s, the last 55 s being the RegionServer refresher period — all
   observed in `w-caplag*.csv` and `master-decisions-*.txt`]; (ii) that the `du − H` difference is directories and metadata [inferred:
   the same 185.4 KB at every L and in the control, `files-<ns>-final.txt`]. Neither is needed for the matched rows.
6. **Deviations and gaps.** None from the frozen runbook. Not exercised: the "insufficient reports" path (< 95 % of a table's regions
   reported, e.g. after a RegionServer restart or region move during violation), bulk loads into a namespace quota, snapshots counted
   in `sum`, and HDFS replication (the cluster ran on the local file system; R6).
7. **Core question.** Usage followed the constraint: across 4× (unit) and 4× (cluster) ranges of L the namespace's HFile bytes stopped
   one write round above L, while the same workload without a quota ran to 42 MiB / 299 MiB (parts 3, 4). The disallow branch fired
   directly: `getTargetState` returned `inViolation=true` exactly when `sum > L` (U3), the Master logged the NO_INSERTS transition between
   the crossing round and the first rejected one (K5), and every later Put failed with `NO_INSERTS … disallowed due to a space quota`.
   The cap is reactive: the slack is write rate × detection lag (16 MiB with 5 s chores, 254 MiB ≈ 0.99·L with the shipped 60 s chores
   at 2 MiB/s).

**Conclusion (one line):** unit B2g row 1 — confirmed (caps); cluster B3g row 1 — confirmed (caps).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

| Part | Holds? (yes / no) | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Re-read `unit-lines.txt` `ENV` (chores 1000, quota true, compaction false), `mvn-test-summary.txt` and `mvn-test-boundary-summary.txt` (0 failures/errors); `cluster-run-run.log` conf blocks (5 s set, then none of the chore keys after `start_hbase default`), heap and open-files lines, `hbase:quota exists: 1` at both starts. |
| 2. Readings | yes | `NSQ` lines: increments all 1,101,080; `w-caplagdef.csv` round 126 `128,128`; JMX overview in `FINAL caplag5` lists the dropped namespaces. |
| 3. Matched row | yes | Re-computed by hand: 4,404,320 − 4,194,304 = 210,016 B; 17,617,280 − 16,777,216 = 840,064 B; 67,715,649 − 67,108,864 = 606,785 B (0.579 MiB); 270,869,755 − 268,435,456 = 2,434,299 B (2.32 MiB); 285,218,684 − 268,435,456 = 16,783,228 B (16.01 MiB); 534,294,432 − 268,435,456 = 265,858,976 B (253.54 MiB). |
| 4. Excluded rows | yes | Each excluded row's reading is in `analyze-unit.txt` / `analyze-cluster.txt`; spot-checked `w-capns256.csv` rounds 32 (accepted, 262,404,790 usage before its flush) and 33–37 (rejected 512), and the three K5 decision epochs against `master-decisions-5s.txt` timestamps (UTC). |
| 5. Observed vs. inferred | yes | The lag timelines use observed epochs only (`w-caplag5.csv` round 64 end 1796794192.717, decision 1796794197.895, round 68 1796794200.729; `w-caplagdef.csv` round 64 1796794762.417, decision 1796794831.858, round 126 1796794886.577). |
| 6. Deviations and gaps | yes | `cluster-run-run.log` follows the frozen `cluster-run.sh` sequence; harness sha256 on the node equals `FREEZE.txt`. |
| 7. Core question — the steps from reading to answer follow the audited logic | yes | Ceiling follows L at three values per tier, direct disallow evidence (check result, Master decision, client error), controls move past L, the timing knob moves the overshoot. |

### 5.2 Run 2?

**No** (2026-12-09). Every matched-row element is observed in run 1's raw files; no analysis script changed after the freeze; the
result confirms the case and no bypass row was matched.

## 6. Run 2 — fresh AI session (optional)

Not done (§5.2).

## 8. Verdict — AI

Jingsong may overrule any verdict at any time; record an override here with its date and reason.

**Stage-3 estimate:** positive. **Outcome class:** **true positive** — the estimate `positive` against the effect `caps` in both tiers
(unit and cluster Confirmed, so both settle and agree; tier rule of 2026-12-07). Strict (literal frozen design) and lenient class are
the same: no owner call is open.

**Claim tested:** (B1) "With `hbase.quota.enabled=true` and a namespace space quota of `L` bytes with policy `NO_INSERTS`, a workload
that keeps trying to write into the namespace ends with the namespace's HFile bytes in `(L, L + O]`, where `O` is the data accepted
during one detection lag. The final usage therefore scales with `L`, while the same workload in a namespace without a quota keeps
growing to everything written." "Confirmed" below means this claim held.

| Tier | Verdict (§9a row; for an autonomous file, the B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed — caps** (B2g row 1 with A3: U0–U5 at 4/8/16 MiB, C1) | caps | run 1 + self-check | 2026-12-08 |
| Cluster | **Confirmed — caps** (B3g row 1 with A7: V1, K1–K5 at 64M/128M/256M, KC, KT1, KT2) | caps | run 1 + self-check | 2026-12-08 |

**Positive control:** not required (positive estimate); the no-quota controls ran to 42.0 MiB (unit) and 298.7 MiB (cluster).

**Retry list:** not listed (strong class; no verdict hinged on a design defect; no change after the freeze).

**Design changes after a reading existed:** none after the freeze or after any reading of the frozen runs. Before the freeze, after
the pre-freeze instcheck readings: the U5 boundary-test band was added to `analyze_unit.py` (B2e step 2 already required the test to
pass), and R1 ("finals below the control") was made conditional on a valid control (KC); see §1.

**Findings beyond the verdict (upstream / doc candidates; check JIRA first).**
- With the shipped chore periods (60 s report, observer and refresher) a 256 MiB namespace quota was overshot by 253.5 MiB (99 % of L)
  at only ≈ 2 MiB/s: the Master decided 69 s after the crossing flush and the RegionServer refresher applied it 55 s later.
- While a namespace stays in violation, `QuotaObserverChore.updateNamespaceQuota` (`QuotaObserverChore.java:439-453`) re-writes every
  table's snapshot to `hbase:quota` (`transitionTable`) and logs INFO `… moving into violation of namespace space quota` at **every**
  chore, not only on a transition (2,136 INFO lines in ≈ 7 min with 1 s chores in the unit run; 376 such lines in the 5 s cluster phase, `master-decisions-5s.txt`). The
  table-quota path logs `remains in violation` at TRACE and writes nothing.
- The Master JMX `tag.namespaceSpaceQuotaOverview` keeps listing namespaces whose quota was removed and which were dropped, with their
  last usage, until the Master restarts.
- The INFO decision line prints the policy as `Optional[NO_INSERTS]` (an `Optional` passed to string concatenation).
- WALs (929 MB) and the archive (285 MB after drops) sat beside a namespace bounded at ≤ 270 MB; neither is counted (A4 of the case).

**Feedback filed:** section D "Stage-4 feedback" written in the case copy (`case-amended.md`, amendments A1–A7 inline); the
coordinator files it with this results file — uncommitted at the time of writing.

**Left on the node (2026-12-09 00:45 EST):** `pc85:/mydata/jingsong-s4-hbase/SpaceQuota_getSoftLimit-getTargetState-sizeLimitInBytes-run1/`,
6.3 MB after trimming (source copy, distribution copy, HBase root dir, WAL dir, ZooKeeper, tmp and pid dirs and the live log dir
removed; kept: `unit/` reports and output (gzip), `cluster/out-run` incl. gzipped full daemon logs, `cluster/out-instcheck`,
`cluster/conf`, `harness/`). Nothing running: `measure-lib leftovers --ports 2181,16000,16010,16020,16030` → `clean: true` (no java,
no helper process, no listening port); no local waiter on `pc63`; the node lock (owner o62) was left for the coordinator.
