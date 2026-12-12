# a18-ledger: implementation notes (2026-12-12)

Implements DESIGN.md §2 (F1, sha256 7b521eea357924c63934342451d3017c9078601649d7cfb20b9444c95aaedb7b, verified before
starting). Java 8 source/target, no dependencies, package `a18.ledger`. Jar `a18-ledger.jar`, sha256
`0584de3ac581286cbdb3cb2aa39a9c27a9b0ccf0b372b3e209d04197154c1592` (reproducible, `./build.sh`). Tests: `TESTS.md`.

Files: `src/main/java/a18/ledger/*.java` (library), `src/test/java/a18/ledger/LedgerTests.java` (harness),
`build.sh`, `tools/mkjar.py` (deterministic jar writer), `run-tests.sh`, `test-output/`.

## 1. Design requirement → code

| Design (§) | Requirement | Code |
|---|---|---|
| §2 | one jar, Java 8, no deps | `build.sh` (`javac -source 8 -target 8 -Werror`, JDK 8); loads and passes on JDK 11 |
| §2.1 modes | OFF, SIMPLE, SIMPLE_PLUS, BREAKER, THROWER, PERSITE, PARTITION, D1, D1_NOGC, D14 via `-Da18.mode=` | `Mode` (role mask per mode), `Config.fromSystemProperties` |
| §2.1 "what is charged" | SIMPLE: SIMPLE points; SIMPLE_PLUS: SIMPLE_PLUS points; THROWER: thrower points; PERSITE/PARTITION: D1's points; D1/D1_NOGC/D14: D1's + SIMPLE's points; BREAKER: its check sites | `Site.Role`, `Site.of(name, family, roles…)`, `Mode.roles`, `Ledger.charge0` (NOOP for sites the mode does not use) |
| §2.1 API `node()`, `on(Site)` static-final, JIT-folded | `Ledger.node()`, `Ledger.on(Site)` = `(NODE_ROLES & s.roles) != 0` with `NODE_ROLES` static final |
| §2.1 `charge(s, o, bytes, holder, mayBlock)` throws LedgerFullException | `Ledger.charge` → `admit` → `tryReserve` / `whenFull` / `refuse`; `LedgerFullException` |
| §2.1 `release(c)` idempotent getAndSet(0), clears phantom | `Ledger.release` → `releaseInternal` (`bytes.getAndSet(0)` under the charge's monitor; `ref.clear()`, removed from the ref set) |
| §2.1 `grow(c, delta, mayBlock)` | `Ledger.grow` (positive: admission, refused → unchanged; negative: partial release) |
| §2.1 `transfer(c, to)` net zero | `Ledger.transfer` (moves owner attribution only; never refused) |
| §2.1 `scope(o)`, `currentOwner()` | `Ledger.scope` / `Scope` (thread-local, nested, restore on close), `Ledger.currentOwner` |
| §2.1 `batch(s, o, quantum)` | `Ledger.batch`, `Batch` (per thread; reserve-ahead in quanta; `Batch.DEFAULT_QUANTUM` = 256 KiB) |
| §2.1 `registerReclaimer` | `Ledger.registerReclaimer`, `Reclaimer` |
| §2.1 `registerExternal(name, LongSupplier)` | `Ledger.registerExternal`; summed in `tryReserve` (single-sum modes) |
| §2.1 `recount(s, supplier)` | `Ledger.recount` → `ledger-recount.log` |
| §2.1 `snapshot()` | `Ledger.snapshot`, `Snapshot` |
| §2.1 PERSITE cap = B per site family, no sum | `Ledger.familyCap` = B; `FamilyState.held` CAS in `tryReserve` |
| §2.1 PARTITION = B/2 per family; site reclaimers still run | `familyCap` = B/2; the same `whenFull` (reclaimer step) runs |
| §2.1 family = the case's charge-point family; flush-only pool counters not in the per-site caps | `Site.family`; externals are ignored by `tryReserve` in per-family modes |
| §2.1 BREAKER: nothing charged; admit iff `MemoryMXBean` heap used + request ≤ 0.95 × Xmx; G1 only: filler-induced young GC, re-check once | `Ledger.breakerCheck`, `g1InduceYoungGc`; returns a check-only `Charge` (bytes 0) whose `grow` re-checks |
| §2.1 Sizes: `array(n)` = align8(16+n), `char[]` align8(16+2n), shells from field layouts (compressed oops), `g1Humongous` on G1 only, R0a 2,094 B | `Sizes.array`, `charArray`, `shell`, `align8`, `g1Humongous(n)` / `(n, region)`, `FILESTATUS_ENTRY_R0A` |
| §2.1 Logging: one refusal line `epoch site owner bytes used budget mode action` | `Output.event` → `ledger.log` (action `REFUSE`) |
| §2.1 `ledger.csv` every 500 ms: used, budget, per-site held, top-5 owners, refusals, gc-assists, assist STW ms, reaper-released bytes, reaper backlog, ledger footprint | `Snapshot.CSV_HEADER` / `csvRow`, written by thread `a18-ledger-csv` (`-Da18.csv.ms`, default 500) and at shutdown |
| §2.2 `used` one AtomicLong CAS loop (as `Bits.tryReserveMemory`) | `Ledger.tryReserve` |
| §2.2 PERSITE one AtomicLong per site | `FamilyState.held` (per family = the "site" of §2.1) |
| §2.2 per-owner and per-site LongAdders for attribution | `Owner.held`, `SiteState.held` |
| §2.2 owners in a ConcurrentHashMap, removed when empty and closed | `Ledger.owners`, `Ledger.owner(kind, id)`, `Owner.close`, `Ledger.maybeRemove` |
| §2.2 slow path under one lock, at most one victim action per 100 ms | `Ledger.slow` (ReentrantLock) in `whenFull`; `d14Decide` 100 ms limit |
| §2.2 phantom refs only for unpooled holders ≥ 64 KiB, or one holder per request | `charge0`: `holder != null && bytes >= 64 KiB`; `Batch` holder: forced (one per request) |
| §2.2 batching 256 KiB per thread | `Batch` |
| §2.3 B = (1 − h)·Xmx − C_cache − L_base, h = 0.15 | `Config.resolvedBudget` (`-Da18.h`, `-Da18.xmx`, `-Da18.ccache`, `-Da18.lbase`), or `-Da18.budget` directly |
| §2.3 pool counters in the sum (memtable pool, RS memstore) | `registerExternal` |
| §2.3 HB-S8: pooled getChunk = transfer SYSTEM → region; putback = transfer back; pooled chunks stay charged | `Ledger.systemOwner`, `transfer`; pooled charges pass `holder = null` (no phantom) |
| §2.4 own PhantomReference subclass carrying the Charge, private ReferenceQueue, refs kept in `ConcurrentHashMap.newKeySet()`, daemon `a18-ledger-reaper`, explicit release clears the ref | `Ledger.PhantomCharge`, `queue`, `refs`, `startReaper` |
| §2.4 THROWER: phantom fallback is the only release path | `release` / negative `grow` ignored in THROWER (counted as `explicit_release_ignored`) |
| §2.5.1 drain with `poll()`, retry | `Ledger.drain` (first step of `whenFull`, and after each wait step) |
| §2.5.2 reclaimer once, retry | `whenFull` step 2; `RECLAIM` line; `reclaims` / `reclaimed_bytes` columns (§5.1 "evictions counted next to refusals") |
| §2.5.3 GC assist only if mayBlock, phantom-tracked bytes ≥ request, DisableExplicitGC false; ≤ 1 `System.gc()` per 2 s on `a18-ledger-gc`; wait 1, 2, …, 256 ms (≤ 511 ms) | `whenFull` step 3, `requestGc`, gc thread; `disableExplicitGc` read from the VM option via `HotSpotDiagnosticMXBean` |
| §2.5.3 GC count and STW reported per run | `gc_requests`, `gc_assists`, `assist_stw_ms` columns; `GC_ASSIST ms=…` lines (GC logs stay authoritative, §7 `gccost.py`) |
| §2.5.3 D1_NOGC | `Mode.gcAssist()` false |
| §2.5.4 all modes except D14: throw | `refuse` |
| §2.5.4 D14: largest non-SYSTEM owner (ties → oldest), pause, close after 5 s if still largest and full; requester refused while full | `d14Decide`, `d14Check`, `largest`; `OwnerControl.pause/close`; lines `PAUSE`, `CLOSE`, `RESUME` |
| §2.5.4 frozen fallback R-m14: close at once | `-Da18.d14.closeAtOnce=true` |
| §2.6 attribution keys | `Owner.Kind` {CONN, CLIENT_IP, JOB, CONTAINER, USER_TABLE, SYSTEM, OTHER}; setting them is hook code |
| §5.1 holder fingerprint: one `dumpHeap(live)` the first time used ≥ 0.9 B | `-Da18.diag.hprof=<path>`; `maybeDiagDump` (thread `a18-ledger-diag`, once) |
| §5.1 drift (a) recount | `recount` |
| §5.1 reaper-released bytes per run (R-m12) | `reaper_released_bytes` (bytes released through the phantom path, by the reaper or a caller's drain) |
| §6 ledger heap footprint | `ledger_footprint_bytes` (`Ledger.footprint`, an estimate) |
| §7 inputs: `ledger.csv`, refusal lines, recount output | `Output`; JMX view `a18.ledger:type=Ledger` (`LedgerMXBean`) |

## 2. Implementation choices where the design is open (simplest choice taken)

1. **Site roles.** A hook declares each point as a `Site` with a family (the case id, e.g. `H-B8`) and the roles of the
   §4.2 columns it serves. A point that is a SIMPLE point *and* a D1 point at the same line is declared as two sites
   when the quantities differ (SIMPLE's existing quantity vs D1's size).
2. **PERSITE / PARTITION use only the D1-role sites** ("D1's points", §2.1 table), not SIMPLE's points.
3. **External pool counters count only in single-sum modes** (SIMPLE, SIMPLE_PLUS, THROWER, D1, D1_NOGC, D14). Whether
   a hook registers one in a mode (e.g. HB-S8 chunks replace the memstore counter, §2.3) is hook code.
4. **Admission is `used + externals + bytes <= B`** (inclusive), and `<= cap` per family.
5. **Xmx**: `-Da18.xmx` if given, else `Runtime.maxMemory()`. The same value is used for B and for BREAKER's 0.95 × Xmx.
   `Runtime.maxMemory()` is about what ES reads (`MemoryMXBean` heap max) but on Parallel it excludes one survivor space,
   so for B the run scripts should pass `-Da18.xmx=<the -Xmx value>` (or `-Da18.budget` from `budget.py`).
6. **Phantom registration** is decided at `charge` time (bytes ≥ 64 KiB, holder non-null). A holder that starts small and
   grows (e.g. C-U3 `ReadResponse.build`'s `DataOutputBuffer`) should be charged through a `Batch` created with the
   request's holder, which is the "one holder object per request" path and always registers its one ref.
7. **Batch reserves ahead** in whole quanta: charged − added ∈ [0, quantum). `batch(s, o, quantum)` uses mayBlock = true
   and no holder; `batch(s, o, quantum, holder, mayBlock)` is the full form. In BREAKER/OFF a Batch is inert.
8. **The GC gate uses the node-wide phantom-tracked bytes** (not per family) in PERSITE/PARTITION. "Possibly dead" bytes
   cannot be known, so the gate compares all phantom-tracked bytes with the request (the design's wording).
9. **Bounded wait only when the GC gate passes.** If the gate is closed, the sequence goes straight to the policy step
   (no sleep). When the gate passes but a GC was requested < 2 s ago, no new GC is requested and the wait still runs.
   Each wait step sleeps, then drains and retries.
10. **mayBlock = false callers never wait on the slow-path lock**: they `tryLock()`; if the lock is busy they retry once
    and are refused. (Netty event loops etc. must not block for up to 511 ms behind another thread's wait.)
11. **"assist STW ms"** is the wall time of the `System.gc()` call on the `a18-ledger-gc` thread. It equals the pause for
    Parallel/CMS-full/G1-full; with `ExplicitGCInvokesConcurrent` it is not a pause. The GC logs (cause `System.gc()`)
    remain the measured number (§5.1 "ledger GC cost").
12. **"reaper backlog"** = phantom refs already enqueued by the GC but not yet processed (`isEnqueued()` scan of the ref
    set at each CSV row; the set only holds ≥ 64 KiB/per-request holders, so it is small).
13. **Ledger footprint** = estimated bytes of owner entries, ref-set entries, live `Charge` objects, site and family
    states (constants from `Sizes`), not a measured heap walk.
14. **Refusal line fields.** `used` and `budget` are the admission counter and cap that refused: sum incl. externals and
    B (single-sum modes), family held and B or B/2 (PERSITE, PARTITION), heap used and 0.95 × Xmx (BREAKER).
    `epoch` is Unix seconds with milliseconds (`1765500000.123`, as the probes' `epoch`). Owner = `KIND:id`; names are
    cleaned of whitespace, `,` `;` `=`. Other lines in the same file use the same 8 fields with actions `START`,
    `RECLAIM`, `GC_ASSIST ms=…`, `PAUSE`, `PAUSE_NOCONTROL`, `CLOSE`, `RESUME full=…,largest=…`, `DIAG_DUMP_*`.
    `refusals.py` should select `action == REFUSE`.
15. **Files**: `-Da18.out=<dir>` (default `${java.io.tmpdir}/a18-ledger-<pid>`): `ledger.log`, `ledger.csv`,
    `ledger-recount.log`, appended, buffered, flushed with every CSV row and at JVM shutdown. OFF writes no files,
    starts no threads and registers no MBean.
16. **D14 "still full 5 s later"** has no requester at the check, so "full" = at least one refusal within the last
    1 s before the check (`d14FullWindowMs` = 1000). "Still the largest" = `largest()` returns the paused owner.
17. **D14 victim actions run outside the slow-path lock** (decided under it, executed after unlock) to avoid lock-order
    deadlocks with the system's own connection locks. The 5 s timer starts after the hook's `pause()` returns.
18. **Owner API additions** (not in the §2.1 sketch, needed by §2.3/§2.5/§2.6): `owner(kind, id)` (an open owner per key;
    a closed one is replaced), `systemOwner()`, `Owner.close()`, `Owner.setControl(OwnerControl)` with `pause`, `close`,
    `resume`. A charge with owner null takes `currentOwner()`, else `OTHER:unattributed`.
19. **Other small additions**: `headroom(Site)` (for the H-B8 reclaimer's "until the requested bytes fit"),
    `enabled(Site)` (instance form of `on`), `recount` returns held − recount, `Charge.NOOP`,
    `LedgerFullException` is unchecked and stackless (hooks map it to their error path, §4.4; Cassandra's
    `LedgerRejectException extends RejectException` wraps it in hook code). JMX bean `a18.ledger:type=Ledger`
    (read-only counters) for live inspection; the analysis input is still `ledger.csv`.
20. **JDK 8 phantom semantics**: before JDK 9 a phantom-reachable referent is not freed until its ref is cleared, so the
    phantom path calls `clear()` and drops the ref when it releases the charge.
21. **BREAKER G1 strategy**: filler `byte[]` of max(64 KiB, region/4) (below region/2, so not humongous), allocated until
    the `G1 Young Generation` collection count changes, bounded by Xmx bytes; run under `tryLock` of the slow lock (a
    concurrent checker skips the fillers and just re-checks). Re-check once, then refuse.
22. **Diagnostic dump** triggers on the node-wide `used` ≥ 0.9 B in every mode when `-Da18.diag.hprof` is set.

## 3. Deviations

None in the semantics. Additions are listed in §2 items 18-19 (API and JMX); nothing in them changes admission,
release or policy.

## 4. Open questions for the owner / session

**Resolved 2026-12-12 by the owner:** see `../ERRATUM-F1.md` (E-Q1…E-Q7). Q2 and Q7 changed the library (role
`SIMPLE_COINCIDENT`, property `a18.families`); the others are hook-side or wording only.

- **Q1 (THROWER release).** THROWER releases by the phantom fallback only (§2.1, §2.4), but phantom refs are registered
  only for holders ≥ 64 KiB or one per request (§2.2). A THROWER charge on a small holder that is not in a `Batch`
  with a holder is never released. Implemented literally (explicit release ignored, no ref under 64 KiB). For C-U3
  THROWER (`ByteBufferUtil.read` per path) the hook must charge through a per-request `Batch` with a holder, or the
  64 KiB rule needs an exception for THROWER.
- **Q2 (D1 = D1's points + SIMPLE's points).** Where both exist at one place (H-B8 `IndexCache:132`: SIMPLE counts
  24 × P; D1 counts the object graph of the same entries), D1 charges both quantities, i.e. counts those entries twice
  (24 × P is small, ≤ 6 MB per §5.2). Implemented literally (two sites). Should D1 omit a SIMPLE point that coincides
  with a D1 point?
- **Q3 (PERSITE and the memstore counter).** §2.3 says the HB-S8 chunks "replace the memstore counter in D1, PERSITE and
  THROWER", which implies the counter would otherwise be in PERSITE's admission; §2.1 says pool counters are not part
  of the per-site caps and PERSITE has no sum. Implemented: externals never count in PERSITE/PARTITION.
- **Q4 (D14 resume).** The design says what happens if the victim is still the largest and the budget still full at 5 s
  (close) but not otherwise. Implemented: otherwise `resume()` (else a legitimate owner would stay paused for good).
  The "full" test (a refusal in the last 1 s) is also an implementation definition (§2 item 16).
- **Q5 (H-C1 D1 note, outside the library).** §5.5 D1 expects "every probe frame is refused". With B ≈ 1.51 GiB
  (≈ 1,546 MiB, §2.3) and 128 MiB frames, 12 frames do not fit but about 138 MiB stay free after 11, so a small probe
  frame is admitted by the ledger arithmetic. The cell is x, so nothing is scored; flagged so the prediction text can be
  checked at Hadoop F2.
- **Q6 (Xmx for B).** The formula uses Xmx; the JVM reports a slightly smaller max heap on Parallel. The library takes
  `-Da18.xmx` if given; `budget.py` should either pass it or pass B itself (`-Da18.budget`).
- **Q7 (PARTITION with more than two families).** B/2 is fixed (O-PART, "the pair"). If a run hooks three families,
  each still gets B/2 (sum 1.5 B).

## 5. Properties (node ledger)

| Property | Default | Meaning |
|---|---|---|
| `a18.mode` | `OFF` | mode (`SIMPLE+` and `D1+4` accepted as aliases) |
| `a18.budget` | — | B in bytes (`123`, `64k`, `512m`, `1.5g`); overrides the formula |
| `a18.xmx`, `a18.h`, `a18.ccache`, `a18.lbase` | `Runtime.maxMemory()`, 0.15, 0, 0 | formula inputs for B (§2.3) |
| `a18.out` | `${java.io.tmpdir}/a18-ledger-<pid>` | output directory (not used in OFF) |
| `a18.csv.ms` | 500 | CSV period |
| `a18.d14.closeAtOnce` | false | R-m14 fallback |
| `a18.diag.hprof` | — | diagnostic-run heap dump path |
| `a18.g1.region` | VM `G1HeapRegionSize` | region size for `Sizes.g1Humongous` |
