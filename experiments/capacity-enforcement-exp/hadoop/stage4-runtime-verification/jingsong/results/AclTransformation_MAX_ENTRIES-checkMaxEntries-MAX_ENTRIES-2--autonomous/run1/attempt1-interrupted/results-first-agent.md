# AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous — stage-4 results  <!-- file: results/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous.md -->

> **Case:** [`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous`](../../../stage3-ai-deep-read/jingsong/cases/AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous.md) (queue order 33; `AclTransformation.java:327`, the default-scope half of `checkMaxEntries`)
>
> **Status:** audited and frozen (2026-11-25 13:26 EST / 18:26 UTC); run 1 pending
>
> **Outcome class:** (filled when both tiers are filed)
>
> **Agent:** autonomous. "§9a" below means B2f/B2g (unit) and B3f/B3g (cluster); "§9b–§9e" means B2a–B2e / B3a–B3e; the feedback section is section D.

Written outside the repository (`~/writeup-hadoop/out/o33/`); paths below are relative to that folder. The amended case file is `case-amended.md`; the harness is `harness/`; run evidence is `run1/`. The stage-3 copy in this folder (`AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.md`, named without `-2`) differs from the repository file only in its heading line (checked with `diff`); the repository file is the one audited.

## 1. Before run 1 — design audit and freeze

| Field | Content |
|---|---|
| **Case-file version** | Repository commit `cd9e1cded` (repo HEAD `8bd1dfb31`), filed sha256 `cc052f280dd9246167d8d2376df2931da9a919ce9eae12fe2bbfed20c112cfd8`. After the audit's amendments (all dated 2026-11-25, both tiers, written before any reading): sha256 `21b0604f9688561666bba6224aae17985c6d5aaedf26a48635286aa2ba1ec2d7` (13:26 EST); one more pre-run amendment to B2c (U3 lock, §3 defect 1, 13:27 EST, no reading yet) gives the frozen file sha256 **`000fe14e078622f6271e5786d69f1c6a1fbdd653b8ca146e991ef9c8a8b0a8fc`** (`run1/freeze-hashes-2.txt`). Frozen blocks, identical in both hashes (first 16 hex of sha256, `harness/freeze-hashes.sh`, `run1/freeze-hashes.txt`): B2f `6b81e4ee2977f3bc`, B2g `cf6956b43fc102cd`, B3f `6494a5d45eff542d`, B3g `f90c411a7896a081`. Frozen 2026-11-25 13:26 EST (18:26 UTC), before the node held any run data for this case. |
| **Harness** | `harness/` (outside the repo; not committed — the task forbids repo edits). Destination if adopted: `hadoop/stage4-runtime-verification/jingsong/harness/<stem>/`. |
| **Tiers and values** | Unit: U1 `k = 1..40` default scope (merge and replace) at `MAX_ENTRIES` 32, 16, 8 (amendment); access-scope control `k = 1..40`; U2 `k ∈ {8,16,28,29,32,33,40}` single directory + distinct variant M = 1000; U3 replay bypass. Cluster: `k ∈ {0,8,16,28,29,32,33}` × M = 20,000 + 28same; CLI boundary k ∈ {28,29,32,33}; step 7 restart; step 7b `MAX_ENTRIES = 16` NameNode, k ∈ {12,13}. |
| **Audit bottom line** | **Ready after amendments** — 2026-11-25 |

### 1.1 Design audit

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
| C | AI can run without re-deriving | Partly | `getUniqueAclFeatures().size()` does not exist (`ReferenceCountMap.java:95` is `getUniqueElementsSize()`); amended in B2d. |
| C | exact values, commands, observables, stop conditions | Partly → Met after amendment | (i) 28same with `jj = 0` duplicates `/acl/k28/d0`'s ACL and would dedup to 0 new instances against the +1 predicted (amended to `jj = 32767`, B3c); (ii) the fsimage relation needs a size per phase, not only baseline + final (amended, B3d). |
| D | harness and prerequisites listed | Met | Test class and driver specified; distribution built on `pc82` (environment.md §3). B2a `install` would overwrite the shared `~/.m2` artifacts — amended to offline `test` in a copy. |
| D | workload arithmetic reaches the limit | Met | k = 29..40 exceed 32 after transformation; cluster M = 20,000 gives 1.28–2.88 MB of `[I` per accepted phase in a 1 GiB heap; < 1 GB disk; ~300k HTTP calls. |
| D | citations spot-checked | Met | Read in `systems/hadoop/source`: `AclTransformation.java:64` (`MAX_ENTRIES = 32`), `:139`, `:201`, `:271-315` (`checkMaxEntries` at 292), `:319-331` (lines 323/327), `:355-438`, `:462-465`; `FSDirAclOp.java:36-60` (exception before `updateINodeAcl`/`logSetAcl`), `:179-195` (`fromEdits` skips the transformation); `FSEditLogLoader.java:975`; `AclStorage.java:67-68`, `:270-337`, `:381`; `AclFeature.java:38-49`; `FSDirectory.java:271-275, 339, 1822, 1841`. All as cited. |

| # | Recommendation | Applied? | Why |
|---|---|---|---|
| 1 | Run the constant itself at three values (32/16/8 unit, 32/16 cluster) | Applied — B2b, B2f, B3b, B3e step 7b, B3f, B3g amendments 2026-11-25 (before run 1) | Audit A (≥ 3 knob values) and B (ceiling follows the knob). |
| 2 | Use `getUniqueElementsSize()` | Applied — B2d amendment | The cited method does not exist. |
| 3 | 28same driver: `jj = 32767` | Applied — B3c amendment | With `jj = 0` the shared ACL dedups into `/acl/k28/d0`'s feature; the +1 prediction could not be met for a reason independent of the cap. |
| 4 | fsimage size after every phase | Applied — B3d amendment | Makes the B3f fsimage relation readable. |
| 5 | No `install` into `~/.m2`; offline `test` in a per-case copy; prebuilt distribution | Applied — B2a, B3a amendments | Shared-build safety (environment.md); same source. |
| 6 | Add a stage-3 note that the cap is per inode only (total ACL heap grows with inode count) | Left for stage 3 (already stated in A2) | Not needed for the run. |

**Agreement criteria** — not applicable unless §5.2 chooses run 2.
