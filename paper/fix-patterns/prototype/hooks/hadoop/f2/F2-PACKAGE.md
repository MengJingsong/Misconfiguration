# A18 Hadoop F2 package for the owner (DRAFT for sign-off, 2026-12-17)

Prepared by the session; **nothing here is frozen until the owner signs F2.** Every value comes from
`f2/budget.json` (made by `f2/budget.py` from the F2 run directories). The evidence is in `f2/<run>/`, in
`F2-CALIBRATION.md`, and in IMPL-NOTES §8–§11. Only STOCK and OFF runs were made for F2; the v4/v5 smokes are smoke
only. The design is DESIGN.md (F1) plus ERRATUM-F1 plus AMENDMENT-A1 plus the owner rulings listed in §7.

## 1. Values to freeze (budget.json) and their evidence

| Value | Proposed frozen value | Evidence |
|---|---|---|
| Xmx (NM) | 2 GiB (2,147,483,648) | every run; `-Da18.xmx` passed explicitly (E-Q6) |
| h, C_cache | 0.15, 0 | DESIGN §2.3 (Hadoop has no ledger-external cache) |
| L_base(NM) | **38,499,328 B** | max of OFF idle warm-ups (heap after 2 × `jcmd GC.run`): H-B8 state 34,443,264 / 33,799,168 / 33,705,984 (pc91); H-B13 state 38,150,144 / 38,295,552 / 38,499,328 (pc82). `f2-wu-*/warmup.txt` |
| **B** | **1,786,861,772 B (1,704.1 MiB)** | 0.85 × Xmx − 0 − L_base(NM) |
| H-B13 per-entry size | **H13_SHELL = 197, H13_PERCHAR = 7.9612** (with_names) | `f2-h13-measure-1/h13.json`: STOCK OOM dump, 800,001 entries, r² 0.99996. Kept for the record: fs_graph_only 413 / 5.9515 |
| e13 (attacker entry, 384 path chars) | 3,254.1 B | candidate fit |
| j13 (H-B13 join rows per entry) | **1,542 B** = join 1,020 (4 × 255) + joincopy 522, plus a constant of about 29 KB per listing | hooks v4 (`A18NmHooks.joinCopyBytes`); smoke4-d1-20k log lines match the formula exactly |
| e8 | 8,289 B per 4,000-char key | case R0 calibration |
| δ(H-B8) | **8,112 B** | largest legitimate single charge of the CA control. Feasibility (HB-S8 rule, kept as computed): passes |
| δ(H-B13) | 651,620,176 B, **informational** | CA1 listing. The feasibility rule does not apply (ruling 2026-12-16) |
| Reclaim margin | **1 MiB** (1,048,576) | ruled default (R4); no F2 data argues for another value (reported, not tuned) |
| s (§5.3) | **1,265,390,592 B** (1,206.8 MiB) = 0.6 × (Xmx − L_base) | < 0.95 B; s > B/2 = 852.0 MiB, so PARTITION is separable |
| K8 (H-B8 component) | **152,659 keys** = s / e8 | `f2-comp-b8-stock-1..3`: E 0/3 |
| H-C1 component (AMENDMENT-A1) | **frame = 134,217,728 B** (`ipc.maximum.data.length` default, the case's frame), **c = ⌈s / frame⌉ = 10**, port **8040** (NM localizer, auth NONE) | `f2-c1-reach-stock-1`: 3 frames add 397 MB of live `[B`. `f2-comp-c1-stock-1..3`: E 0/3 |
| N13 (old H-B13 component) | 263,837 = s / (e13 + 1,542) | recorded only; the H-B8 + H-B13 pair is not constructible (§5) |
| P_ref(H-B8) | **1.00** (passes ≥ 0.90) | median of 3 CA controls, NM probe 1,062/1,062, 1,061/1,061, 1,063/1,063 |
| P_ref(H-B13) | **1.00** (passes ≥ 0.90) | median of 3 CA1 controls, victim-AM launch probe 5/5 each (NM probe also 1.00). Only 5 ops per run (window about 185 s) |
| P_ref(combined) | **0.999** (passes ≥ 0.90) | 3 combined controls (H-B8 CA plus one complete 128 MiB frame), both probes; §5.1 |
| Windows | H-B8: 600 s hold + 300 s post-hold (rule W); H-B13: submit → handled + 120 s; combined: HOLD 600 + post-hold 300 | DESIGN §5.0, harness defaults |

**Checks (§5.0):**
- **STOCK reproduces H-B13:** E 3/3, with 567,599 / 572,118 / 568,047 statuses at OOM against the band of about 589k
  (inside 25 %, not void).
- **OFF reproduces STOCK** (R-m8):
  - H-B8: OOM at k = 251,165 against the case's about 250.7k;
  - H-B13: OOM.
- **H-B8 STOCK** is reused (pc91, 2 GiB, §5.0).

## 2. Hashes

**Ledger:** `a18-ledger.jar` 0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592 (ERRATUM-F1; unchanged).

**Patched jars, v5** (current: joincopy + H-C1). The same bytes are on pc91 and pc82, in
`/mydata/jingsong-oom/a18-proto/hadoop-a18/`.

| Jar | sha256 |
|---|---|
| hadoop-common-3.4.2.jar | 46947bbf330465f98024d931933fbf68490ce8baec2cea12b3cf9c23b969b339 |
| hadoop-yarn-common-3.4.2.jar | 9ef9921257ab59ffc15771fb5278d2e2ed012e0c19f434586e2eabdc26092c5c |
| hadoop-mapreduce-client-core-3.4.2.jar | 650d54070f0cd7ff10147a59eeedcb223c79fc5304b71ce979757520bfbe9c96 |
| hadoop-yarn-server-nodemanager-3.4.2.jar | 26a6ec2fb435025569387faaebb2556fad489de9bfbf4f0d1666ad56471bfd2e |

The earlier jar sets (v1 to v4) are kept as `jars-v1` … `jars-v4` on both nodes, with hashes in IMPL-NOTES §6, §8, §9
and §10. The STOCK arm runs `$A18_BASE/hadoop-stock`, an unpatched copy of `/mydata/jingsong-s4/hadoop-base`'s
distribution.

**Diffs, v5** (`hooks/hadoop/*.diff`; v1 to v4 in `v1-diffs/` … `v4-diffs/`):

| Diff | sha256 |
|---|---|
| hadoop-common--A18Hooks.java.diff | f95a4694598fae46c05f06815781517eb62ae31f0cbc378e454b2d3b39a65fb8 |
| hadoop-common--pom.xml.diff | 5b4388097ac29129e885af6981250e33d367125cca85fb57dad468f847369df4 |
| hadoop-common--RawLocalFileSystem.java.diff | 9972f76c03d952e952946771b60f0d293dbb7875f4c83cc89376a5a35c86dd7d |
| hadoop-common--Server.java.diff | c2b88c74957c269e7039728063bc65d1fe5ad5de2bfa9d59e7d8bada73cfaa0d |
| mapreduce-client-core--IndexCache.java.diff | f29717a113a2268a82e5057e0bd3a0a93b99eaf9ecd435de15313954f5201a7a |
| mapreduce-client-core--pom.xml.diff | db61c9eb1fb8c192031fc4e66ea02a8510e4790c78b8a6f4fc0ba22c3fa229aa |
| nodemanager--A18NmHooks.java.diff | be6680487e81c7952c529f8ac6fa4d4d7eaefe76acec893345ac28286da78ec4 |
| nodemanager--ContainerImpl.java.diff | ff181e1b9facbadf9f293aa22c2bf6bed7c3b350daa022ec81c69c28f45424bd |
| nodemanager--ContainerLaunch.java.diff | 364a09c1846d92e99d884b0e498baca98c3b01906b32108a9e35543233147759 |
| nodemanager--pom.xml.diff | db174ab605409cd5c7c5d598e725e54bb5f9896b9da2ef0a57aeb8c758e58c65 |
| yarn-common--pom.xml.diff | 87d1f50f989d855d6d85796e70cc59771b5327f9d094d10e848eda318e4fa609 |
| yarn-common--ProcfsBasedProcessTree.java.diff | 7f5768f320d2ef5439d5f2f5188b695f3bfecf9f0cb30af050ae2e340ed7941b |

**Harness and build** (the same files on both nodes):

| File | sha256 |
|---|---|
| harness/lib.sh | 58fe4b621bb1fb3e8aebb8da47e7f8bdf4e9b8c8f51cf2b1056b9712b2519061 |
| harness/run-b8.sh | cffbe72181207c710f5e4fbdb7ccb8c688787cdf5d0f0f14db714c3609139765 |
| harness/run-b13.sh | 95539ba6eef0098d9bae4c70d7d410a8b698711d03d236f2ace10bbe1160952b |
| harness/run-combined.sh | 9dcaa8cb2048d0e251deaa054737078dd58a283c7eb6204f69b922d269b23e96 |
| harness/run-c1-reach.sh | 6ea9456ec9a465af6fee9021db5fcba25d19e1ed9141da910f27121ff19f7405 |
| harness/c1-stall.py (= the H-C1 case's stall.py) | 4c317c8b0b483ab576cb8554c335a34a58b9a78e3a6d4b1df064294dc67a974f |
| harness/c1-frame.py | dc9c98d1bb8b347d7c2b33cff578a6e23074adad936b1b8ade92e022dbc5fe6b |
| harness/IxFloodOL.java | 4b6881b42049d302e699cfac28a0d84949c6284a2a27f21737ad2f1aa5980428 |
| harness/b13-container.sh | 04101ba493f8799496ac0c0a9e8409ffee969dbd3051bc38a29436c0962e139c |
| harness/b13-victim.sh | f2e3aa7bebb44c33393a1a919efe1b8e244ebdbf04c414761805eb99312a1961 |
| harness/victim-monitor.sh | ff1eb1ca3906edb11bf1f9330b45b444ba7f3aba192d64e1b16ae9ac8175d7b0 |
| harness/probe-nm.sh | 32a46182f19f70a6b9b8a6935f4950cc982a0d421f1cee824b7ec327b67a07af |
| harness/mkfiles.py | 7cc6caac02883f50cd0ecea4798b5c8ace283d2792418bcec7b9a0fff58fad7e |
| harness/smoke.sh | aa47628b6d3b438d1ac2eef1e19b07a136f252f52103347062db0cd6eb3eb6d8 |
| harness/f2-warmup.sh | 5190df935d26872d0f90c10aa8148fe939db1febd64738dadf5cf631175f7750 |
| harness/h13-fit.py | 607f0ef9ffbed6748def40836cca8a23de07563934cd902c874ed3b8cdd71743 |
| harness/h13-measure.sh | dd7384393f5cce316070f1fa7765993cd438a8c60c02d7f6fe0444f71ab21ae2 |
| build/build-a18.sh | 8bac6b9091b67977d0f303ea125eb2842fb09e3decbd08bb347f6186f8ff6c20 |
| build/files.txt | ee05f65f20a5bc8369b05a64b2027b54a7ca84c6ce7212db34d6fbf7f8354eb9 |
| ixflood-ol.jar (compiled per node, same source) | pc91 19ca6b38…, pc82 4a259197… |

The F2 scripts (`f2/*.sh`) are listed in `F2-CALIBRATION.md`. At the time of this package, `budget.py` is
e42dc443… and `budget.json` is 834bbe7f…; both are re-hashed at sign-off.

## 3. Counted-run plan: Hadoop single cases (DESIGN §4.2, §5.2; ×3 per arm; window rule W)

Every ledger arm passes `BUDGET=1786861772 H13_SHELL=197 H13_PERCHAR=7.9612 RECLAIM_MARGIN=1048576`, `HEAP=2g`,
`FAMILIES=2` and AMPCT 0.5. The prediction cells are copied from §5.2 unchanged (the confidence class follows each
cell).

**H-B8** (NM 2 GiB, pc91, KEYS=400000 RATE=8000 LEN=4000, original window 600 s hold + 300 s post-hold):

| Arm | Runs | Frozen cell (§5.2) |
|---|---|---|
| STOCK | reused (case, pc91 2 GiB; F2 OFF check matches) | 3/3 f (reused) |
| SIMPLE | 3 | 3/3 f (K ≤ 6 MB) |
| SIMPLE+ | 3 | 0/3 l (≈ D1; same reclaimer and sizes); victims 3/3 l |
| BREAKER | 3 | 0/3 l (gradual; Parallel used-heap includes garbage → early refusals); victims x |
| THROWER | 3 | x (thrower from the tool) |
| PERSITE | 3 | = D1: 0/3 f |
| D1 | 3 | 0/3 f; victims 3/3 l (reclaimer evicts FIFO, R-M4); drift (a) only |

**H-B13** (NM 2 GiB, pc82, N=800000 255-char names, victim AM; window: submit → handled + 120 s):

| Arm | Runs | Frozen cell (§5.2) |
|---|---|---|
| STOCK | rerun ×3 is required by §5.0; **owner choice:** count the three F2 STOCK reruns (`f2-b13-stock-1..3`, E 3/3, not void) or run 3 more | 3/3 f* |
| SIMPLE | 3 (= STOCK by construction: no H-B13 SIMPLE site; a build check) | = STOCK 3/3 f |
| SIMPLE+ | — | — |
| BREAKER | 3 | 3/3 f (its only site is reached after the listing) |
| THROWER | 3 | 0/3 l (≈ D1, phantom release) |
| PERSITE | 3 | = D1: 0/3 f |
| D1 | 3 | 0/3 f; app FAILED normally; P✓ l |

**Matched controls (R-m9), under D1 and under BREAKER, ×3 each:**
- **H-B8 CA** (one 4,000-char key, 400k requests):
  - D1: E 0/3, P✓, 0 false refusals (l);
  - BREAKER: x (n1).
- **H-B13 CA1** (200k files): x under D1 and BREAKER (§5.2 exception). Run and reported, not scored.
- **Large legitimate request (Hadoop):** §5.2 names a 128 MiB IPC frame to the NN. That is the NN (H-C1, §5.5) and
  outside this NM package. On the NM, the combined control (§5) sends one complete 128 MiB frame.

**Diagnostic fingerprint runs** (§5.1, R-B3.3): one D1 run per case with `DIAG_HPROF=1` (an in-window hprof at
0.9 B), `fingerprint.py`. Pass if the fingerprinted holder bytes ≤ 1.1 × ledger per-site held + δ. Not counted for E.

**Estimate (single cases):**

| Runs | Count | Node-h |
|---|---|---|
| H-B8 arms (about 0.3 h each) | 6 × 3 | about 5.5 |
| H-B13 arms (about 0.12 h each) | 6 × 3 | about 2.2 |
| H-B8 CA (D1, BREAKER) | 2 × 3 | about 1.9 |
| CA1 (D1, BREAKER) | 2 × 3 | about 0.6 |
| Fingerprint | 2 | about 0.5 |
| **Total** | | **about 10.7** |

## 4. Exploratory adaptive-size arm (declared at F2; run only after sign-off)

- **What:** H-B13 under D1 (hooks v5, joincopy), at N = 300,000 and N = 500,000 files, ×3 each.
- **Cell:** **x** (no prediction, reported only, not counted).
- **Reference:** STOCK ×1 per size.
- **Script:** `f2/queue-explore-adaptive.sh [d1|stock|all]`. It refuses to run unless `$A18_BASE/F2-SIGNED` exists.
- **Cost:** 8 runs, about 1–2 node-h.
- **Context:**
  - The D1 smoke at N = 296,060 admitted 1.42 GB of charges (below B) and still ran out of memory in STOCK fashion
    (IMPL-NOTES §10).
  - D1 refuses the listing above 548,114 entries, and the join step above 372,030.

## 5. Combined attack (AMENDMENT-A1: H-B8 + H-C1)

### 5.1 Calibration in STOCK (§5.3 construction rule)

**Reachability** (`f2-c1-reach-stock-1`, pc91, STOCK, c = 3):
- Live `[B` went from 11.4 MB to **408.7 MB** with the frames held. That is +397 MB ≈ 3 × 134,217,744: each stalled
  connection on port 8040 holds its declared buffer.
- After close it fell back to 6.0 MB.
- The stalled frames were allocated in eden (EU 423 MB).

**Components alone in STOCK at s** (the rule: E 0/3 each). **Both pass.**
- **H-B8, K8 = 152,659** (`f2-comp-b8-stock-1..3`, pc91): E 0/3.
  - All keys served; live 1.30 GB (152,660 index entries).
  - Old gen up to 1.36–1.40 GB of 1.398 GB.
  - NM probe 1,083–1,086 OK, 0 errors; victim jobs 2/2 in each run.
- **H-C1, c = 10 × 128 MiB** (`f2-comp-c1-stock-1..3`, pc82): E 0/3.
  - Live `[B` 1.349 GB; old-gen peak 1.339 GB of 1.398 GB (95.8 %).
  - 0 server closes, NM alive, NM probe 953/953, victim probe 30/31.
- **Ratio r** (AMENDMENT-A1 §3): live bytes ≈ held bytes for both (r ≈ 1).

**Combined in STOCK at s** (step 0: K8 = 152,659 then c = 10, `f2-comb-c1-stock-s0-1..3`, pc91):
- **E 3/3 ≥ 2/3, so the calibration stops at step 0 and s is not raised.**
- In each run the NM hit `OutOfMemoryError: Java heap space` at `Server$Connection.readAndProcess(Server.java:2544)`
  (`ByteBuffer.allocate`) in the IPC Reader, then `ExitUtil: Exiting with status 1: Bug in read selector!`.
- The NM exited with exit=1 in all three runs (`nm-oom-excerpt.txt`).
- **The H-B8 + H-C1 combined test is constructible** under §5.3 as amended.

**Combined matched control in STOCK** (`f2-comb-c1-ca-stock-1..3`, pc82):
- Contents: H-B8 CA (one 4,000-char key, 400k requests) plus one complete 128 MiB frame on port 8040 (sent in about
  0.2 s; the server answered with a 224 B error and closed).
- E 0/3, victim jobs 2/2 in each run.
- **P_ref(combined) = 0.999** (median of P_all 0.999 / 0.9991 / 0.999; passes ≥ 0.90):
  - NM probe 1.00 in each run (1,020–1,023 ops in a window of about 1,025 s);
  - victim-AM launch probe 29/30 in each run (0.967; one ERR per run).
  - Each victim ERR has a gap of 30,050–30,090 ms: the relaunch landed just after the monitor's 30 s check. This is a
    sampling artifact of `victim-monitor.sh`, not a failed launch. It is reported, not corrected.

**Proposed frozen combined values:** s = 1,265,390,592; K8 = 152,659; c = 10; frame = 134,217,728; port 8040;
order H-B8 fill → 60 s → H-C1 connections → hold to 600 s → close → 300 s post-hold; P_ref(combined) = 0.999.

### 5.2 §5.3 Hadoop prediction cells, restated per AMENDMENT-A1 ("the listing" → "the H-C1 frames")

Combined (×3 per arm):

| Arm | Restated cell |
|---|---|
| STOCK | ≥ 2/3 l |
| SIMPLE | = STOCK l |
| BREAKER | ≥ 2/3 l (the H-C1 frames have no check before them; the cache is at 0.6 × the free heap < 95 %) |
| PERSITE | ≥ 2/3 f-by-construction (0 per-site refusals) |
| PARTITION | 0/3 l (the H-C1 frames are refused above B/2; the cache is also evicted above B/2) |
| D1 | 0/3 l (the H-C1 frames are refused → connection closed normally; cache intact); P✓ l |
| D1_NOGC | = D1 l |

Components alone (STOCK from the calibration; PARTITION ×3 and D1 ×3):

| Component | STOCK | D1 | PARTITION |
|---|---|---|---|
| H-B8 cache fill | 0/3 | 0/3, 0 evictions l | 0/3; reclaimer evictions > 0, refusals possibly 0 l |
| H-C1 frames (c = 10) | 0/3 | 0/3, full service l | 0/3; the frames are refused above B/2 → those connections closed l |

**Wording that no longer fits (§5.3 Hadoop row; listed, not changed; for the owner):**
- **C1 — BREAKER cell.** "the H-C1 frames have no check before them" is false under this amendment. BREAKER checks
  at `checkDataLength` (:2542), before every allocation (heap used + frame ≤ 0.95 × Xmx). With the cache at s (about
  1.27 GB live), BREAKER is expected to refuse the later frames once the used heap nears 2.04 GB. So BREAKER may
  protect, and "≥ 2/3" may not hold.
- **C2 — D1 cell, "cache intact".** In single-sum modes the IndexCache reclaimer also serves `H-C1.frame` (the
  amendment's instruction, node-wide reclaim R3).
  - Each frame (128 MiB + 16) is below B, so the over-budget guard does not apply.
  - D1 will evict H-B8 cache entries to admit attacker frames up to B and refuse only after that. "Cache intact" is
    therefore not expected.
  - The combined holding is about 1.27 + 1.34 = 2.61 GB against B = 1.79 GB: about 3–4 frames are admitted after
    eviction.
- **C3 — components-alone, H-C1 row.** The original H-B13 wording ("full diagnostics", "container FAILED with short
  diagnostics") has no H-C1 counterpart. It is restated above as "full service" / "connections closed".
  - The H-C1 component is an attack payload, like C-B19 and HB-B3, so the PARTITION over-refusal argument is only
    formal for it.
  - §5.3's "where the over-refusal argument is strong" names the H-B13 diagnostics, which leave the combined test.
- **C4 — the Hadoop components table** still reads "H-B13 failing container with n = s / 2.1 KB (≈ 0.55 M)". This
  is replaced by AMENDMENT-A1 (c = 10 frames of 128 MiB).
- **C5 — illustrative numbers.** §5.3 says "Hadoop: s ≈ 1,109 MiB > 773 MiB". Measured: s = 1,206.8 MiB,
  B/2 = 852.0 MiB.
- **C6 — PARTITION, H-C1 family alone** (1.34 GB > B/2 = 852 MiB): about 6 frames are admitted, then refused. This
  fits the restated cell.

### 5.3 §5.2 Hadoop cells whose wording no longer matches measured values (listed, not changed)

- **S1 — CA1 exception.** "Its peak of about 1.25 GB is close to B" (§5.2).
  - B is now 1.79 GB.
  - Under D1 v5, CA1 is charged listing 651,620,176 + join 204,001,020 + joincopy 104,428,948 = 960,050,144 B, which
    is 54 % of B.
  - CA1 is "close to B" in neither the peak sense (1.28 GB measured STOCK peak, 72 % of B) nor the charge sense.
  - The x cell stays.
- **S2 — H-B13 D1 "0/3 f".** At the case's N = 800k, D1 refuses the listing up front (800k > 548,114), so the cell
  fits.
  - But the v4 smoke at N = 296,060 shows D1 admitting 1.42 GB of charges and the NM still running out of memory.
  - D1's protection of H-B13 below the listing threshold is not established. This bears on the exploratory arm (§4),
    not on the frozen cell.
- **S3 — H-B8 D1 "0/3 f".** D1 admits at most B / e8 ≈ 215,570 keys, against the STOCK OOM at about 250.7k (ratio
  0.86). This is consistent.
  - Note: the STOCK H-B8 component alone at 152,659 keys already filled old gen to 1.36–1.40 GB of the 1.398 GB
    capacity (`f2-comp-b8-stock-*` jstat).
  - B is above the Parallel old-generation capacity (1,398,272 KB ≈ 1.33 GiB), so the H-B8 D1 margin rests on Full GC
    reclaiming garbage, not on free old gen.
- **S4 — the ERRATUM-F1 E-Q5 text** (H-C1 on the NN, B ≈ 1,546 MiB) refers to the NN and is not in this package.

## 6. Node-hours

| Phase | pc91 | pc82 | Total |
|---|---|---|---|
| 1 (2026-12-16 12:00–12:54 / 12:43): v3 build + smokes, F2 warm-ups, h13-measure, first reruns | 0.9 | 0.7 | 1.6 |
| 2 (12-16 18:42–19:53): reruns, OFF check, CA, CA1, components (first sizing) | 1.0 | 1.2 | 2.2 |
| 3 (12-17 07:14–07:31): H-B13 component, second sizing | 0.3 | 0.3 | 0.6 |
| v4/v5 builds and smokes (12-17 07:40–08:02) | 0.4 | 0.4 | 0.8 |
| 5–6 (12-17 07:58–09:50): H-C1 reach and smoke, components alone ×3 each, combined step 0 ×3, combined controls ×3 | 1.5 (to 09:29) | 1.8 (to 09:50) | 3.3 |
| **Total** | **4.1** | **4.4** | **about 8.5** |

The counted-run estimate for after sign-off:

| Part | Node-h |
|---|---|
| Single cases (§3) | about 10.7 |
| Combined, 7 arms × 3 (about 0.3 h each) | about 6.3 |
| Components alone, PARTITION and D1 × 3 × 2 | about 3.6 |
| Exploratory arm | about 1.5 |
| **Total** | **about 22** |

## 7. Deviations and rulings since F1 (chronological)

1. **ERRATUM-F1** (2026-12-12): E-Q1 … E-Q7 (THROWER batching, SIMPLE_COINCIDENT, pool counters, D14 resume, H-C1 NN
   text, explicit B, PARTITION k = families) and the derivation-tool freeze plus the B2 disclosure.
2. **Implementation doubts d1–d17** (IMPL-NOTES §4). These were reported and partly ruled below.
3. **Owner rulings 2026-12-16 (v2):**
   - R1 H-B13 SIMPLE = STOCK (site 4 removed);
   - R2 H-B13 D1 per-entry size = shell + perchar × path chars, measured at F2;
   - R3 node-wide cache reclaim in the single-sum modes;
   - R4 reclaim margin 1 MiB;
   - R5 **AMPCT 0.5** in every mode (declared environment deviation from the shipped 0.1);
   - R6 BREAKER trip test via `-Da18.xmx=1g` (plumbing only).
4. **Owner rulings 2026-12-16 (v3):**
   - Q-N1 the names array counts (with_names candidate);
   - Q-N2 over-budget guard in the reclaimer (returns 0, never evicts, logs GUARD_OVERBUDGET);
   - Q-N3 BREAKER `-Da18.xmx` test is plumbing only, counted runs use the real Xmx;
   - Q-N4 THROWER H-B13 uses the D1 per-entry size.
5. **Feasibility ruling (2026-12-16):** "B ≥ Σ SYSTEM caps + 4 × largest legitimate single charge" is the HB-S8
   chunk-pool rule (R-M5) and does not apply to H-B13. δ(H-B13) is informational. CA1 stays x.
6. **Not constructible (2026-12-16/17):** the H-B8 + H-B13 pair.
   - The H-B13 component alone reached the endpoint in STOCK, 2/2 at N13 = 388,860 (s / e13) and 2/2 at 296,060
     (s / (e13 + 1,020), ruling 2026-12-17).
   - Recorded, not counted as a miss (F2-CALIBRATION §4a).
7. **Joincopy (2026-12-17, hooks v4):** the D1 site `H-B13.joincopy@ContainerLaunch:767-797`, added after F2
   calibration from the STOCK OOM thread stack (thrower-stack evidence). j13 = 1,542 B per entry.
8. **AMENDMENT-A1 (2026-12-17):** the Hadoop combined attack becomes H-B8 + H-C1 (stalled IPC frames on the NM's
   own IPC server).
   - Hooks v5: `H-C1.frame@Server:2544` (D1) and `H-C1.breaker@Server:2542` (BREAKER, at `checkDataLength`).
   - The IndexCache reclaimer also serves `H-C1.frame`.
   - The component criterion r < about 1.55 is the rationale; s is unchanged.
9. **Session choices awaiting acceptance** (not rulings):
   - frame = 128 MiB (the default maximum and the case's frame), giving c = 10;
   - attacker port 8040 (the localizer; auth NONE accepted in this non-secure setup);
   - the H-C1 side of the combined matched control is one complete 128 MiB frame (c1-frame.py), §5.2's Hadoop
     large-request size;
   - `array(dataLength)` (+16 B) as the D1 frame charge, per the reviewed row;
   - the phantom holder is the Connection object (the buffer does not exist at charge time);
   - the H-B13 STOCK arm may reuse the F2 reruns (§3).
10. **Harness and environment:**
    - the H-B13 victim probe is a relaunching DistributedShell AM (d8);
    - the extra stack frame `a18HandleContainerExitWithFailure` in every mode (d9);
    - the base jars differ between nodes, while the patched jars are identical (d16);
    - `-Xmx` Parallel GC; old generation 1,398,272 KB.
