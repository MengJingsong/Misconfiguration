# AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous — stage-4 results  <!-- file: results/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md -->

> **Case:** [`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md) (queue order 32)
>
> **Status:** verdict filed (run 1 + self-check; no run 2), 2026-11-25
>
> **Outcome class:** true positive — estimate `positive`, effect `caps` in both tiers (a load-path bypass is recorded: oversized ACLs in an fsimage load on the stock NameNode)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Written outside the repository (`~/writeup-hadoop/out/o32/`); paths below are relative to that folder. The amended case file is `case-amended.md`; the harness is `harness/`; run evidence is `run1/`.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` (repo HEAD `8bd1dfb31`), filed sha256 `64b4298e978b665ab3fdb23fbd37f8a1161caaac3dcaec6afbbf174f0bbf613a`. After the audit's amendments (all made before any run, both tiers frozen at the same version): `case-amended.md` sha256 **`06a20cbbaf4053164b720a60dfaa116c22ac62324c0451361cc473430daa27d5`**. Section hashes (sha256 of the text from the section heading to the next heading, amendments included; `harness/freeze-hashes.sh`, `run1/freeze-hashes.txt`, 2026-11-25 13:26 EST = 11:26 MST, before any reading): B2f `01fc6b68ee17adbc…`, B2g `ed8a0137634dca36…`, B3f `622a81ae407c1099…`, B3g `00b392506efe08ea…`. With section D filled, `case-amended.md` sha256 is `bfdf507003d727ec…` (B2f–B3g section hashes unchanged, re-checked). For `_INDEX.md` §4: the hash of the file as committed after section D is filled. |
| **Harness** | `harness/` (outside the repo; not committed — the task forbids repo edits): `TestAclMaxEntriesProbe.java`, `unit-run.sh`, `AclLoad.java`, `cluster-run.sh`, `freeze-hashes.sh`, `editstats.py`, `selfcheck.py`. Destination if adopted: `hadoop/stage4-runtime-verification/jingsong/harness/<stem>/`. |
| **Tiers and values** | Unit: k ∈ {1, 27, 28, 29, 30, 60, 1000} (files and directories), incremental 40 calls, inheritance, Part 3 edit-path control (k = 1000), Part 4 (2,000 unique 61-int ACLs); stock (32) and patched (1024) copies. Cluster: D = 10,000 directories; phase 1 k = 28 / kDefault = 28; phase 2 k = 29, 100, 1000 and modify +1; control on the patched jar k = 1000; step 6 stock reload. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A2/B1: NameNode heap (`AclFeature` `int[]`, one int per stored entry) and `OP_SET_ACL` edit / fsimage bytes; a count with a derivable byte size (`int[n]` = 16 + 4n B, 8-aligned). |
| A | knob varied, ≥ 3 values incl. default — or another approach, with the reason | Met | A1/B2b: the constant is not settable; the design sweeps the requested entry count (7 values bracketing 28/29) and adds two arms that differ only in the cap: stock 32 vs patched 1024 (unit and cluster), plus the check-free edit path (Part 3). |
| A | real resource measured, not only the counter | Met (unit: Partly) | Cluster B3d: `jmap -histo:live` `[I` bytes and `AclFeature` instances, finalized edit segments, fsimage size. Unit B2d reads `getEntriesSize()` (array length, which is the heap size by the formula) with `jmap` optional — gap named: unit heap is inferred from array length. |
| A | usage driven to the limit and past it | Met | k = 28 at the limit, 29…1000 past it; incremental 40 calls past call 28; cluster phase 2. |
| B | each step says what it establishes | Met | B2g/B3g rows and B2h/B3h controls state what each part rules out. |
| B | prediction stated in numbers or a clear relation | Partly → Met after amendment | B2f exact (messages, stored ints). B3f gave "± a few", "≈", "within noise", and its control figure (37.6 MB) missed that `replaceAclEntries` keeps the existing default scope (`AclTransformation.java:218-226`): source arithmetic gives 1033 stored ints, 38.88 MB. Amended (B3f, B3g) with explicit tolerances. |
| B | every plausible outcome has a conclusions row with its evidence | Met | B2g/B3g: confirm, client-path bypass, state mutated before throw, control moved / did not move, load-path bypass / load check. "Counter capped but real resource grows" = B3g row 2 (`[I` growth > 0.5 MB). "Flat across values" is not applicable (the knob is a constant; the arms are stock vs patched). |
| B | confirmation needs ceiling-follows-knob and direct disallow evidence | Met | Disallow evidence: `AclException` message carrying the operand N (only thrown at `AclTransformation.java:323/327`); ceiling follows the cap: stock 32 vs patched 1024 arms. |
| B | alternative explanations and their controls | Met | B2h/B3h: dedup (unique `x<i>`), ACLs disabled (asserted), pre-check-only (incremental), other bounds (Part 3, patched), garbage (histo:live), checkpoint (24 h). |
| C | a human can follow it from the intro and B1 | Met | Estimate row and B1. |
| C | an AI can run B2–B3 without re-deriving the code path | Partly → Met after amendment | Static `UNIQUE_ACL_FEATURES` shared across test methods (Part 4 count is a delta); `start-dfs.sh` needs SSH to localhost (not available); `install` into the shared `~/.m2`. Amended (B2a, B2b, B2c, B2e, B3a, B3d). |
| C | knob, values, workload, commands, observables, sampling, stop conditions exact | Partly → Met after amendment | Tolerances and the edits procedure made exact (B3d, B3f, B3g amendments). |
| D | harness and environment prerequisites exist or are listed | Met | `TestAclMaxEntriesProbe` and `AclLoad` are step-1 work (B2a, B3a); JDK 8, Maven, built distribution on `pc72` (environment.md). |
| D | workload arithmetic reaches the limit (data, time, disk, memory) | Met | Cluster ≈ 45 MB of ACL heap in a 1 GB NameNode heap; edits ≈ 150 MB, fsimage ≈ 50 MB on `/mydata` (706 GB free); unit heap tiny. |
| D | load-bearing citations spot-checked against the pinned source | Met | Checked in `systems/hadoop/source` (clean): `AclTransformation.java:64, 199-228, 292, 318-331, 462-466`; `FSDirAclOp.java:50-53, 181, 191-196`; `AclStorage.java:67-68, 76-149, 270-304, 319-338, 381-382`; `AclFeature.java:36-48`; `FSNamesystem.java:1815, 1825`; `FSDirectory.java:271-280, 1822, 1841`; `FSEditLogLoader.java:972-976`; `ReferenceCountMap.java:95`; `acl.proto` / `editlog.proto` / `fsimage.proto` ACL messages. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | B2a: source via `copy-source.sh`, `mvn -o test` in the module against `~/.m2` (no full build) | Applied, B2a amendment 2026-11-25 (before run 1) | Environment; predictions unchanged. |
| 2 | B2b/B2e: run the patched (1024) arm in a second copy; build its jar with `package`, never `install` | Applied, B2b and B2e amendments 2026-11-25 | The B3 control needs the jar; `~/.m2` is shared. |
| 3 | B2c: Part 4 unique count read as a delta; Part 2 records unique count around rejected calls | Applied, B2c amendment 2026-11-25 | `UNIQUE_ACL_FEATURES` is static and shared by all test methods. |
| 4 | B3a: `hdfs --daemon` instead of `start-dfs.sh`; stock = copy of the built dist; non-default ports | Applied, B3a amendment 2026-11-25 | No SSH to localhost on the nodes. |
| 5 | B3d: exact edits-per-phase procedure | Applied, B3d amendment 2026-11-25 | Makes E0…E3 unambiguous. |
| 6 | B3f/B3g: control arithmetic (1033 ints, 38.88 MB, 1036 entries per op) and explicit tolerances | Applied, B3f and B3g amendments 2026-11-25 (source-derived, before any reading) | Needed for an unambiguous match; the filed 37.6 MB lies inside the new band. |
| 7 | A3/B: add an edit-log replay arm at cluster tier (restart without saveNamespace) so both load paths are exercised at cluster tier | Left for stage 3 | Unit Part 3 already drives the edit-replay call (`fromEdits=true`); step 6 tests the fsimage path. |

**Agreement criteria** — not applicable unless run 2 is chosen.

## 2. Environment

| Field | Run 1 |
|---|---|
| Date | 2026-11-25, 11:22–11:42 MST on the node (13:22–13:42 EST session clock; daemon logs in UTC, 18:33–18:41) |
| Node | `pc72` (`node2.jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held 11:22–11:42 MST |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) |
| Build tool | Maven 3.6.3, offline (`-o`) against `~/.m2` 3.4.2 artifacts (untouched: `hadoop-hdfs-3.4.2.jar` still dated 2026-11-23); distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24) |
| Local source copies | `copy-source.sh` → `<run>/src` (stock) and `<run>/src-patched` (`MAX_ENTRIES = 1024`, `run1/patch.diff`) from `systems/hadoop/source` at repo `8bd1dfb31` (tag `rel/release-3.4.2`; `git status` clean) |
| Patched jar | `hadoop-hdfs-3.4.2.jar` from `src-patched` (`mvn -o package -DskipTests`); `javap -constants`: stock 32, patched 1024; the two jars differ in exactly one class, `AclTransformation.class` (`run1/cluster/cluster-run.log` setup section) |
| Case-file commit / harness commit | `cd9e1cded` / not committed (outside the repo) |
| Storage | Unit: MiniDFSCluster under `<run>/minidfs-{stock,patched}`. Cluster: NameNode dir `<run>/cluster/nn`, DataNode `<run>/cluster/dn` on local `/mydata`; NameNode `-Xms1g -Xmx1g -XX:+UseParallelGC` (confirmed from the process arguments, `cluster-run.log`) |
| Full logs | `run1/` here; node copy `/mydata/jingsong-s4/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-run1/logs/` and `cluster/logs/` |

`<run>` = `/mydata/jingsong-s4/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-run1`.

## 3. Runbook defects

| # | Run | Step | Problem | Fix | Decision (date) | Case-file change |
|---|---|---|---|---|---|---|
| 1 | unit attempt 1 | B2c Part 2 | `MiniDFSCluster` with 0 DataNodes sets `dfs.replication` to 0, so `fs.create(path)` failed with "Requested replication factor of 0 is less than the required minimum of 1" (`run1/unit-attempt1/stock-error.txt`); Part 2 errored. | Harness: `fs.create(path, (short) 1)` for the empty files. | Instrument bug; unit tier (both arms) restarted from its beginning, 2026-11-25. Attempt-1 readings were not used. | none (harness only) |

Not a runbook defect: `selfcheck.py` first mis-parsed `edits.csv` (`EDITSTATS` lines also start with `EDITS`); fixed before its recorded output (`run1/selfcheck.txt`).

## 4. Run 1

**Scope:** unit (B2e steps 1–6, both arms: stock 32 and patched 1024) and cluster (B3e steps 1–7, including optional step 6). **Command log:** `run1/unit-stock/unit-run.log`, `run1/unit-patched/unit-run.log`, `run1/cluster/cluster-run.log`, `run1/cluster/aclload.log`.

### 4.1 Readings

**Unit tier** (surefire: stock and patched each `Tests run: 4, Failures: 0, Errors: 0`, `run1/unit-*/surefire-summary.txt`; READING lines in `run1/unit-*/readings.txt`)

| Test | Stock (MAX_ENTRIES = 32) | Prediction (B2f) | Patched (1024) |
|---|---|---|---|
| Part 1 replace / merge, k = 1, 27, 28 | accepted, result 5 / 31 / 32 entries | accepted | same |
| Part 1 k = 29 (spec 32) | `AclException` "ACL has 33 access entries" (both ops) | 33, post-check | accepted, 33 entries |
| Part 1 k = 30, 60, 1000 | "ACL has 33 / 63 / 1003 access entries" (both ops) | 33 / 63 / 1003, pre-check | accepted, 34 / 64 / 1004 |
| Part 2 files k = 1, 27, 28 | accepted, stored ints 2 / 28 / 29 (`AclStatus` same) | 2 / 28 / 29 | same; k = 29, 30, 60, 1000 accepted, stored 30 / 31 / 61 / 1001 (= k + 1) |
| Part 2 dirs k = 1, 27, 28 | accepted, stored 7 / 59 / 61 | 7 / 59 / 61 | same; k = 29 … 1000 stored 63 / 65 / 125 / 2005 |
| Part 2 k = 29, 30, 60, 1000 (files and dirs) | rejected, messages 33 / 33 / 63 / 1003; stored 0 before and after; unique-feature count 6 → 6 on every rejection | rejected, unchanged | — |
| Incremental, 40 × `modifyAclEntries` | calls 1–28 accepted (stored 2 → 29); calls 29–40 rejected "ACL has 33 access entries", stored stays 29, unique count 7 → 7 | 1–28, then 29 throws, 29 | all 40 accepted, stored 41 |
| Inheritance under `/p/d_28` | child dir 61, child file 29 | 61 / 29 | 61 / 29 |
| Part 3 edit-path control (`unprotectedSetAcl(..., fromEdits=true)`, 1004 entries) | accepted, stored **1001** | 1001 | 1001 |
| Part 4, 2,000 unique full ACLs | 2,000 accepted; unique delta **2,000**; Σ stored **122,000**; max 61 | 2,000; 122,000; ≤ 61 | same |
| Part 4 heap (`jmap -histo:live`, extra reading, no row) | `AclFeature` +2,000 instances (+48,000 B); `[I` +585,824 B (2,000 × 264 = 528,000) | — | +2,000; +554,192 B |

**Cluster tier** (D = 10,000; `run1/cluster/histo.csv`, `edits.csv`, `fsimage.csv`, `getfacl.csv`, `aclload.log`; `jmap -histo:live` rows in `run1/cluster/histo/histo-rows.txt`)

| Step | Load (AclLoad) | `AclFeature` instances | `[I` bytes | Edits (new finalized segments) | Fsimage | `getfacl /acl/d0`, `d9999` (named access / default) |
|---|---|---|---|---|---|---|
| H0 (×3, 30 s apart) | 10,000 mkdirs | 0 | 189,080 / 190,536 / 190,288 (spread 1,456 B) | — | F0 569,404 | — |
| Phase 1 (k = 28, kDefault = 28) | 10,000 accepted, 0 rejected | **10,000** (+10,000) | 2,833,200 (**+2,642,912**) | E1: 8,047,822 B; **10,000 `OP_SET_ACL` × 64 entries** | F1 3,228,632 (+2,659,228) | 28 / 28 |
| Phase 2 (k = 29, 100, 1000; modify +1) | each 0 accepted / 10,000 rejected; one message per load: "ACL has **33** / **103** / **1003** / **33** access entries, which exceeds maximum of 32." | 10,000 (**+0**) | 2,840,072 (**+6,872**) | E2: 84 B; **0 `OP_SET_ACL`** | F2 3,228,632 (= F1) | 28 / 28 |
| H2r (patched NameNode restarted, before its load; extra reading) | — | 10,000 | 2,823,200 | — | — | — |
| Control, patched jar (k = 1000, kDefault = 0) | 10,000 accepted, 0 rejected | 10,000 (+0) | 41,741,600 (**+38,901,528** vs H2; +38,918,400 vs H2r) | E3: **144,446,482 B; 10,000 `OP_SET_ACL` × 1036 entries** | F3 42,121,183 (+38,892,551) | 1000 / 28 |
| Step 6, stock jar restarted on the same name dir | (supplementary: `set 5 29 0` → 0 / 5, "ACL has 33 access entries") | 10,000 | 41,703,216 (H4; −0.09 % vs H3) | — | loaded `fsimage_…30024` with no error | **1000** / 28 |

NameNode log (`run1/cluster/nn-log-excerpt.txt`): the server logged each rejection as `IPC Server handler … ClientProtocol.setAcl …: AclException: Invalid ACL: ACL has N access entries` — "33" 20,005 times (phase 2 k = 29 and modify, plus the 5 supplementary calls), "103" 10,000, "1003" 10,000. Its only `ERROR` lines are the three `RECEIVED SIGNAL 15: SIGTERM` of the planned stops. The step-6 startup log shows the image load and one edits segment, no ACL error (`cluster-run.log`, "NN log lines" section).

### 4.2 Conclusion and logic

1. **Validity.** Both tiers drove the entry count to the limit (k = 28: 32 access + 32 default) and past it (k = 29 … 1000, 40 incremental calls, 40,000 cluster rejections) [observed: `unit-stock/readings.txt`, `aclload.log`]. Fixed settings held: ACLs enabled [observed: `part=setup aclsEnabled=true`; NN log "ACLs enabled? true"]; MAX_ENTRIES = 32 stock / 1024 patched, the jars differing only in `AclTransformation.class` [observed: `part=setup MAX_ENTRIES=`; `cluster-run.log` setup]; NameNode heap 1 GB ParallelGC [observed: `cluster-run.log`]; no checkpoint mid-phase (fsimage files change only at the `saveNamespace` calls) [observed: `fsimage.csv`]. Valid.
2. **Readings.** No gaps; every READING / HISTO / EDITS line expected is present. The H0 spread is 1,456 B, far below the 0.5 MB band. The H3 − H2 comparison crosses a NameNode restart; the extra post-restart baseline H2r differs from H2 by −16,872 B, so the restart does not move the control reading [observed: `histo.csv`].
3. **Matched rows.** Unit: B2g "Accepted up to k = 28, rejected from k = 29, stored ints never > 61 per inode" — accepted k ≤ 28 (Parts 1, 2), rejected k ≥ 29 with the operand in the message, max stored 61 (Part 2, Part 4, inheritance) [observed: `unit-stock/readings.txt`]; with "Part 3 stores 1001 ints" (positive control OK) and "Patched build accepts 1000 and stores 1001" [observed: `unit-patched/readings.txt`]. Cluster: B3g "Phase 1 accepted, phase 2 all rejected, H2 ≈ H1, no new `OP_SET_ACL`" — 10,000 accepted; 40,000 rejected; Δ`[I` +6,872 B (≤ 0.5 MB) and Δ`AclFeature` 0; E2 0 `OP_SET_ACL` [observed: `aclload.log`, `histo.csv`, `edits.csv`]; with "Control H3 − H2 ≈ +37 MB and edits ≈ +100 MB" as amended — +38,901,528 B (band 34.99–42.77 MB) and 10,000 ops of 1036 entries, 144.4 MB (≥ 100 MB) [observed]; and "H4 loads oversized ACLs without error" — stock NameNode loaded 1033-int ACLs, `getfacl` shows 1000 named entries, `[I` within 0.1 % of H3 [observed: `getfacl.csv`, `histo.csv`, `cluster-run.log`]. Direct disallow evidence: the `AclException` text "ACL has N access entries, which exceeds maximum of 32", which only `AclTransformation.java:323-325` produces, logged by the server for each rejected call with N = 33 / 103 / 1003 [observed: `nn-log-excerpt.txt`].
4. **Excluded rows.** Unit "Any client-path call stores > 29 access-derived or > 32 default ints" — excluded: max stored 61 = 29 + 32 on stock. "Rejection but `getEntriesSize()` changed, or `UNIQUE_ACL_FEATURES` grew" — excluded: stored and unique count unchanged on every rejection (Part 2, incremental 29–40). "Part 3 fails or stores ≤ 61" — excluded (1001). Cluster "Phase 2 on stock shows accepted calls or `[I` growth > 0.5 MB" (refuting row) — excluded: 0 accepted, +6,872 B; `getfacl` stays 28 / 28. "Phase 2 rejected but edits contain `OP_SET_ACL`" (refuting row) — excluded: E2 has none. "Control did not move" — excluded (+38.9 MB, 10,000 accepted). "H4 fails to load" — excluded.
5. **Observed vs. inferred.** (i) The rejections come from `checkMaxEntries` and not from another check [inferred: the message text exists only at `AclTransformation.java:324-325/328-329`; the patched jar, which differs only in that class's constant, accepts the same loads]. (ii) The `[I` growth in phase 1 and in the control is the `AclFeature` arrays [inferred: matches 10,000 × 264 B and 10,000 × (4,152 − 264) B to within 0.1 %; `AclFeature` count moves by exactly 10,000 in phase 1]. (iii) The step-6 load went through the fsimage path without a count check [inferred from the startup log, which loads `fsimage_…30024` and one 1-transaction edits segment; the source shows no check in `FSImageFormatPBINode`].
6. **Deviations and gaps.** Amendments (§1) changed tools, ports, the control arithmetic and tolerances, all before any reading. The unit tier restarted once (§3 defect 1). The edit-replay load path was driven only at unit tier (Part 3); at cluster tier step 6 exercised the fsimage path (recommendation 7). `getfacl` was sampled on two directories (d0, d9999), not all 10,000; the per-op entry counts in the edits cover all 10,000. Harness not committed (task scope).
7. **Core question.** Usage followed the constraint: with the stock cap every client path stopped at 32 entries per scope (61 stored ints, 264 B per `int[]`) and every request past it was refused before any heap or edit-log change (parts 3, 4); with only the constant raised to 1024 the same workload grew `[I` by 38.9 MB, edits by 144 MB and the fsimage by 38.9 MB (part 3). `MAX_ENTRIES` caps the per-inode ACL heap and its edit/fsimage records on the client write path; it is not enforced when an fsimage is loaded (step 6) or an edit is replayed (unit Part 3).

**Conclusion (one line):** B2g row 1 + Part 3 control + patched row, and B3g row 1 + control row + "H4 loads oversized ACLs without error" — **confirmed** (both tiers), with the load-path bypass confirmed.

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

`harness/selfcheck.py run1` re-derives every B2f/B3f comparison from the raw files (`run1/selfcheck.txt`: `SELFCHECK all OK`, 0 FAIL lines).

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | `unit-*/readings.txt` setup lines (aclsEnabled true, 32 / 1024); `cluster-run.log` setup (javap 32 / 1024, one differing class) and NN arguments; `fsimage.csv` changes only at saveNamespace. |
| 2. Readings | yes | `histo.csv`: H0 spread 1,456 B; H2r − H2 = −16,872 B. |
| 3. Matched row | yes | `selfcheck.txt`: every Part 1/2 row, incremental, inheritance, Part 3 = 1001, Part 4 = 2,000 / 122,000 / 61; P1 +10,000 / +2,642,912; P2 0 / +6,872; E1 {64: 10000}; E2 0; control +38,901,528, E3 {1036: 10000}, 144,446,482 B; H4 ≈ H3. `nn-log-excerpt.txt`: 20,005 / 10,000 / 10,000 server-side rejections. |
| 4. Excluded rows | yes | Same files; `getfacl.csv` P2 = 28 / 28; `edits.csv` E2 only start/end-segment ops. |
| 5. Observed vs. inferred | yes | Re-read `AclTransformation.java:318-331` (only source of the message) and `FSImageFormatPBINode` load path (`:109-116` `loadAclEntries`, `:184-186` `new AclFeature(entries)`: no count check); step-6 startup lines in `cluster-run.log`. |
| 6. Deviations and gaps | yes | Amendments dated and before run 1 (`run1/freeze-hashes.txt` 11:26 MST; first compile 11:28, first run 11:29 MST in `unit-attempt1/stock-unit-run.log`); attempt-1 log kept (`run1/unit-attempt1/`). |
| 7. Core question | yes | Stock: stops at 61 ints, rejections change nothing; patched: same load grows heap/edits/fsimage linearly; both tiers. |

### 5.2 Run 2?

**No** — 2026-11-25. Every reading matches the frozen prediction within its stated tolerance, the decisive statements are observed (messages, counts, histograms, edit op counts), the result confirms the claim, and the bypass it confirms was predicted by the trace (B3g row) and needs no extra step to see (`getfacl` 1000 entries on the stock NameNode).

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** true positive (positive, caps).

**Claim tested (B1):** No ACL-modifying client operation can make the NameNode store an `AclFeature` with more than 29 access-derived plus 32 default packed entries (61 ints), so per-inode ACL heap and `OP_SET_ACL` record size stop growing at the 32-per-scope boundary; requests past it are rejected with no heap or edit-log change; removing the cap lets the same workload grow heap and edits in proportion to the requested entry count.

| Tier | Verdict | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | Confirmed — B2g "Accepted up to k = 28, rejected from k = 29, stored ints never > 61 per inode", with "Part 3 stores 1001 ints" and "Patched build accepts 1000 and stores 1001" | caps | run 1 + self-check | 2026-11-25 |
| Cluster | Confirmed — B3g "Phase 1 accepted, phase 2 all rejected, H2 ≈ H1, no new `OP_SET_ACL`", with the control row (+38.90 MB `[I`, 10,000 × 1036-entry ops, 144.4 MB edits) and "H4 loads oversized ACLs without error" | caps (bypass recorded on the fsimage / edit-replay load path, which no client RPC reaches) | run 1 + self-check | 2026-11-25 |

**Findings beyond the verdict.** (1) Load-path bypass, observed: a stock 3.4.2 NameNode loads an fsimage whose ACLs have 1004 access entries (1033 stored ints, 4,152 B per inode, 38.9 MB for 10,000 directories) with no error and serves them; edit replay (`FSEditLogLoader.java:972-976`) likewise stores 1001 ints (unit Part 3). Metadata written by a NameNode with a different limit, or crafted offline, is not re-checked. (2) Memory holder worth an OOM look: total ACL heap is bounded only by the number of distinct ACLs (≈ 288 B per inode at the cap: 264 B `int[61]` + 24 B `AclFeature`; measured +2.64 MB per 10,000 unique ACLs) and so by the inode count; plus the never-shrunk `SerialNumberManager` name table (one entry per distinct user name). (3) Transient cost before the pre-check: a 1003-entry spec is fully deserialized before it is rejected (phase-2 load at k = 1000 took 39.0 s vs 16.0 s at k = 29 for 10,000 calls); bounded only by `ipc.maximum.data.length` (128 MiB).

**Feedback filed:** section D of the case file in `case-amended.md` (with the dated amendments to B2a, B2b, B2c, B2e, B3a, B3d, B3f, B3g). Not committed: this session writes outside the repo only.

## 9. What stays on the node

`pc72:/mydata/jingsong-s4/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-run1/` (4.0 MB): `harness/` (the scripts above except `selfcheck.py`, which ran here), `logs/` (unit and cluster run logs, readings, histograms, getfacl files, copy-source log, patch diff), `cluster/conf/`, `cluster/logs/` (daemon logs; NameNode log gzipped), `cluster/pids/` (stale pid files of stopped daemons). Deleted: name/data dirs, `tmp`, both distribution copies, both source copies (≈ 3.3 GB), MiniDFS dirs, `oev` XML. No process of this run remains (checked with `ps -u jason92 … | awk`); the driver PID file `/mydata/s4/DRIVER-jingsong-h32.pid` was removed after the driver exited; node lock released 11:42 MST.
