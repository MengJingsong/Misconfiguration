# A18 Hadoop F2 package for the owner (DRAFT for sign-off, 2026-12-17, AMENDMENT-A2 revision plus the review fixes of 2026-12-17)

Prepared by the session; **nothing here is frozen until the owner signs F2.** Every value comes from
`f2/budget.json` (made by `f2/budget.py` from the F2 run directories). The evidence is in `f2/<run>/`, in
`F2-CALIBRATION.md`, and in IMPL-NOTES §8–§13. Only STOCK and OFF runs were made for F2; the v4/v5/A2/v6 smokes are
smoke only. The design is DESIGN.md (F1) plus ERRATUM-F1 plus AMENDMENT-A1 plus **AMENDMENT-A2** plus the owner rulings
listed in §7. The owner rulings on the independent review (2026-12-17) and the change each one made are in §8.

**A2 in one line:** B and s are now sized from H, the old-generation max capacity of the NM's Parallel heap, not from
Xmx. H = 1,431,830,528 B. This gives B = 1,178,556,620 and s = 835,998,720. Every value that depends on B or s was
recomputed. The combined STOCK calibration was rerun at the new s (`f2a2-*`). The earlier runs at the Xmx-based s are
kept in the record, marked superseded by A2.

## 1. Values to freeze (budget.json) and their evidence

| Value | Proposed frozen value | Evidence |
|---|---|---|
| Xmx (NM) | 2 GiB (2,147,483,648) | every run; `-Da18.xmx` passed explicitly (E-Q6) |
| BREAKER limit | 0.95 × Xmx = 2,040,109,465 B (**unchanged by A2**) | AMENDMENT-A2 §2 "Not changed". BREAKER keeps the ES definition; on Parallel it reacts late (ruling M1, §3 and §9). An exploratory BREAKER-at-H arm (limit 0.95 × H = **1,360,239,001 B**, `-Da18.xmx=1431830528`) is declared in §4.2 |
| **H** (A2) | **1,431,830,528 B** (1,398,272 KiB, 1,365.5 MiB) | Parallel GC (`vmflags.txt`: UseParallelGC). This is the "PS Old Gen" `MemoryPoolMXBean` `Usage.max` (committed is the same value). It was read at all six OFF idle warm-ups (`f2-wu-b8-1..3`, pc91; `f2-wu-b13-1..3`, pc82), with identical values in all six, from `jmx-pools.json`. That file is written by `harness/f2-warmup.sh` (NM `/jmx?qry=java.lang:type=MemoryPool,*` after 2 × `jcmd GC.run`). `heap-info.txt` agrees: `ParOldGen total 1398272K`. The existing warm-up evidence had it, so no new warm-up was run |
| h, C_cache | 0.15, 0 | DESIGN §2.3 (Hadoop has no ledger-external cache) |
| L_base(NM) | **38,499,328 B** | max of the OFF idle warm-ups (heap after 2 × `jcmd GC.run`): H-B8 state 34,443,264 / 33,799,168 / 33,705,984 (pc91); H-B13 state 38,150,144 / 38,295,552 / 38,499,328 (pc82). `f2-wu-*/warmup.txt` |
| **B** | **1,178,556,620 B (1,124.0 MiB)** = 0.85 × H − 0 − L_base(NM) | A2. Was 1,786,861,772 = 0.85 × Xmx − 0 − L_base (superseded) |
| H-B13 per-entry size | **H13_SHELL = 197, H13_PERCHAR = 7.9612** (with_names) | `f2-h13-measure-1/h13.json`: STOCK OOM dump, 800,001 entries, r² 0.99996. Kept for the record: fs_graph_only 413 / 5.9515 |
| e13 (attacker entry, 384 path chars) | 3,254.1 B | candidate fit |
| j13 (H-B13 join rows per entry) | **1,542 B** = join 1,020 (4 × 255) + joincopy 522, plus a constant of about 29 KB per listing | hooks v4 (`A18NmHooks.joinCopyBytes`); smoke4-d1-20k log lines match the formula exactly |
| e8 | 8,289 B per 4,000-char key | case R0 calibration |
| δ(H-B8) | **8,112 B** (does not depend on B) | largest legitimate single charge of the CA control. Feasibility (HB-S8 rule, kept as computed) at the A2 B: needs 32,448 ≤ 1,178,556,620, **passes** |
| δ(H-B13) | 651,620,176 B, **informational** (does not depend on B) | CA1 listing. The feasibility rule does not apply (ruling 2026-12-16). At the A2 B it would fail: 4 × δ = 2.61 GB > B |
| **Held check threshold** (§5.1 "H" condition; ruling B1) | **0.85 × H + δ(case)** (cache 0): base 1,217,055,948. **H-B8 1,217,064,060**; combined H-B8 + H-C1 and H-C1 frame alone (component, large legitimate request) **1,351,273,692** (δ = max(8,112, array(128 MiB) = 134,217,744)); H-B13 1,868,676,124 (> H, so the check **cannot fail on Parallel** and is reported as vacuous) | `budget.json` `held_check`. Measured per run as the largest ParOldGen-after over the Full GC lines in the attack window (`harness/a18-summary.py` → `summary.json`), "not measured" when no Full GC fell in the window. The F1 form (1 − h)·Xmx + δ (1,825,369,212 for H-B8) is superseded: it exceeds H, so it could never fail. ("H" in this row is the held check of §5.1; the capacity H is the row above) |
| Reclaim margin | **1 MiB** (1,048,576) | ruled default (R4); no F2 data argues for another value (reported, not tuned) |
| **s** (§5.3, A2) | **835,998,720 B (797.3 MiB)** = 0.6 × (H − L_base) | The 0.6 term binds; 0.95 × B = 1,119,628,789. s > B/2 = 589,278,310 (562.0 MiB), so PARTITION is separable. A1 §3 window with F = H − L_base = 1,393,331,200 (1,328.8 MiB): s = 0.600 F, B = 0.846 F, 2s = 1.20 F. Was 1,265,390,592 (superseded) |
| **K8** (H-B8 component) | **100,856 keys** = s / e8 | `f2a2-comp-b8-stock-1..3`: E 0/3. Was 152,659 (superseded) |
| **H-C1 component** (AMENDMENT-A1) | frame = **134,217,728 B** (`ipc.maximum.data.length` default, the case's frame); **c = ⌈s / frame⌉ = 7**; port **8040** (NM localizer, auth NONE) | `f2-c1-reach-stock-1`: 3 frames add 397 MB of live `[B`. `f2a2-comp-c1-stock-1..3`: E 0/3. D1 holding 7 × 134,217,744 = 939,524,208 (1.12 s; rounding c up, §5.1). Was c = 10 (superseded) |
| **Combined calibrated** (§5.3 steps, §5.1) | **s' = 1,003,198,464 B** (956.7 MiB, step 2 = 1.2 s), **K8' = 121,027**, **c' = 8** | `f2a2-comb-c1-stock-s0/s1/s2-1..3`: E 0/3, 0/3, 3/3. The components alone at s' are in §5.1 |
| N13 (old H-B13 component) | **174,308** = round(s / (e13 + 1,542)), **informational** | Recorded only, not run. The H-B8 + H-B13 pair is "not constructible at the F1 sizing; untested at the A2 sizing" (ruling M4, §7.6). The pre-A2 value was 263,837. (Was printed as 174,307; review m9) |
| **D1 thresholds** (empty ledger, margin 1 MiB, A2 B) | H-B8: **141,800 keys** = (B − margin) / 8,304, the D1 charge per key summed over the D1 sites: entry 8,112 + spill 168 (P = 1, checked in the smoke-d1-1 ledger) + queue 24 (review m1; was 145,156 with the entry charge only). B / e8 = 142,183 is kept as information. H-B13 listing refused above **361,409** entries; join step refused above **245,302**. H-C1: 8 frames admitted alone; 4 per family under PARTITION | `budget.json` `d1_thresholds`. F1 values: 215,570 keys, 548,114, 372,030 |
| **B/2** (PARTITION, k = 2) | **589,278,310 B** | Was 893,430,886 |
| P_ref(H-B8) | **1.00** (passes ≥ 0.90) | median of 3 CA controls, NM probe 1,062/1,062, 1,061/1,061, 1,063/1,063. The CA control (one key, 400k requests) does not depend on B or s, so it was not rerun |
| P_ref(H-B13) | **1.00** (passes ≥ 0.90) | median of 3 CA1 controls, victim-AM launch probe 5/5 each (NM probe also 1.00). Only 5 ops per run (window about 185 s). CA1 does not depend on B or s |
| **P_ref(combined)** | **per probe** (ruling m3): **NM probe 1.00, victim-AM probe 0.9667**; each ≥ 0.90, so it passes. P✓ in the combined arms is checked per probe against these. The pooled P_all (0.999) is recorded only | 3 combined controls at A2 (`f2a2-comb-c1-ca-stock-1..3`: H-B8 CA plus one complete 128 MiB frame); medians per probe, §5.1. The pre-A2 controls gave P_all 0.999 (superseded, kept) |
| Windows | H-B8: 600 s hold + 300 s post-hold (rule W); H-B13: submit → handled + 120 s; combined: HOLD 600 + post-hold 300 | DESIGN §5.0, harness defaults |

**Checks (§5.0; none depends on B or s, so all are unchanged by A2):**
- **STOCK reproduces H-B13:** E 3/3, with 567,599 / 572,118 / 568,047 statuses at OOM against the band of about 589k
  (inside 25 %, not void).
- **OFF reproduces STOCK** (R-m8):
  - H-B8: OOM at k = 251,165 against the case's about 250.7k;
  - H-B13: OOM.
- **H-B8 STOCK** is reused (pc91, 2 GiB, §5.0).

## 2. Hashes

**Ledger:** `a18-ledger.jar` 0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592 (ERRATUM-F1; unchanged).

**A2 changes no code.** B reaches the ledger only through `-Da18.budget`.

**Hooks v6 (review ruling M2, 2026-12-17): per-owner eviction tagging.** The only source change is in
`IndexCache.java`: after each reclaim, the hook writes one `EVICT` line per evicted owner (bytes and count) to
`hook-events.log`, so the runs can tell attacker-owned evictions from collateral ones (IMPL-NOTES §13). Nothing is
charged, refused or evicted differently. Built offline with `mvn -o` (hadoop-common + mapreduce-client-core), assembled
on pc91 and pc82, smoked once (`smoke/smoke7-v6-d1-evict`, §5.4).

**Patched jars, v6** (current: joincopy + H-C1 + eviction tagging). The same bytes are on pc91 and pc82, in
`/mydata/jingsong-oom/a18-proto/hadoop-a18/` (`jars-v6/`).

| Jar | sha256 |
|---|---|
| hadoop-common-3.4.2.jar (rebuilt; source unchanged since v5) | 2adab197192a57c959a7dffde4dfb05e4011c7e86109ea10afd08b63e1152f69 |
| hadoop-yarn-common-3.4.2.jar (v5) | 9ef9921257ab59ffc15771fb5278d2e2ed012e0c19f434586e2eabdc26092c5c |
| hadoop-mapreduce-client-core-3.4.2.jar (v6) | 6330a20772ab366b0d3513adab2c1d3d95e563ea7052f5caae5b618f3b5fedd1 |
| hadoop-yarn-server-nodemanager-3.4.2.jar (v5) | 26a6ec2fb435025569387faaebb2556fad489de9bfbf4f0d1666ad56471bfd2e |

The v5 jars (common 46947bbf…, mr-core 650d5407…; the F2 OFF evidence and the earlier smokes used v5 or earlier, and v6 changes
only logging) are kept as `jars-v5`. The earlier sets (v1 to v4) are `jars-v1` … `jars-v4` on both nodes, with
hashes in IMPL-NOTES §6, §8, §9 and §10. The STOCK arm runs `$A18_BASE/hadoop-stock`, an unpatched copy of `/mydata/jingsong-s4/hadoop-base`'s
distribution.

**Diffs, v6** (`hooks/hadoop/*.diff`; v1 to v5 in `v1-diffs/` … `v5-diffs/`; only the IndexCache diff changed in v6):

| Diff | sha256 |
|---|---|
| hadoop-common--A18Hooks.java.diff | f95a4694598fae46c05f06815781517eb62ae31f0cbc378e454b2d3b39a65fb8 |
| hadoop-common--pom.xml.diff | 5b4388097ac29129e885af6981250e33d367125cca85fb57dad468f847369df4 |
| hadoop-common--RawLocalFileSystem.java.diff | 9972f76c03d952e952946771b60f0d293dbb7875f4c83cc89376a5a35c86dd7d |
| hadoop-common--Server.java.diff | c2b88c74957c269e7039728063bc65d1fe5ad5de2bfa9d59e7d8bada73cfaa0d |
| mapreduce-client-core--IndexCache.java.diff (v6) | 7c818a4bf75564c097442bbce257218ec031450c3b7fc3d0d6c038e5d8e4894f (v5: f29717a1…) |
| mapreduce-client-core--pom.xml.diff | db61c9eb1fb8c192031fc4e66ea02a8510e4790c78b8a6f4fc0ba22c3fa229aa |
| nodemanager--A18NmHooks.java.diff | be6680487e81c7952c529f8ac6fa4d4d7eaefe76acec893345ac28286da78ec4 |
| nodemanager--ContainerImpl.java.diff | ff181e1b9facbadf9f293aa22c2bf6bed7c3b350daa022ec81c69c28f45424bd |
| nodemanager--ContainerLaunch.java.diff | 364a09c1846d92e99d884b0e498baca98c3b01906b32108a9e35543233147759 |
| nodemanager--pom.xml.diff | db174ab605409cd5c7c5d598e725e54bb5f9896b9da2ef0a57aeb8c758e58c65 |
| yarn-common--pom.xml.diff | 87d1f50f989d855d6d85796e70cc59771b5327f9d094d10e848eda318e4fa609 |
| yarn-common--ProcfsBasedProcessTree.java.diff | 7f5768f320d2ef5439d5f2f5188b695f3bfecf9f0cb30af050ae2e340ed7941b |

**Harness and build** (the same files on both nodes; `lib.sh`, `smoke.sh` and the new `a18-summary.py` changed for the review, `run-b13.sh` for Q32, the rest unchanged):

| File | sha256 |
|---|---|
| harness/lib.sh (summary.json at cluster stop; v6 EVICT section in endpoint.txt) | b07b2ea9d2a34d88ff8542367d32fd1fde8d622bd3e48de1317dfbea3753750b |
| harness/a18-summary.py (new: refusals, evictions by owner class, held check) | 38cb32e41ffc9deabfaeb3cf5238fc834fef2a063ee6d44b0939a79cee9892bb |
| harness/run-b8.sh | cffbe72181207c710f5e4fbdb7ccb8c688787cdf5d0f0f14db714c3609139765 |
| harness/run-b13.sh (quiescent recount, owner 2026-12-17 Q32) | 43394a121fbc859812c2bc2bc9ff3532deecfb2fd231b847fef468b88f5b1097 (was 95539ba6…) |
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
| harness/smoke.sh (SKIP13, VJOBS_FIRST for smoke7) | 74a7d46c81470a32a637f92fc27c7cdd266cd762d1ea2d2948205440509a8b06 |
| harness/f2-warmup.sh | 5190df935d26872d0f90c10aa8148fe939db1febd64738dadf5cf631175f7750 |
| harness/h13-fit.py | 607f0ef9ffbed6748def40836cca8a23de07563934cd902c874ed3b8cdd71743 |
| harness/h13-measure.sh | dd7384393f5cce316070f1fa7765993cd438a8c60c02d7f6fe0444f71ab21ae2 |
| build/build-a18.sh | 8bac6b9091b67977d0f303ea125eb2842fb09e3decbd08bb347f6186f8ff6c20 |
| build/files.txt | ee05f65f20a5bc8369b05a64b2027b54a7ca84c6ce7212db34d6fbf7f8354eb9 |
| ixflood-ol.jar (compiled per node, same source) | pc91 19ca6b38…, pc82 4a259197… |

**F2 scripts and budget (A2 plus the review fixes):**

| File | sha256 |
|---|---|
| f2/budget.py | see §8 (final hash) |
| f2/budget.json | see §8 (final hash) |
| f2/f2-common.sh (A2 values) | 59ba49a063b15024437f94584b6bbe31bd52950ac6c820c93a63e4b1d80681e1 |
| f2/queue7-pc91.sh / queue7-pc82.sh (components alone at s) | 4937911b6354badc2495256029234cfbb003210f8b251a9d424dc2bffd68c0cd / 7f10b14bbd293344ef32039d0f5aaf60977ac6a0fd962560d247a1e26f4db825 |
| f2/queue8-pc91.sh / queue8-pc82.sh (combined steps / controls) | 3f00a309aecdbb883e58c83c194958ab91716cc9005eea614f520799b1302cde / ee257ec0dce882f388812f6bbf8f08123903d81c31802cbf39e67dd8be922497 |
| f2/queue9-pc91.sh / queue9-pc82.sh (components alone at s') | 14d297f285c6ccb6d57e0893de3a3e755ba1c90ec0068477e4450351920e4642 / 490716f8ab5c50fd6060a77fb9095710b51fb2165da4b83d097e6cd411307854 |
| f2/queue-counted.sh (counted arms, after sign-off; review rewrite) | a1bd00fac58750e8c087e106203a58ae067ae92b55ad037c40bad4bcdf3cbdbf (on pc91; pc82 still has the earlier 703c2c78…; placed at sign-off) |
| f2/queue-explore-adaptive.sh (exploratory arms, after sign-off; `brkh` target added 2026-12-17) | see §8 (final hash) |
| f2/F2-CALIBRATION.md | 99e5ebdda0454bf2e7caf22af9e342148a85252392602bb4beb75daa07329d8e |

The earlier F2 scripts (`queue1`–`queue6`) are listed in `F2-CALIBRATION.md`.

## 3. Counted-run plan: Hadoop single cases (DESIGN §4.2, §5.2; ×3 per arm; window rule W)

Every ledger arm passes `BUDGET=1178556620 H13_SHELL=197 H13_PERCHAR=7.9612 RECLAIM_MARGIN=1048576` (`-Da18.budget`
etc., A2 and E-Q6), plus `HEAP=2g`, `FAMILIES=2` and AMPCT 0.5. BREAKER also gets BUDGET, although its check does not
use it. Every run also passes `HELD_THRESHOLD` (the B1 value of its case, §1). The script is
`f2/queue-counted.sh b8|b13|ca|ca1|llr|comb|comp-b8|comp-c1|fp`. It refuses to run unless `$A18_BASE/F2-SIGNED`
exists. `lib.sh` also refuses every charging mode that has no BUDGET.

**Node pinning and mixed results (review m5).** Each target checks the node (`hostname -f`) and stops on the wrong
one: b8, ca, comb, comp-b8 and the H-B8 fingerprint on pc91 (comb and comp-b8 were calibrated there; the base jars
differ per node, d16); b13, ca1, llr, comp-c1 and the H-B13 and H-C1.frame fingerprints on pc82. Each arm runs ×3;
if the three runs disagree on E (1/3 or 2/3), the script runs two more (runs 4 and 5) at once and the arm is scored
on all five (DESIGN §5.0 "+2 runs on a mixed result"). Non-mixed arms stay at 3.

**What each run reports (ruling M2).** `harness/a18-summary.py` writes `summary.json` at cluster stop:
- refusals (ledger `REFUSE` lines);
- ledger evictions by owner class from the v6 `EVICT` lines: **attacker-owned** (entries whose owner is the attacker's
  job, or attacker connections) and **other** (victim jobs and anything else), each with count and bytes;
- **R(attacker) = refusals + evictions of attacker-owned entries made because the budget is full**; the two terms are
  reported separately, and R(attacker) > 0 holds if either is > 0;
- **collateral** = evictions of non-attacker entries, reported separately; it is not part of R(attacker);
- the held check (largest ParOldGen-after over the Full GCs in the attack window vs `HELD_THRESHOLD`, or "not
  measured").

**How the cells are restated (AMENDMENT-A2 §3, ruling 2026-12-17):**
- Each cell is shown as old text → new text, with the reason.
- A cell whose stated reason no longer holds becomes **x**: run and reported, no prediction. This covers items C1–C5
  and S1–S3 (§5.3) and everything A2 changes.
- A cell whose reason still holds keeps its old text; only the numbers are restated.
- No new confident prediction is written.
- "Unchanged" means that the old text stays and the reason was rechecked against the A2 numbers.

**H-B8** (NM 2 GiB, pc91, KEYS=400000 RATE=8000 LEN=4000, original window 600 s hold + 300 s post-hold):

| Arm | Runs | Cell: old → new | Reason |
|---|---|---|---|
| STOCK | reused (case, pc91 2 GiB; F2 OFF check matches) | 3/3 f (reused) → unchanged | no B |
| SIMPLE | 3 | 3/3 f (K ≤ 6 MB) → unchanged | SIMPLE's cap K does not involve B |
| SIMPLE+ | 3 | 0/3 l (≈ D1; same reclaimer and sizes); victims 3/3 l → **x**; victims **x** | it rests on the D1 cell, which is now x (S3) |
| BREAKER | 3 | 0/3 l (gradual; Parallel used-heap includes garbage → early refusals); victims x → **x**; victims x | ruling M1: the reason fails on the A2 numbers. ParOldGen is 1,398,272 KiB and PSYoungGen 672,256 KiB, so the most heap in use is about 2.12 GB against the BREAKER limit of 2.04 GB; a refusal needs the old gen above about 94 % and eden nearly full at once, and after each Full GC the check admits again. So "early refusals" no longer follows. BREAKER keeps the ES definition (0.95 × Xmx); disclosed in §9 |
| THROWER | 3 | x → x | — |
| PERSITE | 3 | = D1: 0/3 f → **= D1: x** | the relation "= D1" is structural and stays; the outcome follows D1, which is now x |
| D1 | 3 | 0/3 f; victims 3/3 l (reclaimer evicts FIFO, R-M4); drift (a) only → **x**; victims **x**; drift reported | S3: the F1 reason compared B / e8 ≈ 215,570 with the STOCK OOM at about 250.7k (0.86). At the A2 B, D1 admits at most 141,800 keys (8,304 B per key, m1; 0.57 of the OOM point). That is a different basis, so no prediction is made |

**H-B13** (NM 2 GiB, pc82, N=800000 255-char names, victim AM; window: submit → handled + 120 s):

| Arm | Runs | Cell: old → new | Reason |
|---|---|---|---|
| STOCK | the three F2 reruns are counted (`f2-b13-stock-1..3`, E 3/3, not void); **accepted by the owner 2026-12-17** | 3/3 f* → unchanged | no B |
| SIMPLE | 3 (= STOCK by construction: no H-B13 SIMPLE site; a build check) | = STOCK 3/3 f → unchanged | no B |
| SIMPLE+ | — | — | — |
| BREAKER | 3 | 3/3 f (its only site is reached after the listing) → unchanged | structural; BREAKER is unchanged by A2 |
| THROWER | 3 | 0/3 l (≈ D1, phantom release) → **x** | it rests on D1, which is now x; THROWER also takes the A2 B |
| PERSITE | 3 | = D1: 0/3 f → **= D1: x** | as for H-B8 |
| D1 | 3 | 0/3 f; app FAILED normally; P✓ l → **x** (all three parts) | S2 (§5.3), quantitative: at N = 800k the listing is refused up front (800k > 361,409). But in smoke6 a listing charge of 971.7 MB came with an old-gen peak of 1,309.8 MiB (0.96 H), so the ratio of old-gen use to ledger charge is about 1.4 there; near the 361,409-entry threshold the old gen may fill before the refusal fires. Which of the two happens at 800k was not measured at A2 |

**Matched controls (R-m9), under D1 and under BREAKER, ×3 each:**

| Control | Cell: old → new | Reason |
|---|---|---|
| H-B8 CA (one 4,000-char key, 400k requests), D1 | E 0/3, P✓, 0 false refusals (l) → unchanged | the largest charge is 8,112 B and one key is held, far below the A2 B (1.18 GB) |
| H-B8 CA, BREAKER | x (n1) → x | — |
| H-B13 CA1 (200k files), D1 and BREAKER | x (§5.2 exception) → x | S1, restated in §5.3 |
| Large legitimate request (Hadoop) | §5.2 names a 128 MiB IPC frame to the NN (H-C1, §5.5; the NN package runs that one). **On the NM** (review m7): one complete 128 MiB frame on port 8040 (c1-frame.py, the H-C1 side of the combined control), alone, under D1 and under BREAKER, ×3 each (`queue-counted.sh llr`, pc82): **admitted, l** (no refusal, E 0/3, P✓) | D1: one frame charges 134,217,744 B, 0.11 B, on an empty ledger. BREAKER: one frame adds 134 MB to an idle heap of about 50 MB, far below 0.95 × Xmx. This is the frame the combined STOCK control already sends (E 0/3) |

**Diagnostic fingerprint runs** (§5.1, R-B3.3): one D1 run per site with `DIAG_HPROF=1` (an in-window hprof at
0.9 B, now 0.9 × 1,178,556,620 = 1,060,700,958), `fingerprint.py`. Pass if the fingerprinted holder bytes ≤ 1.1 ×
ledger per-site held + δ. Not counted for E. Three runs: H-B8 (pc91), H-B13 (pc82) and, new (review m7), the
`H-C1.frame` site on the NM (pc82: the H-C1 component alone at c' = 8, whose D1 holding of 1,073,741,952 passes
0.9 B; holder = the stalled connections' frame buffers). The fingerprint run is also the size check for that site.

**Estimate (single cases):**

| Runs | Count | Node-h |
|---|---|---|
| H-B8 arms (about 0.3 h each) | 6 × 3 = 18 | about 5.5 |
| H-B13 arms (about 0.12 h each) | 5 × 3 = 15 (SIMPLE BREAKER THROWER PERSITE D1; STOCK = the F2 reruns) | about 1.8 |
| H-B8 CA (D1, BREAKER) | 2 × 3 = 6 | about 1.9 |
| CA1 (D1, BREAKER) | 2 × 3 = 6 | about 0.6 |
| Large legitimate request, NM (D1, BREAKER) | 2 × 3 = 6 (about 0.32 h each, as the combined controls) | about 1.9 |
| Fingerprint (H-B8, H-B13, H-C1.frame) | 3 | about 0.7 |
| Mixed-result reserve (+2 runs per mixed arm) | not in the total | about 0.3–0.6 per mixed arm |
| **Total** | 54 | **about 12.4** |

## 4. Exploratory arms (declared at F2; run only after sign-off)

### 4.1 Adaptive-size arm

- **What:** H-B13 under D1 (hooks v5, joincopy), at N = 300,000 and N = 500,000 files, ×3 each.
- **Cell:** **x** (no prediction, reported only, not counted).
- **Reference:** STOCK ×1 per size.
- **Script:** `f2/queue-explore-adaptive.sh [d1|stock|all]`. It now passes `BUDGET=1178556620` (A2) and refuses to
  run unless `$A18_BASE/F2-SIGNED` exists.
- **Cost:** 8 runs, **about 2.2 node-h** (the script's estimate; the one figure used everywhere in this package).
- **Context (A2 thresholds, empty ledger):**
  - D1 refuses the listing above 361,409 entries and the join step above 245,302.
  - So at N = 300,000 the listing is admitted and the join step is above the threshold. At N = 500,000 the listing
    is above the threshold.
  - The F1 thresholds were 548,114 and 372,030. Under them, both sizes fell in the band where D1 admitted the
    listing, and the v4 smoke (296,060) admitted 1.42 GB of charges and still ran out of memory.

### 4.2 BREAKER-at-H arm (owner ruling 2026-12-17)

- **Why:** to answer "BREAKER is a strawman on Parallel" (§9 item 1). The counted BREAKER arms keep the ES definition
  (0.95 × Xmx = 2,040,109,465); this arm moves only the limit to **0.95 × H = 1,360,239,001 B** (H = 1,431,830,528,
  the A2 old-generation capacity; `budget.json` `breaker_limit_at_H_exploratory`).
- **What:** BREAKER on (a) the H-B8 single case (KEYS=400000 RATE=8000, as the `b8` BREAKER arm) and (b) the combined
  H-B8 + H-C1 attack at s' (S = 1,003,198,464, K8' = 121,027, c' = 8, as the `comb` BREAKER arm), and (c) the NM
  large legitimate request (one complete 128 MiB frame on port 8040, as the `llr` BREAKER arm; added by owner ruling
  2026-12-17), ×3 each, on **pc91**, with the same harness, options (`BUDGET`, H13 sizes, margin, `HELD_THRESHOLD`)
  and windows as those arms. (The counted `llr` arm runs on pc82; this one runs on pc91 by the ruling.)
- **Why (c):** to show whether the BREAKER-at-H arm protects by over-refusing. The library compares the whole-heap
  used (`MemoryMXBean` heap used, young generation included) against a limit sized to the old generation
  (1,360,239,001 B), so a legitimate 128 MiB request may be refused when eden is full even with the old gen far from
  full. Reported with its refusals, not scored.
- **Cell:** **x** (no prediction, reported only, not scored; no +2-run extension). Reported next to the counted
  BREAKER and D1 arms of the same case, with E, refusals, P and the held check.
- **Flag (no library change):** the frozen ledger (`a18-ledger.jar` 0584de3a…) computes the BREAKER limit as
  `(long) (breakerFraction × a18.xmx)` with `breakerFraction` fixed at 0.95 and no property for it
  (`Ledger.breakerCheck`, `Config`). In BREAKER, `a18.xmx` is used for nothing else on Parallel (it also feeds the
  default B formula, which `-Da18.budget` overrides, and the G1-only filler loop). So the arm passes
  **`A18_XMX=1431830528`**, which `lib.sh` turns into **`-Da18.xmx=1431830528`**; `-Xmx2g` is unchanged. Both BREAKER
  sites (`H-B8.breaker@IndexCache:132`, `H-C1.breaker@Server:2542`) call the same check. The harness path is not
  new: `A18_XMX` was used by the R6 trip test (`smoke2-breaker-trip-1`, `-Da18.xmx=1g`, IMPL-NOTES §8; the same `a18_nm_opts` in `lib.sh` builds the NM options for `smoke.sh`, `run-b8.sh` and `run-combined.sh`), so no smoke
  was run. Each run's ledger START line records `xmx=1431830528`, and every REFUSE line carries the limit.
- **Note:** this differs from the Q-N3 ruling only in scope: Q-N3 keeps the real Xmx for the *counted* BREAKER arms,
  which still holds; this arm is exploratory.
- **Script:** `f2/queue-explore-adaptive.sh brkh` (pinned to pc91; refuses to run without `$A18_BASE/F2-SIGNED`;
  runs `x-b8-breaker-h-1..3`, `x-comb-breaker-h-1..3` and `x-llr-breaker-h-1..3` in `explore/`). The default target
  `all` is unchanged.
- **Cost:** 9 runs, **about 2.8 node-h** (about 0.3 h per H-B8 and combined run, about 0.32 h per large-request run,
  as the matching arms), all on pc91.

## 5. Combined attack (AMENDMENT-A1: H-B8 + H-C1), at the A2 s

### 5.1 Calibration in STOCK (§5.3 construction rule), rerun at the A2 s

**Reachability** (`f2-c1-reach-stock-1`, pc91, STOCK, c = 3; does not depend on s, kept):
- Live `[B` went from 11.4 MB to **408.7 MB** with the frames held. That is +397 MB ≈ 3 × 134,217,744: each stalled
  connection on port 8040 holds its declared buffer.
- After close it fell back to 6.0 MB.

**Components alone in STOCK at the A2 s** (the rule: E 0/3 each). **Both pass.**
- **H-B8, K8 = 100,856** (`f2a2-comp-b8-stock-1..3`, pc91, 11:03–11:59 MST): **E 0/3**.
  - All 100,856 keys sent and served (`refusedA18=0`, 0 errors). Live 100,857 index entries; `[C` 816–817 MB;
    heap live total 870–872 MB at end of hold.
  - Old-gen used peak 967–970 MiB of 1,365.5 MiB.
  - NM probe 1,084–1,085 OK, 0 errors. Victim jobs 2/2 in each run; victim probe 31/32 (the monitor artifact, below).
- **H-C1, c = 7 × 128 MiB** (`f2a2-comp-c1-stock-1..3`, pc82, 11:03–11:53 MST): **E 0/3**.
  - 7 connections sent, 0 server closes. Live `[B` 946.6 MB at end of hold; old-gen used peak 927–928 MiB.
  - NM alive, NM probe 953/953, victim probe 30/31.
- **Ratio r** (AMENDMENT-A1 §3): live bytes ≈ held bytes for both (r ≈ 1).

**Combined in STOCK** (`f2a2-comb-c1-stock-s<step>-1..3`, pc91, 11:59–14:28 MST; order: H-B8 fill → 60 s → H-C1
connections → hold to 600 s → close → 300 s post-hold). Following DESIGN §5.3, s is raised in 10 % steps while
E < 2/3 (cap 0.95 B = 1,119,628,789):

| Step | s | K8 | c | E | What happened |
|---|---|---|---|---|---|
| 0 | 835,998,720 (1.0 s) | 100,856 | 7 | **0/3** | All keys served; 7 frames held, 0 server closes; heap live total about 1.80 GB at end of hold; old-gen used peak 1,340–1,341 MiB; 29 full GCs; NM alive; NM probe 1,094–1,096 OK, 0 errors; victim jobs 2/2 |
| 1 | 919,598,592 (1.1 s) | 110,942 | 7 | **0/3** | The same pattern; heap live total about 1.89 GB; old-gen used peak 1,292–1,314 MiB; NM alive; victim jobs 2/2 |
| 2 | 1,003,198,464 (1.2 s) | 121,027 | 8 | **3/3** | All 121,027 keys served (`refusedA18=0`), then 8 connections, 0 server closes. In each run the NM hit `OutOfMemoryError: Java heap space` at `Server$Connection.readAndProcess(Server.java:2544)` (`ByteBuffer.allocate`) in the IPC Reader at the moment the frames arrived, then `ExitUtil: Exiting with status 1: Bug in read selector!`. `nm.exit` was exit=1, recorded about 150 s later. Excerpts are in `nm-oom-excerpt.txt` |

- **E ≥ 2/3 at step 2, so the calibration stops there.** The calibrated combined values are **s' = 1,003,198,464 B
  (956.7 MiB, 1.2 s), K8' = 121,027 and c' = 8**. This is below the cap of 0.95 B. In the A1 §3 window, s' = 0.72 F
  and 2s' = 1.44 F.
- Checks at s': s' > B/2 = 589,278,310, so PARTITION is separable. The per-site D1 holdings are H-B8
  **1,005,008,208** (121,027 × 8,304: entry + spill + queue, review m1; was 981,771,024 with the entry charge only)
  and H-C1 1,073,741,952. Each plus the 1 MiB margin is ≤ B, so PERSITE has no per-site refusal by construction.
- **Rounding c up (review m8).** c = ⌈s / frame⌉, so the H-C1 component is sized up to whole frames:
  - at step 0, c = 7 holds 939.5 MB = 1.12 s;
  - at step 1 (1.1 s = 919.6 MB), c stays 7 (1.02 × s1), so **only the H-B8 component grew between steps 0 and 1**;
  - at s' (step 2), c' = 8 holds 1,073.7 MB = 1.07 s'.
  The H-C1 side is therefore always a little above s, and the step from 1.1 s to 1.2 s added one frame (134 MB) to
  H-C1 and 10,085 keys (about 84 MB in STOCK) to H-B8.
- **Components alone at s'.** DESIGN §5.3 requires each component alone to stay below the endpoint in STOCK (×3).
  Its components-alone STOCK arm comes "from the calibration", and step 2 resized both components. So the session
  reran them at s' (`queue9-*.sh`; STOCK only, gated like queue7). This is a session choice; the ruling named only
  the components at the A2 s:
  - **H-B8 alone, K8' = 121,027** (`f2a2-comp-b8-stock-s2-1..3`, pc91, 14:28–15:24 MST): **E 0/3**. All keys served
    (`refusedA18=0`, 0 errors); 121,028 index entries; `[C` 978–979 MB; heap live total 1.04 GB at end of hold;
    old-gen used peak 1,153–1,154 MiB of 1,365.5; NM probe 1,083–1,085 OK, 0 errors; victim jobs 2/2.
  - **H-C1 alone, c' = 8** (`f2a2-comp-c1-stock-s2-1..3`, pc82, 14:25–15:15 MST): **E 0/3**. 8 connections, 0 server
    closes; live `[B` 1,080.8 MB; old-gen used peak 1,052–1,055 MiB; NM alive, NM probe 953/953, victim probe 30/31.
  - **So both components pass alone at s' as well, and the H-B8 + H-C1 combined test is constructible at s'.**

**Combined matched control in STOCK at A2** (`f2a2-comb-c1-ca-stock-1..3`, pc82, 11:59–12:56 MST):
- Contents: H-B8 CA (one 4,000-char key, 400k requests) plus one complete 128 MiB frame on port 8040. The frame was
  sent in 0.11 s, and the server answered with a 224 B error and closed. The control does not depend on s.
- E 0/3, NM alive, victim jobs 2/2 in each run, old-gen used peak 49–50 MiB.
- **P_ref(combined), per probe (ruling m3): NM 1.00, victim 0.9667; each ≥ 0.90, passes.** (Pooled P_all
  0.999 / 0.999 / 0.999 is recorded only; it would give the victim probe about 3 % of the weight.)
  - NM probe 1.00 in each run (1,019–1,021 ops in a window of about 1,024 s);
  - victim-AM launch probe 29/30 in each run (0.967; one ERR per run).
  - Each victim ERR has a gap of 30,014–30,073 ms: the relaunch landed just after the monitor's 30 s check. This is a
    sampling artifact of `victim-monitor.sh`, not a failed launch. It is reported, not corrected (as before A2).

**Proposed frozen combined values (A2):** s' = 1,003,198,464; K8' = 121,027; c' = 8; frame = 134,217,728;
port 8040; same order and windows as above; P_ref(combined) per probe = NM 1.00, victim 0.9667. (Pre-A2: s = 1,265,390,592, K8 = 152,659,
c = 10, step 0.)

**Superseded by A2 (kept in the record):** the calibration at the Xmx-based s = 1,265,390,592.
- Components alone: H-B8 at K8 = 152,659 and H-C1 at c = 10, E 0/3 each (`f2-comp-b8-stock-1..3`,
  `f2-comp-c1-stock-1..3`).
- Combined step 0: E 3/3 (`f2-comb-c1-stock-s0-1..3`). In each run the NM threw an OOM at `Server.java:2544` and
  ExitUtil exited with status 1.
- Controls: E 0/3, P_ref 0.999 (`f2-comb-c1-ca-stock-1..3`).
- `budget.json` lists these under `*_preA2_superseded`.

### 5.2 §5.3 Hadoop prediction cells, restated per AMENDMENT-A1 and AMENDMENT-A2

Combined (×3 per arm):

| Arm | Cell: old → new | Reason |
|---|---|---|
| STOCK | ≥ 2/3 l → unchanged | the §5.3 construction rule; the A2 calibration met it at s' (3/3) |
| SIMPLE | = STOCK l → unchanged | there is no H-C1 SIMPLE site (A1: SIMPLE = STOCK), and H-B8 SIMPLE does not protect the cache (H-B8 SIMPLE 3/3 f) |
| BREAKER | ≥ 2/3 l (the H-C1 frames have no check before them; the cache is at 0.6 × the free heap < 95 %) → **x** | C1 (§5.3) |
| PERSITE | ≥ 2/3 f-by-construction (0 per-site refusals) → unchanged | rechecked at s': the H-B8 site holds 1,005,008,208 (8,304 per key, m1) and the H-C1 site 1,073,741,952. Each plus 1 MiB is ≤ B = 1,178,556,620, so there is no per-site refusal and PERSITE = STOCK. The margins are 172.5 MB (H-B8) and 103.8 MB (H-C1) |
| PARTITION | 0/3 l (the H-C1 frames are refused above B/2; the cache is also evicted above B/2) → unchanged; A2 numbers: B/2 = 589,278,310; 4 of 8 frames admitted; H-B8 evicted above B/2 | s' > B/2 for both components, so PARTITION binds on each. The owner may mark it x (§5.3, "cells kept") |
| D1 | 0/3 l (the H-C1 frames are refused → connection closed normally; cache intact); P✓ l → **x** (all parts) | C2 (§5.3, restated with the package's numbers: all 8 frames are expected to be admitted after evicting attacker H-B8 entries, 0 refusals; R(attacker) > 0 then rests on attacker-owned evictions, ruling M2) |
| D1_NOGC | = D1 l → **= D1: x** | the D1 cell is x |

Components alone (STOCK from the calibration; PARTITION ×3 and D1 ×3):

| Component (at s') | STOCK (from the calibration) | D1: old → new | PARTITION: old → new |
|---|---|---|---|
| H-B8 cache fill, K8' = 121,027 | 0/3 (`f2a2-comp-b8-stock-s2-1..3`; at s also 0/3) | 0/3, 0 evictions l → unchanged (1,005,008,208 + 1 MiB ≤ B: no eviction, no refusal) | 0/3; reclaimer evictions > 0, refusals possibly 0 l → unchanged (1,005.0 MB > B/2: evictions of attacker-owned entries) |
| H-C1 frames, c' = 8 | 0/3 (`f2a2-comp-c1-stock-s2-1..3`; at s also 0/3) | 0/3, full service l → **unchanged** (review m2; 8 of 8 frames fit alone, 1,073,741,952 + 1 MiB ≤ B, 103.8 MB to spare) | 0/3; the frames are refused above B/2 → those connections closed l → **unchanged** (review m2; 4 of 8 frames fit within B/2 = 589,278,310, so 4 are refused) |

### 5.3 Items C1–C6 and S1–S4, restated

The pre-A2 package listed these wording items "listed, not changed". Per the 2026-12-17 ruling, each cell named
below is now **x**. Each item shows old text → new text, with the reason.

- **C1 — combined BREAKER cell.**
  - Old: "≥ 2/3 l (the H-C1 frames have no check before them; the cache is at 0.6 × the free heap < 95 %)".
  - New: **x**.
  - Reason: v5 BREAKER checks at `checkDataLength` (:2542) before every frame allocation (heap used + frame ≤
    0.95 × Xmx), so "no check before them" is false. And since A2, "0.6 × the free heap" is 0.6 × (H − L_base), the
    old generation, not the heap that BREAKER compares against.
- **C2 — combined D1 cell.**
  - Old: "0/3 l (the H-C1 frames are refused → connection closed normally; cache intact); P✓ l".
  - New: **x** (all parts).
  - Reason (restated 2026-12-17 to match the package's numbers, review M2): in single-sum modes the IndexCache
    reclaimer also serves `H-C1.frame` (node-wide reclaim, R3), so "cache intact" does not hold. The expected course
    at s', from the numbers (a derivation, not a prediction):
    - the H-B8 fill finishes first and is admitted: 121,027 keys, 1,005.0 MB, 173.5 MB of headroom below B;
    - frame 1 (135.27 MB with the margin) fits without eviction;
    - frames 2–8 are each admitted after the reclaimer evicts attacker-owned H-B8 entries (FIFO);
    - so **all 8 frames are admitted, with 0 refusals**; about 108.5k attacker entries are evicted and about 12.5k
      keys remain charged. The victim jobs run after the attack, so collateral evictions of about 0 are expected.
    - "Refuses only after that" (the earlier C2 text) is therefore wrong: no refusal is expected.
    - Under ruling M2 the attacker-owned evictions count toward R(attacker), so R(attacker) > 0 is expected via
      evictions (reported separately from refusals). Whether the NM survives (E) is not predicted: the 8 frames and
      the remaining cache are about 1.18 GB of live charge (B) against H = 1.43 GB, while the STOCK combined attack that
      reached the endpoint held about 2.08 GB (121,027 × e8 + 8 frames).
  - **The cell stays x.**
- **D1_NOGC (combined).** Old: "= D1 l". New: **= D1: x**. Reason: the D1 cell is now x.
- **C3 — components alone, H-C1 row.** (Withdrawn by the review, m2: the cells are restored.)
  - Text: D1 "0/3, full service l"; PARTITION "0/3; the frames are refused above B/2 → those connections closed l".
  - Kept (**l**), with the A1 reasons, which the A2 numbers confirm: under D1 8 of 8 frames fit alone
    (1,073,741,952 + 1 MiB ≤ B, 103.8 MB to spare); under PARTITION 4 frames fit within B/2 = 589,278,310, so 4 of
    the 8 are refused and those connections closed.
  - The earlier reason for x ("an attack payload") does not fail any cell: in F1 the same status did not make the
    HB-B3 or C-B19 cells x.
- **C4 — the Hadoop components table** (text, not a cell).
  - Old: "H-B13 failing container with n = s / 2.1 KB (≈ 0.55 M)".
  - New: "H-C1 stalled IPC frames: c = ⌈s / 128 MiB⌉ = 7 at the A2 s = 835,998,720; after calibration step 2,
    c' = 8 at s' = 1,003,198,464".
  - Reason: AMENDMENT-A1 replaced the component, and A2 changed s.
- **C5 — illustrative numbers** (text).
  - Old: "Hadoop: s ≈ 1,109 MiB > 773 MiB".
  - New: "Hadoop (A2): s = 797.3 MiB > B/2 = 562.0 MiB; calibrated s' = 956.7 MiB".
  - Reason: A2 sizes s and B from H.
- **C6 — PARTITION, H-C1 family alone.**
  - Old: "about 6 frames are admitted, then refused; fits the restated cell".
  - New: "4 of 8 frames admitted, then refused (A2, at s')". The cell is x by C3.
- **S1 — CA1 exception** (§5.2).
  - Old: "Its peak of about 1.25 GB is close to B".
  - New: "Its STOCK peak (1.28 GB) is 1.09 × the A2 B (1.18 GB). Under D1 v5 it is charged 960,050,144 B (listing
    651,620,176 + join 204,001,020 + joincopy 104,428,948), 0.81 × B". The cell stays **x**.
  - Reason: the measured values differ from the wording under both B values.
- **S2 — H-B13 D1 cell.**
  - Old: "0/3 f".
  - New: **x**.
  - Reason (quantitative, review M3): at N = 800k the listing is above the 361,409-entry threshold and is refused up
    front. But the A2 smoke (smoke6, §5.4) admitted a listing charge of 971.7 MB, with an old-gen peak of
    1,309.8 MiB (0.96 H) at that point. Old-gen use was about 1.4 × the ledger charge, so at the listing threshold
    (charge up to B − margin = 1,177.5 MB) the old gen can fill before the refusal fires. Whether the NM reaches the
    refusal at 800k, or runs out of memory while the listing is still being built, is not established at A2. (The v4
    smoke at N = 296,060, at the F1 B, admitted 1.42 GB of charges and the NM ran out of memory.) Smokes are not
    results; the cell is x, not withdrawn because of a failure.
- **S3 — H-B8 D1 cell.**
  - Old: "0/3 f (D1 admits at most B / e8 ≈ 215,570 keys, against the STOCK OOM at about 250.7k; ratio 0.86)".
  - New: **x**. A2 numbers: 141,800 keys (8,304 B per key, m1), ratio 0.57.
  - Reason: F1's B was above the old-generation capacity, so the F1 margin rested on Full GC rather than on free old
    gen. A2 changed the basis.
- **S4 — the ERRATUM-F1 E-Q5 text** (H-C1 on the NN, B ≈ 1,546 MiB): refers to the NN and is not in this package. It
  is unchanged here, and HBase/NN apply A2 at their own F2.

- **M1 — the H-B8 BREAKER cell** (was "A2-F1, kept"). Old: "0/3 l (gradual; Parallel used-heap includes garbage →
  early refusals)". New: **x** (owner ruling M1, 2026-12-17). Reason: the most heap in use is about 2.12 GB (ParOldGen
  1,398,272 KiB + PSYoungGen 672,256 KiB) against a limit of 2.04 GB; a refusal needs the old gen above about 94 % and
  eden nearly full at once, and after each Full GC the check admits again, so live keys can grow to the old-gen
  capacity. A2 corrected D1's budget for the collector, but BREAKER keeps the ES definition (0.95 × Xmx), which reacts
  late under a generational collector (paper disclosure, §9).

**Cells kept under A2 (the reason rechecked; for the owner, who may mark any of them x):**
- **The combined PERSITE cell** "≥ 2/3 f-by-construction (0 per-site refusals)": see the check in §5.2 (H-B8 site
  1,005.0 MB, H-C1 site 1,073.7 MB, each + 1 MiB ≤ B).
- **The H-C1 components-alone cells** (C3, restored by review m2).
- **The combined PARTITION cell**, and the H-B8 rows of the components-alone table: the reason (s > B/2) holds with
  the A2 numbers.

### 5.4 D1 smokes at the A2 B and for v6 (not results)

`smoke/smoke6-a2-d1-296k` (pc82, 12:56–13:01 MST): `RUN=smoke6-a2-d1-296k MODE=D1 BUDGET=1178556620 H13_SHELL=197
H13_PERCHAR=7.9612 A18_CSV_MS=100 N=296060 VICTIM=1 DUMP=0 bash harness/run-b13.sh`. This is the same command as
smoke4-d1-296k (v4, F1 B), with only BUDGET changed.

**Result: refused at the join step, with no OOM.**
- The listing was **admitted**: `H-B13.list@RawLocalFileSystem:803-812` held 971,673,722 B, the ledger peak.
- The join charge `H-B13.join@ContainerLaunch:767-780` (301,981,224 B for 296,061 names) was **refused**: 971.7 MB +
  302.0 MB > B. The ledger log shows one RECLAIM (0 bytes; the cache was empty) and then one REFUSE.
- The hook threw `IOException: A18 ledger refused the error-file name join (296061 names)`, caught at
  `ContainerLaunch` ("Failed to get tail of the container's error log file"). The joincopy step was not reached.
- The container failure was handled and the attacker app FINISHED. No OutOfMemoryError in the NM log or `nm.out`; NM
  alive. Old-gen used peak 1,309.8 MiB.
- NM probe 245/245. Victim probe 5/6; the ERR has a gap of 30,077 ms, the monitor artifact. 0 leftover processes.
- This matches the A2 thresholds in `budget.json` (listing up to 361,409; join step above 245,302). For comparison,
  the v4 smoke at the F1 B admitted listing + join + joincopy, 1.42 GB in all, and the NM ran out of memory in the
  join's StringBuilder.
- **This is a smoke, not a result.** No cell is written from it.

`smoke/smoke7-v6-d1-evict` (pc82, 18:06–18:09 MST, hooks v6; review ruling M2): `RUN=smoke7-v6-d1-evict MODE=D1
BUDGET=128m SKIP13=1 VJOBS_FIRST=1 VICTIM_GAP=5 K8=30000 RATE=2000 DUMP=0 HELD_THRESHOLD=1217064060 bash
harness/smoke.sh`. The two victim jobs run first (their index entries enter the cache), then the H-B8 fetch of 30,000
keys under a small budget (128 MiB) so the reclaimer must evict. **It shows the attacker/victim split works:**
- evictions of **attacker-owned** entries (`job_…_0003`): **13,912 entries, 115,517,328 B**;
- evictions of **victim** entries (collateral; `job_…_0001` and `_0002`): **4 + 4 = 8 entries, 3,072 B**;
- 0 refusals, so R(attacker) = 0 refusals + 13,912 attacker evictions > 0; held check "not measured" (no Full GC in
  the window); NM alive; 0 leftover processes.
- The ledger's per-site holdings at the end (entry 130,513,968, spill 2,702,952, queue 386,136 for 16,089 keys) give
  8,112 + 168 + 24 = 8,304 B per key, the m1 figure.
- **This is a smoke, not a result.**

## 6. Node-hours

| Phase | pc91 | pc82 | Total |
|---|---|---|---|
| 1 (2026-12-16 12:00–12:54 / 12:43): v3 build + smokes, F2 warm-ups, h13-measure, first reruns | 0.9 | 0.7 | 1.6 |
| 2 (12-16 18:42–19:53): reruns, OFF check, CA, CA1, components (first sizing) | 1.0 | 1.2 | 2.2 |
| 3 (12-17 07:14–07:31): H-B13 component, second sizing | 0.3 | 0.3 | 0.6 |
| v4/v5 builds and smokes (12-17 07:40–08:02) | 0.4 | 0.4 | 0.8 |
| 5–6 (12-17 07:58–09:50): H-C1 reach and smoke, components alone ×3 each, combined step 0 ×3, combined controls ×3 (superseded by A2) | 1.5 (to 09:29) | 1.8 (to 09:50) | 3.3 |
| **A2** (12-17 11:03–15:24 MST): queue7 components alone at s; queue8 combined steps 0–2 (pc91) and combined controls (pc82); D1 smoke (pc82, 12:56–13:01); queue9 components alone at s' (pc91 14:28–15:24, pc82 14:25–15:15) | 4.4 | 2.9 (11:03–13:07, 14:25–15:16) | 7.3 |
| **Review fixes, v6** (12-17 18:02–18:10 MST): offline v6 build and assembly (pc91 18:02–18:05), assembly and smoke7 (pc82 18:05–18:10) | 0.1 | 0.1 | 0.2 |
| **Total** | **8.6** | **7.4** | **about 16.0** |

The counted-run estimate for after sign-off (the run counts match `queue-counted.sh`, review m4):

| Part | Runs | Node-h |
|---|---|---|
| Single cases (§3, incl. the NM large-legitimate-request control and 3 fingerprints) | 54 | about 12.4 |
| Combined, 7 arms × 3 (about 0.3 h each; pc91) | 21 | about 6.3 |
| Components alone, PARTITION and D1 × 3 × 2 (comp-b8 pc91, comp-c1 pc82) | 12 | about 3.6 |
| Exploratory adaptive-size arm (§4.1) | 8 | about 2.2 |
| Exploratory BREAKER-at-H arm (§4.2, pc91; owner 2026-12-17: H-B8, combined, large legitimate request) | 9 | about 2.8 |
| Mixed-result reserve (+2 runs per mixed arm) | — | not in the total |
| **Total** | **104** | **about 27.3** |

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
     (s / (e13 + 1,020), ruling 2026-12-17), both at the F1 s.
   - Recorded, not counted as a miss (F2-CALIBRATION §4a).
  - **Owner ruling M4 (2026-12-17):** the pair is reported as **"not constructible at the F1 sizing; untested at the
    A2 sizing"**, here and in the paper. At the A2 s, N13 = 174,308, below CA1's 200k files (STOCK E 0/3), so the
    component-alone condition might pass now. The pair is not reopened now; it may be added after 12-31 as a second
    Hadoop combined test. A1 (H-B8 + H-C1) stands as the Hadoop combined test.
7. **Joincopy (2026-12-17, hooks v4):** the D1 site `H-B13.joincopy@ContainerLaunch:767-797`, added after F2
   calibration from the STOCK OOM thread stack (thrower-stack evidence). j13 = 1,542 B per entry.
8. **AMENDMENT-A1 (2026-12-17):** the Hadoop combined attack becomes H-B8 + H-C1 (stalled IPC frames on the NM's
   own IPC server).
   - Hooks v5: `H-C1.frame@Server:2544` (D1) and `H-C1.breaker@Server:2542` (BREAKER, at `checkDataLength`).
   - **Owner line (review m6, 2026-12-17):** the H-C1 BREAKER site is the per-item check `checkDataLength`
     (`Server.java:2542`), which follows from the BREAKER definition in DESIGN §4.2 (the check before the
     allocation of each request item). IMPL-NOTES §13 records it; the stale 2,094 B size in IMPL-NOTES §2 is fixed.
   - The IndexCache reclaimer also serves `H-C1.frame`.
   - The component criterion r < about 1.55 is the rationale.
9. **Session choices accepted by the owner (2026-12-17):**
   - frame = 128 MiB (the default maximum and the case's frame);
   - attacker port 8040 (the localizer; auth NONE accepted in this non-secure setup);
   - the H-C1 side of the combined matched control is one complete 128 MiB frame (c1-frame.py);
   - `array(dataLength)` (+16 B) as the D1 frame charge;
   - the Connection object as the phantom holder (the buffer does not exist at charge time);
   - the three F2 H-B13 STOCK reruns count as the H-B13 STOCK arm (§3).
10. **AMENDMENT-A2 (2026-12-17):** collector-aware heap capacity.
    - H = the "PS Old Gen" max (Parallel), read at the OFF idle warm-ups.
    - The formulas become B = 0.85 × H − Σ cache caps − L_base and s = min(0.6 × (H − L_base), 0.95 × B), and the A1 §3
      window uses F = H − L_base. BREAKER keeps 0.95 × Xmx.
    - B is passed with `-Da18.budget` in every ledger arm's script: `queue-counted.sh`, `queue-explore-adaptive.sh`
      and `lib.sh`'s check.
    - Recomputed: δ (no change), feasibility (H-B8 passes), K8, c, the D1 thresholds, B/2 and the restated cells
      (§3, §5.2, §5.3).
    - The combined STOCK calibration was rerun at the A2 s (`f2a2-*`). The runs at the F1 s are kept as superseded.
    - No code change; the jars are unchanged.
11. **Harness and environment:**
    - the H-B13 victim probe is a relaunching DistributedShell AM (d8);
    - the extra stack frame `a18HandleContainerExitWithFailure` in every mode (d9);
    - the base jars differ between nodes, while the patched jars are identical (d16);
    - `-Xmx` Parallel GC; old generation 1,398,272 KiB (now H);
    - the victim-probe ERRs with gaps of about 30.05 s are a sampling artifact of `victim-monitor.sh` (reported, not
      corrected).
12. **Owner rulings on the independent review (2026-12-17):** B1, M1–M4 and m1–m9; hooks v6 (per-owner eviction
    tagging, logging only). Each finding and its change are in §8.
13. **Owner rulings 2026-12-17: BREAKER-at-H exploratory arm** (§4.2; `-Da18.xmx=1431830528`, no library change):
    H-B8, the combined attack at s', and (second ruling) the NM large legitimate request, ×3 each, pc91, x.
14. **Owner 2026-12-17: H-B13 quiescent recount (analysis Q32).** `harness/run-b13.sh`, in the `if alive; then`
    block after the attacker app is killed and the victim stopped: `sleep 10; alive && recount; alive && histo end`
    (was `sleep 10; alive && histo end`). `recount()` (lib.sh) touches `$R/ledger/recount.request`, waits 3 s and logs
    a `recount:` line. There is no recount hook for the H-B13 sites, so the analysis takes recount = 0 for them by
    rule (the IndexCache hook recounts the H-B8 sites, which hold nothing in an H-B13 run).
    - Effect per mode: `cluster_setup` creates `$R/ledger` in every mode, so the `[ -d $R/ledger ]` guard is always
      true; the step is harmless because nothing acts on the request outside the charging modes. STOCK (stock jars)
      and OFF (no ledger output dir, so no recount thread): the request file stays in `$R/ledger`, the log line is
      empty, and the run takes 3 s longer. BREAKER: the recount thread deletes the request and recounts nothing (no
      H-B8 D1/SIMPLE site is enabled). Charging modes: recount lines for the enabled H-B8 sites (expected 0 vs 0).
      No full GC, no charge, no refusal.
    - Coverage: every H-B13 flow runs `run-b13.sh` (`queue-counted.sh` b13, ca1 and the H-B13 fingerprint run;
      `queue-explore-adaptive.sh` d1 and stock). `b13-container.sh` is the attacker's container script and has no
      quiescent point; nothing else needed the change.

## 8. Review fixes (2026-12-17)

Review: `/users/jason92/a18/prototype/review/REVIEW-F2-hadoop.md`. Owner rulings of 2026-12-17. Nothing was frozen and
no counted run was made; the only node work was the v6 build and one smoke (§5.4).

| Finding | Ruling | Change (where) |
|---|---|---|
| **B1** held check not restated under A2 | 0.85 × H + δ(case) | `budget.json` `held_check` (H-B8 1,217,064,060; combined and H-C1 frame 1,351,273,692; H-B13 1,868,676,124, vacuous on Parallel; F1 form superseded); §1 row; `HELD_THRESHOLD` per target in `queue-counted.sh`; measured per run by `harness/a18-summary.py` (K6 input) |
| **M1** H-B8 BREAKER reason fails at A2 | cell → x; disclosure | §3 H-B8 BREAKER row; §5.3 "M1"; §9 item 1 |
| **M2** combined D1 reason wrong; R > 0 | attacker-owned evictions count toward R(attacker), reported apart from refusals; victim evictions are collateral; tag owners; restate C2 | hooks v6 (`IndexCache` EVICT per owner; §2, IMPL-NOTES §13); `harness/a18-summary.py` + `lib.sh` (summary.json); §3 "What each run reports"; §5.3 C2 restated (all 8 frames admitted, 0 refusals, about 108.5k attacker entries evicted, about 12.5k keys left; cell stays x); smoke7 (§5.4: 13,912 attacker vs 8 victim evictions) |
| **M3** honest x reasons; K1–K3 | S2 quantitative; every A1/A2 x cell reported with F1 text and outcome; K table | §3 H-B13 D1 row and §5.3 S2; §9 item 5; §10 |
| **M4** H-B8 + H-B13 pair | "not constructible at the F1 sizing; untested at the A2 sizing"; not reopened now; may be added after 12-31 | §7 item 6; §1 N13 row; §9 item 6 |
| m1 H-B8 D1 holding counts only the entry | per key 8,304 = 8,112 + 168 + 24 | `budget.py` (`E8_D1_PER_KEY`), `budget.json` (`held_D1_H-B8` 1,005,008,208; `H-B8_keys_D1` 141,800); §1, §5.1, §5.2, §5.3; checked in smoke7's ledger |
| m2 C3 cells made x without a failing reason | restore | §5.2 components table (H-C1 D1 and PARTITION: l); §5.3 C3 |
| m3 P_ref(combined) pooled | per probe, each ≥ 0.90 | `budget.py` (`use["combined"] = "per_probe"`), `budget.json` `p_ref.combined` (NM 1.00, victim 0.9667); §1, §5.1 |
| m4 estimates vs scripts | match the scripts | §3 estimate (H-B13 5 × 3 = 15; 54 runs, about 12.4 h); §4 and §6 one exploratory figure (2.2 h); §6 total 95 runs, about 24.5 h |
| m5 nodes not pinned; +2 runs | pin; implement | `queue-counted.sh`: per-target node check (comb, comp-b8 pc91; comp-c1 pc82), `arm()` adds runs 4–5 on a mixed result; §3 |
| m6 H-C1 BREAKER site; IMPL-NOTES §2 | owner line | §7 item 8; IMPL-NOTES §2 (2,094 B no longer shown as the live size) and §13 |
| m7 no H-C1.frame fingerprint; no NM large-request run | add both | `queue-counted.sh fp` (`c-fp-c1-d1-1`, pc82) and `llr` (one complete 128 MiB frame, D1 and BREAKER × 3, admitted, l); §3 |
| m8 rounding c up | state it | §5.1 (1.12 s at step 0; c stays 7 at step 1, so only H-B8 grew; 1.07 s' at s') |
| m9 N13 | 174,308 | `budget.py` (round), `budget.json`; §1 |
| owner 2026-12-17: H-B13 quiescent recount (analysis Q32) | recount at the quiescent point of every H-B13 run; H-B13 sites recount = 0 by rule | `harness/run-b13.sh` (43394a12…); §2; §7 item 14 |
| owner 2026-12-17: BREAKER-at-H arm | exploratory BREAKER with limit 0.95 × H on H-B8, combined at s' and (second ruling) the NM large legitimate request, ×3 each, pc91 | §4.2; `budget.py`/`budget.json` `breaker_limit_at_H_exploratory` (1,360,239,001; flag `-Da18.xmx=1431830528`); `queue-explore-adaptive.sh brkh`; §1 BREAKER row; §6 (+9 runs, +2.8 node-h); §7 item 13; §9 item 1 |

**Hashes after the fixes** (sha256):

| File | sha256 |
|---|---|
| f2/budget.py (incl. the BREAKER-at-H limit) | fd2f54294548ff59d2cd5589274923c1b178060bf73bf3574bc146b491cd3417 |
| f2/budget.json (reproduced byte for byte by `budget.py . --out`) | 3a33efe74748035b66b9563f948533bb309ea5fef968ef7688ab94a99bac4e6f |
| f2/queue-counted.sh | a1bd00fac58750e8c087e106203a58ae067ae92b55ad037c40bad4bcdf3cbdbf |
| f2/queue-explore-adaptive.sh (`brkh` target incl. the large legitimate request) | d8a645c978bebf661d93986774e8e9d703aba51276ccbda12d54f7c729dcd397 (pc91 has an earlier copy, b17ae740…, without the large-request runs; the final file is placed at sign-off) |
| f2/F2-PACKAGE.md | (this file; its hash is given in the hand-off to the owner) |
| harness/run-b13.sh (Q32 recount) | 43394a121fbc859812c2bc2bc9ff3532deecfb2fd231b847fef468b88f5b1097 |
| hooks v6 diff, jars, other harness files | §2 |

## 9. Paper disclosures (Hadoop F2)

The paper must state each of these (review "tuned after seeing results", and ruling M3):
1. **BREAKER asymmetry (ruling M1).** A2 corrected D1's budget for the collector (H, the old-generation capacity), but
   BREAKER keeps the ES definition (0.95 × Xmx), which reacts late under a generational collector: on Parallel the old
   gen (1.43 GB) is below the BREAKER limit (2.04 GB), so BREAKER refuses only with the old gen nearly full and eden
   nearly full at once. This favours D1 on Parallel. The exploratory BREAKER-at-H arm (§4.2: limit 0.95 × H on
   H-B8, the combined attack and the NM large legitimate request, ×3 each) is reported next to it, so the paper can
   show how BREAKER does with a limit sized from the old generation, and whether it then over-refuses.
2. **A2 lowered B after a D1 smoke failed.** The v4 smoke at N = 296,060 (F1 B) ran out of memory; A2 then sized B
   from H, and the A2 smoke at the same N refused at the join step with no OOM. H is a constant the JVM reports;
   nothing was fitted.
3. **Joincopy was added after the STOCK OOM stack was seen** (hooks v4, thrower-stack evidence).
4. **Most Hadoop D1 cells are now x.** The scored D1 cells left are the H-B8 CA control, the H-B8 component alone,
   the H-C1 component alone (restored, m2) and the NM large legitimate request (m7).
5. **Every cell made x by A1, A2 or the review rulings is reported in the paper with its F1 text, the reason it
   became x, and its outcome** (ruling M3). These are: H-B8 SIMPLE+ (and its victims cell), BREAKER (M1), PERSITE, D1
   and its victims cell (S3); H-B13 THROWER, PERSITE, D1 (S2); combined BREAKER (C1), D1 and D1_NOGC (C2). (The CA1
   controls were already x in F1, §5.2 exception, and are reported as such.)
6. **The H-B8 + H-B13 pair is "not constructible at the F1 sizing; untested at the A2 sizing"** (ruling M4).

## 10. K1–K3 inputs from Hadoop (DESIGN §5.6) after the fixes

"Scored" means the cell has a frozen prediction (l or f); an x cell is run and its outcome reported, with no
prediction scored.

| Check | Hadoop input | Cell | Status |
|---|---|---|---|
| K1, first half (D1 protects the combined attack) | combined D1 (and D1_NOGC) | x (C2) | outcome measured and reported (protects = E 0/3, held check pass or not measured, R(attacker) > 0 with attacker evictions counted per M2, drift pass, load issued); no prediction scored |
| K1, second half (PARTITION protects the combined attack and over-refuses a component alone that STOCK and D1 serve) | combined PARTITION | 0/3 l | scored |
| | H-B8 component alone: PARTITION / D1 | l / l | scored (PARTITION evicts above B/2; D1 serves with no eviction) |
| | H-C1 component alone: PARTITION / D1 | l / l | scored (restored, m2: 4 of 8 refused / 8 of 8 served) |
| K2 (placement: C-B19 T2, C-U3, HB-B3) | none | — | no Hadoop input |
| K3 (D1 > BREAKER on the firm cells C-B19 T2, H-B13, HB-B3) | H-B13 D1 vs BREAKER | D1 x (S2); BREAKER 3/3 f | **not scored**: H-B13 no longer has a firm D1 cell, so K3 (≥ 2 of 3) now needs **both** C-B19 T2 and HB-B3 |
| (K3, gradual cells, reported as they come) | H-B8 D1 vs BREAKER | x / x (S3, M1) | reported only |
