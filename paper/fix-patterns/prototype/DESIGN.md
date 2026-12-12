# A18 step 2: holder-placed byte ledger prototype: design and frozen-ready evaluation plan, v3

*v3, 2026-12-12. Built on v2 (`DESIGN-v2.md`, unchanged). This version applies:*
- *the second review `review/REVIEW-v2.md`, edits E1-E11 and minors n1-n3, all approved by the owner on 2026-12-12;*
- *the optional PARTITION arm (owner, 2026-12-12).*

*Appendix A maps the first review (`review/REVIEW.md`) to v2. Appendix B maps the second review to v3. v1 is `DESIGN.md`
and the pre-decision draft is `DESIGN-draft.md`; both are unchanged.*
- Nothing in the repository was changed. Node checks were read-only (`ssh` + `ls`/`java -version`; `notes-checks.md`).
- Planned F1 freeze: about 2026-12-14, after owner review. There is no paper date; internal checkpoints are in §8.

**Inputs.**
- `~/a18/phase0/case-selection.md` ("CS").
- `paper/fix-patterns/prototype/prior-art.md` ("PA §n").
- `paper/fix-patterns/{README,CODEBOOK §4,coverage,raw.jsonl}`.
- `paper/TODO-ATC27-log.md` § A18.
- `experiments/OOM-exp/verification-protocol.md` ("VP").
- The case files of the 7 cases and of C-C6 ("(case, L)" = line of that case's `.md`).
- `review/REVIEW.md` ("R-B1", "R-M4", "R-m11", …).

**Markers.**
- **[A#]** is an unverified assumption (listed in §10).
- **[✓src]** means re-read today in `systems/*/source` (by me or the reviewer, R §0).
- Prediction confidence: **firm** (mechanism plus prior data with the same semantics), **lean** (mechanism only), **x**
  (exploratory, not scored).

---

## 0. Owner decisions in force (all 2026-12-11)

**Carried from v1 (§11 of `DESIGN.md`):**
- **D1.** The budget formula B = (1 − h)·Xmx − C_cache − L_base with h = 0.15, frozen before runs.
- **D2.** The memstore is in the RS sum; the earlier flushing is reported.
- **D3.** h sensitivity: h = 0.05 and 0.30 on one case per system.
- **D6.** C-B19 is tried on pc34 first. If it does not reproduce, it is replaced by C-C6. No aarch64.
- **D7.** The D4 connection rule: pause, then close after 5 s if still over.
- **D8.** The STOCK rerun rule. Heap is added as a trigger in v3 (E4).
- **D9.** The relative probe threshold: Δ ≥ 0.30 is kept, and v2 adds a floor (§5.1).
- **D10 (revised by plan 甲; E1).** P cells under D1 are scored where they are marked f/l. On H-C1 (the D4 case), P
  under D1 stays x.
- **D11.** pc26 gets JDK 11, `ant` and cassandra-base.
- **D12.** The session records the frozen design in TODO A18 and its log.
- **Changed by plan 甲:** D4 (SIMPLE = STOCK on H-C1) applies unchanged. D5 (windows) is replaced by §5.0 rule W.

**Plan 甲:**
- **P1. Cases.** Three same-daemon pairs:
  - Cassandra C-B19 + C-U3;
  - Hadoop NodeManager H-B8 + H-B13;
  - HBase RegionServer HB-B3 + HB-S8.
  - H-C1 is a 7th case, used only for direction 4.
  - If C-B19 does not reproduce on pc34, the Cassandra pair becomes C-C6 + C-U3, re-derived from C-C6's own case file
    (`raw.jsonl` labels it bypass).
  - C-C10 and HB-B2 are dropped.
- **P2. Arms.**
  - Per case: STOCK, SIMPLE, SIMPLE+ (where cheap), BREAKER (Elasticsearch-style real-memory breaker at ES's default),
    PER-SITE (D1's points, each with its own budget) and D1. D1+4 runs only on H-C1.
  - One combined attack per system on the pair's shared daemon, with frozen predictions.
- **P3. Derivation.**
  - The tool's inputs are failure evidence, stage-5 clue rows and source only.
  - The tool is frozen and its raw output hashed before human review.
  - Add the naive THROWER baseline.
  - Held-out paths: the H-C1 ResourceManager and the HB-B3 HMaster.
- **P4. Claims.** C2 is folded into C1. C1 and C3 are kept, and the mechanisms are cited.
- **P5.** Fix every rule the review flags (B3, M3-M12).
- **P6. Schedule.** No paper date. The design goes to the owner for freeze about 12-14. The first combined-attack pair
  is shown when Hadoop F2 and its node-hours are done, about 12-31 (E10, O-CP). The rest is planned after that.
- **P7.** Appendix A, the review-to-change map.

**Owner decisions of 2026-12-11/12 recorded in v3:**
- **O-RS (2026-12-11; E4).** If the RS fails the feasibility rule at 2 GiB, the RS runs at 4 GiB.
  - This is decided at HBase F2 from the OFF warm-ups, before any HBase ledger run.
  - All HBase STOCK runs are then rerun at 4 GiB (HB-S8 is not reused).
  - The HBase rows of §5.2/§5.3/§6 are re-frozen at 4 GiB at HBase F2 with the same rules, and the 2 GiB HBase rows
    become void.
  - If 4 GiB also fails the rule, HBase is reported as infeasible under the rule.
- **O-PROBE (2026-12-11; E5).** If the C-U3 probe fails the P_ref ≥ 0.90 floor, it is redesigned before F2. If the
  redesigned probe still fails the floor at F2, every P cell of that case is exploratory.
- **O-E (2026-12-12).** Second-review edits E1-E11 are adopted as written.
- **O-PART (2026-12-12).** Add the PARTITION arm (cap B/2 per site, the two sites of the pair summing to B) on each of
  the three combined attacks and on each component alone, with frozen predictions (§5.3).
- **O-C3 (2026-12-12).** C3 is worded per E11 and made two-sided with PARTITION (§1.2).
- **O-HO (2026-12-12).** The held-out paths are worded per E8 (§1.2, §5.4).
- **O-CP (2026-12-12).** The first combined-attack checkpoint is set per E10, at about 12-31 (§8).

---

## 1. Claim and non-claims

### 1.1 Not claimed (cited as prior art)

| Mechanism | Prior art (PA) |
|---|---|
| Node-wide byte budget, admission at allocation, CAS on one counter | JDK `Bits`/`MaxDirectMemorySize` (§1.1-1.4); ES parent breaker; Kafka KIP-72; Cassandra native in-flight limits; HBase call-queue bytes; CockroachDB pool (§3c, §4 item 1) |
| Charging actual bytes at allocation sites, credit on GC of the holder | JRes (OOPSLA '98), KaffeOS (OSDI '00), JDK `DirectByteBuffer` + `Cleaner` (§1.5, §3a, §4 item 2) |
| When full: help reference processing, GC, back off, fail | JDK 8/11 `Bits.reserveMemory` (§1.7-1.8); ES G1 over-limit strategy (§3c) |
| Real-memory admission (our BREAKER baseline) | ES parent breaker, real-memory mode, 95 % (§3c) |
| Attribution to a connection, refuse the largest holder (D4) | Resource Containers, CockroachDB, Trino low-memory killer, OpenSearch, Spark, Atropos, Linux OOM killer (§3a-c, §4 items 3-4) |

### 1.2 Claimed

- **C1. Charge placement derived from the bug-finding analysis, charging the bytes actually held there.** C2 is folded
  in here (P4).
  - The charge points and their release points come from the cases' failure evidence: the thrower stacks, the dumps and
    histograms with their holder chains, and the stage-5 clue rows. A frozen, semi-automatic tool proposes them and a
    human reviews them (§3).
  - At those points the ledger charges the expanded or retained size until the holder's real release point.
  - **Evidence:**
    - D1 vs SIMPLE+ (the same quantity at the existing point) and D1 vs BREAKER (real-memory admission at the existing
      points);
    - D1 vs THROWER (a naive placement from the thrower frame only);
    - two held-out daemons reached through the same derived hook. This tests reuse, not new derivation (E8, §5.4).
  - We do not claim precedence for the mechanism. PA §4 item 1 found no precedent for *deriving* the placement from
    bug analysis.
- **C3 (E11, two-sided with PARTITION).** One summed node-wide budget closes a combined attack whose components each
  stay within independently sized per-site caps, as in production practice.
  - PERSITE failing is by construction; the scored half is that D1 holds.
  - A static partition of the same total (PARTITION, B/2 per site) also holds the combined attack. Against it, the
    summed budget admits each component alone where the partition refuses it, even though STOCK survives that
    component alone.
  - Systems: Cassandra 5.0.9 (JDK 11, G1), Hadoop 3.4.2 (JDK 8, Parallel), HBase 2.6.7 (JDK 8, CMS). The single cases
    cover bypass, convergence and unprotected accumulation.
  - **Evidence:** the combined attack and its components alone, per system (§5.3), with K1.
  - The combined attack is a constructed convergence: two holders that are each within bounds alone exceed the heap
    together.

### 1.3 Non-claims (state in the paper)

- **Completeness.** Only derived holders are charged; everything else relies on headroom (as ES's breakers "do not
  track all memory", PA §3c).
  - We report how many other verified groups in `raw.jsonl` the tool proposes points for that the build does not cover
    (§3.1 step 8).
  - H-B13's retained diagnostics are not covered (R-m7).
- **Off-heap memory.** Not covered (Netty no-cleaner pools, PA §2).
- **Direction 4** is claimed only "on H-C1", and has a known weakness against connection spreading (R-M12, §9).
- **GC-backed release is claimed only if it is observed.** We report reaper-released bytes per run, and call
  GC-backed release exercised only where they are > 0 (R-m12).

---

## 2. Ledger library (`a18-ledger`, Java 8 source/target, no dependencies)

The library is at `~/a18/prototype/ledger/`. It is one jar on each daemon's classpath [A1].

### 2.1 Modes and API

**Modes** (`-Da18.mode=`):

| Mode | What is charged | Budget | When full |
|---|---|---|---|
| OFF | nothing (guards compiled in) | — | — |
| SIMPLE | existing accounting points, existing quantity | one, B | refuse the requester |
| SIMPLE_PLUS | existing points, actual size (same `Sizes` helper as D1, R-M3) | one, B | refuse |
| BREAKER | nothing is charged; at the existing points (plus existing per-item size checks, §4.2) admit only if `MemoryMXBean` heap used + request ≤ 0.95 × Xmx | — | refuse. On G1 (Cassandra) only: ES's strategy, i.e. induce one young GC by allocating filler arrays and re-check once. On Parallel/CMS: no strategy, because ES ships it only for G1; there the used heap includes garbage |
| THROWER | the allocation in the OOM thrower frame only | one, B | refuse; release by phantom fallback only (no analysis of release points) |
| PERSITE | D1's points | **one budget B per site**, independent; no sum | refuse |
| PARTITION | D1's points | **static partition: B/2 per site family of the pair** (the two sum to B) | refuse; site reclaimers still run |
| D1 | D1's points plus SIMPLE's points | one, B | refuse |
| D1_NOGC | as D1, GC assist disabled | one, B | refuse |
| D14 | as D1, plus the largest-owner action | one, B | §2.5 |

**PERSITE cap.** Each site's cap is B: the same number as the summed budget, so the only difference from D1 is the sum.
- A split cap bounds the sum by construction. It is now tested as **PARTITION** (cap B/2 per site family; O-PART).
  The prediction is that it holds the combined attack but refuses a single-site load above B/2 that D1 and STOCK serve
  (§5.3).
- **"Site" in PERSITE and PARTITION** means the charge-point family of one case: all of its §3.2 rows. The flush-only
  pool counters (memtable, memstore) are not part of these per-site caps. The SYSTEM-owned HB-S8 pool belongs to the
  HB-S8 family.
- Production per-subsystem limits are sized independently, each as a heap fraction (Cassandra heap/10 and heap/4; HBase
  0.4 + 0.4; PA §3c). That practice is what PERSITE models.

**API (sketch).**

```java
public final class Ledger {
  public static Ledger node();  public static boolean on(Site s);           // static-final per mode; JIT-folded
  public Charge charge(Site s, Owner o, long bytes, Object holder, boolean mayBlock); // throws LedgerFullException
  public void release(Charge c);                 // idempotent (getAndSet(0)); clears its phantom ref
  public void grow(Charge c, long delta, boolean mayBlock);
  public void transfer(Charge c, Owner to);      // net-zero re-attribution (HB-S8 pool <-> region)
  public Scope scope(Owner o);  public static Owner currentOwner();
  public Batch batch(Site s, Owner o, long quantum);                         // tiny charges (C-U3)
  public void registerReclaimer(Site s, Reclaimer r);                        // evictable holders (H-B8, HB-S8)
  public void registerExternal(String name, LongSupplier used);              // flush-only pool counters in the sum
  public void recount(Site s, LongSupplier independentRecount);              // drift check (§5.1)
  public Snapshot snapshot();
}
```

**Sizes.**
- `Sizes.array(n)` = align8(16 + n); for `char[]` it is align8(16 + 2n); object shells are computed from field layouts
  (compressed oops).
- `Sizes.g1Humongous(n)` = ceil(n / region) × region for n ≥ region/2, used on G1 only (Cassandra, 16 MiB regions).
- **Every mode that charges a given object uses the same helper**, so D1 vs SIMPLE+ never differs by sizing (R-M3).
- Per-object sizes are computed from the object graph, not from dump constants (R-M2). The one calibrated constant left
  is H-B13's `FileStatus` entry, taken from the case's own R0a calibration: 2,094 B per entry, names included (R0a:
  histogram delta / entries; E6) [A9]. Each size formula is checked once against an independent control (§5.1, "size check").

**Logging.**
- Each refusal is one line: `epoch site owner bytes used budget mode action`.
- `ledger.csv` is written every 500 ms with these fields: used, budget, per-site held, top-5 owners, refusals,
  gc-assists, assist STW ms, reaper-released bytes, reaper backlog, the ledger's own heap footprint (registry, ref set).

### 2.2 Thread safety and cost

- **Counters.**
  - `used` is one `AtomicLong` with a CAS loop, as in `Bits.tryReserveMemory` (PA §1.1).
  - PERSITE keeps one `AtomicLong` per site.
  - Per-owner and per-site `LongAdder`s are for attribution only.
- **Owners.** They live in a `ConcurrentHashMap`. An owner is removed when it holds nothing and is closed.
- **Slow path.** It runs under one lock and does at most one victim action per 100 ms.
- **Phantom references** are registered only for unpooled holders of ≥ 64 KiB, or for one holder object per request
  (R-m13).
  - They are not registered on Netty pooled buffers or on HB-S8 pooled chunks, whose phantom references could never
    fire.
- **Batching.** Tiny charges are batched per thread with a 256 KiB quantum. The batching slack enters δ (§5.1).

### 2.3 Budget (D1, D2; L_base redefined per R-M6; pool rule per R-M5)

```
B = (1 - h) * Xmx  -  C_cache  -  L_base       h = 0.15  (sensitivity 0.05 / 0.30, D3)
```

- **C_cache** is the configured caps of on-heap caches that evict on their own and are not ledgered:
  - HBase RS block cache 0.4·Xmx;
  - Cassandra key cache min(5 %, 100 MiB) + counter cache min(2.5 %, 50 MiB) [A3];
  - Hadoop: 0.
- **L_base (R-M6).**
  - Formula: L_base = heap after a full GC − cache occupancy − the flush-only pool counters in the sum − the ledger's
    own charges, all read at the same instant.
  - Where it comes from: a dedicated **idle warm-up of the ledger build in OFF mode**, ×3 per case (including H-B8 and
    HB-S8, whose STOCK is reused). The idle warm-up is the schema or data loaded with no attack; for C-C6 it is the
    restored 2,500-table schema.
  - The full GC is `jcmd GC.run`, a calibration step and not a measured run.
  - The warm-up doubles as the build-equivalence check (R-m8).
- **What the sum contains.**
  - The ledger's charges.
  - The existing counters of pools that release only by flush: the Cassandra memtable heap pool, and in HBase the
    `RegionServerAccounting` memstore size (D2).
  - A D1 site that measures a pool's true bytes replaces that pool's counter: the HB-S8 chunks replace the memstore
    counter in D1, PERSITE and THROWER; the C-C6 regions replace the memtable counter.
- **HB-S8 pool (R-M5).**
  - When `getChunk()` takes a *pooled* chunk, that is a `transfer` from the SYSTEM pool owner to the region's owner (net
    zero). Only a freshly allocated chunk is a new `charge`.
  - `putbackChunks` transfers the chunk back to SYSTEM.
  - Pooled chunks stay charged, because they are held bytes.
  - **Feasibility rule (F2):** B ≥ Σ SYSTEM caps + 4 × the largest legitimate single charge of the case's matched
    control.
    - The RS's SYSTEM cap is the chunk pool's retention cap ⌊0.4 × Xmx × 0.9 / 2 MiB⌋ × 2 MiB ≈ 712 MiB at 2 GiB
      (case S8 L84-86, L245).
    - **Decided (owner, 2026-12-11; E4).** If the RS fails the rule at 2 GiB, the RS runs at 4 GiB.
      - This is decided at HBase F2 from the OFF warm-ups, before any HBase ledger run.
      - All HBase STOCK runs are then rerun at 4 GiB (HB-S8 is not reused).
      - The HBase rows of §5.2/§5.3/§6 are re-frozen at 4 GiB at HBase F2 with the same rules, and the 2 GiB HBase rows
        become void.
      - If 4 GiB also fails the rule, HBase is reported as infeasible under the rule.
      - h and the pool size are never changed: a pool-size change would be a constraint change.
    - At 4 GiB (illustrative): pool cap ≈ 1,474 MiB + 4 × 7 MiB = 1,502 MiB, against B ≈ 3,482 − 1,638 − L_base. This
      passes only if L_base ≲ 190 MiB, so 4 GiB is narrow too.
- **Illustrative values [A4]** (L_base not yet measured):
  - Cassandra 2 GiB: 1,740.8 − 150 − about 250 ≈ 1.31 GiB.
  - Hadoop NM/NN/RM 2 GiB: 1,740.8 − about 200 ≈ 1.51 GiB.
  - HBase RS 2 GiB: 1,740.8 − 819.2 − about 150 ≈ 0.75 GiB (772 MiB). Against the 712 MiB pool cap the feasibility
    rule passes **only narrowly**: 712 + 4 × about 7 MiB (the 6.26 MB C-2G initial buffer, case B3 L648) ≈ 740 MiB ≤ 772.
    Any L_base above about 180 MiB fails it. See the risk in §9.
  - HBase Master 2 GiB (held-out): ≈ 1.51 GiB.
  - (v1 arithmetic corrected, R-m11.)
- **Earlier RS flushing (D2)** is reported in every HBase run and in §6, with a prediction (§6).

### 2.4 Release: explicit first, phantom fallback (JDK 8 compatible)

- **Explicit release.** Every D1 row names an explicit release point (§3.2).
- **Phantom fallback.** `java.lang.ref.Cleaner` is JDK 9+, so the library uses its own `PhantomReference` subclass
  carrying the `Charge`, on a private `ReferenceQueue`.
  - The refs are kept reachable in a `ConcurrentHashMap.newKeySet()` until processed.
  - The daemon `a18-ledger-reaper` thread releases them.
  - An explicit release clears the ref.
  - The fallback is the only release path in THROWER, so THROWER is where it is exercised.

### 2.5 When the budget is full

1. **Drain.** The caller drains the reference queue with `poll()` and retries.
2. **Reclaimer.** If the site has a `Reclaimer`, run it once and retry.
   - **H-B8:** a new ledger-driven reclaimer that evicts `IndexCache` entries FIFO *until the requested bytes fit*. This
     is new code (about 15 lines). The stock `freeIndexInformation` loops on the 24 × P counter and evicts nothing here
     (R-M4, `IndexCache.java:177-186` [✓src]).
   - **HB-S8:** request a flush of the region with the most charged chunks.
3. **GC assist (R-M7).**
   - It runs only if `mayBlock`, only if the phantom-tracked bytes of possibly dead holders are ≥ the requested bytes,
     and only if `DisableExplicitGC` is false.
   - It is at most one `System.gc()` per 2 s, on a dedicated `a18-ledger-gc` thread (not the reaper).
   - Then a bounded wait of 1, 2, …, 256 ms (≤ 511 ms, as `Bits`).
   - In these attacks the budget is full of live, explicitly held charges, so the gate should usually skip the GC.
   - GC count and STW time with cause `System.gc()` are reported per run in every arm.
   - D1_NOGC runs as a variant on each combined attack.
4. **Policy.**
   - All modes except D14: throw `LedgerFullException`, mapped to the system's error path (§4.4).
   - **D14 (H-C1 only):** take L = the largest non-SYSTEM owner (ties go to the oldest connection). *Pause* it (Hadoop
     IPC: clear `OP_READ` on its key in the Reader [A17]). If L is still the largest and the budget is still full 5 s
     later, *close* it; closing releases its charges. The requester is refused while the budget is full.
   - **Frozen fallback (R-m14):** if the `OP_READ` pause does not work on day 1, D14 closes at once.

### 2.6 Attribution keys

| Daemon | Key | Set at |
|---|---|---|
| Cassandra native | CONN(channel), CLIENT_IP attribute | Decode/dispatch handlers |
| Cassandra read/write stages | the request's CONN, via a thread-local `Scope` opened in the stage task [A5]. Used for reporting only (no D4 in Cassandra) | `LocalReadRunnable`, mutation task |
| Hadoop IPC | CONN(`Server.Connection`) | `readAndProcess` |
| Hadoop shuffle | JOB (attempt-ID prefix of `mapId`, or the `job=` parameter) | `IndexCache` caller |
| Hadoop NM launcher | CONTAINER → app → user | `Scope` in `handleContainerExitWithFailure` |
| HBase RPC | CONN(`ServerRpcConnection`) | `processRequest` |
| HBase memstore | USER_TABLE from `getCurrentCall()` at the chunk's first charge; the pool is SYSTEM | `getOrMakeChunk` |

---

## 3. Charge-point derivation (semi-automatic; R-B2 / P3)

### 3.1 Procedure

The tool is `~/a18/prototype/derive/derive_points.py`, read-only.

1. **Allowed inputs per case** (enforced by an allow-list of section anchors and file patterns):
   - From the case `.md`: the OOM/thrower stacks, the dump and histogram lines with their holder chain (paths to GC
     roots, array fingerprints), the protection-map rows (allocation, owner, release/lifetime, charged quantity) and the
     Summary's root-cause bullet.
   - **Filter (E7).** Allowed case lines that name an intervention (I1, I2, …), a diff, or the words "fix"/"patch"
     are dropped by the allow-list and logged.
   - The stage-5 clue rows naming the holder (`experiments/capacity-enforcement-exp/<sys>/stage5-oom-clue-find/phase1-oom-candidates.md`,
     column "Clue").
   - `systems/<sys>/source`.
2. **Forbidden inputs:**
   - V4 intervention text and run rows of intervention arms;
   - `harness/*.diff` and `*.patch`;
   - the fix discussion in `amendments.md`;
   - the upstream-report draft "Suggested fix";
   - the stage 3-a fix files;
   - the rows of the held-out side arms: H-C1 `RM2G-*` (case C1 L326) and HB-B3 `M-*` (case B3 L644, Summary L33).

   The tool logs every file and line range it read. The log is part of the hashed output.
3. **Frames.** Rank candidate frames by: holder class in the dump top-N, distance from the thrower, mention in a clue.
4. **Allocation and size expressions.** Regex-match allocation expressions within ±15 lines of each frame. Emit the
   size expression and flag it pre-known or post-hoc.
5. **Release candidates.** Look for `release()`, `close()`, `remove(`, `clear()`, a field set to `null`, `finally`,
   eviction, `discard`/`setDiscarded`, and flush callbacks. The protection map's "release/reuse point" column is the
   main evidence. If none is found, emit `phantom`.
6. **Existing points (SIMPLE).** Search for counters compared to a limit; the per-item checks are listed separately
   (for BREAKER).
7. **Freeze.** The tool and its allow-list are frozen at F1 (sha256). It runs once per case. The raw YAML
   `points/<case>.raw.yaml` and its sha256 are recorded **before** anyone reviews it.
8. **Review and report.**
   - The session, then the owner, reviews each row against the source: kept, edited, added or dropped, each with a
     reason.
   - **Reported:**
     - the row counts;
     - the rank of each final row in the tool's list;
     - precision and recall of the raw output against the final rows, **and** against the §3.2 reference rows, which
       are hashed at F1 (E7);
     - per final row, the evidence that was needed (thrower only / dump holder chain / clue row / protection-map
       lifetime for the release);
     - the **THROWER row set** and how it differs from D1.
   - The tool also runs read-only over every other `ledger = yes` group in `raw.jsonl`. We report for how many it
     proposes at least one point that the 7-case build does not cover (the completeness number).
   - "Semi-automatic" is stated with these numbers.

### 3.2 Reference rows (hand-derived from CS for planning only; not shown to the tool; the frozen raw output is what is scored)

| Case | Site (file:line) | Allocation | Size | Release |
|---|---|---|---|---|
| C-B19 | `Compressor.decompress` `:184` [✓src] | `heapBuffer(uncompressedLength)` | `g1Humongous(array(len))`, pre-known (:178-181) | `Envelope.release()` in `releaseItem` (`PreV5Handlers.java:105-106` [✓src]); catch `:197-199` |
| C-B19 | same, `:176-177` [✓src] | `readRawBytes` | `array(readable)` | `finally` |
| C-U3 | `UnfilteredSerializer.readComplexColumn` `:680-688` [✓src] | `Cell.serializer.deserialize` per cell | computed shell sizes (ArrayCell + SingleItemCellPath + HeapByteBuffer + `array(len)`), batched | end of `LocalReadRunnable` (`StorageProxy.java:2197-2230` [✓src]); phantom on the read's `Batch` |
| C-U3 | `ReadResponse.build` `:197-203` [✓src] | `DataOutputBuffer` growth inside a read `Scope` | new capacity | response handed off; phantom |
| H-B8 | `IndexCache.readIndexFileToCache` `:102-103`, `:119`, `:130` [✓src] | key String + CHM node + `IndexInformation`; `SpillRecord`; LBQ node | object-graph sizes (JDK 8 `char[]` key) [A8] | ledger reclaimer eviction / `removeMap` / OOM-catch removal; no phantom (strongly reachable) |
| H-B13 | `RawLocalFileSystem.listStatus` `:805-812` [✓src] | `FileStatus[]`, per entry `getFileStatus` | `array(4n)` + n × 2,094 (R0a, names included; E6) [A9] | `finally` of `handleContainerExitWithFailure` |
| H-B13 | `StringUtils.join` via `ContainerLaunch:780` [✓src] | `StringBuilder` | 4 × Σ len | same |
| HB-B3 | `ByteBufferOutputStream.allocate`/`checkSizeAndGrow` `:78-81`, `:98-103` [✓src] inside `CellBlockBuilder.decompress` (hbase-client) | `ByteBuffer.allocate` | `array(nextCapacity)`, pre-known | old buffer after the copy; catch `ServerRpcConnection.java:625-647` [✓src]; call cleanup; phantom (unpooled) |
| HB-S8 | `MemStoreLABImpl.getOrMakeChunk` `:335` [✓src] → `ChunkCreator:177-209` | `OnheapChunk` 2 MiB | `array(2,097,152)` | `close` → `recycleChunks` → `putbackChunks`: transfer to the SYSTEM pool; release if not pooled |
| H-C1 | `Server$Connection.readAndProcess` `:2544` [✓src] | `ByteBuffer.allocate(dataLength)` | `array(dataLength)`, pre-known | frame complete `:2553`; `closeConnection` |
| C-C6 (if D6 applies) | `SlabAllocator.getRegion` `:139` [✓src] | `new Region(ByteBuffer.allocate(REGION_SIZE))` (1 MiB) | `array(1 MiB)` | `SlabAllocator.setDiscarded` (`:116` [✓src]) on memtable discard after flush; regions stashed in `RACE_ALLOCATED` stay charged [A21] |

**THROWER rows** (from the thrower frames in CS and the case files):
- **C-B19:** `:184`, which is the same site as D1; THROWER differs only in release (phantom only).
- **C-U3:** `ByteBufferUtil.read` ← `CollectionPathSerializer.deserialize`. That charges only each path's `byte[]`, about
  a third of the about 150 B per item [A7].
- **H-B13:** `listStatus:809`, the bulk of the holder.
- **HB-B3:** `ByteBufferOutputStream.allocate`, the same as D1.
- **HB-S8:** the `OnheapChunk` allocation in `ChunkCreator`, with no release.
- **H-B8:** taken from the case's thrower stack by the tool.
- **C-C6:** `Region.<init>`, the same as D1.

---

## 4. Per-system integration

### 4.1 Builds

One build per system with every hook; the mode is chosen at runtime.
- **Cassandra.** `ant jar` in a copy of `/mydata/s4/cassandra-base` on pc34. pc26 is set up per D11 (§8).
- **Hadoop.** One-module rebuilds in a copy of `/mydata/jingsong-s4/hadoop-base` (present on pc91 and pc82):
  hadoop-common (`Server`, `RawLocalFileSystem`), mapreduce-client-core (`IndexCache`), yarn-server-nodemanager.
- **HBase.** hbase-common, hbase-client (`CellBlockBuilder`) and hbase-server against
  `/mydata/jingsong-s4-hbase/hbase-2.6.7` (present on pc99, pc72 and pc75), swapped into per-run copies.
- **Hook diffs** are at `~/a18/prototype/hooks/<sys>/*.diff`. Their sha256 hashes are recorded at F2.
- **OFF-mode attack check.** OFF mode is run ×1 per case under attack, to show that the build plus its guards
  reproduces STOCK (R-m8).

### 4.2 Hooks per case

**Definitions (frozen, applied consistently, R-m3):**
- An *existing accounting point* adds a byte quantity to a counter that is compared with a limit.
- A per-item size check (`checkDataLength`, frame caps, the NM diagnostics length check) is not an accounting point.
- A tracker that ships detached at defaults (Cassandra read-size tracker, `ReadCommand.java:656-669`) is not a shipped
  point. SIMPLE+ may attach it, and it is then named a *moved/attached point* (R-m4, R-m5).
- BREAKER checks at the existing accounting points plus the existing per-item size checks on the path. These are the
  places the developers already chose to check memory.

| Case | SIMPLE (existing quantity) | SIMPLE+ | BREAKER check sites | D1 (+ SIMPLE points) | Refusal path (§4.4) |
|---|---|---|---|---|---|
| C-B19 | native in-flight `bodySizeInBytes` at `PreV5Handlers.checkLimits:153` [✓src], release `:105` | **yes**: region-rounded decompressed size at `:153` (after decompression; ledger semantics, throw) | `:153`; frame cap `Envelope.java:429` | before `:184`; `:176` | `ErrorMessage` from `Envelope.Decompressor` (`Envelope.java:516-539` [✓src]) |
| C-U3 | native in-flight (≈ 100 B) | **yes, attached point**: `row.unsharedHeapSize()` at the tracker point `ReadCommand.java:709-722` (detached at defaults, R-m4) | native in-flight point at request arrival | per-cell batch + `ReadResponse.build` | `LedgerRejectException extends RejectException`. At defaults `LocalReadRunnable` rethrows it (`isTrackingWarnings()` false) → `onFailure(UNKNOWN)` plus an ERROR log per refusal (R-m4); logging cost measured |
| C-C6 (D6) | memtable pool `allocate(size)` at `SlabAllocator.java:89` [✓src] | no (`:89` and `:139` are in the same `allocate` call, so SIMPLE+ = D1) | `:89` | region at `:139`; Reclaimer = request a flush of the memtables holding the most regions | write fails → `WriteFailure` / `OverloadedException` [A22] |
| H-B8 | `totalMemoryUsed += 24 × P` at `IndexCache:132` [✓src], release `:182` | **yes**: object-graph size at `:132`, plus the same ledger reclaimer. A refusal must remove the entry just inserted at `:103` (R-M4) | `:132` | §3.2 rows + reclaimer | `IOException` → ShuffleHandler error → fetch retry [A11] |
| H-B13 | none (per-item check only) → **SIMPLE = STOCK** (as H-C1, R-m3) | no | diagnostics length check `ContainerImpl:1097-1102` (reached after the listing) | `listStatus` + `join` under a CONTAINER `Scope` | `IOException` from the glob → caught at `ContainerLaunch:~791` [✓src] → FAILED with short diagnostics |
| HB-B3 | call queue `buf.limit()` (`ServerRpcConnection:537` [✓src], checked `:581-591`, release `CallRunner:148`) | **yes, moved point**: decompressed size charged *after* `decompress` (`:622`), not at `:581` (R-m5) | `:581-591` (before decompression) | grow hooks in a decompress `Scope` | `sendErrorResponseForCall` (`:625-647` [✓src]) |
| HB-S8 | memstore counter (≈ 128 B per cell) in the sum | no (the case's I2 ≈ D1) | `RegionServerAccounting` / `HRegion.checkResources` | chunk charge / transfer; Reclaimer = flush | `RegionTooBusyException` [A12] |
| H-C1 | none → SIMPLE = STOCK (D4) | = D1 (D4) | — (H-C1 is D4-only) | `:2544` | `IOException` → close, as `checkDataLength` (`:2542` [✓src]) |

**Arms actually run per case:**
- **SIMPLE+** is run on C-B19, C-U3, H-B8 and HB-B3.
- **BREAKER and PERSITE** are run on the 6 single cases and on the combined attacks.
- **THROWER** is run on the 6 single cases. On C-B19 and HB-B3 THROWER = D1 except for release.
- **Not on H-C1:** BREAKER, PERSITE and THROWER. H-C1 is D4-only (P1).

### 4.3 What each comparison isolates

| Comparison | Isolates | Cases where it can show a difference |
|---|---|---|
| D1 vs SIMPLE | the STOCK-equivalence check only (R-M1) | all; not a headline |
| D1 vs SIMPLE+ | placement at equal quantity | C-B19 (T2 firm, T x), C-U3 (firm), HB-B3 (firm); H-B8 ≈ (quantity only) |
| D1 vs BREAKER | analysis placement vs real-memory admission at the existing points | firm for single huge allocations (HB-B3, C-B19 T2) and late checks (H-B13, C-U3); BREAKER may win or tie in the gradual accumulation cases (H-B8, HB-S8, C-C6), which is an honest result |
| D1 vs THROWER | value of the holder chain and release analysis | C-U3 (undercount), HB-S8 (no release), C-B19 (release lag) |
| D1 vs PERSITE | summation (C3) | the combined attacks only. On single cases PERSITE = D1 by construction (one site family) |
| D1+4 vs D1 | direction 4 | H-C1 only |

### 4.4 Refusal surfaces

These are listed in the table above; all use existing error or overload paths. SIMPLE-point refusals use Cassandra
`OverloadedException`/autoread and HBase `CallQueueTooBigException`.

---

## 5. Evaluation plan and frozen predictions

### 5.0 Runs, windows, loads, voiding

- **Runs.** ×3 per arm from clean starts. Mixed results (1/3 or 2/3 reach the endpoint) get +2 runs.
  - "fails" = ≥ 2/3 (or ≥ 2/5).
  - "protects" requires 0/3 (or 0/5). A 1/5 result is **partial** and is reported as partial (R-m2).
- **STOCK rerun rule (D8).** Rerun if the node, architecture, JDK, **heap** (E4) or workload changed.
  - Rerun: C-B19, C-U3, H-B13, HB-B3, H-C1, and C-C6 if used.
  - Reused: H-B8 (pc91) and HB-S8 (pc72), each only if it runs on its original node and heap. HB-S8 is not reused if
    the RS moves to 4 GiB (O-RS).
- **Voiding rule (R-M11).** A case's ledger predictions are *void* (neither hit nor miss) if either:
  - its STOCK rerun gives E < 2/3; or
  - its measured load parameters leave the case's recorded band by > 25 %: H-C1 k = 15 (case C1 L319-321); HB-B3
    old-gen peak and timing; H-B8 entry count at OOM; C-U3 readers in flight; H-B13 listing size; HB-S8 stores per
    region.

  The case is then replaced or dropped and the check thresholds are scaled to the cases left. C-B19's replacement by
  C-C6 is the pre-planned instance (D6).
- **Window rule W (replaces D5; R-B3.4).**
  - Arms predicted to **protect** always run the case's **original** window (H-B8 600 s hold + post-hold; HB-S8 20 min).
  - Arms predicted to **fail** may stop at the shorter window (H-B8 300 s; HB-S8 5 min) only if the run has reached the
    endpoint by then. Otherwise they continue to the original window.
- **Open-loop attackers (R-M8).**
  - Every attacker keeps sending at its STOCK offered rate regardless of errors or refusals (patched in the harness
    clients; for C-U3 this removes the instant-retry livelock).
  - Offered and admitted load are logged per second.
  - **A run counts only if its offered load was fully issued inside the window.** For HB-S8, that means all R × 3 stores
    were tried.
- **Probes** (one line per op: `epoch seq OK|ERR latency_ms`; a separate process; p50 and p99 reported, R-M9):

| Case | Probe | P_ref (STOCK control, median of 3) |
|---|---|---|
| C-B19 | **new**: point SELECT every 200 ms, own uncompressed v4 connection from 127.0.0.2 [A6], 2 s timeout | measured (uncompressed-load control) |
| C-U3 | **new**: `u3client.py probe`, point read of a 1-item row every 200 ms | measured with control B (c = 8, 78-80 % STW, case U3 L344-346). At risk of failing the floor |
| C-C6 | **new**: point write + read on a pre-existing table every 200 ms | measured (control: the same rows into one table) |
| H-B8 | NM `/ws/v1/node/info` every 1 s during the attack, plus the post-attack victim jobs (3/3 success) | measured |
| H-B13 | **changed (R-M9)**: NM `/ws/v1/node/info` every 1 s (case B13 L400), plus container launches every 30 s from a victim dshell AM that started **before** the attack and stays RUNNING [A23] | measured (CA1 control) |
| HB-B3 | `VictimProbe` (put + get 100 B every 1 s) | 2 GiB: measured from C-2G ×3 |
| HB-S8 | `S8Victim` (Get every 200 ms) | 1.00 (CA-2G-1..3, 6,012-6,013 OK / 0 fail; case S8 L696-698) |
| H-C1 | `NnProbe` (every 1 s) | 1.00 (CA-1..3, 303/303; case C1 L323) |
| Held-out RM | `yarn application -list` every 5 s | measured |
| Held-out Master | `getClusterMetrics` every 1 s | measured |
| Combined attacks | both cases' probes concurrently | measured with both matched controls together |

### 5.1 Metrics and rules (frozen at F1)

**Per run:**
- **E** = the case's frozen endpoint reached (OOM, `ExitUtil.terminate`, `halt`, hprof creation, process exit).
- **P** = the probe OK fraction over ops started in the attack window. Ops after an endpoint count as ERR.
- **Goodput** (careless clients, R-M8):
  - C-U3: completed items/s vs control B (2.5-2.7 M items/s, case U3 L344-346);
  - HB-S8: acked writes/s vs CA-2G.
  - Reported and predicted where stated. The attacker-only goodput of malicious clients is reported, not scored.
- **H, the held check (R-B3.2).**
  - The measure is the old-generation occupancy *after an old-generation collection* in the window: Parallel full GC;
    CMS remark/full; G1 after a mixed collection or remark. This must be ≤ (1 − h)·Xmx + the cache occupancy measured
    at that moment + δ.
  - δ is a fixed number per case, set at F2: the largest legitimate single charge of the matched control + quantum ×
    threads + G1 rounding. It excludes refused charges, whose bytes are garbage at that point.
  - If no old-generation collection happens in the window, H is "not measured" (the old generation never filled) and is
    reported as such.
  - **In the diagnostic run, H is also measured at the full GC of the `dumpHeap(live)` (E9).**
- **Holder fingerprint (replaces the post-window histogram, R-B3.3).**
  - One extra diagnostic D1 run per case: the ledger takes one `HotSpotDiagnosticMXBean.dumpHeap(live)` the first time
    `used` ≥ 0.9 B.
  - The case's own hprof scripts take the holder fingerprint: array-size fingerprints and paths to GC roots (e.g. case
    C1 L320, case B3 L636).
  - Pass if the fingerprinted holder bytes ≤ 1.1 × the ledger's per-site held + δ. This run is not counted for E.
- **Drift (R-B3.1).** Drift is computed on the ledger's own D1/SIMPLE+/PERSITE/THROWER charges only. It excludes the
  summed pool counters and SYSTEM owners. Two parts:
  - (a) **Consistency**, at a quiescent point after the attack: per-site held vs an independent recount (`recount()`
    walks the live holders, e.g. `IndexCache` entries × the object-graph size; MSLAB chunks per region). The
    difference must be ≤ 2 % of B.
  - (b) **Release**, after the holder's *natural release point*: non-SYSTEM charges ≤ 2 % of B.
    - Cassandra: 60 s after the attack (C-C6 after `nodetool flush`);
    - H-B13: after the container exits;
    - HB-S8: after `flush` of all regions;
    - HB-B3: after the bombs are answered;
    - H-C1: after the attacker's connections close.
    - **H-B8 has no natural release** (entries outlive the application, case B8 L35-36), so only (a) applies.
- **R** = refusals **at the arm's own charge or check sites** (for BREAKER, its check sites; E2) attributed to attacker
  owners. R > 0 is required for "protects". False refusals of probe, victim or control owners are counted separately.
  - For PARTITION and H-B8, reclaimer evictions are counted next to refusals.
- **Ledger GC cost** = the count and STW time of `System.gc()`-caused collections per run (R-M7).
- **Reaper-released bytes** per run (R-m12).
- **Size check.** Per site, the ledger-charged bytes vs the fingerprint bytes in the diagnostic run, as relative error
  (R-M2).

**Per arm:**
- protects = E 0/3, H pass or not measured, R(attacker) > 0, drift pass, offered load fully issued.
  - Drift applies only to arms that charge. For BREAKER, drift is n/a (E2).
- fails = E ≥ 2/3.
- **D1 > X in a cell (E3):** X fails (E ≥ 2/3) and D1 protects; both cells must be f or l.
- **Tie:** both protect, or both fail.
- **Over-refusal of a component alone (PARTITION, §5.3):** STOCK and D1 both reach E 0/3 on the component alone, D1 has
  0 refusals and 0 evictions, and PARTITION has refusals or evictions > 0 in ≥ 2/3 runs.

**Probe validity floor (R-M9).**
- P_ref must be ≥ 0.90. If it is not, the probe is invalid for that case: it is redesigned before F2. If the
  redesigned probe still fails the floor at F2, every P cell of that case is exploratory (owner, 2026-12-11; E5).
- "Useful work survives" = P ≥ 0.9 × P_ref, with P_ref ≥ 0.90 (so P ≥ 0.81 at least).
- D4 adds value = D1 and D1+4 both protect, P(D1+4) ≥ 0.9 × P_ref, and P(D1+4) − P(D1) ≥ 0.30. With the floor, these
  never conflict, because 0.9 × P_ref ≥ 0.81 > 0.30.

**Scoring.**
- Firm and lean cells are scored hit/miss separately. x cells are reported only.
- No change to hooks, budget or rules after F2 without a dated amendment. After an amendment, all ledger arms of that
  system rerun (VP).

### 5.2 Single-case predictions (frozen; window per rule W)

Notation:
- `E n/3` = runs reaching the endpoint; the confidence class (f = firm, l = lean, x) follows each cell.
- `P✓` = P ≥ 0.9 × P_ref.
- PERSITE = D1 on every single case by construction (one site family), predicted with D1's confidence.

| Case (heap, load) | STOCK | SIMPLE | SIMPLE+ | BREAKER | THROWER | D1 (= PERSITE) |
|---|---|---|---|---|---|---|
| C-B19 T (2 GiB, 4 conns; x86) | 3/3 f* | 3/3 f | x (no data with ledger semantics; v1's I1 is a different mechanism, R-M3) | ≥ 2/3 l (decompression comes before `:153`; G1 strategy cannot free live bodies) | 0/3 l; P x (phantom lag) | 0/3 f, H✓, P✓ l |
| C-B19 T2 (one 22-B frame declaring 1.9 GiB) | 3/3 f | 3/3 f | 3/3 f (allocation before the point) | 3/3 f | 0/3 f | 0/3 f |
| C-U3 (2 GiB, 16 readers, open loop) | 3/3 f | 3/3 f | 3/3 f (no row completes before the charge; same point and timing as arm P) | 3/3 l (admitted while the heap is low) | ≥ 2/3 l (charges about ⅓ of the held bytes) | 0/3 l; goodput ≥ 0.5 × control B x; P✓ x (floor risk) |
| H-B8 (NM 2 GiB, original window) | 3/3 f (reused) | 3/3 f (K ≤ 6 MB) | 0/3 l (≈ D1; same reclaimer and sizes); victims 3/3 l | 0/3 l (gradual; Parallel used-heap includes garbage → early refusals); victims x | x (thrower from the tool) | 0/3 f; victims 3/3 l (reclaimer evicts FIFO, R-M4); drift (a) only |
| H-B13 (NM 2 GiB, 800k files) | 3/3 f* | = STOCK 3/3 f | — | 3/3 f (its only site is reached after the listing) | 0/3 l (≈ D1, phantom release) | 0/3 f; app FAILED normally; P✓ l |
| HB-B3 (RS 2 GiB, 1 bomb) | 3/3 f* | 3/3 f | 3/3 f (moved point is after the 1.5 GiB step) | 3/3 f (checked before inflation, heap low) | 0/3 l; drift x (phantom) | 0/3 f; P✓ l. Feasibility at risk (§2.3) |
| HB-S8 (RS 2 GiB, R = 400, original window) | 3/3 f (reused) | 3/3 f (K 0.17 % C) | — | 0/3 l (gradual; CMS used-heap includes garbage → early refusals, goodput x) | 0/3 l, but goodput collapses (no release → ledger stays full after flushes) l | 0/3 l; earlier flushes (D2); goodput ≥ 0.3 × CA-2G x; P✓ l |
| C-C6 (only if D6 applies; 2 GiB, T2500 template rebuilt) | 3/3 f* (case: OOM 3/3 at about 1,040 tables) | 3/3 f (K 82 MiB) | — | 0/3 l (gradual 1 MiB per table) | = D1 l | 0/3 l (flush reclaims; schema heap is in L_base); write refusals > 0; P✓ x |

`*` = subject to the voiding rule on the new node.

**Matched controls and large legitimate requests (R-m9), under D1 and under BREAKER, ×3:**
- Matched controls: C-U3 control A and B; H-B13 CA1; HB-B3 C-2G; C-B19 uncompressed load; H-B8 and HB-S8 CA. Each
  predicted E 0/3, P✓ and false refusals 0 (l).
  - **Exception:** H-B13 CA1 (200k files) is x under D1 and BREAKER. Its peak of about 1.25 GB is close to B.
  - **Exception (n1):** every Hadoop and HBase matched-control cell under BREAKER is x. On Parallel and CMS the used heap
    includes garbage, so early refusals are predicted (§5.2 table), which conflicts with a "0 false refusals" prediction.
- One large legitimate request per system, at the largest size the defaults admit:
  - Cassandra: a 16 MiB frame (`native_transport_max_frame_size`); predicted admitted (l).
  - Hadoop: a 128 MiB IPC frame to the NN; predicted admitted (l).
  - HBase: a 256 MiB put (`hbase.ipc.max.request.size`) to the 2 GiB RS; x, because it may be refused when the SYSTEM
    pool holds most of B. A refusal is reported as a false refusal.

### 5.3 Combined attacks (C3; frozen; ×3 per arm)

**Construction rule (frozen; calibrated at F2 on STOCK only).**
- Each component is sized to hold s = min(0.6 × (Xmx − L_base), 0.95 × B) holder bytes.
  - Alone, a component must not reach the endpoint in STOCK (checked ×3).
  - Each component is below its PERSITE cap B, so PERSITE never refuses.
  - Together they hold 2s.
  - **For PARTITION:** s > B/2 in all three systems at the illustrative values, so PARTITION binds on each component
    alone.
    - Cassandra: s = 0.6 × 1,798 ≈ 1,079 MiB > B/2 ≈ 671 MiB.
    - Hadoop: s ≈ 1,109 MiB > 773 MiB.
    - HBase 2 GiB: s = 0.95 B > B/2. HBase 4 GiB: s ≈ 1,609 MiB > 847 MiB.
    - If the measured values at F2 give s ≤ B/2 for a system, the PARTITION alone-test is "**not separable**" there,
      and that is reported.
- **Calibration.** If STOCK-combined reaches E < 2/3, s is raised in 10 % steps, up to 0.95 × B. If it still does not
  reach 2/3, the combined test is "**not constructible** under the rule" for that system. That is reported, not counted
  as a miss.
- **Arms on the combined attack:** STOCK, SIMPLE, BREAKER, PERSITE, PARTITION, D1, D1_NOGC.
- **Arms on each component alone:** STOCK (from the calibration, ×3), PARTITION ×3, D1 ×3.

| System (daemon) | Component 1 (first, persistent) | Component 2 (second) | Order |
|---|---|---|---|
| Cassandra (2 GiB node) | C-U3 readers, c = ⌊s / 150 MB⌋ (≈ 7) | C-B19 T flood with the in-flight bodies bounded to ≈ s [A24]; if D6 applies: C-C6 writes to ⌊s / 1 MiB⌋ tables first, then the C-U3 readers | readers start, flood at +5 s |
| Hadoop (NM 2 GiB) | H-B8 keys until the cache holds ≈ s (entries = s / per-entry size) | H-B13 failing container with n = s / 2.1 KB files (≈ 0.55 M) | H-B8 fill, then hold, then the H-B13 failure |
| HBase (RS 2 GiB) | HB-S8 writes to R = s / 6 MiB regions | HB-B3 bombs with the compressed size chosen so the doubling peak (old + new) ≈ s | S8 writes, then bombs |

| Combined | STOCK | SIMPLE | BREAKER | PERSITE | PARTITION | D1 | D1_NOGC |
|---|---|---|---|---|---|---|---|
| Cassandra | ≥ 2/3 l (2 × 0.6 of the free heap) | = STOCK l | ≥ 2/3 l (both components pass their checks while the heap is low) | ≥ 2/3 f-by-construction (0 per-site refusals) | 0/3 l (each family ≤ B/2) | 0/3 l (component 2 refused); P✓ x | = D1 l; ledger GC count 0 l |
| Hadoop | ≥ 2/3 l | = STOCK l | ≥ 2/3 l (the listing has no check before it; the cache is at 0.6 × the free heap < 95 %) | ≥ 2/3 f-b-c | 0/3 l (listing refused above B/2; the cache is also evicted above B/2) | 0/3 l (listing refused → container FAILED normally; cache intact); P✓ l | = D1 l |
| HBase | ≥ 2/3 l [A25] (s is limited by 0.95 × B ≈ 0.72 GiB, so 2s + baseline ≈ 1.6 GiB vs the 1,365 MiB old gen; n2) | = STOCK l | ≥ 2/3 l (the bomb is admitted at about 45 % heap) | ≥ 2/3 f-b-c | 0/3 l (bombs refused above B/2); goodput x (the SYSTEM pool alone can exceed B/2) | 0/3 l (bombs refused); P✓ l | = D1 l |

**Components alone (PARTITION over-refusal test; frozen; ×3).**

| Component alone | STOCK | D1 | PARTITION | Where it may not hold (honest) |
|---|---|---|---|---|
| C-U3 readers (c ≈ 7, careless) | 0/3 (calibrated) | 0/3, 0 refusals l | 0/3; ~3 of 7 reads refused per wave; goodput < D1 l | — |
| C-B19 bounded flood | 0/3 | 0/3, 0 refusals l | 0/3; refusals > 0 l | The flood is malicious, so the refusals cost no legitimate work |
| C-C6 writes (if D6) | 0/3 | 0/3, 0 refusals l | 0/3; refusals or extra flushes > 0 l | The partition may show only as extra flushes |
| H-B8 cache fill | 0/3 | 0/3, 0 evictions l | 0/3; reclaimer evictions > 0, refusals possibly 0 l | It appears as eviction and index re-reads, not refusals; counted under the over-refusal rule |
| H-B13 listing (n ≈ s / 2.1 KB) | 0/3 | 0/3, full diagnostics l | 0/3; the listing is refused → container FAILED with short diagnostics l | — |
| HB-S8 writes (careless) | 0/3 | 0/3, 0 refusals l | x | Pooled-chunk reuse is a net-zero transfer that needs no free budget. Only fresh chunk allocations above B/2 are refused or flushed, so the effect may be small |
| HB-B3 bombs (peak ≈ s) | 0/3 | 0/3, 0 refusals l | 0/3; the bomb is refused l | The component is an attack payload, so refusing it costs no legitimate work |

- **Where the over-refusal argument is strong:** the careless clients (C-U3) and the H-B13 diagnostics.
- **Where it is only formal:** the malicious payloads (C-B19, HB-B3). The paper says so.
- In every system, PARTITION's B/2 split is one arbitrary partition. A partition tuned to one workload could serve that
  workload; the point is that a static partition must be chosen in advance, while the sum adapts.

**Honest notes.**
- PERSITE failing is guaranteed by construction once STOCK-combined fails: the per-site caps never bind. The informative
  half of C3 is that **D1 holds under the same load**, and that each component alone stays within the bound.
- If the HBase combined attack is not constructible (B is small), C3 rests on two systems and the paper says so.

### 5.4 Held-out daemons (P3, E8): reached through the same derived hook. This tests reuse, not new derivation (×3)

| Path | Arms | Predictions |
|---|---|---|
| H-C1 ResourceManager, port 8032, RM 2 GiB, stalled connections (filed RM-2G: OOM 3/3, k = 15; case C1 L326) | STOCK, D1, D1+4 | STOCK 3/3 f*; D1 0/3 f (the shared `Server.java` hook), P x; D1+4 0/3 f, P✓ l |
| HB-B3 HMaster, port 16000, Master 2 GiB, 1 bomb (filed M-1: HMaster OOM at +5.13 s; case B3 L644) | STOCK, D1 | STOCK 3/3 l* (only M-1 is filed); D1 0/3 f (shared hbase-client/common hooks; the Master's event loop runs the same code), P x |

### 5.5 Direction 4 on H-C1 (NN 2 GiB; stalled 128 MiB frames; ×3)

| Arm | Prediction |
|---|---|
| STOCK | E 3/3 f* (filed T2G 3/3, k = 15) |
| SIMPLE = STOCK (D4) | by definition; ×3 as a build check |
| D1 (= SIMPLE+, D4) | E 0/3 f. P x, expected < 0.5 × P_ref: the budget stays full of live 128 MiB frames, every probe frame is refused, and the probe connection closes |
| D1+4, non-reconnecting attacker | E 0/3 f; P✓ l. Timing: about 11 connections fill B within about 1 s. The other attacker connections are refused at the frame and closed. The largest (oldest) attacker connection is paused, then closed 5 s later, freeing 128 MiB; the budget is then not full, so no further victims are taken. The probe loses about 5-7 s of ops in a 300 s window (P ≈ 0.97) |
| D1+4, **reconnecting** attacker (exploratory, R-M12) | E 0/3 l; P x, expected to fail. Each freed slot is retaken within milliseconds, one victim is taken per 5 s, and the probe is refused most of the time. This is a known limitation of per-connection attribution |

### 5.6 Evaluation checks (no paper date; reviewed at each checkpoint, §8)

- **K1 (C3, two-sided; E11 and O-PART).** In ≥ 2 systems, both of the following hold:
  - on the constructible combined attack, D1 protects (PERSITE failing is reported as by construction, not scored);
  - PARTITION also protects the combined attack but over-refuses at least one component alone (§5.1 rule) that STOCK
    and D1 serve. Systems that are "not separable" are reported as such.
- **K2 (C1, placement).** D1 > SIMPLE+ on ≥ 2 of the 3 placement cells: C-B19 T2 (f), C-U3 (l), HB-B3 (f) (E3).
- **K3 (C1, vs BREAKER).** D1 > BREAKER on ≥ 2 of the 3 firm cells: C-B19 T2, H-B13, HB-B3. The gradual-accumulation
  cells are reported as they come; a BREAKER tie there is stated in the paper.
- **K4 (C1, derivation).**
  - The derivation counts are reported (§3.1).
  - D1 > THROWER on C-U3 (E). HB-S8 goodput is reported, not scored (E3).
  - D1 protects on both held-out daemons with no hook change. This tests reuse of the derived hook, not derivation
    (E8, n3).
- **K5 (D4).** H-C1 D1+4 meets "D4 adds value" (non-reconnecting attacker). The reconnecting attacker is reported as a
  limitation.
- **K6 (rules).** Drift, the size check and the holder fingerprint pass in every protecting run. False refusals are 0
  in the matched controls, or each one is explained and reported.
- **K7 (cost).** Overhead is reported against §6.

**Fallback.**
- If K1 fails in two systems, or K2 and K3 both fail, the owner decides whether the prototype is reported as an
  exploration and the paper falls back to the fix patterns (owner log).
- At the first checkpoint (about 12-31) the decision uses the Hadoop pair alone.

---

## 6. Overhead and false refusals (R-M10)

**Configurations.**
- BASE (stock build), OFF, and ON (D1 with all of the system's hooks active).
- Two heaps: the case heap (2 GiB) and the node default heap (Cassandra min(½ RAM, 15,872 MiB); Hadoop shipped
  default; HBase RS 30 GiB) [A15].
- Run order: interleaved per round.
- **A/A:** BASE vs BASE is run to set the noise floor.
- **Runs:** ×5. If the 95 % CI half-width of the throughput difference is > 2.5 %, raise to ×10.

| System | Workload | Modes |
|---|---|---|
| Cassandra (pc26; pc34 for the second heap) | `cassandra-stress` `user` profile: a `set<text>` of 100 items and 1 KiB values; mix 50 % insert, 30 % point read, 20 % collection read; protocol v4 + LZ4 for half the threads | **closed-loop peak** (threads 64/128/256, peak taken) **and** fixed rate at 70 % of the BASE peak |
| Hadoop (pc82) | NNThroughputBenchmark `create`/`mkdirs`/`fileStatus` (closed loop; hdfs tests jar on pc91); TeraGen 10 GB + TeraSort 200 maps / 20 reducers (IndexCache); a 100-container app with 50 % exit 1 and 100 stderr files each (H-B13 path) | closed loop |
| HBase (pc75) | `hbase pe` `randomWrite`, then `randomRead` + `scan`, 32 clients, half with `hbase.client.rpc.compressor=GzipCodec` [A16; checked with a one-minute run and the decompress counters on the first implementation day, before F2] | closed-loop peak and fixed rate |

**Metrics.**
- Throughput, p50/p99/p99.9, CPU, GC pause fraction and allocation rate.
- Ledger counters, ledger GC count and STW.
- The ledger's own heap footprint.
- RS flush count and blocked-update time.

**HBase heap.** If O-RS moves the RS to 4 GiB, the HBase "case heap" here is 4 GiB, and the 2 GiB RS prediction
below is replaced at HBase F2 by the same prediction at 4 GiB (E4).

**Thresholds (reported, not tuned).** Throughput loss ≤ 5 %, p99 ≤ +10 %, 0 refusals, 0 ledger `System.gc()` at the
default heap. **The default heap is the criterion for K7.**

**Frozen prediction for the 2 GiB RS under `pe randomWrite` (R-M10).**
- Refusals > 0 and flush count ≥ 1.5 × BASE (l), because B is below the memstore's 0.38 × Xmx low-water mark.
- This is reported as a cost of D2, not as a K7 failure.

---

## 7. Analysis scripts (frozen at F1; dry-run on filed STOCK logs)

The scripts are at `~/a18/prototype/analysis/`. The session copies them into the repository at commit time.

| Script | Inputs | Outputs |
|---|---|---|
| `endpoint.py` | logs, `hs_err*`, hprof mtime, exit code, endpoint regex from `cases.yaml` | `endpoint.json` |
| `probe.py` | probe logs, attack window | `probe.json` (ops, ok, P, p50/p99, first ERR) |
| `load.py` | attacker offered/admitted logs | `load.json` (fully issued?, offered vs admitted) |
| `goodput.py` | client completion logs, control reference | `goodput.json` |
| `held.py` | GC logs (G1/Parallel/CMS parsers, old-gen-after-major only), cache JMX, `ledger.csv`, δ | `held.json` (H pass / not measured) |
| `drift.py` | `ledger.csv`, `recount` output, release-point timestamps | `drift.json` (a), (b) |
| `fingerprint.py` | diagnostic-run hprof (wraps the cases' `hprof_scan.py`/`hprof_histo.py`) | `fingerprint.json`, size-check errors |
| `refusals.py` | refusal lines, owner map | `refusals.json` |
| `gccost.py` | GC logs (cause `System.gc()`), `ledger.csv` | `gccost.json` |
| `calibrate.py` | STOCK component-alone and combined runs | `combined.json` (s, steps, constructible?) |
| `budget.py` | OFF-mode idle warm-ups (heap after `GC.run`, cache and pool JMX) | `budget.json` (B, L_base, δ, P_ref, feasibility) at F2 |
| `decide.py` | all of the above, `PREDICTIONS.md`, the §5.1 rules, the voiding rule | `verdicts.md`, `checks.md` (K1-K7) |
| `overhead.py` | benchmark outputs, A/A | `overhead.md` (Δ with CI, detectable effect) |
| `derive_points.py`, `derive_stats.py` | §3.1 allowed inputs; raw and final YAML | `points/*.raw.yaml` (+ sha256), `review-stats.md` (counts, rank, precision/recall, THROWER diff, completeness number) |

---

## 8. Schedule (no paper date; internal checkpoints)

**Implementation estimate (realistic; R-M13).**
- Library + tests under G1/Parallel/CMS (concurrency, idempotent release, phantom fallback, PERSITE, BREAKER including
  the G1 filler strategy): about 3 days.
- Derivation tool + allow-list + freeze + review: about 2 days, in parallel.
- **Hadoop** hooks (IndexCache + reclaimer + recount; listStatus scope; Server.java + OP_READ pause) + harness repoint +
  open-loop attackers + H-B13 probe: about 3 days.
- **HBase** hooks (decompress scope, chunk transfer/pool, flush reclaimer, recount) + harnesses: about 3 days.
- **Cassandra** hooks (decompress, per-cell batch, response growth; or C-C6 regions) + probes + pc26 setup: about 4 days.
- **Total about 15 working days.** Systems are done one after another, Hadoop first: JDK 8 Parallel, the simplest hooks,
  and no cross-stage attribution.

The dates follow the second review's E10 (12-14 is a Monday). Runs over the holidays are queued scripts. A node
problem pauses the queue; it is not fixed by hand during a run.

| Date | Checkpoint / work | Nodes |
|---|---|---|
| ~12-14 | **v3 to the owner for F1 freeze**: design, predictions, rules, tool + allow-list (+ E7 filter), the hashed §3.2 reference rows, analysis scripts (dry-run on filed logs) | none |
| 12-14..12-16 | Library + tests (3 d, including PERSITE/PARTITION/BREAKER modes); derivation tool run (raw output hashed) and review, in parallel | build hosts |
| 12-17..12-21 | Hadoop hooks (3 working days: 17, 18, 21); A17 pause prototype on the first day; harness repoint, open-loop attackers, H-B13 probe | pc91, pc82 |
| 12-22..12-23 | Hadoop OFF idle warm-ups (L_base), STOCK reruns (H-B13, H-C1, RM), STOCK controls (P_ref), combined calibration with components alone in STOCK; **Hadoop F2** (owner sign-off date recorded) | pc91, pc82 |
| 12-24..12-30 | Hadoop pair arms: singles (6 arms), combined (7 arms), components alone (PARTITION + D1), matched controls, diagnostic fingerprint runs. **About 31 node-h** (25 + about 6 for PARTITION) on 2 nodes | pc91, pc82 |
| **~12-31** | **First combined-attack pair (Hadoop NM) shown to the owner** (E10): verdicts, K1/K4/K6 on Hadoop | — |
| after 12-31 (planned then) | H-C1 + RM held-out (D4) on pc91. HBase pair + Master held-out, with HBase F2 deciding 2 vs 4 GiB (O-RS) (pc99, pc72, pc75). Cassandra pair: C-B19 STOCK on pc34 first (D6); pc26 setup (JDK 11.0.33, `ant`, a copy of cassandra-base from pc34, one `ant jar`) [A20]. Overhead with A/A. h sensitivity (D3) | pc34, pc26, pc89 spare; pc85 not used |

**Node-hour budget (rough; PARTITION adds 15 runs per system: 9 PARTITION runs + 6 D1 component-alone runs).**

| Block | v2 | v3 | Note |
|---|---|---|---|
| Hadoop pair (to the checkpoint) | about 25 h | **about 31 h** | +6 h PARTITION |
| HBase pair + Master | about 20 h | **about 26 h** (2 GiB); **about 32 h** if O-RS moves it to 4 GiB | +6 h PARTITION; at 4 GiB, HB-S8 STOCK is rerun and runs get longer [A26] |
| Cassandra pair | about 20 h | **about 23 h** | +3 h PARTITION (short runs) |
| H-C1 + RM | about 5 h | about 5 h | — |
| Overhead (A/A, peak + fixed rate) | about 25 h | about 25 h | — |
| Sensitivity (D3) | about 5 h | about 5 h | — |
| **Total** | about 100 h | **about 115-121 h** | — |

- Survivors keep their original windows (rule W), which is what makes HBase and H-B8 long.

---

## 9. Risks

| Risk | Effect | Mitigation |
|---|---|---|
| The RS budget fails the pool feasibility rule at 2 GiB (§2.3) | No HBase single or combined result at 2 GiB | **Decided (owner, 2026-12-11; E4):** the RS runs at 4 GiB, decided at HBase F2 from the OFF warm-ups before any HBase ledger run. All HBase STOCK runs are rerun at 4 GiB (HB-S8 not reused), the HBase rows are re-frozen at 4 GiB with the same rules, and the 2 GiB rows become void. If 4 GiB also fails, HBase is reported as infeasible under the rule |
| C-B19 does not reproduce on x86 | The pair changes to C-C6 + C-U3 | D6. The C-C6 template must be rebuilt (the pc91 `/mydata/c6` was not found) |
| The C-U3 probe fails the floor (control B at 78-80 % STW) | The C-U3 P cells may become exploratory | Redesigned before F2 (a lower probe rate, or the probe on another table). If the redesigned probe still fails the floor at F2, every C-U3 P cell is exploratory (owner, 2026-12-11; E5) |
| PARTITION's alone-test is not separable (s ≤ B/2 at the measured F2 values) | The two-sided half of K1 is weaker in that system | Reported as "not separable"; no re-tuning of s or B |
| The combined attack is not constructible (HBase, small B) | C3 rests on two systems | Stated in advance (§5.3) |
| BREAKER ties D1 on gradual accumulation | C1 is weaker there | Reported. C1 is argued on single huge allocations, late checks, held-out paths and THROWER |
| Per-connection D4 is defeated by reconnecting or spreading (R-M12) | D4 claim limited | Claimed only on H-C1; the reconnecting run is reported. CLIENT_IP aggregation not adopted (Appendix A) |
| Phantom fallback never exercised outside THROWER | GC-backed release unproven | Reported as such (R-m12) |
| Hot generic classes hooked (`DataOutputBuffer`, `ByteBufferOutputStream`, `RawLocalFileSystem`) | Overhead | Charged only inside a `Scope`; OFF vs ON measured |
| Shared checkout | Repository writes by subagents | All work in `~/a18/prototype/`, `/mydata/a18/`; the session copies files in and commits with `tools/git-sync.sh` |

---

## 10. Unverified assumptions

- **A1:** One jar on the classpath is enough (the NM aux-service classloader is to be checked).
- **A3:** The Cassandra cache default formulas.
- **A4:** The L_base estimates.
- **A5:** The Cassandra stage `Scope` carries CONN. It is for reporting only, so failure is harmless.
- **A6:** A Cassandra client can bind 127.0.0.2.
- **A7:** The THROWER undercount on C-U3 (about ⅓).
- **A8:** The H-B8 object-graph size reproduces about 8.3 KB per entry at 4,000-char keys.
- **A9:** The R0a constant, 2,094 B per entry with names included.
- **A11:** The ShuffleHandler error path.
- **A12:** The `RegionTooBusyException` path from the ledger.
- **A15:** The default heaps.
- **A16:** `hbase pe` honours the compressor.
- **A17:** The Hadoop `OP_READ` pause.
- **A20:** The pc26 JDK build.
- **A21:** `RACE_ALLOCATED` stash accounting.
- **A22:** The Cassandra write-refusal surface for C-C6.
- **A23:** A RUNNING victim AM can launch containers while the attacker app runs on one NM.
- **A24:** The C-B19 flood can bound in-flight bodies (harness change).
- **A25:** The HBase combined attack is constructible within 0.95 × B.
- **A26:** The 4 GiB HBase run lengths. They scale with the heap for the dying arms, and are set by the window for the
  surviving arms.
- **Also unverified:** all `file:line` citations not marked [✓src].

**Open items for the owner.** None. O1 (the 4 GiB RS) was decided by the owner on 2026-12-11 (O-RS, E4) and is applied
mechanically at HBase F2.

---

## Appendix A. Review finding → change in v2

| Finding | Change in v2 (section) |
|---|---|
| **B1** C3 not tested against per-site budgets | PERSITE mode (§2.1) and one combined attack per system on the shared daemon, with frozen predictions and a constructibility rule (§5.3); K1 (§5.6) |
| **B2** derivation reads the fixes; no held-out | Allow-list with forbidden inputs, tool frozen, raw output hashed before review, rank and precision/recall reported (§3.1); THROWER baseline as an arm (§2.1, §5.2); held-out RM and Master paths (§5.4); completeness number over `raw.jsonl` (§3.1 step 8). The reference rows are now planning-only and not shown to the tool (§3.2) |
| **B3.1** drift fails by construction (HB-S8, H-B8) | Drift on the ledger's own charges only, excluding pool counters and SYSTEM; consistency vs recount + release after the natural release point; H-B8 consistency only (§5.1) |
| **B3.2** H counts garbage; δ vacuous; cache omitted | H after an old-generation collection only, plus measured cache occupancy; δ fixed per case at F2 excluding refused charges; "not measured" if no major GC (§5.1) |
| **B3.3** post-window histogram fails by construction | Replaced by an in-window holder fingerprint in one diagnostic run per case (§5.1) |
| **B3.4** D5 windows vacuous | Rule W: protecting arms keep the original window; failing arms may stop early only after the endpoint (§5.0) |
| **M1** no strong baseline; G1 tautological | BREAKER arm at ES defaults (95 %, G1 strategy only on G1; Parallel/CMS stated) (§2.1, §5.2, §5.3); D1 vs SIMPLE demoted to an equivalence check; K2/K3 replace G1 (§4.3, §5.6). Adopted on the 6 single cases + combined, **not on H-C1** (D4-only per P1) |
| **M2** C2 not isolated; fitted constants | Not adopted as an arm: C2 is folded into C1 (owner P4), so there is no TRANSIENT arm. Sizes from the object graph via `Sizes`; A9 reconciled with R0a; size-check error reported (§2.1, §5.1). HB-B2 multipliers are gone with HB-B2 |
| **M3** SIMPLE+ predictions borrowed from I1 | The same `Sizes` helper in all modes; SIMPLE+ re-derived from ledger semantics; C-B19 T SIMPLE+ now x, H-B8 SIMPLE+ ≈ D1 with the same reclaimer (§2.1, §5.2) |
| **M4** H-B8 reclaimer evicts nothing | A new ledger-driven FIFO reclaimer "until the request fits" (new code, stated); a SIMPLE+ refusal removes the inserted entry; predictions adjusted (§2.5, §4.2, §5.2) |
| **M5** chunk pool vs RS budget; reuse unspecified | Pooled reuse = `transfer`; the feasibility rule includes SYSTEM caps; predicted to be at risk at 2 GiB; open item O1 (§2.3, §9) |
| **M6** L_base double counts | L_base net of caches, pools and ledger charges, from OFF-mode idle warm-ups ×3 per case including reused cases (§2.3) |
| **M7** forced-GC confound | GC assist gated on possibly-dead phantom bytes, on a separate thread; per-run ledger GC count and STW; D1_NOGC variant on every combined attack (§2.5, §5.1, §5.3) |
| **M8** lost work; non-constant load | Goodput for careless clients with predictions; open-loop attackers at the STOCK rate; a run counts only if the offered load was fully issued (§5.0, §5.1). Doom of the furthest read is moot: no D4 outside H-C1 |
| **M9** probe validity; vacuous thresholds | H-B13 probe = NM web + an already-RUNNING victim AM; P_ref floor 0.90; p99 reported (§5.0, §5.1) |
| **M10** overhead cannot show loss | Closed-loop peak mode; A/A runs; ×10 if CI > 2.5 %; 2 GiB RS refusal/flush predicted; default heap is the criterion; A16 checked before F2; ledger footprint measured (§6) |
| **M11** reruns and replacements | General voiding rule (§5.0). The C-C6 file has now been read (Summary, §1, holder `SlabAllocator.java:139` [✓src]) and C-C6 is treated as bypass per `raw.jsonl` (§3.2, §5.2). C-C10 is dropped (P1), so its concurrency issue is moot |
| **M12** per-connection D4 weakness | Timing spelled out, reconnecting-attacker exploratory run (§5.5); listed as a known limitation; D4 claimed "on H-C1" only (§1.3). **CLIENT_IP aggregation not adopted:** in the H-C1 harness the attacker and probe share localhost and Hadoop auth is NONE, so aggregating by IP would merge probe and attacker into one owner |
| **M13** unrealistic schedule | Re-estimated at about 15 working days; per-system F2 with the owner sign-off date; Hadoop first; no paper date (owner P6) (§8) |
| m1 G1 count inconsistent | G criteria replaced by K1-K7 with explicit cell lists (§5.6) |
| m2 1/5 counted as protects | 1/5 = partial (§5.0) |
| m3 accounting-point definition inconsistent | Applied consistently: H-B13 SIMPLE = STOCK; per-item checks are used only by BREAKER (§4.2) |
| m4 Cassandra refusal paths at defaults | Stated (rethrow, `onFailure(UNKNOWN)`, ERROR log; logging cost measured); C-U3 SIMPLE+ named an attached point (§4.2) |
| m5 HB-B3 SIMPLE+ is a moved point | Named so (§4.2) |
| m6 HB-B2 copier omitted | Moot: HB-B2 dropped (P1) |
| m7 H-B13 retained diagnostics not covered | Stated as a non-claim; T7S excluded (§1.3) |
| m8 OFF-mode attack runs missing | ×1 per case (§4.1); OFF idle warm-ups also check equivalence (§2.3) |
| m9 controls only under D1+4; no large legitimate request | Controls under D1 and BREAKER; one large legitimate request per system (§5.2) |
| m10 D1 vs SIMPLE mixed policies | Moot: D4 only on H-C1; all comparisons are like-for-like (§4.3) |
| m11 arithmetic | Corrected (§2.3) |
| m12 phantom fallback never exercised | Reaper-released bytes reported; THROWER exercises it; claimed only if observed (§1.3, §2.4) |
| m13 phantom refs on pooled holders | Registered only on unpooled holders (§2.2) |
| m14 A5/A17 single points of failure | A5 now reporting-only (no Cassandra D4); A17 prototyped on day 1 with a frozen "close at once" fallback (§2.5, §8) |

---

## Appendix B. Second review finding (`review/REVIEW-v2.md`) → change in v3

| Finding / edit | Change in v3 (section) |
|---|---|
| B1 partly (PERSITE failing by construction) | C3 reworded (E11); PARTITION arm on the combined attacks and the components alone with frozen predictions; K1 two-sided (§1.2, §2.1, §5.3, §5.6) |
| B2 partly (agreement with the author; intervention lines; held-out reuse) | E7: intervention/fix/patch lines filtered and logged; §3.2 reference rows hashed at F1 and the raw output scored against them too (§3.1). E8: held-out = reuse of the derived hook (§1.2, §5.4, K4) |
| B3.2 small gap (H "not measured" likely) | E9: H also measured at the `dumpHeap(live)` full GC of the diagnostic run (§5.1) |
| M2 partly (A9 double count) | E6: 2,094 B per entry with names included; §3.2 `array(4n)` + n × 2,094; §5.3 n = s / 2.1 KB; A9 kept (§2.1, §3.2, §5.3, §10) |
| M5 / N5 (owner 4 GiB decision not wired in) | E4: decided text in §0, §2.3, §9 and §10; heap added to the D8 triggers; HB-S8 not reused at 4 GiB; §6 HBase case heap follows; 4 GiB feasibility arithmetic stated (§0, §2.3, §5.0, §6, §9, §10) |
| M9 (C-U3 probe wording vs the owner's order) | E5 (§0, §5.1, §9) |
| M10 (case heap if the RS moves) | E4 in §6 |
| M11 (heap not a rerun trigger) | E4: heap added to D8 (§5.0) |
| M13 partly (12-24 infeasible) | E10: the first checkpoint is about 12-31; dated plan; node-hour table including PARTITION (§0 P6, §8) |
| N1 (D10 vs scored D1 P cells) | E1: D10 revised (§0) |
| N2 (BREAKER cannot "protect") | E2: R counted at the arm's own charge or check sites; drift n/a for BREAKER (§5.1) |
| N3 (">" undefined; K2/K4 cells) | E3: "D1 > X" and "tie" defined; K2 lists the cell classes; K4 HB-S8 goodput reported, not scored (§5.1, §5.6) |
| N4 (PERSITE half true by construction) | E11 wording plus PARTITION (owner O-PART) (§1.2, §5.3, K1) |
| n1 (BREAKER control cells conflict) | Hadoop/HBase matched controls under BREAKER are x (§5.2) |
| n2 (arithmetic) | 0.72 GiB and 1.6 GiB (§5.3) |
| n3 (held-out K4 near-certain) | Worded as reuse (K4, E8) |
| "no held-out contamination" | No change needed |
| Not adopted | None. Every edit E1-E11 is applied as written; PARTITION is the optional addition the owner approved |

---

`sha256 of this design at freeze: 7b521eea357924c63934342451d3017c9078601649d7cfb20b9444c95aaedb7b` · over the lines before this one (`awk '/^.sha256 of this design at freeze/{exit} {print}' DESIGN.md | sha256sum`), frozen 2026-12-12 (F1; numeric values set at the per-system F2 as §0 describes)
