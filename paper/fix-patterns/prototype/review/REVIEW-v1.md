# Independent review of `DESIGN.md` (A18 step 2, holder-placed byte ledger), before the F1 freeze

*Reviewer: independent subagent, 2026-12-11. Read: `DESIGN.md` (676 lines), the 9 case files and their `amendments.md`
(paths taken from `paper/fix-patterns/raw.jsonl`), `experiments/OOM-exp/verification-protocol.md` ("VP"),
`paper/fix-patterns/prototype/prior-art.md` ("PA"), and the pinned source under `systems/*/source`. Not read (as instructed):
`DESIGN-draft.md`, `notes-checks.md`, `~/a18/phase0/`. Nothing was run on any node, and nothing in the repository was changed.
Line numbers like "D:123" refer to `DESIGN.md`. Case files are abbreviated as (case, line).*

Severity: **blocker** = the freeze would lock in a test that cannot support the claim, or rules that fail for reasons
unrelated to the ledger. **Major** = a reviewer would likely reject the result, or a prediction is very likely wrong for
a known reason. **Minor** = fix it for the record.

---

## 0. Hook locations I re-checked in the pinned source

| Cited (DESIGN) | Source | Result |
|---|---|---|
| C-B19 `Compressor.java:177`, `:179-184`, `:197-199` (D:293-294) | `cassandra/.../transport/Compressor.java:176-199` | **OK**: `readRawBytes` at 176, declared length from the first 4 bytes at 178-181, `heapBuffer(uncompressedLength)` at 183-184, `output.release()` in the catch |
| C-B19 `PreV5Handlers.java:105-106`, `:153`, `:224` (D:293, 340) | `PreV5Handlers.java:100-110`, `:151-153`, `:219-226` | **OK**: `releaseItem` uses `bodySizeInBytes` (compressed); `checkLimits` charges `header.bodySizeInBytes`; `pauseConnection` → `setAutoRead(false)` |
| H-C1 `Server.java:2541-2544`, `:2553` (D:299, 344) | `hadoop-common/.../ipc/Server.java:2538-2553` | **OK**: `checkDataLength` then `ByteBuffer.allocate(dataLength)` before any data arrives; `data = null` once the frame is complete |
| H-B8 `IndexCache.java:102-103`, `:119`, `:130-132`, `:178-186` (D:298, 343) | `IndexCache.java:97-133`, `:177-186`, `:188-195` | **OK**, with one consequence for the design (finding M4): `freeIndexInformation` loops only `while (totalMemoryUsed > totalMemoryAllowed)`, i.e. on the 24 × P counter |
| HB-B3 `ServerRpcConnection.java:537`, `:625-647`; `ByteBufferOutputStream.java:78-81`, `:98-103`; `CellBlockBuilder.java:294-300` (D:302, 346) | the same files | **OK**: `totalRequestSize = buf.limit()` at 537; the call-queue check at **581-591 runs before** `createCellScannerReusingBuffers` at 622-623; the catch at 625-647. `CellBlockBuilder` lives in **hbase-client** |
| HB-B2 `MasterRpcServices.java:619-627` (D:303) | the same file | **OK**: `getErrorMessage` at 621, concatenation at 623, `LOG.warn` at 624, `rsFatals.add` at 625 |
| HB-S8 `MemStoreLABImpl.java:335` (D:304) | the same file | **OK**: `chunkCreator.getChunk()` |
| H-B13 `RawLocalFileSystem.listStatus:805-812`, `ContainerLaunch:780` (D:300-301) | the same files | **OK** |
| C-U3 `StorageProxy.java:2197-2230`, `ReadCommand.java:709-722` (D:295, 341, 373) | the same files | Lines OK, **but the paths behave differently at shipped defaults** (finding m4): the `catch (RejectException)` at 2213-2219 rethrows unless `command.isTrackingWarnings()`; the size tracker at 709-722 is not attached at all unless read thresholds are on (`shouldTrackSize`, `ReadCommand.java:656-669`) |
| C-C10 `ReadResponse.java:197-203`, `:338` (D:296-297) | the same file | **OK** |

The citations are accurate. The problems below are about design and method, not about the citations.

---

## 1. Blockers

### B1. C3 ("one summed node-wide budget") is never tested against a non-summed alternative
- **Where:** C3 at D:47-51. Arms at D:81, D:338-348 and D:386-391. Totals and go criteria at D:514-527.
- **Evidence:**
  - Every case has a single dominant holder: one site, or one site family per case (D:291-304).
  - No arm uses a *per-site* or *per-subsystem* budget at the same D1 sites. SIMPLE does sum its counters, but K ≪ U in
    every bypass case (that is how the cases were selected: VP:43-44, "U > C, K ≤ C"), so the summation never matters.
  - No run combines two holders in one daemon.
  - So no result can tell "one summed budget" apart from "a separate cap at each analysis-derived site". In the convergence
    cases (H-C1, C-C10, HB-S8), the sum is over many instances of *one* site, which a per-site cap also bounds.
- **Why it matters:** C3 claims that the summed budget is what closes the three classes. As planned, the evaluation
  supports only "a cap at the derived sites closes them".
- **Fix (cheap, uses existing harnesses):**
  - Add one arm, **D1-PERSITE**: the same hooks, with each site capped separately.
  - Add one **combined-attack** condition per system, using two cases that already share a daemon:
    - Cassandra node: C-B19 flood plus C-U3 readers;
    - Hadoop NM: H-B8 keys plus H-B13 listing;
    - HBase RS: HB-B3 bombs plus HB-S8 stores.
  - Each attack is sized to stay under its own per-site cap, with the two together above the heap.
  - Predict at F1: PERSITE fails, D1 protects.
  - Run STOCK, D1-PERSITE and D1, ×3 each. That is about 3 × 9 short runs.
  - Without this, weaken C3 to "a cap at analysis-derived sites" and drop "summed" from the claim.

### B2. The C1 derivation reads the cases' own fixes, and it is evaluated on the cases it was derived from
- **Where:** inputs at D:260-263 ("V4 interventions", "the case's `harness/*.diff`"). Expected output at D:289-304,
  "hand-derived … the tool's output will be compared to this". Review at D:284-287.
- **Evidence:** several interventions are already the D1 charge point:
  - HB-B3 `harness/intervention-B3.diff` bounds the decompressed size at the decompress (case HB-B3 L16-30);
  - HB-S8 `harness/S8-I2-charge-chunk.diff` charges each chunk (case S8 L429, L435);
  - H-B8 `harness/i1-i2.diff` I1 charges the whole entry (case B8 L340);
  - C-B19 I1 and I2 charge or cap the decompressed length (case B19 L195, L397-405).

  A tool that reads those diffs "derives" the fix it was handed. The reference table (§3.2) is written first, and the
  review then "keeps/edits/adds" rows until they match it. That makes the reported counts measure agreement with the
  author, not derivation. Every D1 hook is also tested only on the case it came from. A reviewer will call this "9
  hand-written patches" (PA:163-165 already expects that attack).
- **Fix:**
  1. Remove the V4 intervention text and the harness diffs from the tool's inputs. Keep the dump and histogram, the thrower
     stack, the protection map and the clue rows.
  2. Freeze `derive_points.py` at F1. Run it once and hash its raw output before anyone reviews it. Report the rank of the
     final site in the tool's list, plus precision and recall against the final rows.
  3. Report a **THROWER baseline**: a charge at the allocation in the OOM thrower frame only. In most cases the thrower is
     the D1 site (H-C1 `:2544`, HB-B3 `ByteBufferOutputStream.allocate`, C-B19 `:184`, C-U3 `readComplexColumn`, H-B13
     `listStatus:809`/`join`). Say per row which evidence was needed: thrower only, dump holder, clue row, or the
     protection-map lifetime (for release points). The analysis plausibly adds value in the **release points** and in
     the non-thrower sites (HB-S8 pool and owner, HB-B2 retained copies, C-C10 local versus remote). Claim that, not the
     thrower site.
  4. Add at least one **held-out** run per system: the same D1 build, an attack path not used for the derivation. Ready-made
     examples: the H-C1 ResourceManager arm (case C1 L326: the same `ipc.Server`, port 8032), the HB-B3 HMaster side arm M
     (case B3 L30), and, for Cassandra, one reserve case. Also run `derive_points.py` read-only over the other verified
     cases in `raw.jsonl` and report how many it proposes points for that the 9-case build does not cover (the
     completeness non-claim, D:57-59, with a number).

### B3. Several per-run rules fail, or cannot fail, for reasons unrelated to the ledger
- **Where:** H at D:441-444, drift at D:450, "protects" at D:453, D5 windows at D:405-411.
- **Evidence and failure modes:**
  1. **Drift ≤ 2 % of B, 60 s after the attack (D:450).** `used` includes the non-droppable pool counters (D:155-157)
     and the pooled HB-S8 chunks, which "stay charged" (D:304, D:233).
     - HB-S8: the attacker's cells and chunks stay in the memstore until a flush, and the chunk pool keeps up to
       ⌊0.4 × heap × 0.9 / 2 MiB⌋ ≈ 356 chunks ≈ 712 MiB at 2 GiB (case S8 L84-86, L245). Drift therefore fails by
       construction, and "protects" is unreachable for HB-S8 D1 and D1+4, although D:508 predicts protection.
     - H-B8: the entries "outlive the application" (case B8 L35-36, L458), so under D1 (no D4) the ledger stays full after
       the attack. Drift fails again, although D:500 predicts D1 protects.
  2. **H = max post-GC heap ≤ B + L_base + δ (D:442-443).**
     - On Parallel (Hadoop) and CMS (HBase), the heap after a young GC includes dead old-generation objects. Refused bombs
       and old buffer generations (HB-B3 c1…c6, HB-B2 copies) are exactly such garbage, so H can fail with the ledger
       working.
     - δ includes "the largest single charge". For HB-B3 at 2 GiB that is c6 ≈ 400 MB on a 1,365 MiB old generation (case
       B3 L16-30), which makes H nearly vacuous there.
     - The bound leaves out the cache occupancy that B deliberately subtracts (C_cache, D:147-152). A block cache or key
       cache that fills during the window fails H with no ledger fault.
  3. **Histogram check (D:444).** A `jmap -histo:live` *after* the window compares generic classes (`byte[]`, `char[]`,
     `String`, `ArrayCell`) with the ledger's per-site held bytes. After the window the per-site held bytes should be
     about 0, while the baseline `byte[]` is large, so the check fails by construction. Class histograms cannot identify a
     holder.
  4. **D5 conditions (D:405-411) are vacuous.** STOCK dies within seconds (HB-S8, about 11 s; H-B8, 61-129 s, case B8
     L21-22), so "every STOCK run reaches the endpoint inside the shorter window" always holds. The window matters only
     for the *ledger* arms: whether protection is sustained, whether drift appears, whether victims run afterwards. The
     shortening is therefore unconditional in effect, and it removes exactly the evidence that D1 holds over time.
- **Fix:**
  - Drift: define it on the ledger's *own* D1/SIMPLE+ charges only, net of what is still legitimately held. Measure it
    after the holder's natural release point (application killed plus cache eviction for H-B8; a flush, or reading the
    pool as SYSTEM, for HB-S8).
  - H: use the occupancy after an old-generation collection (Parallel/CMS full GC or CMS remark; G1 after mixed
    collections or remark), and compare it with (1 − h)·Xmx + measured cache occupancy + δ. Fix δ as a number per case at
    F2, excluding any refused charge.
  - Replace the histogram check by an in-window holder fingerprint taken in one diagnostic run per case, as the cases
    themselves did with array-size fingerprints and paths to GC roots (case C1 L320, case B3 L636).
  - D5: tie the window to the *ledger* arms. Keep the original window for at least D1 and D1+4, or justify the short
    window from the ledger-arm expectations, and require "offered load fully issued" (see M8).

---

## 2. Major findings

### M1. There is no strong baseline; SIMPLE ≈ STOCK by construction, so G1 is close to a tautology
- **Where:** SIMPLE definition at D:331-336. Table at D:338-348. D1 ⊇ SIMPLE at D:315-316. G1 at D:521-522.
- **Evidence:**
  - In every bypass case the existing counter K is far below the holder U. This is the selection criterion: VP:43-44,
    and the case summaries (HB-S8 K ≤ 0.17 % of C; H-B8 ≤ 6 MB of 10 MiB; C-B19 4 MiB; HB-B3 0 B of call queue).
  - So SIMPLE runs STOCK plus a sum that never approaches B. The predicted "SIMPLE E 3/3" in 8 cases restates the case
    selection. Counting "D1 > SIMPLE" as the headline (G1, ≥ 5 of 8) is not evidence for C1–C3.
  - The baseline an ATC/OSDI reviewer will expect is missing: an **Elasticsearch real-memory parent breaker**. At the
    existing points (and at the frame check for H-C1), admit only if heap used + request ≤ 0.95 × Xmx, with ES's
    "induce a GC, then re-check" step (PA:111).
  - That baseline might protect the accumulation cases (H-B8, HB-S8, C-U3 under slow growth) without any
    analysis-derived placement. If it does, that is an important and honest result for C1/C2. If it does not (C-B19,
    HB-B3, HB-B2: one allocation larger than the headroom), that is the cleanest evidence for C1.
- **Fix:**
  - Add a **REAL** arm (ES parent-breaker semantics at the SIMPLE points) on all 9 cases, ×3. It is about 1 h of
    implementation, because the points already exist as SIMPLE hooks.
  - Make the headline comparisons D1 vs SIMPLE+ (placement at equal quantity) and D1 vs REAL.
  - Report D1 vs SIMPLE as a STOCK-equivalence check only.
  - Rewrite G1 accordingly.

### M2. C2 ("count the bytes actually held") is not isolated, and several "held" sizes are constants fitted to the attack
- **Where:** C2 at D:42-46; sizes at D:295, D:298, D:300, D:303; A7-A10 at D:632-635.
- **Evidence:**
  - No arm keeps the D1 placement and changes only the quantity semantics. For example, a "transient" arm could charge at
    the D1 sites but release at request completion, as Cassandra, HBase and KIP-72 do.
  - Several D1 charges are released at the end of the handler or method anyway (H-B13 `finally`, HB-B2 transient copies,
    C-B19 compressed input). Those are in-flight decoded bytes, not retained ones.
  - Several sizes are per-case constants or multipliers taken from that case's own dumps or JFR: 3,400 B per `FileStatus`
    (A9), the 3N/4N/2N/4N copies (A10), 8.3 KB per entry (A8). That is "estimates × overhead" (ES children, PA:112)
    calibrated on the evaluation workload.
  - A9 also disagrees with the case's own calibration: R0a measured **f = 2,094 B per `FileStatus` entry**, with names at
    554 B each (case B13 amendments N3). The 3,400 B figure appears to be total live heap per status at the OOM,
    including names and arrays. Adding "names array post-hoc" on top (D:300) would double-count.
- **Fix:**
  - Add a **D1-TRANSIENT** ablation (D1 sites, released at request or handler end) on the three cases whose holders
    outlive a request: H-B8, HB-S8, H-C1. Predict that it fails on H-B8 and HB-S8.
  - Compute sizes from the object graph (`Sizes.*` applied to the fields) and not from dump constants, or state plainly
    that A7-A10 are calibrated and report the error of each against an independent case (CA/CB controls).
  - Reconcile A9 with R0a.
  - Reword C2 to what is measured: "expanded or retained size at the expanding allocation, until the holder's real
    release point".

### M3. SIMPLE+ predictions are borrowed from interventions that used a different mechanism
- **Where:** D:340 and D:496 (C-B19 SIMPLE+ "= the case's I1", "E ≥ 2/3 … on aarch64"); D:343 and D:500 (H-B8 SIMPLE+
  "= I1", E 0/3).
- **Evidence:**
  - C-B19 I1 charged the decompressed size into Cassandra's own in-flight limiter. That is heap/10 = 204.8 MiB, with
    pause/backpressure semantics, on aarch64 (case B19 L182, L195, L361, L397-445).
  - Ledger SIMPLE+ charges a 1.26 GiB budget and throws. Whether SIMPLE+ uses `g1Humongous` sizing is also unstated:
    32 MiB bodies take 3 × 16 MiB regions (`G1HeapRegionSize=16m`, `conf/jvm11-server.options:66`). If SIMPLE+ charges
    `capacity` and D1 charges region-rounded bytes, "D1 > SIMPLE+" in C-B19 would come from the sizing helper, not from
    placement.
  - H-B8 I1 changed `IndexCache`'s *own* counter, so its own FIFO eviction worked at the 10 MiB cap (≤ 1,261 entries,
    case B8 L340). Ledger SIMPLE+ instead refuses at a 1.5 GiB node budget, with no eviction.
- **Fix:**
  - State that SIMPLE+ and D1 use the same `Sizes` helper for the same object.
  - Re-derive the SIMPLE+ predictions from the ledger semantics, not from I1.
  - Where no prior data exist, mark the cell exploratory instead of predicting from a different mechanism.

### M4. The H-B8 D1 reclaimer as specified evicts nothing, so "victims 3/3" under D1 is very likely wrong
- **Where:** Reclaimer at D:207 and D:343; prediction at D:500.
- **Evidence:**
  - `freeIndexInformation` (IndexCache.java:177-186) loops only while `totalMemoryUsed > totalMemoryAllowed`, which is
    the 24 × P counter. That counter stays at ≤ 6 MB (case B8 L18). So the stock eviction frees nothing when the ledger
    is full.
  - The attacker's roughly 1.5 GiB of entries then hold B forever, because entries outlive the application.
  - Under D1 (no D4), the post-attack victim jobs' `getIndexInformation` charges are then refused, and the victims fail.
    The same holds for SIMPLE+.
  - Only D1+4 (evict that JOB's entries) frees space.
- **Fix:** either specify a new reclaimer ("evict FIFO until the requested bytes fit", which is new code, not
  `freeIndexInformation`), or predict "E 0/3, victims fail" for D1 and SIMPLE+, and move "victims 3/3" to D1+4. In both
  cases, also make SIMPLE+'s refusal remove the entry it just inserted (the charge at `:132` comes after `putIfAbsent` at
  `:103`), or that entry leaks uncharged.

### M5. The HB-S8 chunk pool can exceed the RS budget, and reuse of pooled chunks is unspecified
- **Where:** D:304 ("pool chunks stay charged"), D:233 (pool is a SYSTEM owner, never a victim), D:172 (RS B ≈ 0.68 GiB),
  D:609 (A12).
- **Evidence:**
  - The pool is on by default. Its retention cap is ⌊0.4 × heap × 1.0 × 0.9 / 2 MiB⌋ ≈ 356 chunks ≈ **712 MiB at
    2 GiB** (case S8 L84-86, L245).
  - By the formula, B ≈ 0.85 × 2048 − 819 − 250 ≈ **672 MiB**. After flushes, the SYSTEM-owned pool alone can fill the
    whole budget, and no victim can be chosen.
  - The design does not say whether `getChunk()` taking a *pooled* chunk is a `transfer` from SYSTEM (correct) or a new
    `charge` (double count, then livelock).
  - The feasibility check (D:177-180) checks only the largest legitimate charge, so it does not catch this.
- **Fix:**
  - Specify pooled reuse as `transfer`.
  - Treat the pool's retention cap like an on-heap cache in C_cache (it releases nothing, but it is bounded by
    configuration), or add a feasibility rule: B ≥ Σ SYSTEM caps + 4 × the largest legitimate charge.
  - Decide this before F1, because it changes HB-S8 and the RS overhead runs.

### M6. L_base double-counts pooled and cached memory, which biases B downwards
- **Where:** D:153-157.
- **Evidence:**
  - L_base is the median post-GC heap during the STOCK warm-up. That heap includes block-cache, key-cache and counter-cache
    contents, plus memtable or memstore contents.
  - The cache caps are subtracted again as C_cache, and the pool counters are summed again in `used`.
  - For the HBase RS this can remove a large part of an already small 2 GiB budget. In the overhead benchmark, L_base comes
    from a normal-load warm-up that has a warm cache and a full memstore, which makes the problem worse.
  - For H-B8 and HB-S8, STOCK is reused (D:397), so the source of L_base is undefined.
- **Fix:**
  - Define L_base = post-GC heap − cache occupancy − ledger-summed pool counters, at the same instant.
  - Take it from a dedicated idle warm-up of the ledger build in OFF mode (which also checks build equivalence, m8), ×3,
    for every case, including the reused ones.

### M7. Forced `System.gc()` is a confound for P and for overhead on Parallel and CMS heaps
- **Where:** D:209-216.
- **Evidence:**
  - On HBase (CMS, no `ExplicitGCInvokesConcurrent`) and Hadoop (Parallel), `System.gc()` is a stop-the-world full GC.
    On the 30 GiB HB-B3 T-def and the 6 GiB HB-B2 B4c conditions, that means pauses of seconds to tens of seconds (the
    case measured 20 s single pauses at 30 GiB, case B3 L645).
  - The assist runs at up to one per 2 s while the budget is full. Requests with `mayBlock = false` still post it
    (D:215-216), and the budget in these attacks is full of **live, explicitly held** charges that no GC can free.
  - So D1+4 runs can lose P because of the ledger's own GCs, which has nothing to do with placement.
  - The assist runs on the reaper thread, which then cannot drain the queue during the GC.
- **Fix:**
  - Gate the assist on phantom-tracked bytes whose holders may be dead (the ledger knows the bytes registered with a
    `Ref`). If those are < the requested bytes, skip the GC and go to policy.
  - Run the GC on a separate thread.
  - Report the `System.gc()` count and the STW time it caused in every arm, not only in §6. Make "ledger GC STW share" a
    per-run reported metric.

### M8. Lost work is not measured for careless clients, and the attack load is not held constant
- **Where:** P at D:438-439; "Refusal → livelock" at D:610; client types in the cases.
- **Evidence:**
  - C-U3 (case U3 L12), C-C10 (case C10 L12) and HB-S8 (case S8 L12) are **careless** clients making ordinary API calls.
    Refusing them destroys legitimate work, yet only the probe counts.
  - D1+4 "dooms the largest QUERY" (D:341-342). Among symmetric readers, that is the read that has progressed furthest:
    the maximum-waste choice (Trino's "least-waste" exists for this reason, PA:120).
  - The attack harnesses react to errors. In HB-B2 "the attacker gives up after its retries" (D:378), and C-U3 clients
    retry at once. Protection can therefore come partly from a smaller offered load.
- **Fix:**
  - For careless cases, add a **goodput** metric with a prediction: completed items/s or acked writes against the matched
    control (C-U3 control B c = 8: 2.5-2.7 M items/s, case U3 L344-346).
  - Make every attacker open-loop at the STOCK offered rate (keep sending regardless of errors), and report offered vs
    admitted load per run.
  - Count a run only if its offered load was fully issued inside the window. This matters for HB-S8, where D1 slows the
    writes and the 5-minute window (D5) may end before all 1,200 stores have been tried.

### M9. Probe validity, and thresholds that cannot fail
- **Where:** P_ref at D:457-473; H-B13 probe at D:425; P✓ at D:490 and D:510.
- **Evidence:**
  - **H-B13:** "a victim dshell `echo ok` app every 30 s during the attack". On these single-NM setups, the capacity
    scheduler admits one application at a time; the design itself uses this to justify having no in-attack probe in H-B8
    (D:426-427), and H-B8 cites the first-AM exemption (case B8 L352). While the attacker's application is alive, the
    victim application waits in ACCEPTED. P then measures the scheduler, P_ref ≈ 0, and "P ≥ 0.9 × P_ref" passes for any
    arm.
  - **C-U3:** P_ref is taken from control B, which ran at 78-80 % STW with 150+ full GCs (case U3 L344-346). A low P_ref
    again makes 0.9 × P_ref easy to meet.
  - The "undecidable" clause at D:479-480 covers only the D4 Δ test, not P✓.
- **Fix:**
  - Use the NM's own `/ws/v1/node/info` (already in case B13 L400) or a container launch by an already-running victim AM
    as the H-B13 probe.
  - Add a validity floor: if P_ref < 0.9, the probe is invalid for that case. Redesign it before F2, or mark every P cell
    of that case exploratory.
  - Report the probe p99 latency as well as the OK fraction.

### M10. The overhead plan cannot show a throughput loss, and its false-refusal result is decided in advance
- **Where:** D:543-558.
- **Evidence:**
  - Cassandra runs at a fixed rate of about 70 % of BASE peak. At a fixed rate, throughput loss is zero by construction
    unless the system saturates, so the "≤ 5 % loss" threshold cannot fail.
  - Five runs with a t-interval: there is no A/A (BASE vs BASE) run to show the noise floor is below 5 % throughput and
    10 % p99. Cassandra p99 often varies more than that between runs.
  - The HBase RS at the 2 GiB case heap under `pe randomWrite`: B (≈ 0.66 GiB, memstore included per D2) is below the
    memstore's own 0.38 × Xmx low-water mark. Refusals and flushes are therefore expected, and G3 passes only through its
    "each one explained" escape (D:525-526). That is not a test.
  - [A16] (that `pe` honours the compressor setting) is unverified. If it does not, the HB-B3 hook is never exercised.
- **Fix:**
  - Add a closed-loop peak-throughput run per system.
  - Add an A/A pair to set the detectable effect, and raise the number of runs if the CI half-width is > 2.5 %.
  - Predict the 2 GiB RS refusal and flush counts at F1, and report the default-heap result as the G3 criterion.
  - Check A16 with a one-minute `pe` run and `RequestSize` / decompress counters before F1.
  - Measure the ledger's own heap footprint (registry, `Ref` set).

### M11. Reruns on new nodes and replacement cases are not covered by the prediction rules
- **Where:** D:392-404, D:503, D:645 (A19).
- **Evidence:**
  - Ledger predictions are frozen at F1, before the STOCK reruns on different nodes. Only C-B19 has a "void or replace"
    rule (D6).
  - C-C10's load depends on `concurrencyFactor = min(48, 10 × availableProcessors)`, with node 1 pinned to 16 CPUs and
    three instances pinned across 30 CPUs of pc91 (case C10 L171, L192, L199-206). That has not been checked for pc26.
  - C-U3's golden data are reloaded.
  - The C-C6 predictions are frozen from a case file that was **not read** (A19), whose templates may be lost. The design
    calls C-C6 "convergence" (D:402), but `raw.jsonl` labels it **bypass**. Its D1 cell already says that about 0.9 GiB is
    outside D1.
- **Fix:**
  - Add a general rule: if a case's STOCK rerun on the new node gives E < 2/3, or the measured load parameters (k, c,
    concurrency) leave the case's band, that case's ledger predictions are void (neither hit nor miss) and the case is
    replaced or dropped, with G1/G2 thresholds scaled to the cases left.
  - Read the C-C6 file before F1, or remove its predictions from the frozen table.

### M12. D4 with per-connection owners can be defeated by spreading load (Sybil), and its only firm test may not stand
- **Where:** D:224-232, D:244, D:501, D:516.
- **Evidence:**
  - The H-C1 attacker uses 15-32 connections of exactly 128 MiB each. All owners are equal, so the "largest" is
    arbitrary.
  - Pausing does not free bytes. Until the close 5 s later, every request that finds the budget full is refused,
    **including the probe's** small frames (step 4 refuses the requester when the retry fails).
  - P✓ under D1+4 then depends on the attacker not reconnecting. With a reconnecting attacker, closing one connection
    every 5 s frees one 128 MiB slot, which the attacker takes again.
  - "D4 adds value" rests on one firm case (H-C1).
- **Fix:**
  - Predict H-C1 D1+4 with the timing spelled out.
  - Add one exploratory run with a reconnecting attacker.
  - Consider aggregating owners by CLIENT_IP (D:241 already keeps it as an attribute) for the victim choice, with probe and
    attacker on different addresses in all systems, not only Cassandra (D:250-251).
  - In the paper, claim D4 only as "on H-C1".

### M13. The schedule is not realistic for this scope
- **Where:** D:582-596.
- **Evidence:** 12-16..12-22 (7 days, including a weekend) must deliver all of the following:
  - the library and its concurrency/phantom tests under three GCs;
  - about 20 hooks in three code bases, including Cassandra query attribution across stages and internode transfer (A5),
    Hadoop `OP_READ` pause (A17) and Netty autoread pause;
  - the derivation tool, plus the owner's sign-off on every row (on the critical path before F2);
  - four new probes and the repointing of nine harnesses;
  - pc26 setup, and the STOCK and STOCK-control reruns that produce L_base and P_ref.

  Case arms start 12-19, before most of that is done, and run over the holidays. The fixes above add the REAL,
  D1-PERSITE and D1-TRANSIENT arms and the combined attacks, roughly +10-15 h of node time.
- **Fix:**
  - Freeze per system. Do Hadoop first (H-C1, H-B8, H-B13: the simplest hooks, all JDK 8 Parallel).
  - Cut SIMPLE where it is only a STOCK equivalent, replacing it with one OFF-mode run. Accept two systems as the go
    minimum (already the "partial go", D:617-618).
  - Write the owner sign-off date per system into the schedule.

---

## 3. Minor findings

- **m1. The G1 count is inconsistent (D:514-522).**
  - H-C1 meets the §5.1 definition of "D1 beats SIMPLE": SIMPLE = STOCK fails, D1 protects, and P(D1+4) is predicted ✓
    (D:501). Yet the totals exclude it.
  - If C-B19 is replaced by C-C6, which is exploratory, the predicted count drops to 7 and G1 is not rescaled.
  - "≥ 1 convergence case" then depends on C-C10 alone, the riskiest Cassandra case (A5, new node).
- **m2. "protects" accepts 1 node death in 5 runs (D:453).** Report 1/5 as "partial", not "protects".
- **m3. The D4 accounting-point definition is applied inconsistently (D:331-336, D:344-345).** H-C1's per-frame
  `checkDataLength` is "not an accounting point". H-B13's SIMPLE uses the per-item diagnostics *length* check
  (10,000 chars, `ContainerImpl:1097-1102`), which is the same kind of check.
- **m4. The Cassandra refusal paths behave differently at defaults (D:341, D:373).**
  - `LocalReadRunnable` rethrows a `RejectException` unless `isTrackingWarnings()` (StorageProxy.java:2213-2219). At
    defaults the refusal therefore arrives as `onFailure(UNKNOWN)` plus a rethrow (`:2243-2253`), probably with an ERROR
    log line per refusal.
  - C-U3 SIMPLE+'s size tracker is not attached when read thresholds are off (ReadCommand.java:656-669). By VP's
    "disabled stays disabled" (VP:240-241), it is arguably not a shipped point at defaults.
  - State both, and measure the logging cost.
- **m5. HB-B3 SIMPLE+ is not at "the same point" (D:346).** The call-queue check (ServerRpcConnection.java:581-591) runs
  before decompression (:622). "After decompress" is a moved point. Name it as such.
- **m6. HB-B2 leaves out a copier the case found (D:303).** The case found a fifth full-size copy made by
  `ClusterStatusChore` → `TaskMonitor` → `MonitoredRPCHandlerImpl.generateCallInfoMap` (case B2 L26-27, L614-617,
  L674-675). D1 has no row for it. Add the row, or name it as a known completeness gap for the 6 GiB B4c condition.
- **m7. H-B13 D1 covers only the transient listing.** It does not cover the retained 2D + 174 diagnostics capacity that
  gives the case its name (case B13 L16-24, L536). The `finally` release (D:300-301) does not cover what `ContainerImpl`
  keeps. Say so, and keep the T7S condition out of the claims.
- **m8. Missing OFF-mode attack runs.** Run one per case to show that the rebuilt jars plus guards reproduce STOCK. Only
  H-C1 SIMPLE is called a build check (D:344).
- **m9. Matched controls run only under D1+4 (D:415-418).** Run them under D1 as well, because G1 is stated for D1.
  Also add one **large legitimate request** per system at the largest size the defaults admit: a 128 MiB IPC frame, a
  256 MiB HBase put, a 16 MiB Cassandra frame. The matched controls are small by design, and the feasibility rule
  (D:177) should be checked against the defaults' own limits.
- **m10. "D1 beats SIMPLE" mixes policies (D:474-475).** It uses P(D1+4) on one side and SIMPLE without D4 on the other.
  Compare like with like, or rename the comparison.
- **m11. Arithmetic (D:169-172).** 0.85 × 2048 − 150 − 300 = 1,290.8 MiB = **1.26 GiB**, not 1.29.
  0.85 × 2048 − 819.2 − 250 = 671.6 MiB = **0.66 GiB**, not 0.68.
- **m12. The phantom fallback is probably never exercised**, because every site has an explicit release. Report
  reaper-released bytes per run, and do not present GC-backed release as validated unless they are > 0 somewhere. A
  deliberate leak test in the unit tests is not the same as evidence from a case.
- **m13. Some phantom refs can never fire.** Pooled buffers (Netty `CBUtil.allocator`, HB-S8 pooled chunks) are not
  reclaimed by GC, so phantom refs on them never fire. Register refs only on unpooled holders.
- **m14. Cassandra internode attribution (A5) and Hadoop `OP_READ` pause (A17)** are each a single point of failure for
  a case. Prototype both on day 1, and fix the fallback (CONN of the coordinator) as the frozen behaviour if they fail.

---

## 4. What a reviewer will demand that is missing (summary)

1. A real-memory (ES parent-breaker) baseline, and a per-site-budget ablation with a combined attack (M1, B1).
2. Derivation that does not read the fixes, a THROWER baseline, and held-out attack paths (B2).
3. Isolation of C2 (D1-TRANSIENT) and sizes not fitted to the attack (M2).
4. Goodput for careless clients and an open-loop attack load (M8).
5. Peak-throughput and A/A overhead runs, plus a reported cost for forced GCs (M10, M7).

## 5. Verdict

**Freeze after the listed fixes. Not ready to freeze as is.**
- B1-B3 are mandatory. They are design-text changes plus three small arms and one combined-attack condition per system,
  and they do not need any new node data before F1.
- M1, M3-M6 and M9 should also be fixed before F1, because each one changes a frozen prediction or rule.
- M7, M8 and M10-M13 can be settled at F2 if they are written down as F1 commitments.
