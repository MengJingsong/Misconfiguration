# AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous — stage-4 results  <!-- file: results/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous.md -->

> **Case:** [`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous.md) (queue order 33; `AclTransformation.java:327`, the default-scope half of `checkMaxEntries`)
>
> **Status:** verdict filed (run 1 + self-check; no run 2) — unit **Confirmed**, cluster **Confirmed** — caps (2026-11-25)
>
> **Outcome class:** **true positive** (estimate positive, effect caps; replay/load bypass as recorded by the file)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Written outside the repository (`~/writeup-hadoop/out/o33/`); paths below are relative to that folder. The amended case file is `case-amended.md`; the harness is `harness/`; run evidence is `run1/`. The stage-3 copy in this folder (`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md`, named without `-2`) differs from the repository file only in its heading line; the repository file is the one audited.

**History.** A first stage-4 agent audited and froze this file on 2026-11-25 (13:26–13:27 EST), ran the unit tier and part of the cluster tier, and was stopped by the owner at ~13:50 EST with all work (§3, D1). Its run data was moved aside unread (`run1/attempt1-interrupted/`, with its results draft as `results-first-agent.md`). A fresh agent re-audited its audit, amendments and harness from 16:02 EST, kept the freeze unchanged, made three harness-only changes before any reading (§1.2), and ran both tiers again from the start (fresh source copy, fresh distribution copy, freshly formatted NameNode).

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` (repo HEAD `8bd1dfb31`), filed sha256 `cc052f280dd9246167d8d2376df2931da9a919ce9eae12fe2bbfed20c112cfd8`. After the audit's amendments (all dated 2026-11-25, both tiers, written before any reading): sha256 `21b0604f9688561666bba6224aae17985c6d5aaedf26a48635286aa2ba1ec2d7` (13:26 EST); one more pre-run amendment to B2c (namesystem write lock for U3, §3 D0, 13:27 EST, no reading yet) gives the frozen file sha256 **`000fe14e078622f6271e5786d69f1c6a1fbdd653b8ca146e991ef9c8a8b0a8fc`** (`run1/freeze-hashes-2.txt`). Frozen blocks, identical in both hashes (first 16 hex of sha256, `harness/freeze-hashes.sh`, `run1/freeze-hashes.txt`): B2f `6b81e4ee2977f3bc`, B2g `cf6956b43fc102cd`, B3f `6494a5d45eff542d`, B3g `f90c411a7896a081`. Frozen 2026-11-25 13:26 EST (18:26 UTC). **Re-verified unchanged by the rerun agent at 16:03 EST** (`sha256sum case-amended.md` and `freeze-hashes.sh` give the same five values), before any run of its own; no further amendment was made. |
| **Harness** | `harness/` (outside the repo; not committed — the task forbids repo edits). Destination if adopted: `hadoop/stage4-runtime-verification/jingsong/harness/<stem>/`. sha256 of each file as run: `run1/unit/setup.log`. |
| **Tiers and values** | Unit: U1 `k = 1..40` default scope (merge and replace) at `MAX_ENTRIES` 32, 16, 8; access-scope control `k = 1..40` (merge) at 32; U2 `k ∈ {8,16,28,29,32,33,40}` single directory, default scope and (added, §1.2) access scope; U2b distinct variant M = 1000; U3 replay bypass + checked-path contrast. Cluster: `k ∈ {0,8,16,28,29,32,33}` × M = 20,000 + 28same; CLI boundary k ∈ {28,29,32,33}; step 7 restart; step 7b `MAX_ENTRIES = 16` NameNode, k ∈ {12,13}. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 (first agent); re-audit by the rerun agent: **agrees, no further amendment** (§1.2). |

### 1.1 Design audit (first agent, 13:26 EST; re-checked by the rerun agent, §1.2)

| Group | Check | Rating | Note (section checked) |
|---|---|---|---|
| A | constrained quantity is memory or disk bytes | Met | A2/B1: entries per scope of the stored ACL, packed one `int` each in `AclFeature.entries` (4 B/entry, `align8(16+4n)` per array); edit-log and fsimage records carry the same entries. A count with a derivable byte size. |
| A | knob varied, ≥ 3 values incl. default — or another approach | Partly → Met after amendment | `MAX_ENTRIES` is a compile-time constant (A1); the design varies the workload `k` (B2b, B3b) and offered one optional patched value (16). Amended: the constant is run at 32 / 16 / 8 in the unit tier and 32 / 16 in the cluster tier. |
| A | real resource measured, not only the counter | Met | Unit: `getEntriesSize()` is the length of the stored array itself; cluster: `GC.class_histogram` `[I` and `AclFeature` rows, `jstat` OU, edits (`oev`) and fsimage (`oiv`, size). |
| A | usage driven to the limit and past it | Met | `k` up to 40 (result 44) on the client path; the stored size at the limit is exactly 32. |
| B | each step says what it establishes | Met | B2g/B3g rows; B2h/B3h controls (accepted k as positive control, 28same dedup, access twin, acls-enabled gate). |
| B | prediction stated in numbers | Met | B2f per-k sizes, messages and throw sites; B3f Δ instances, Δ `[I` bytes, record counts. |
| B | every plausible outcome has a conclusions row | Met | Accepted > 32, 29–32 accepted (post-check missing), rejection after allocation, dedup collapse, positive control flat, boundary not following the constant, replay checked. |
| B | confirmation needs ceiling-follows-knob and direct disallow evidence | Partly → Met after amendment | Disallow evidence: exception message + throw site (B2d) and HTTP/CLI error (B3d). Ceiling-follows-knob was only the optional 16 build; made part of the run (B2b, B3b, step 7b). |
| B | alternatives and controls | Met | B2h/B3h. |
| C | human can follow from intro and B1 | Met | Estimate row + B1. |
| C | AI can run without re-deriving | Partly → Met after amendment | `getUniqueAclFeatures().size()` does not exist (`ReferenceCountMap.java:95` is `getUniqueElementsSize()`); amended in B2d. |
| C | exact values, commands, observables, stop conditions | Partly → Met after amendment | (i) 28same with `jj = 0` duplicates `/acl/k28/d0`'s ACL and would dedup to 0 new instances against the +1 predicted (amended to `jj = 32767`, B3c); (ii) the fsimage relation needs a size per phase, not only baseline + final (amended, B3d). |
| D | harness and prerequisites listed | Met | Test class and driver specified; distribution built on `pc82` (environment.md §3). B2a `install` would overwrite the shared `~/.m2` artifacts — amended to offline `test` in a copy. |
| D | workload arithmetic reaches the limit | Met | k = 29..40 exceed 32 after transformation; cluster M = 20,000 gives 1.28–2.88 MB of `[I` per accepted phase in a 1 GiB heap; < 1 GB disk; ~300k HTTP calls. |
| D | citations spot-checked | Met | `AclTransformation.java:64` (`MAX_ENTRIES = 32`), `:139`, `:201`, `:271-315` (`checkMaxEntries` call at 292), `:319-331` (323/327, throws at 324/328), `:464`; `FSDirAclOp.java:36-60` (exception before `updateINodeAcl`/`logSetAcl`), `:179-195` (`fromEdits` skips the transformation); `FSDirectory.java:271-277` (`writeLock()` only asserts); `FSNamesystem.java:1815, 1825`. Re-checked by the rerun agent against `systems/hadoop/source` (clean, repo `8bd1dfb31`): all as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Run the constant itself at three values (32/16/8 unit, 32/16 cluster) | Applied — B2b, B2f, B3b, B3e step 7b, B3f, B3g amendments 2026-11-25 (before run 1) | Audit A (≥ 3 knob values) and B (ceiling follows the knob). |
| 2 | Use `getUniqueElementsSize()` | Applied — B2d amendment | The cited method does not exist. |
| 3 | 28same driver: `jj = 32767` | Applied — B3c amendment | With `jj = 0` the shared ACL dedups into `/acl/k28/d0`'s feature; the +1 prediction could not be met for a reason independent of the cap. |
| 4 | fsimage size after every phase | Applied — B3d amendment | Makes the B3f fsimage relation readable. |
| 5 | No `install` into `~/.m2`; offline `test` in a per-case copy; prebuilt distribution | Applied — B2a, B3a amendments | Shared-build safety (environment.md); same source. |
| 6 | Add a stage-3 note that the cap is per inode only (total ACL heap grows with inode count) | Left for stage 3 (already stated in A2) | Not needed for the run. |
| 7 (rerun) | B2f's access-scope bullet ("U2 `getEntriesSize()` for accepted access-only ACLs = `k + 1`") had no instrument in the harness | Applied in the harness only (U2a arm, §1.2); file unchanged | An unobserved prediction is a gap; the arm adds a reading without changing any row. |
| 8 (rerun) | The access-scope control runs `merge` only, not `replace` | Left as is | `replaceAclEntries` with an access-only spec of named users replaces the whole access scope and drops the base entries, so it fails on "the user, group and other entries are required", not on the count; B2b names the access sweep only as the twin of the merge path. |

**Agreement criteria** — not applicable (§5.2: no run 2).

### 1.2 Re-audit by the rerun agent (2026-11-25, 16:02–16:06 EST, before any reading)

- **Freeze kept.** File and block hashes re-computed and identical (table above). The first agent's amendments are all reading-independent (made before its own run 1) and sound; I agree with each and made none.
- **Checked critically:** (a) B2f's `k + 4` holds for `replaceAclEntries` with a default-only spec: the access scope is not dirty, its entries are copied, then `copyDefaultsIfNeeded` (+3) and `calculateMasks` (+1) run — the counterpart of order 32's "replace keeps the default scope" lesson. (b) `UNIQUE_ACL_FEATURES` is static and shared by all tests in the surefire JVM: the harness reads it as before/after deltas (order 32 lesson). (c) U2b's distinct encoding (`i < 4`, 8^4 = 4096 > 1000) never equals U2's all-`r-x` spec (that would need j = 2925). (d) `createAclFeature` stores no access entries for a minimal access ACL, so the default-only `getEntriesSize()` is `k + 4`. (e) MiniDFSCluster with 0 DataNodes (order 32: replication 0) matters only for file creation; this harness only makes directories. (f) Edit retention: ~240k transactions < `dfs.namenode.num.extra.edits.retained` default 1,000,000, so per-phase `saveNamespace` cannot purge the `OP_SET_ACL` segments before step 5. (g) oev (`ENTRY/SCOPE`, `FSEditLogOp.java:5552-5562`) and oiv (`acls/acl`, `directory/parent/child`, `PBImageXmlWriter.java:165-166, 256-259, 567-571`) tags match the counting scripts. (h) Daemons start with `hdfs --daemon` (SSH to localhost fails) and the 16 jar is made by `package`, not `install` (order 32 lessons).
- **Harness changes (before any reading, no change to the case file):**
  1. `TestAclMaxEntriesProbe.java`: new **U2a** loop, access-scope `k ∈ {8,16,28,29,32,33,40}` on `/u2a/k<k>` through `DistributedFileSystem.modifyAclEntries` — the instrument for B2f's access bullet (`getEntriesSize() = k + 1`).
  2. `unit-run.sh`: the `mvn test` steps use `try` (log rc, continue) instead of `run` (stop), so a test error still leaves the surefire output to read; surefire counts decide (environment.md §3).
  3. `unit_check.py`: accepts the `checkMaxEntries` throw-frame line 327–329 (default) / 323–325 (access) and prints the line seen, instead of requiring 328/324 exactly. The line seen was 328 / 324 in every reading.
- The first agent's harness is otherwise used as written (cluster script, driver with the `jj = 32767` amendment, histogram/oev/oiv parsers); its original copy is kept at `run1/attempt1-interrupted/node/harness/`.

## 2. Environment

| Field | Run 1 (rerun, 2026-11-25) |
|---|---|
| Date | 2026-11-25, 14:04–14:48 MST on the node (16:04–16:48 EST session clock; daemon logs in UTC = MST + 7 h) |
| Node | `pc82` (`node1.jason92-326665`), 40 cores, 125 GiB RAM; node lock `/mydata/s4/NODE-LOCK` held from 14:04:51 MST |
| OS and kernel | Ubuntu 22.04.2 LTS, `5.15.0-203-generic` |
| JDK | OpenJDK `1.8.0_514` (`/usr/lib/jvm/java-8-openjdk-amd64`) for build, unit and daemons |
| Build tool | Maven 3.6.3, offline (`-o`) against the `~/.m2` 3.4.2 artifacts (nothing installed); distribution `/mydata/jingsong-s4/hadoop-base/hadoop-dist/target/hadoop-3.4.2` (built 2026-11-24), copied to `<run>/hadoop` |
| Local source copy | `copy-source.sh <run>/src` at 14:06 MST from `systems/hadoop/source` at repo `8bd1dfb31` (tag `rel/release-3.4.2`; the repository source clean) — `run1/unit/setup.log` |
| Patched jar (16) | `hadoop-hdfs-3.4.2.jar` from `<run>/src` with line 64 set to 16 (`mvn -o package -DskipTests`), copied to `<run>/jar16/`; `javap -constants`: `MAX_ENTRIES = 16` (`run1/unit/unit-run.log`, 14:09:03) |
| Case-file commit / harness commit | `cd9e1cded` (+ amendments, frozen sha256 `000fe14e…`) / not committed (outside the repo) |
| Storage | Unit: MiniDFSCluster under the copy's `target/test/data` (deleted after). Cluster: `<run>/cluster/{name,data,tmp,logs,pids}` on local `/mydata`; NameNode `-Xms1g -Xmx1g` (from the process arguments, `cluster-run.log`) |
| Full logs | `run1/unit/`, `run1/cluster/` here; node copy `<run>/unit/`, `<run>/cluster/` (small files only after cleanup, §9) |

`<run>` = `/mydata/jingsong-s4/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2-run1`.

## 3. Runbook defects and deviations

| # | Run | Step | Problem | Fix | Decision (date) | Case-file change |
|---|---|---|---|---|---|---|
| D0 | first agent, before any run | B2c (U3) | `FSDirectory.writeLock()` takes no lock in 3.4.2 (it only asserts) | Take `FSNamesystem.writeLock()` | 2026-11-25 13:27 EST, before any reading; predictions unchanged | B2c amendment (inside the frozen sha256 `000fe14e…`) |
| D1 | first agent's run 1 | whole case | **Owner stop.** The owner stopped all work at ~11:50 MST (13:50 EST) on 2026-11-25; the orchestrator killed the first agent's processes and removed the node lock. The first agent had finished a unit run (outputs never read) and was in the cluster tier's bulk phases (k = 32). Nothing ran on `pc82` for this case from ~13:50 to 16:04 EST. | Fresh agent: run data moved aside unread to `<run>/attempt1-interrupted/` on the node (NameNode/DataNode dirs, histograms, source and distribution copies deleted; logs gzipped) and `run1/attempt1-interrupted/` here; both tiers re-run from the start from a fresh `copy-source.sh` copy, a fresh distribution copy and a freshly formatted NameNode. | 2026-11-25 16:04 EST. The interrupted attempt is not evidence and is not cited below. | none |
| D2 | rerun, before reading | harness | Three harness changes (§1.2: U2a arm, `try` for `mvn test`, throw-line tolerance in the checker) | Applied before the rerun started | 2026-11-25 16:05 EST | none |
| D3 | rerun, cluster attempt 1 | B3e step 7 (restart) | Harness timing bug: `hdfs dfsadmin -safemode wait` ran 2 s after `hdfs --daemon start namenode`, before the RPC port was open ("Connection refused", rc 255), and the script stopped with the NameNode and DataNode up (14:26:57 MST). Steps 1–6 had completed. Not a defect of the case file's runbook. | Daemons stopped; `cluster-run.sh` gets `nnwait` (retry `safemode wait` every 2 s up to 120 s) at all three waits; the cluster tier restarted from its beginning (fresh format, distribution copy verified unchanged, sha256 `63a3d162…` = base) at 14:27:51 MST. Attempt-1 logs kept at `run1/cluster-attempt1/`, not evidence. | 2026-11-25 16:27 EST | none (harness only) |

## 4. Run 1

**Scope:** both tiers, all values in §1. **Command logs:** `run1/unit/unit-run.log`, `run1/cluster/cluster-run.log`.

### 4.1 Readings

**Unit tier** (14:06:39–14:09:48 MST; surefire: arm 32 `Tests run: 3, Failures: 0, Errors: 0`; arms 16 and 8 `Tests run: 1, Failures: 0, Errors: 0` — `run1/unit/summary-max*.txt`; 307 `READING` lines in `run1/unit/readings.txt`; checker output `run1/unit/unit-check.txt`)

| Test or assertion | Result | Evidence (file) |
|---|---|---|
| Constant in each arm (reflection) | 32, 16, 8 as intended | `readings.txt` (`READING jvm … MAX_ENTRIES=`) |
| U1, all 280 readings (3 arms × default merge/replace × k = 1..40, + access merge at 32) against the B2f rule | **0 mismatches** | `unit-check.txt` |
| U1 `MAX_ENTRIES = 32`, default, merge and replace | accepted k = 1–28 (default size `k + 4`: 5, 12, 20, 32 at k = 1, 8, 16, 28); k = 29–32 rejected from `buildAndValidateAcl:292` ("has 33 … 36 default entries, which exceeds maximum of 32."); k = 33–40 rejected from `ValidatedAclSpec.<init>:464` ("has k default entries"); throw frame `checkMaxEntries:328` | `readings.txt`, `unit-check.txt` |
| U1 `MAX_ENTRIES = 16`, merge and replace | accepted k = 1–12 (size 16 at 12); 13–16 post-check ("has 17 default entries, which exceeds maximum of 16." at 13); 17–40 pre-check | `unit-check.txt` |
| U1 `MAX_ENTRIES = 8`, merge and replace | accepted k = 1–4 (size 8 at 4); 5–8 post-check ("has 9 default entries, which exceeds maximum of 8." at 5); 9–40 pre-check | `unit-check.txt` |
| U1 access control (32, merge) | accepted 1–28 (access size `k + 4`); 29–32 post-check, 33–40 pre-check, "access entries", frame `checkMaxEntries:324` | `unit-check.txt` |
| U2 default, single dir, k = 8 / 16 / 28 | accepted; `getEntriesSize()` 12 / 20 / 32; `getAclStatus` entries 12 / 20 / 32; int[] 64 / 96 / 144 B; unique `AclFeature`s +1 each (0→1→2→3) | `readings.txt` (`READING U2 k=`) |
| U2 default, k = 29 / 32 / 33 / 40 | rejected, `AclException` "has 33 / 36 / 33 / 40 default entries, which exceeds maximum of 32. Path: /u2/k…" from `FSDirAclOp.modifyAclEntries(FSDirAclOp.java:55)`; feature null, `getAclStatus` 0 entries, unique count unchanged (3→3) | `readings.txt` |
| U2a access, single dir (harness addition) | k = 8 / 16 / 28 accepted, `getEntriesSize()` 9 / 17 / 29 (= `k + 1`); k = 29 / 32 / 33 / 40 rejected "has 33 / 36 / 33 / 40 access entries", feature null, unique count unchanged (6→6) | `readings.txt` (`READING U2a`) |
| U2b distinct, M = 1000 | k = 8 / 16 / 28: 1000 accepted, unique Δ +1000 each, 1000 dirs with feature, Σ entries 12,000 / 20,000 / 32,000; k = 29 / 32 / 33 / 40: 1000 rejected each, unique Δ 0, 0 dirs with feature. Heap-used Δ (after `System.gc()` ×3): −9.47 MB, +0.23 MB, −2.77 MB (accepted) and +0.48 MB, +5 KB, +3 KB, +5 KB (rejected) — noise | `readings.txt` (`READING U2b`) |
| U3 replay (`fromEdits = true`), 44 default entries | accepted; `getEntriesSize() = 44`, int[] 192 B; `getAclStatus` 44 entries | `readings.txt` (`READING U3 `) |
| U3c same list, `fromEdits = false` | rejected from `ValidatedAclSpec.<init>:464` → `checkMaxEntries:328`, "has 44 default entries"; feature null | `readings.txt` (`READING U3c`) |

**Cluster tier** (attempt 2, 14:27:51–14:45:04 MST; attempt 1 stopped at step 7, §3 D3, not evidence). M = 20,000 directories per phase; Δ = ACL phase minus mkdir phase of the same k, each read after `GC.class_histogram` (full GC). Raw: `run1/cluster/phases.txt`, deltas `run1/cluster/cluster-check.txt`, histograms `run1/cluster/histo-*.txt.gz`, edits `run1/cluster/oev-count.txt` and `edits-segments.txt`, fsimage `run1/cluster/oiv-count.txt`, command log `run1/cluster/cluster-run.log`.

| k | Driver codes (`drive-k*-acl.out`) | Δ `AclFeature` inst. | Δ `[I` bytes | Δ histogram total / Δ OU | `OP_SET_ACL` records / entries per record (default) | ACL-phase edit segment | Δ fsimage (per dir) | `oiv` ACL entries per dir |
|---|---|---|---|---|---|---|---|---|
| 0 | (mkdir only: 20,000 × 200) | — | — | — | 0 | — | — | 0 (20,000 dirs) |
| 8 | 20,000 × 200 | **+20,000** | +1,300,008 | +3.14 MB / +3,063 kB | 20,000 / 15 (12) | 3,728,932 B | +1,040,000 B (52.0) | 12 (all 20,000) |
| 16 | 20,000 × 200 | **+20,000** | +1,936,480 | +3.83 MB / +3,738 kB | 20,000 / 23 (20) | 5,788,932 B | +1,700,000 B (85.0) | 20 |
| 28 | 20,000 × 200 | **+20,000** | +2,890,264 | +4.93 MB / +4,814 kB | 20,000 / 35 (32) | 8,908,932 B | +2,720,000 B (136.0) | 32 |
| 29 | 20,000 × 403, `AclException` "ACL has 33 default entries, which exceeds maximum of 32. Path: /acl/k29/…" | **0** | +10,064 | +0.22 MB / +217 kB | 0 | 42 B (segment markers only) | **0** | 0 |
| 32 | 20,000 × 403, "has 36 default entries" | **0** | +8,712 | +0.16 MB / +159 kB | 0 | 42 B | **0** | 0 |
| 33 | 20,000 × 403, "has 33 default entries" | **0** | +17,096 | +0.17 MB / +163 kB | 0 | 42 B | **0** | 0 |
| 28same | 20,000 × 200 | **+1** | +1,536 | +0.63 MB / +612 kB (Δ `Feature[]` +20,000) | 20,000 / 35 (32) | 8,988,932 B | +2,720,000 B (136.0) | 32 |

- Slope Δ`[I`(28) − Δ`[I`(8) = **1,590,256 B** (predicted ≈ 20,000 × 4 × 20 = 1.6 MB). Δ `[Lorg.apache.hadoop.hdfs.server.namenode.INode$Feature;` = +20,000 in every accepted phase (including 28same), 0 in every rejected phase. Edit-log opcodes over all 16 finalized segments: `OP_MKDIR` 160,014, `OP_SET_ACL` 80,001 (= 4 × 20,000 + `/b/k28`).
- Setup checks: NameNode log "ACLs enabled? true" (21:27:53 UTC); NameNode JVM `-Xms1g -Xmx1g` (`cluster-run.log`).

| Step | Reading | Evidence |
|---|---|---|
| 2 CLI boundary, `MAX_ENTRIES = 32` | k = 28: `setfacl` rc 0, `getfacl` 32 `default:` lines; k = 29 / 32 / 33: rc 1, "setfacl: Invalid ACL: ACL has 33 / 36 / 33 default entries, which exceeds maximum of 32. Path: /b/k29 / k32 / k33", 0 `default:` lines | `setfacl_b-k*.err`, `getfacl_b-k*.txt`, `cluster-run.log` (BOUNDARY) |
| 7 restart (stock jar) | `getfacl /b/k28` 32 `default:` lines | `getfacl-restart-b-k28.txt` |
| 7b NameNode on the 16 jar (sha256 `57f010ce…` vs stock `63a3d162…`) | restart succeeded (safe mode OFF); `getfacl /b/k28` still **32** `default:` lines (loaded unchecked); `/b16/k12` rc 0 with **16** `default:` lines; `/b16/k13` rc 1, "setfacl: Invalid ACL: ACL has 17 default entries, which exceeds maximum of 16. Path: /b16/k13"; stock jar restored (`63a3d162…`) | `getfacl-max16-b-k28.txt`, `getfacl_b16-k12.txt`, `setfacl_b16-k13.err`, `cluster-run.log` |
| Cleanup | "left: 0 daemons" (14:45:04 MST); re-checked by `ps` after cleanup: none | `cluster-run.log`, §9 |

### 4.2 Conclusion and logic

**Unit tier**

1. **Validity.** The limit was reached and passed: k up to 40 (results up to 44) in every arm [observed: `run1/unit/readings.txt`]. The constant was 32 / 16 / 8 in the three arms [observed: `readings.txt`, `READING jvm … MAX_ENTRIES=`]. ACLs enabled in the MiniDFSCluster [observed: `readings.txt`, `cluster up aclsEnabled=true`]. Surefire: 3 + 1 + 1 tests, 0 failures, 0 errors [observed: `summary-max*.txt`]. Valid.
2. **Readings.** Nothing unusual in the mechanism readings: 280 U1 readings, 0 mismatches [observed: `unit-check.txt`]. The U2b heap-used deltas are noise (−9.5 MB to +0.5 MB, sign changes) [observed: `readings.txt`]; B2f flagged them as "coarse, may be lost in noise — supporting only".
3. **Matched row.** B2g "Table B2f reproduced (accepted ≤ 28, stored size `k + 4` ≤ 32; rejected ≥ 29 with no `AclFeature`) → Claim confirmed at the mechanism level": accepted k ≤ 28 with default size `k + 4` (32 at 28) in merge and replace; k = 29–32 rejected from `buildAndValidateAcl:292` with "has k+4 default entries", k ≥ 33 from `ValidatedAclSpec.<init>:464` [observed: `unit-check.txt`]; through the RPC path `getEntriesSize()` 12 / 20 / 32, int[] 64 / 96 / 144 B, and for rejected k no feature and no new unique `AclFeature` [observed: `readings.txt` U2]; distinct variant +1000 per accepted k, 0 per rejected k [observed: U2b]. Also matched: "U3 shows 44 entries → expected: replay bypass" [observed: U3 `entriesSize=44`], and the amended "`MAX_ENTRIES` arm boundary" rows in the expected direction (16: last accepted 12, 13 rejected "has 17"; 8: 4 / 5 "has 9") [observed: `unit-check.txt`].
4. **Excluded rows.** "Accepted with size > 32": no accepted reading above 32 (max 32 at k = 28) [observed]. "k = 29..32 accepted": all rejected [observed]. "Rejected k leaves an `AclFeature` / raises the unique count": feature null and unique count unchanged for every rejected k in U2, U2a, U2b [observed]. "Unique rises by 1 instead of M": +1000 [observed]. "U3 throws at line 327": U3 accepted [observed]. "Boundary does not move with the constant": moved to 12 and 4 [observed].
5. **Observed vs. inferred.** The int[] byte sizes are computed from `getEntriesSize()` with `align8(16 + 4n)` [inferred: 64-bit JVM with compressed oops, as B2d states]; the conclusion does not depend on them (the entry counts are exact).
6. **Deviations and gaps.** U2a (access, single directory) is a harness addition (§1.2); its readings match the B2f access bullet (`k + 1` = 9 / 17 / 29). Heap-used Δ not usable (noise; supporting only by design).
7. **Core question.** Line 327 caps the stored default ACL: the stored entry count follows `k + 4` up to exactly the constant and never above it, at three values of the constant (32 / 16 / 8, parts 3–4); the disallow branch fired with its own message and throw site, and a refused request leaves no `AclFeature` (parts 3–4). The only path that stored more than 32 was the unchecked replay path (U3, 44 entries), the bypass the file predicted.

**Conclusion (one line):** B2g "Table B2f reproduced" — **confirmed** (caps; replay bypass as recorded).

**Cluster tier**

1. **Validity.** The limit was reached and passed on the real client paths (WebHDFS `MODIFYACLENTRIES` and `hdfs dfs -setfacl`) with k = 29, 32, 33 [observed: `drive-k*-acl.out`, `setfacl_b-k*.err`]. Hold-fixed settings: ACLs enabled ("ACLs enabled? true"), NameNode `-Xms1g -Xmx1g`, one NameNode + one DataNode, fresh format [observed: `cluster-run.log`]. Every phase had 20,000 × 200 for mkdir [observed: `drive-k*-mkdir.out`]. Valid.
2. **Readings.** Rejected phases still grow the whole heap histogram by 0.16–0.22 MB and `[I` by 9–17 kB [observed: `cluster-check.txt`]; this is 20–30× below the smallest accepted phase (3.14 MB) and has no `AclFeature`, `Feature[]`, edit or fsimage component [observed], so it is request-handling residue (RPC/HTTP/audit objects), not stored ACL. The accepted phases' Δ histogram total exceeds Δ`[I` + M × 80 B by 0.24–0.44 MB [inferred: `ConcurrentHashMap` table resizes in `UNIQUE_ACL_FEATURES` and similar k-independent objects]; B3f states this relation as "≈". 28same Δ`[I` is +1,536 B against "≈ +144 B": within the rejected phases' `[I` noise (8.7–17.1 kB) [observed].
3. **Matched row.** B3g "Table B3f reproduced → Claim confirmed: the NameNode's stored ACL (heap, edits, fsimage) is capped at 32 per scope": driver codes as B3f (200 for 8 / 16 / 28 / 28same, 20,000 non-2xx with the predicted messages for 29 / 32 / 33); Δ `AclFeature` +20,000 / +20,000 / +20,000 / 0 / 0 / 0 / +1; Δ`[I` 1.30 / 1.94 / 2.89 MB (predicted ≈ 1.28 / 1.92 / 2.88 MB) and ≈ 0 for rejected k; `OP_SET_ACL` 20,000 / 15, 20,000 / 23, 20,000 / 35, 0, 0, 0, 20,000 / 35; fsimage ACL entries per dir 12 / 20 / 32 / 0 / 0 / 0 / 32; CLI k = 28 rc 0 with 32 `default:` lines, k = 29 / 32 / 33 non-zero with "Invalid ACL: ACL has N default entries, which exceeds maximum of 32. Path: /b/k.." [observed: files in §4.1]. Also matched: "28same moves +1 AclFeature while 28 moves +M → the measured object is the per-distinct-ACL feature"; "MAX_ENTRIES=16 build: k=12 accepted, k=13 rejected → boundary follows the constant"; "MAX_ENTRIES=16 restart loads `/b/k28` with 32 default entries → expected load-path bypass" [observed]. Slope 1,590,256 B vs ≈ 1.6 MB; fsimage +1.04 / +1.70 / +2.72 MB for accepted k (k = 28 within the predicted 2.6–2.8 MB), exactly 0 for rejected k [observed: `cluster-check.txt`].
4. **Excluded rows.** "Any k ≥ 29 accepted, or `getfacl` > 32 default lines": 0 accepted, max 32 lines [observed]. "Rejected k shows Δ AclFeature or Δ`[I` near the accepted slope": Δ AclFeature 0, Δ`[I` ≤ 17 kB vs ≥ 1.3 MB [observed]. "Accepted k shows Δ AclFeature ≈ +1 instead of +M": +20,000 [observed]. "Positive control did not move": heap, edits and fsimage moved for 8 / 16 / 28 [observed]. "Δ`[I` noisy but AclFeature counts exact": the counts are exact and also used; `[I` is not noisy at the accepted scale (not needed as a fallback). "16 build: boundary not at 12/13": it is at 12/13 [observed]. "16 restart fails or drops `/b/k28`'s ACL": restart succeeded with 32 lines [observed].
5. **Observed vs. inferred.** (i) The cause of the 0.16–0.22 MB residue in rejected phases (part 2) is inferred; the conclusion does not depend on it because every ACL-specific row (`AclFeature`, `Feature[]`, `[I` scale, `OP_SET_ACL`, fsimage) is 0. (ii) The accepted-phase excess over Δ`[I` + M × 80 B is inferred; B3f's relation is approximate and the matched row rests on counts.
6. **Deviations and gaps.** Cluster attempt 1 stopped at step 7 on a harness timing bug and the tier was restarted from its beginning (§3 D3). `du -b name/current` per phase mixes edits with the fsimages saved by the B3d amendment; edit growth is read from the per-phase segment sizes and `oev` instead (`edits-segments.txt`). No other gap.
7. **Core question.** Usage followed the constraint: the stored per-inode ACL in NameNode heap (`AclFeature` + its `int[]`), the edit log and the fsimage grow with k up to the stored size 32 and stop growing — exactly zero bytes of ACL heap, edit records and fsimage — for every request that would exceed it (parts 3–4); the boundary moved with the constant on a real NameNode (16: 12 accepted, 13 rejected) and the disallow branch's message reached the client. The cap is per inode and per request: total ACL heap, edits and fsimage keep growing with the number of directories carrying ACLs, and the load path does not re-check (a 32-entry ACL loads under a 16 limit).

**Conclusion (one line):** B3g "Table B3f reproduced" — **confirmed** (caps; load-path bypass as recorded).

## 5. Self-check of run 1 — AI

### 5.1 Check of run 1's conclusion

Re-opened after writing §4.2 (2026-11-25 ~16:45 EST): `run1/unit/readings.txt`, `unit-check.txt`, `summary-max*.txt`, `run1/cluster/phases.txt`, `cluster-check.txt`, `oev-count.txt`, `oiv-count.txt`, `edits-segments.txt`, `drive-k*-acl.out`, `setfacl_b*-k*.err`, `getfacl*.txt`, `cluster-run.log`.

| Part | Holds? | Note (file re-read) |
|---|---|---|
| 1. Validity | yes | Unit: `MAX_ENTRIES=32/16/8` lines and `aclsEnabled=true` present; summaries 0 failures/errors. Cluster: "ACLs enabled? true", `-Xms1g -Xmx1g`, 20,000 × 200 in every mkdir `.out`. |
| 2. Readings | yes | Rejected phases' Δ total 222,360 / 163,104 / 167,048 B and Δ`[I` 10,064 / 8,712 / 17,096 B in `cluster-check.txt`; Δ `AclFeature` 0 and Δ `Feature[]` 0 in the same rows. |
| 3. Matched row | yes | Each B3f column checked against `cluster-check.txt`, `oev-count.txt` (15/23/35 entries, 12/20/32 default), `oiv-count.txt` (12/20/32/0/0/0/32), driver `.out` (`{200: 20000}` / `{403: 20000}`), CLI `.err` texts. Unit: `unit-check.txt` 0 mismatches and the per-arm ranges. |
| 4. Excluded rows | yes | Every B2g and B3g row addressed in §4.2 part 4 (unit: 6 rows; cluster: 7 rows). |
| 5. Observed vs. inferred | yes | The two inferred statements are about residue sizes, not about any ACL-specific counter; removing them leaves the matched rows unchanged. |
| 6. Deviations and gaps | yes | D1–D3 recorded; the restarted cluster tier is complete (steps 1–7b, "done"). |
| 7. Core question | yes | Ceiling follows the constant (unit 32/16/8, cluster 32/16) and direct disallow evidence (messages, throw sites, HTTP 403, CLI rc 1) are both present, as audit group B requires. |

### 5.2 Run 2?

**No** — 2026-11-25. The conclusions rest on exact counts (entries per inode, `AclFeature` instances, `OP_SET_ACL` records, fsimage entries), each observed directly; the two tiers agree, the result confirms the case's own claim and the bypasses it predicted, and no self-check part is unsettled.

## 6. Run 2 — not done

## 8. Verdict — AI

**Stage-3 estimate:** positive. **Outcome class:** **true positive** (positive, caps) — both tiers Confirmed, effect `caps` (with the replay/load bypass the file itself recorded).

**Claim tested (B1):** through the normal client path the NameNode stores an ACL only if each scope has at most 32 entries: for a fresh directory and `k` named default users the stored default ACL has `k + 4` entries; `k ≤ 28` is accepted and allocates exactly one `AclFeature` with `k + 4` ints (heap, edits, fsimage about 4 B per entry), every `k ≥ 29` is rejected with no heap, edit-log or fsimage growth for that inode.

| Tier | Verdict (B2g / B3g row) | Effect on the constraint | Basis | Date |
|---|---|---|---|---|
| Unit | **Confirmed** — "Table B2f reproduced"; boundary moved with the constant (32 → 28/29, 16 → 12/13, 8 → 4/5); replay bypass (U3, 44 entries) as predicted | caps (bypass on edit-log replay, as recorded in A3.7) | run 1 + self-check | 2026-11-25 |
| Cluster | **Confirmed** — "Table B3f reproduced"; 28same +1 `AclFeature`; 16 NameNode boundary 12/13; load path keeps a 32-entry ACL under a 16 limit, as predicted | caps (per inode and per request; bypass on fsimage/edit load, as recorded) | run 1 + self-check | 2026-11-25 |

**Deciding numbers:** cluster Δ `AclFeature` +20,000 for k = 8/16/28 and 0 for k = 29/32/33 (each 20,000 × HTTP 403 "has 33/36/33 default entries"); Δ`[I` 1.30/1.94/2.89 MB vs ≤ 17 kB; `OP_SET_ACL` 20,000 per accepted k, 0 per rejected k; fsimage +1.04/+1.70/+2.72 MB vs 0; 16-limit NameNode: k = 12 stored 16, k = 13 refused "has 17 … maximum of 16".

**Feedback filed:** `case-amended.md` section D filled (outside the repo; the frozen version is kept as `run1/case-frozen-000fe14e.md`). Not committed (task: no repo edits).

**Findings for stage 5 / beyond the verdict** (no new bug found):
- The cap is per inode and per request only. In the cluster tier, 20,000 directories with 32-entry default ACLs held 2.89 MB of `int[]` plus 0.48 MB of `AclFeature` and 0.48 MB of `Feature[]` (about 2.0 MB of non-`[I` growth in all, histogram total 4.93 MB per 20,000 directories), appended 8.9 MB of edits and 2.72 MB of fsimage; nothing bounds the number of such inodes (A2). Memory holders worth an OOM look: `AclStorage.UNIQUE_ACL_FEATURES` (one entry per distinct ACL, grows without limit) and the per-inode `Feature[]` slot; the `OP_SET_ACL` edit record stores names as strings (≈ 445 B per 35-entry record here vs 136 B per inode in the fsimage).
- Load-path bypass confirmed at runtime: a NameNode whose limit is lower than the stored ACL (16 vs 32) loads it unchanged; with a hand-crafted edit log the replay path stores any count (unit U3: 44).
- Rejected requests are cheap and leave nothing behind (no edit record, 42-byte edit segments for the whole rejected phase).

## 9. What stays on the node

`pc82:/mydata/jingsong-s4/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2-run1/` (14 MB): `harness/`, `unit/` (logs, surefire outputs), `cluster/` (logs gzipped, phases, counts, driver outputs, `histo-*.txt.gz`), `cluster-attempt1/` (logs of the cluster attempt stopped at step 7, not evidence), `attempt1-interrupted/` (the first agent's logs, gzipped, unread, not evidence), `cluster-nohup.out`. Deleted: source copy, distribution copy, 16 jar, NameNode/DataNode dirs, `oev`/`oiv` dumps, plain histograms. No process runs (checked with `ps` and `ss` at the end, 14:47 MST); node lock released 14:47:58 MST.
