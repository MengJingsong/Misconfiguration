# A18 Hadoop F2 calibration (DRAFT, 2026-12-16): stopped on a design rule

Status: **stopped**. The feasibility rule fails for H-B13 (details below). The owner's instruction was "if anything
fails a design rule ... stop and report; do not redesign", so the F2 queues were stopped right after the H-B13
per-entry measurement. The runs that were already running were allowed to finish. Nothing is frozen. `budget.json`
here is a draft.

All runs are STOCK or OFF; there were no counted ledger runs.
- Logs on the nodes: `/mydata/jingsong-oom/a18-proto/f2/<run>/`.
- Small files copied here: `f2/<run>/` and `queue-pc*.log`.
- Heap dumps were counted and then deleted.
- Scripts: `queue1-pc91.sh`, `queue1-pc82.sh`, `budget.py` (sha256 57aed5e2…), `budget.json` (43f01ff4…).

## 1. Runs done

| Run | Node | Mode | Result |
|---|---|---|---|
| f2-wu-b8-1..3 | pc91 | OFF idle, H-B8 state (job held, 1 IndexCache entry) | heap after GC.run: 34,443,264 / 33,799,168 / 33,705,984 B |
| f2-wu-b13-1..3 | pc82 | OFF idle, H-B13 state (victim AM running) | 38,150,144 / 38,295,552 / 38,499,328 B |
| f2-h13-measure-1 | pc82 | STOCK, 800k files, names 60/120/180/255 chars | OOM; dump of 2.20 GB, 800,001 entries; fit below |
| f2-b8-off-attack-1 | pc91 | OFF, H-B8 T2G (400k keys at 8,000/s) | OOM "GC overhead limit exceeded" in Container Monitor, NM exit 255, k = 251,165 (case: ≈ 250.7k). **OFF reproduces STOCK** (R-m8, H-B8) |
| f2-b8-ca-stock-1 | pc91 | STOCK, H-B8 CA (one key, L = 4,000, 400k requests, B8MODE=same) | all 400,000 requests served, no OOM, NM alive; victim jobs 2/2 OK; NM probe 1,125/1,125 OK |
| f2-b13-stock-1 | pc82 | STOCK, H-B13 T1 (800k × 255-char names) | OOM "GC overhead limit exceeded" (ContainersLauncher) about 205 s after submit; **567,599 statuses at OOM** vs case band ≈ 589k (−3.6 %, inside 25 %: **not void**); NM probe 340/344; 10 victim launches |

The heap figures after the histogram's own GC were about 24–33 MB. The design (§2.3) uses the GC.run value, which is
the larger one.

## 2. Draft budget.json values and their evidence

| Quantity | Draft value | Evidence / formula |
|---|---|---|
| L_base(H-B8) | 34,443,264 B | max of f2-wu-b8-1..3 (`warmup.txt`, GC.heap_info after 2 × GC.run); IndexCache idle entries 1 |
| L_base(H-B13) | 38,499,328 B | max of f2-wu-b13-1..3 |
| L_base(NM) | 38,499,328 B | max over both cases (one NM serves both cases and the combined attack) |
| B | **1,786,861,772 B (1,704.1 MiB)** | (1 − 0.15) × 2 GiB − 0 − L_base(NM) |
| H-B13 per-entry size (frozen candidate) | **H13_SHELL = 197, H13_PERCHAR = 7.9612** | `f2-h13-measure-1/h13.json` `with_names` (FileStatus graph plus the FileUtil.list names array, per the ruling). r² = 0.99996 over 800,001 entries. Kept alongside: fs_graph_only 413 / 5.9515; names alone 43.0 + 2.0097 per name char |
| e13 for an attacker entry | 3,254.1 B | 197 + 7.9612 × 384 path chars (container log dir + "/" + 255-char name) |
| e8 | 8,289 B | case STOCK calibration (unchanged) |
| δ(H-B8) | 8,112 B | largest legitimate single D1 charge of the CA control (one 4,000-char key entry) + 0 (no batching) + 0 (Parallel GC, no G1 rounding) |
| δ(H-B13) | 651,620,176 B | the CA1 listing as one D1 charge: 200,000 × 3,254.1 + 4 × 200,000 (names array) |
| Feasibility H-B8 | pass | B ≥ 0 + 4 × 8,112 |
| **Feasibility H-B13** | **FAIL** | needs 4 × 651,620,176 = 2,606,480,704 B > B = 1,786,861,772 B |
| s (§5.3) | 1,265,390,592 B (1,206.8 MiB) | min(0.6 × (2 GiB − L_base), 0.95 × B) = 0.6 × (Xmx − L_base) |
| PARTITION separable | yes | s > B/2 = 893,430,886 |
| K8 / N13 (components) | 152,659 keys / 388,860 files | s / e8, s / e13 (not run) |
| Reclaim margin | 1 MiB (the default from the ruling) | **No F2 data argues for another value yet.** Reported here, not chosen. The v3 smoke showed a victim listing larger than the margin being reclaimed and admitted |
| P_ref(H-B8) | 1.0 from 1 of 3 controls | f2-b8-ca-stock-1: probe OK 1,062/1,062 over a window of 1,065.6 s. Needs ×3 for the median |
| P_ref(H-B13), P_ref(combined) | not measured | CA1 STOCK and combined controls not run (stopped) |
| Window | H-B8: 600 s hold + 300 s post-hold (rule W); H-B13: attack submit → failure handled + 120 s | DESIGN §5.0 |

## 3. Rule failure

**The feasibility rule fails for H-B13.** The rule is B ≥ Σ SYSTEM caps + 4 × the largest legitimate single charge.
- The largest legitimate single charge is the CA1 listing, charged as one D1 charge: 200k files × 3,254 B ≈ 652 MB.
- The rule then needs 2.61 GB against B = 1.79 GB.
- It also fails with the fs-graph-only size (no names array): 4 × ≈ 540 MB = 2.16 GB.
- It passes only with the older R0a size of 2,094 B per entry (4 × ≈ 420 MB ≈ 1.68 GB). The owner replaced that size
  with the measured one.
- At the measured size, the largest single listing that keeps the rule is B/4 ≈ 447 MB, which is about 137k files.

The rule's text sits in DESIGN §2.3's HB-S8 pool paragraph. The owner's F2 brief states it in general terms, so I
applied it to every case.

**Choices for the owner (I chose none of them):**
- (a) The rule does not apply to the Hadoop H-B13 listing.
- (b) A smaller CA1 matched control.
- (c) Accept δ(H-B13) ≈ 652 MB with a waiver.

All the other checks done so far pass:
- STOCK reproduces H-B13: 567,599 statuses at OOM, inside the band.
- OFF reproduces H-B8.
- P_ref(H-B8) is above 0.90 so far.
- s > B/2, so the components are separable.

Note: δ(H-B13) is about 36 % of B. That is large next to the H-B8 δ.

## 4. Not run (stopped); scripts ready, estimate about 3 node-hours

| Run | Node | Estimate |
|---|---|---|
| H-B13 STOCK reruns ×2 more | pc82 | about 8 min each |
| OFF attack check H-B13 ×1 (R-m8) | pc82 | about 7 min |
| CA1 STOCK ×3 (P_ref H-B13) | pc82 | about 6 min each |
| H-B8 CA STOCK ×2 more | pc91 | about 19 min each |
| Components alone in STOCK ×3 each (K8 = 152,659 keys; N13 = 388,860 files) | either node | — |
| Combined-attack calibration at s, then +10 % steps up to 0.95 B | either node | — |
| Combined STOCK controls ×3 (P_ref combined) | either node | — |

- The first four rows are in `queue1-pc82.sh` and `queue1-pc91.sh`.
- The component, combined-attack and combined-control runs are not scripted yet. They would use
  `run-combined.sh COMPONENT=b8|b13|both` with `S_BYTES`.
- The last three rows together take about 1.5 h.

## 5. Node-hours and node state

**Node-hours** (both nodes locked the whole time, `NODE-LOCK` "jingsong A18 hadoop hooks v3 + F2 calibration
2026-12-16"):

| Node | v3 build and smokes | F2 | Total |
|---|---|---|---|
| pc91 | about 12:00–12:21 MST | 12:23–12:54 | about 0.9 h |
| pc82 | about 12:00–12:21 MST | 12:23–12:43 | about 0.7 h |

That is about 1.6 node-hours in all.

**Node state:**
- The locks are removed. No java, harness or queue processes remain.
- No heap dumps are left.
- `hadoop-stock` (a copy of the base distribution) is kept on both nodes.
- The f2 run data on the nodes: pc91 9.4 MB; pc82 487 MB, mostly the attacker file trees.

**Disclosure:** while reading the control definitions in the case files, I saw the case-file intervention rows
(I1/I2/I3). They were not used for anything here.
