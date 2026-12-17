# A18 Hadoop F2 calibration (DRAFT, 2026-12-16): stopped a second time, on the components-alone rule

**Status: stopped. Nothing is frozen, and `budget.json` is a draft.**
- **Stop 1** (phase 1): the feasibility rule failed for H-B13. The owner then ruled that the rule is the HB-S8
  chunk-pool rule (DESIGN §2.3, R-M5) and does not apply to H-B13 (§3).
- **Stop 2** (phase 2): the H-B13 component alone reached the endpoint in STOCK. DESIGN §5.3 says "Alone, a component
  must not reach the endpoint in STOCK (checked ×3)", so the rule fails (§4). Following the instruction to stop and not
  redesign, both queues were stopped at 19:36 MST. The two runs already going were allowed to finish.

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
| f2-common.sh | 0c117062… |
| queue2-pc91.sh | cbdb0b33… |
| queue2-pc82.sh | 41d8428c… |
| budget.py | 80b95043… |
| budget.json | 046cc18e… |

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
| **f2-comp-b13-stock-1, -2** | pc82 | **H-B13 component alone, N13 = 388,860 files** | **E = 1 in both**: `java.lang.OutOfMemoryError: Java heap space` in ContainersLauncher, about 90 s after submit (excerpts in `nm-oom-excerpt.txt`). NM alive afterwards; victim probe 31 ops, 30 OK |

**Runs not done**, because of stop 2:
- H-B8 alone runs 2–3.
- H-B13 alone run 3.
- The combined STOCK calibration (at s, then 10 % steps).
- The combined matched controls ×3.

So P_ref(combined) is not measured.

## 2. Draft budget.json values and their evidence

| Quantity | Draft value | Evidence |
|---|---|---|
| L_base(H-B8) / L_base(H-B13) / L_base(NM) | 34,443,264 / 38,499,328 / 38,499,328 B | max of the OFF idle warm-ups (heap after 2 × GC.run) |
| B | **1,786,861,772 B (1,704.1 MiB)** | (1 − 0.15) × 2 GiB − 0 − L_base(NM) |
| H-B13 per-entry size (candidate) | **H13_SHELL = 197, H13_PERCHAR = 7.9612** | `f2-h13-measure-1/h13.json`, with_names fit, r² 0.99996. Kept beside it: fs_graph_only 413 / 5.9515 |
| e13 (attacker entry, 384 path chars) / e8 | 3,254.1 B / 8,289 B | candidate fit; case value |
| δ(H-B8) | 8,112 B | largest legitimate single charge of the CA control; feasibility kept as computed: pass (needs 32,448 B) |
| δ(H-B13) | 651,620,176 B, **informational** | the CA1 listing. Per the owner ruling of 2026-12-16 the feasibility rule does not apply (`cases.H-B13.note` in budget.json). CA1 is "x" under D1 and BREAKER (§5.2): it was run and reported, not scored |
| s | 1,265,390,592 B (1,206.8 MiB) | min(0.6 × (Xmx − L_base), 0.95 × B) |
| PARTITION separable | yes | s > B/2 = 893,430,886 |
| K8 / N13 | 152,659 / 388,860 | s / e8, s / e13 |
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

## 4. Stop 2: the H-B13 component alone reaches the endpoint in STOCK (DESIGN §5.3 rule fails)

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

## 5. Observation (measured, not acted on): the D1 refusal threshold for an H-B13 listing vs the STOCK OOM point

- **D1 refuses an H-B13 listing, with an empty ledger, above about 548,114 entries.**
  - The charge is align8(16 + 4n) + n × e13, refused when it plus the 1 MiB margin exceeds B.
  - B / e13 alone gives 549,110.
- **The STOCK OOM point of the T1 attack is 568,047 entries** (median of 567,599 / 572,118 / 568,047).
- **Ratio: 548,114 / 568,047 = 0.965** (549,110 / 568,047 = 0.967).
- Related, from stop 2, also not acted on:
  - A listing of 388,860 entries (below the D1 threshold) still caused an OOM in STOCK, through the join that
    follows the listing.
  - Under D1 the listing charge (≈ 1.27 GB) and the B13_JOIN charge (4 × n × 255 ≈ 397 MB) total ≈ 1.66 GB < B, so
    with an empty ledger D1 would admit both.
  - Whether D1 prevents that OOM was not tested: ledger runs are outside F2.

## 6. Node-hours and node state

**Node-hours** (both nodes under `/mydata/s4/NODE-LOCK` while in use):

| Phase | pc91 | pc82 | Subtotal |
|---|---|---|---|
| Phase 1 (v3 build/smokes + F2) | about 12:00–12:54 MST (0.9 h) | about 12:00–12:43 (0.7 h) | 1.6 h |
| Phase 2 | about 18:42–19:40 (1.0 h) | about 18:42–19:53 (1.2 h) | 2.2 h |

That is **about 3.8 node-hours** in all.

**Node state:**
- The locks are removed on both nodes. No java, harness, queue or probe processes remain.
- No heap dumps are left.
- `hadoop-stock` is kept on both nodes.
- f2 run data: pc91 21 MB; pc82 1.9 GB, mostly the attacker file trees.

**Disclosure:** while reading control definitions in the case files, I saw the case-file intervention rows (I1/I2/I3).
They were not used. DESIGN.md §5.0 and §5.3 were read in the repo (read only).
