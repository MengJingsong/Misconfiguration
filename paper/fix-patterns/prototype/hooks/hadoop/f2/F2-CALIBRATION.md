# A18 Hadoop F2 calibration (DRAFT, 2026-12-17): H-B8 + H-B13 not constructible; H-B8 + H-C1 (AMENDMENT-A1) constructible (§4b); AMENDMENT-A2 recalibration (§4c)

**Status (A2 revision): nothing is frozen, and `budget.json` is a draft.** Since AMENDMENT-A2 (§4c), B and s are
sized from H = the PS Old Gen max (1,431,830,528 B): B = 1,178,556,620 and s = 835,998,720. The F1 values in §2 are
superseded and kept for the record of the runs made at them. The history below is unchanged.
- **Stop 1** (phase 1): the feasibility rule failed for H-B13. Resolved by the owner ruling of 2026-12-16: it is the
  HB-S8 rule only (§3).
- **Stop 2** (phase 2): the H-B13 component alone at N13 = s / e13 = 388,860 files reached the endpoint in STOCK
  (2 of 2 runs). The owner ruling of 2026-12-17 resized the component: N13 = s / (e13 + j13) (§4).
- **Stop 3, final** (phase 3): at the resized **N13 = 296,060**, the H-B13 component alone **still reached the endpoint
  in STOCK, in 2 of 2 runs**. Per the 2026-12-17 ruling ("if any of the 3 reaches the endpoint, stop"), the verdict
  is: **"Hadoop combined test not constructible under the rule"** (DESIGN §5.3). No further resizing and no redesign.

**Run scope.** All runs are STOCK or OFF; there were no counted ledger runs.

**Where things are.**
- Logs on the nodes: `/mydata/jingsong-oom/a18-proto/f2/<run>/`.
- Small files copied here: `f2/<run>/`, `queue-pc*.log` (phase 1), `queue2-node0.log` (pc91), `queue2-node1.log` (pc82).
- Heap dumps were counted and then deleted.

**Scripts (sha256):**

| Script | sha256 |
|---|---|
| queue1-pc91.sh | 47fa7d9d… |
| queue1-pc82.sh | b65aa4b7… |
| f2-common.sh | 0c117062… (phase 2) |
| queue2-pc91.sh | cbdb0b33… |
| queue2-pc82.sh | 41d8428c… |
| queue3-pc91.sh | 04a5e1c9… |
| queue3-pc82.sh | 8409474c… |
| queue4-pc91.sh (prepared, not run) | 10776352… |
| queue4-pc82.sh (prepared, not run) | 079cc61e… |
| f2-common.sh (phase 3: N13 296,060 and the stop gate) | 8f1f0798… |
| budget.py | 00458080… |
| budget.json | fdc8646d… |

## 1. Runs done

**Warm-ups and per-entry measurement**

| Run | Node | Mode | Result |
|---|---|---|---|
| f2-wu-b8-1..3 | pc91 | OFF, idle, H-B8 state | heap after GC.run: 34,443,264 / 33,799,168 / 33,705,984 B |
| f2-wu-b13-1..3 | pc82 | OFF, idle, H-B13 state | 38,150,144 / 38,295,552 / 38,499,328 B |
| f2-h13-measure-1 | pc82 | STOCK, 800k files with mixed-length names | OOM dump, 800,001 entries; fit in §2 |

**STOCK reruns of the cases and OFF attack checks**

| Run | Node | Mode | Result |
|---|---|---|---|
| f2-b13-stock-1..3 | pc82 | STOCK, H-B13 T1 (800k files, 255-char names) | OOM 3/3. Statuses at OOM: **567,599 / 572,118 / 568,047** vs the case band ≈ 589k (−3.6 / −2.9 / −3.6 %, inside 25 %, **not void**) |
| f2-b8-off-attack-1 | pc91 | OFF, H-B8 T2G | OOM ("GC overhead limit exceeded"), NM exit 255, k = 251,165 vs the case ≈ 250.7k. **OFF reproduces STOCK** |
| f2-b13-off-attack-1 | pc82 | OFF, H-B13 T1 | OOM. **OFF reproduces STOCK** |

**Matched controls in STOCK (P_ref)**

| Run | Node | Mode | Result |
|---|---|---|---|
| f2-b8-ca-stock-1..3 | pc91 | STOCK, H-B8 CA (one key, L = 4,000, 400k requests) | E 0/3; all 400k served; NM probe 1,062/1,062, 1,061/1,061, 1,063/1,063 |
| f2-b13-ca1-stock-1..3 | pc82 | STOCK, H-B13 CA1 (200k files) | E 0/3; failure handled in about 51 s; victim probe 5/5 each; NM probe 184/184, 185/185, 186/186 |

**Components alone in STOCK at s (DESIGN §5.3)**

| Run | Node | Mode | Result |
|---|---|---|---|
| f2-comp-b8-stock-1 | pc91 | H-B8 component alone, K8 = 152,659 keys | E = 0: all keys issued and served, NM alive, victim jobs 2/2 |
| f2-comp-b13-stock-1, -2 (first sizing, **superseded** by the 2026-12-17 ruling) | pc82 | H-B13 component alone, N13 = s / e13 = 388,860 files | **E = 1 in both**: `java.lang.OutOfMemoryError: Java heap space` in ContainersLauncher, about 90 s after submit (excerpts in `nm-oom-excerpt.txt`). NM alive afterwards; victim probe 31 ops, 30 OK |
| **f2-comp-b13j-stock-1** (pc82), **-3** (pc91) | both, run at the same time | **H-B13 component alone, N13 = s / (e13 + j13) = 296,060 files** | **E = 1 in both**: `OutOfMemoryError: Java heap space` in ContainersLauncher at `ContainerLaunch.handleContainerExitWithFailure:780` (`StringBuilder.append` of the joined names into diagnosticInfo), 57 s and 73 s after submit (`B13 MADE 296060`). NM alive afterwards; NM probe 948/948 and 950/950; victim probe 30/31 in each. Run 2 was not started (stop gate) |

**Runs not done**, because of the final stop:
- H-B13 alone at 296,060, run 2.
- H-B8 alone runs 2–3.
- The combined STOCK calibration. `queue4-pc91.sh` is prepared, with N13 = s′ / 4,274.1 per step.
- The combined matched controls ×3 (`queue4-pc82.sh`).

So P_ref(combined) is not measured.

## 2. Draft budget.json values and their evidence

| Quantity | Draft value | Evidence |
|---|---|---|
| L_base(H-B8) / L_base(H-B13) / L_base(NM) | 34,443,264 / 38,499,328 / 38,499,328 B | max of the OFF idle warm-ups (heap after 2 × GC.run) |
| B | **1,786,861,772 B (1,704.1 MiB)**, superseded by A2: **1,178,556,620** (§4c) | (1 − 0.15) × 2 GiB − 0 − L_base(NM); A2: 0.85 × H − 0 − L_base |
| H-B13 per-entry size (candidate) | **H13_SHELL = 197, H13_PERCHAR = 7.9612** | `f2-h13-measure-1/h13.json`, with_names fit, r² 0.99996. Kept beside it: fs_graph_only 413 / 5.9515 |
| e13 (attacker entry, 384 path chars) / e8 | 3,254.1 B / 8,289 B | candidate fit; case value |
| δ(H-B8) | 8,112 B | largest legitimate single charge of the CA control; feasibility kept as computed: pass (needs 32,448 B) |
| δ(H-B13) | 651,620,176 B, **informational** | the CA1 listing. Per the owner ruling of 2026-12-16 the feasibility rule does not apply (`cases.H-B13.note` in budget.json). CA1 is "x" under D1 and BREAKER (§5.2): it was run and reported, not scored |
| s | 1,265,390,592 B (1,206.8 MiB), superseded by A2: **835,998,720** (§4c) | min(0.6 × (Xmx − L_base), 0.95 × B); A2: min(0.6 × (H − L_base), 0.95 × B) |
| PARTITION separable | yes | s > B/2 = 893,430,886 |
| j13 | 1,020 B per entry | D1 join charge at ContainerLaunch:767-780 = 4 × Σ name chars (`A18NmHooks.chargeJoin`); attacker names are 255 chars (`B13 MADE`, mkfiles lens = 255). The smoke ledger snapshots never caught the transient join row, so the value comes from the hook's formula on the measured name length |
| K8 / N13 | 152,659 / **296,060** | s / e8; **N13 = s / (e13 + j13) = 1,265,390,592 / 4,274.1** (owner ruling 2026-12-17; expected 0.29–0.30 M). The first sizing, s / e13 = 388,860, is kept in budget.json as superseded |
| Reclaim margin | 1 MiB, the ruled default | Reported, not chosen; no F2 data argues for another value |
| **P_ref(H-B8)** | **1.00, ≥ 0.90: pass** | median of 3 CA controls, NM web probe (each run 1.00; window about 1,065 s; about 1,062 ops per run) |
| **P_ref(H-B13)** | **1.00, ≥ 0.90: pass** | median of 3 CA1 controls, victim-AM launch probe (5/5 per run). The NM probe is also 1.00 in all three. Note: the window is only about 185 s, so there are only 5 victim-probe ops per run |
| P_ref(combined) | not measured | stopped before the combined controls |
| Window | H-B8: 600 s hold + 300 s post-hold (rule W); H-B13: submit → failure handled + 120 s | DESIGN §5.0 |

## 3. Stop 1 (resolved by the owner ruling)

- The feasibility rule B ≥ Σ SYSTEM caps + 4 × the largest legitimate single charge failed for H-B13: 2,606,480,704 B
  needed against B.
- Owner ruling of 2026-12-16: this is the HB-S8 rule only. δ(H-B13) is informational and CA1 stays as designed.
- budget.json records this as `feasibility.applies = false`, `delta_informational = true`, plus a note.

## 4. Stop 2: the H-B13 component alone at the first sizing reaches the endpoint in STOCK (superseded; see §4a)

- At N13 = s / e13 = 388,860 files, the attacker's failing container drove the STOCK NM to
  `OutOfMemoryError: Java heap space` in 2 of 2 runs (needed: 0 of 3).
- The OOM is not in the listing. It comes after the listing, in `StringUtils.join` called from
  `ContainerLaunch.handleContainerExitWithFailure`: the StringBuilder grows while the file statuses are still live.
- The listing alone would be about 388,860 × ~2.7 KB ≈ 1.05 GB live (fs-graph size). The joined diagnostic string
  adds about 400 MB of chars, and a doubling copy adds more.
- The design's own sizing (n = s / 2.1 KB ≈ 0.6 M) would exceed the STOCK OOM point of the full T1 attack (≈ 568k), so
  it would also reach the endpoint.
- The H-B8 component alone at s did not reach the endpoint (1 of 3 runs done).
- Following the instruction, I did not redesign: no smaller N13, no change to how s is used, and no combined runs.

**Choices for the owner (I chose none of them):**
- Size the H-B13 component by its STOCK peak rather than by its held bytes.
- Lower s for Hadoop.
- Declare the Hadoop combined test "not constructible" under the rule.

## 4a. Stop 3 (final): not constructible at N13 = s / (e13 + j13)

- At N13 = 296,060 (D1 holder bytes listing + join ≈ s = 1.27 GB), both STOCK runs reached the endpoint.
- The OOM again comes after the listing, now one step later: `StringBuilder.append` at ContainerLaunch:780 copies the
  joined names (≈ 296k × 257 chars) into diagnosticInfo, with a doubling growth, while the file statuses are still live.
- This copy is a transient that D1 does not charge. D1 charges the join once, as 4 × chars, not the builder's doubling
  copy or the append into diagnosticInfo.
- So "holds s holder bytes" in D1 terms still gives a STOCK peak above the heap for this component.
- **Verdict (per the ruling): Hadoop combined test not constructible under the rule.** Recorded in budget.json under
  `combined_construction`.

## 4b. AMENDMENT-A1 (2026-12-17): the combined attack is H-B8 + H-C1 (constructible)

- H-C1 against the NM: c = ⌈s / 128 MiB⌉ = 10 stalled frames on port 8040 (the localizer, auth NONE).
- Reachability: STOCK, c = 3, live `[B` +397 MB (`f2-c1-reach-stock-1`).
- **Components alone in STOCK** (the rule passes):
  - H-B8 at K8 = 152,659: E 0/3 (`f2-comp-b8-stock-1..3`);
  - H-C1 at c = 10: E 0/3 (`f2-comp-c1-stock-1..3`).
- **Combined STOCK at s:** E 3/3 (`f2-comb-c1-stock-s0-1..3`). The NM ran out of memory at `Server.java:2544`, then
  `ExitUtil` exit 1. The calibration stops at step 0.
- **Combined matched control** (H-B8 CA plus one complete 128 MiB frame): E 0/3, **P_ref(combined) = 0.999**
  (`f2-comb-c1-ca-stock-1..3`).
- Values, restated cells and wording items: `F2-PACKAGE.md` §5. Hooks v5: IMPL-NOTES §11.
- Phase 5–6 node time: pc91 07:58–09:29, pc82 07:58–09:50 MST (about 3.3 node-h). The locks are removed and no
  processes are left.

## 4c. AMENDMENT-A2 (2026-12-17): collector-aware heap capacity; recalibration

- **H** = the "PS Old Gen" `Usage.max` = 1,431,830,528 B (1,398,272 KiB). It is identical in all six OFF idle
  warm-ups (`f2-wu-*/jmx-pools.json`, written by `harness/f2-warmup.sh`; `heap-info.txt`: ParOldGen 1398272K).
  No new warm-up was run.
- **New values** (`budget.json`): B = 1,178,556,620; s = 835,998,720; K8 = 100,856; c = 7; B/2 = 589,278,310.
  - δ is unchanged; the H-B8 feasibility check passes.
  - D1 thresholds: H-B8 142,183 keys; H-B13 listing 361,409 and join step 245,302.
  - The F1 values are under `superseded_A2`.
- **Components alone in STOCK at s** (queue7, 11:03–11:59 MST):
  - H-B8, K8 = 100,856: E 0/3 (`f2a2-comp-b8-stock-1..3`, pc91; old-gen used peak 967–970 MiB);
  - H-C1, c = 7: E 0/3 (`f2a2-comp-c1-stock-1..3`, pc82; old-gen used peak 927–928 MiB).
- **Combined in STOCK** (queue8-pc91, 11:59–14:28): E 0/3 at s, 0/3 at 1.1 s, and **3/3 at 1.2 s**
  (`f2a2-comb-c1-stock-s0/s1/s2-*`). At 1.2 s the NM ran out of memory at `Server.java:2544` when the frames arrived,
  then ExitUtil exited with status 1. Calibrated: s' = 1,003,198,464, K8' = 121,027, c' = 8. The test is constructible.
- **Combined matched controls** (queue8-pc82, 11:59–12:56): E 0/3, **P_ref(combined) = 0.999**
  (`f2a2-comb-c1-ca-stock-1..3`).
- **Components alone at s'** (queue9, session choice; DESIGN §5.3 "checked ×3" at the resized components):
  - H-B8, K8' = 121,027: E 0/3 (`f2a2-comp-b8-stock-s2-1..3`, pc91, 14:28–15:24; old-gen used peak 1,153–1,154 MiB);
  - H-C1, c' = 8: E 0/3 (`f2a2-comp-c1-stock-s2-1..3`, pc82, 14:25–15:15; old-gen used peak 1,052–1,055 MiB).
  - **Constructible at s'.**
- **A2 node time:** pc91 11:03–15:24 MST (4.4 h); pc82 11:03–13:07 and 14:25–15:16 (2.9 h). That is 7.3 node-h.
  The locks are removed on both nodes. No java, queue, harness or probe processes remain, and there are no heap
  dumps. Each node keeps `f2/STOP-not-constructible` from phase 3; no `STOP-a2-*` marker was written.
- **D1 smoke at the A2 B** (`smoke/smoke6-a2-d1-296k`, pc82): H-B13 N = 296,060. The listing was admitted
  (971,673,722 B) and the join was refused. No OOM; NM alive. A smoke, not a result.
- Superseded by A2 and kept: `f2-comp-b8-stock-*`, `f2-comp-c1-stock-*`, `f2-comb-c1-stock-s0-*`,
  `f2-comb-c1-ca-stock-*` (`budget.json`: `*_preA2_superseded`).
- Values, restated cells and wording items: `F2-PACKAGE.md`.

## 5. Observation (measured, not acted on): the D1 refusal threshold for an H-B13 listing vs the STOCK OOM point

The join's transient doubling copy (StringBuilder growth in the join and in the append into diagnosticInfo) is not
charged by D1 (§4a).


- **D1 refuses an H-B13 listing, with an empty ledger, above about 548,114 entries.**
  - The charge is align8(16 + 4n) + n × e13, refused when it plus the 1 MiB margin exceeds B.
  - B / e13 alone gives 549,110.
- **The STOCK OOM point of the T1 attack is 568,047 entries** (median of 567,599 / 572,118 / 568,047).
- **Ratio: 548,114 / 568,047 = 0.965** (549,110 / 568,047 = 0.967).
- **At the A2 B** (1,178,556,620): the listing threshold is 361,409 entries (0.636 of the STOCK OOM point) and the join
  step 245,302 (0.432). The F1 figures above are superseded and kept.
- Related, from stop 2, also not acted on:
  - A listing of 388,860 entries (below the D1 threshold) still caused an OOM in STOCK, through the join that
    follows the listing.
  - Under D1 the listing charge (≈ 1.27 GB) and the B13_JOIN charge (4 × n × 255 ≈ 397 MB) total ≈ 1.66 GB < B, so
    with an empty ledger D1 would admit both.
  - Whether D1 prevents that OOM was not tested: ledger runs are outside F2.
  - The same holds at 296,060 entries: listing + join ≈ 1.27 GB < B, so D1 would admit both; STOCK OOMs there.

## 6. Node-hours and node state

**Node-hours** (both nodes under `/mydata/s4/NODE-LOCK` while in use):

| Phase | pc91 | pc82 | Subtotal |
|---|---|---|---|
| Phase 1 (v3 build/smokes + F2) | about 12:00–12:54 MST (0.9 h) | about 12:00–12:43 (0.7 h) | 1.6 h |
| Phase 2 | about 18:42–19:40 (1.0 h) | about 18:42–19:53 (1.2 h) | 2.2 h |
| Phase 3 (2026-12-17) | 07:14–07:31 MST (0.3 h) | 07:14–07:31 (0.3 h) | 0.6 h |

That is **about 4.4 node-hours** in all.

**Node state:**
- The locks are removed on both nodes. No java, harness, queue or probe processes remain.
- No heap dumps are left. Each node keeps a `f2/STOP-not-constructible` marker (written by the stop gate).
- `hadoop-stock` is kept on both nodes.
- f2 run data: pc91 134 MB; pc82 2.0 GB, mostly the attacker file trees.

**Disclosure:** while reading control definitions in the case files, I saw the case-file intervention rows (I1/I2/I3).
They were not used. DESIGN.md §5.0 and §5.3 were read in the repo (read only).
