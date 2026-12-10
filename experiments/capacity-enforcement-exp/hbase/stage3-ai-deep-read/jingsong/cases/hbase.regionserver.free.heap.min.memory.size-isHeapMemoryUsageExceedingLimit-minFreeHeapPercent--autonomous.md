# hbase.regionserver.free.heap.min.memory.size — verification solution  <!-- file: cases/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`HeapMemoryManager.java:242`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java#L242): `return memStorePercent + blockCachePercent + minFreeHeapPercent > CONVERT_TO_PERCENTAGE;`. It sits in helper method `isHeapMemoryUsageExceedingLimit` (lines 233-243). Two places call it: `checkHeapMemoryLimits` ([:247](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java#L247), the startup check of the tuning ranges) and `HeapMemoryTunerChore.tune` ([:381](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java#L381), the runtime check of each resize the tuner proposes). |
| Pinned source | `rel/2.6.7` |
| Session / date | agent, 2026-12-07 |
| Estimate | `positive`. The check reserves a minimum fraction of the RegionServer heap. A RegionServer will not start, and the heap tuner will not resize, when the global memstore budget plus the on-heap (L1) block-cache budget exceeds `(1 − free-heap fraction)` of max heap. So the free-heap setting caps how much heap the two largest heap consumers are allowed to grow to. Those two budgets in turn cap the memstore and block-cache contents through flush/blocking and LRU eviction. The cap works on whole percentage points with truncation, so it can overshoot by up to about 2–3 % of heap. It caps the two budgets, not total heap use. |
| Ground | — |

> Naming note. `[constraint]` is the key a user sets: `hbase.regionserver.free.heap.min.memory.size`. When the key is unset, the constant `HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD` (0.2) is used instead. `[function]` is `isHeapMemoryUsageExceedingLimit`, the method that directly holds the comparison. It is a `return` expression, not an `if`; the two `if`s that use its result are at :247 and :381. `[operand]` is `minFreeHeapPercent`. At line 242 the literal right-hand side is the constant `CONVERT_TO_PERCENTAGE` (100). The configured limit enters the comparison as `minFreeHeapPercent`: the check is `memStore% + blockCache% > 100 − minFreeHeapPercent`, which `MemorySizeUtil.java:106-109` writes out in that form (`usedPercent > maxAllowedUsed`).

## A. Constraint trace

**A1. The constraint.**
- Name: `hbase.regionserver.free.heap.min.memory.size`. It is a configuration key, declared as `MemorySizeUtil.HBASE_REGION_SERVER_FREE_HEAP_MIN_MEMORY_SIZE_KEY` at [`MemorySizeUtil.java:63-64`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java#L63-L64).
- `hbase-default.xml:291-299`: the value is empty, and the description reads "If not set, the default is 20% of the total heap size. To disable the check entirely, set this value to 0."
- Unit: bytes. A plain long or a storage-size string such as `512m` or `4g` is accepted (`MemorySizeUtil.java:131-138`, which uses `StorageSize.getStorageSize`).
- How the value becomes a fraction (`getRegionServerMinFreeHeapFraction`, `MemorySizeUtil.java:143-155`):
  - If the key holds a value ≥ 0 bytes, fraction = `bytes / MemoryMXBean.getHeapMemoryUsage().getMax()`.
  - If the key is unset, blank or negative, `getStorageSize` returns −1 (`StorageSize.java:61-62`). The fraction then falls back to the constant [`HConstants.HBASE_CLUSTER_MINIMUM_MEMORY_THRESHOLD = 0.2f`](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java#L1095).
  - If the heap MXBean throws, the fraction is 0, which disables the check (`MemorySizeUtil.java:145-147`).
- The Java fallback (0.2) and the XML (empty → "20 %") agree.
- Other inputs to the same check:
  - Usage side, as fractions of max heap: `hbase.regionserver.global.memstore.size` / `hbase.regionserver.global.memstore.memory.size` (`MemorySizeUtil.java:39-41`, default 0.4) and `hfile.block.cache.size` / `hfile.block.cache.memory.size` (`HConstants.java:1064-1071`, default 0.4).
  - The tuning ranges `hbase.regionserver.global.memstore.size.{min,max}.range` and `hfile.block.cache.size.{min,max}.range` (`HeapMemoryManager.java:53-58`). These are not in `hbase-default.xml`, and each defaults to the initial size.
  - `CONVERT_TO_PERCENTAGE = 100` (`HeapMemoryManager.java:51`).
- Where to set it: `hbase-site.xml` of the RegionServer. HMaster extends HRegionServer (`HMaster.java:291`), so the master also runs the initial-value check at `HRegionServer.java:637`.
- Read once at construction (`HeapMemoryManager.java:114`, `HRegionServer.java:637`). A change needs an RS restart; `update_config` does not reach it.

**A2. What it caps.**
- Resource: RegionServer JVM heap.
- Quantity compared: the sum of three integer percentages: the on-heap global memstore budget, the L1 (on-heap) block-cache budget, and the free-heap reserve, each truncated with `(int)(fraction*100)` (`HeapMemoryManager.java:238-240`). The sum must be ≤ 100.
- So it caps the memstore and block-cache budgets together at `(1 − minFree)·maxHeap`.
- The budgets are themselves caps:
  - The memstore budget is the global memstore limit, where updates block and flushes are forced (`MemStoreFlusher.setGlobalMemStoreLimit`, `MemStoreFlusher.java:835-838`).
  - The block-cache budget is `LruBlockCache` max size, where eviction runs (`blockCache.setMaxSize`, `HeapMemoryManager.java:404`).
- The check does not measure free heap at runtime.

**A3. Mechanism.**
1. RS constructor `HRegionServer.java:637` → `MemorySizeUtil.validateRegionServerHeapMemoryAllocation` (`MemorySizeUtil.java:95-122`). This is the same formula applied to the initial sizes. If it fails, it throws `RuntimeException`, the constructor fails, and the RS (or master) never starts. This is not the given line, but it is the same constraint.
2. After report-for-duty: `startServices` → `startHeapMemoryManager()` (`HRegionServer.java:2357`, `:1827-1832`). This happens only when an L1 block cache exists. Then `new HeapMemoryManager(...)` runs:
   - `minFreeHeapFraction` is computed once (`HeapMemoryManager.java:114`).
   - `doInit` (`:131-199`) reads the initial sizes (`:133-134`), re-runs the initial validation (`:135`), and reads and normalises the ranges (`:137-191`).
   - It then calls `checkHeapMemoryLimits` twice: memstore-max + blockcache-min (`:193-194`) and memstore-min + blockcache-max (`:195-196`).
3. `checkHeapMemoryLimits` → [`if (isHeapMemoryUsageExceedingLimit(...))` at :247](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java#L247) → **[the comparison at :242](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java#L242)**.
   - True: `throw new RuntimeException("Current heap configuration for MemStore and BlockCache exceeds the allowed heap usage. ...")` (`:248-254`).
   - The exception leaves `handleReportForDutyResponse` through `catch (Throwable)` → `stop("Failed initialization")` and an IOException "Region server startup failed" (`HRegionServer.java:1796-1798`). It then reaches `run()`'s `catch (Throwable)` → `abort("Unhandled: ...")` (`HRegionServer.java:1181-1185`), and the RS exits.
4. Runtime: `HeapMemoryTunerChore.chore()` (`:276-317`) runs every `hbase.regionserver.heapmemory.tuner.period` (default 60 000 ms, `:59-61`). It calls `tune()` only when tuning is enabled (some range differs from the initial size, `:159-191`) and heap occupancy (`used/committed`) is below `hbase.heap.occupancy.low_water_mark` (default 0.95, `HConstants.java:1559-1561`).
   - `tune()` gets a proposal from the tuner class (`hbase.regionserver.heapmemory.tuner.class`, default `DefaultHeapMemoryTuner`, `:269-271`, `:351`).
   - It clamps each size into its range (`:360-379`).
   - Then [`if (isHeapMemoryUsageExceedingLimit(memstoreSize, blockCacheSize))` at :381](https://github.com/apache/hbase/blob/rel/2.6.7/hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java#L381) → :242.
   - True: it logs "Current heap configuration from HeapMemoryTuner exceeds the allowed heap usage ..." and skips the resize, so the sizes stay unchanged (`:382-388`).
   - False: it applies `blockCache.setMaxSize((long)(maxHeap*bc))` and `memStoreFlusher.setGlobalMemStoreLimit((long)(maxHeap*ms))` (`:396-412`) and logs "Setting block cache heap size to X and memstore heap size to Y".
5. Bypasses and overshoot:
   - Each of the three fractions is truncated before the sum, so an accepted configuration can exceed `1 − minFree` by just under 3 percentage points. Example: memstore 0.409 + block cache 0.409 with minFree 0.20 → 40 + 40 + 20 = 100 → accepted, while the true sum is 1.018.
   - A memstore fraction > 0.8 is silently reset to 0.4 before the check (`MemorySizeUtil.java:183-192`).
   - `minFreeHeapFraction` is fixed at construction.
   - If the heap MXBean fails, the reserve is 0.
   - With no L1 block cache, `HeapMemoryManager` is not created (`HRegionServer.java:1828`); only the initial check at :637 runs.
   - Each budget can itself be overshot at runtime. LRU accepts inserts up to `1.2 × acceptableSize` (`LruBlockCache.java:141`, `:414`), and the memstore can pass its limit until the flusher blocks writes.
   - With `DefaultHeapMemoryTuner` the runtime check at :381 should practically never fire. That tuner moves equal and opposite steps (`DefaultHeapMemoryTuner.java:196-211`). The sum grows only when the shrinking side is clamped up to its minimum (`:219-228`). So every proposal is bounded by max(initial sum, memMin+bcMax, memMax+bcMin), and all three were checked at startup. The runtime branch therefore binds mainly for a plugged-in tuner class. The tests below use one.

**A4. Other consumers.** These use RS heap outside this check:
- RPC call queues and request buffers (`hbase.ipc.server.max.callqueue.size`)
- scanner result batches
- compaction and flush working buffers
- WAL ring-buffer entries
- region and store metadata
- coprocessors
- the MSLAB chunk pool, which counts inside the memstore budget
- the off-heap BucketCache (L2) and off-heap memstore (`hbase.regionserver.offheap.global.memstore.size`), which are not on heap and not counted here
- direct buffers (Netty)

The reserve guarantees none of this a fixed amount. It only keeps the two budgets from claiming it.

**A5. Evidence beyond the source.**
- `hbase-default.xml:291-299`: the key's description ("the RegionServer will fail to start").
- Tests in the tree:
  - `TestMemorySizeUtil.testValidateRegionServerHeapMemoryAllocation` (`hbase-server/src/test/.../io/util/TestMemorySizeUtil.java:43-` ; 0.4+0.4 with default passes, 0.5 fails, key `0` disables, negative falls back to default).
  - `TestHeapMemoryManager.testWhenMemstoreAndBlockCacheMaxMinChecksFails` (`:88-111`) and `testWhenCombinedHeapSizesFromTunerGoesOutSideMaxLimit` (`:573-597`). These cover the startup and runtime branches with the default 0.2 reserve only. None of them varies the key.
- No external documents relied on.

## B. Verification solution

**B1. Claim under test.**
- For a RegionServer with max heap `H`, the memstore and L1 block-cache budgets are kept within `(100 − F)` whole percent of `H` together, where `F = (int)(100·bytes/H)` for the configured `hbase.regionserver.free.heap.min.memory.size` (20 when unset, 0 when `0`).
- At startup, a range combination over the limit refuses to start the RS. At runtime, a proposed resize over the limit is not applied.
- Therefore the largest block-cache capacity and occupancy reachable moves down as the reserve moves up.
- The claim is wrong if a configuration or resize with `m% + b% + F > 100` is accepted, or one with `≤ 100` is refused.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8, Maven ≥ 3.5.
- Copy the source to local disk: `rsync -a ~/hbase-2.6.7/ /mydata/o79/src/`, then work only in that copy.
- `cd /mydata/o79/src && mvn -pl hbase-server -am install -DskipTests -Dhadoop.profile=3.0`.
- Test source: add two test methods and one nested tuner class (code below) to the local copy of `hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java`. This reuses its `BlockCacheStub`, `MemstoreFlusherStub`, `RegionServerStub` and `RegionServerAccountingStub`; the constructor is package-private, so the test must be in this package.
- JVM options: the surefire defaults. The test reads `H` from `ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getMax()` (field `maxHeapSize`, `:62`) and expresses every size as a fraction of it, so the absolute heap does not matter.

> **A1 (stage-4 audit, 2026-12-10, before any reading).** B2a runbook for the shared nodes: no `-am install` (it
> would write into the shared `~/.m2`, which already holds the `2.6.7` modules). The source is copied per case with
> `copy-source.sh pc82:<run folder>/src`; the probe-carrying `TestHeapMemoryManager.java` (`harness/TestHeapMemoryManager.java`
> = the pinned file + the A2 code before its closing brace) replaces the copy's file; the test runs with
> `mvn -B -pl hbase-server test -Dtest='TestHeapMemoryManager#testO79*' -Dhadoop.profile=3.0 -DfailIfNoTests=false
> -Dsurefire.failIfNoSpecifiedTests=false -Do79.out=<file>` (Maven online, no `-DargLine`: the module default
> `-Xmx2200m -Xms1000m`, Parallel GC on JDK 8). The class is JUnit 5 and `MediumTests`-tagged. Script: `harness/unit-run.sh`.

**B2b. Knobs.**
- `hbase.regionserver.free.heap.min.memory.size`, five settings:
  - `"0"` → F = 0
  - `(long)(H*0.105)` → F = 10
  - unset → F = 20 (constant)
  - `(long)(H*0.305)` → F = 30
  - `(long)(H*0.405)` → F = 40
- Set with `conf.set(...)` / `conf.setLong(...)` / `conf.unset(...)` on a fresh `HBaseConfiguration.create()` each case. The +0.005 keeps truncation away from the boundary.
- Sweep A (startup, :193 → :247 → :242):
  - Initial `hbase.regionserver.global.memstore.size=0.30` and `hfile.block.cache.size=0.30`, so the initial check passes for every F ≤ 40.
  - `memstore.size.min.range=0.30`, `hfile.block.cache.size.min.range=0.30`, `hfile.block.cache.size.max.range=0.30`.
  - `memstore.size.max.range = X ∈ {0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70}`.
  - These float literals truncate to exactly 30…70: products such as `0.65f*100` round to 65.0f.
- Sweep B (runtime, :381 → :242):
  - Initial 0.30/0.30, memstore range [0.10, 0.50], block-cache range [0.10, 0.50]. The startup checks give 50+10+F ≤ 100 for every F ≤ 40.
  - `hbase.regionserver.heapmemory.tuner.period=1000`, `hbase.heap.occupancy.low_water_mark=1.01` (never alarming, see B2h).
  - Tuner class = the nested `ProposalTuner` below.
  - The proposed memstore is fixed at 0.30. The proposed block cache is `Y ∈ {0.30, 0.35, 0.40, 0.45, 0.50}`, stepped upward.

**B2c. Workload.**
- Sweep A: construct a `HeapMemoryManager` and record whether it throws. The range sum checked at :194 is `X% + 30 + F`.
- Sweep B: start the chore and set the proposal. After at least 2 tuner invocations per Y, read `blockCache.maxSize` (the stub's field, set by `setMaxSize`) and `memStoreFlusher.memstoreSize` (set by `setGlobalMemStoreLimit`).
- Arithmetic: the proposal is applied iff `30 + 100·Y + F ≤ 100`, i.e. `Y ≤ 0.70 − F/100`. Y runs from 0.30 to 0.50, so it crosses the limit for F = 30 and F = 40 and stays under it for F ≤ 20.

Code to add (inside `TestHeapMemoryManager`):

```java
  static class ProposalTuner implements HeapMemoryTuner {
    static volatile float memstore = 0.30f, blockCache = 0.30f;
    static final java.util.concurrent.atomic.AtomicInteger calls =
      new java.util.concurrent.atomic.AtomicInteger();
    @Override public Configuration getConf() { return null; }
    @Override public void setConf(Configuration c) { }
    @Override public TunerResult tune(TunerContext ctx) {
      calls.incrementAndGet();
      TunerResult r = new TunerResult(true);
      r.setMemStoreSize(memstore); r.setBlockCacheSize(blockCache);
      return r;
    }
  }

  private static final String FH = MemorySizeUtil.HBASE_REGION_SERVER_FREE_HEAP_MIN_MEMORY_SIZE_KEY;
  // label -> setter; null value = unset
  private Configuration confWithFreeHeap(Double frac) {
    Configuration conf = HBaseConfiguration.create();
    if (frac == null) conf.unset(FH);
    else if (frac == 0d) conf.set(FH, "0");
    else conf.setLong(FH, (long) (maxHeapSize * (frac + 0.005)));
    return conf;
  }
  private static final Double[] FREES = { 0d, 0.10, null, 0.30, 0.40 };

  @Test
  public void testO79StartupSweep() throws Exception {
    float[] xs = { 0.30f, 0.35f, 0.40f, 0.45f, 0.50f, 0.55f, 0.60f, 0.65f, 0.70f };
    for (Double f : FREES) for (float x : xs) {
      Configuration conf = confWithFreeHeap(f);
      conf.setFloat(MemorySizeUtil.MEMSTORE_SIZE_KEY, 0.30f);
      conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.30f);
      conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MIN_RANGE_KEY, 0.30f);
      conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MAX_RANGE_KEY, x);
      conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MIN_RANGE_KEY, 0.30f);
      conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MAX_RANGE_KEY, 0.30f);
      int fPct = (int) (MemorySizeUtil.getRegionServerMinFreeHeapFraction(conf) * 100);
      String res;
      try {
        new HeapMemoryManager(new BlockCacheStub((long) (maxHeapSize * 0.3)),
          new MemstoreFlusherStub((long) (maxHeapSize * 0.3)), new RegionServerStub(conf),
          new RegionServerAccountingStub(conf));
        res = "OK";
      } catch (RuntimeException e) { res = "THROW"; }
      System.out.println("O79-A F=" + fPct + " X=" + x + " sum=" + ((int) (x * 100) + 30 + fPct)
        + " result=" + res);
    }
  }

  @Test
  public void testO79TunerSweep() throws Exception {
    float[] ys = { 0.30f, 0.35f, 0.40f, 0.45f, 0.50f };
    for (Double f : FREES) {
      Configuration conf = confWithFreeHeap(f);
      conf.setFloat(MemorySizeUtil.MEMSTORE_SIZE_KEY, 0.30f);
      conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.30f);
      conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MIN_RANGE_KEY, 0.10f);
      conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MAX_RANGE_KEY, 0.50f);
      conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MIN_RANGE_KEY, 0.10f);
      conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MAX_RANGE_KEY, 0.50f);
      conf.setLong(HeapMemoryManager.HBASE_RS_HEAP_MEMORY_TUNER_PERIOD, 1000);
      conf.setFloat(HConstants.HEAP_OCCUPANCY_LOW_WATERMARK_KEY, 1.01f);
      conf.setClass(HeapMemoryManager.HBASE_RS_HEAP_MEMORY_TUNER_CLASS, ProposalTuner.class,
        HeapMemoryTuner.class);
      int fPct = (int) (MemorySizeUtil.getRegionServerMinFreeHeapFraction(conf) * 100);
      ProposalTuner.memstore = 0.30f; ProposalTuner.blockCache = 0.30f;
      BlockCacheStub bc = new BlockCacheStub((long) (maxHeapSize * 0.30));
      MemstoreFlusherStub ms = new MemstoreFlusherStub((long) (maxHeapSize * 0.30));
      HeapMemoryManager m = new HeapMemoryManager(bc, ms, new RegionServerStub(conf),
        new RegionServerAccountingStub(conf));
      ChoreService cs = new ChoreService("O79");
      m.start(cs);
      try {
        for (float y : ys) {
          ProposalTuner.blockCache = y;
          int c0 = ProposalTuner.calls.get();
          UTIL.waitFor(15000, () -> ProposalTuner.calls.get() >= c0 + 2);
          System.out.printf("O79-B F=%d Y=%.2f sum=%d bcMax=%.4f msLimit=%.4f tunerOn=%s%n", fPct,
            y, 30 + (int) (y * 100) + fPct, (double) bc.maxSize / maxHeapSize,
            (double) ms.memstoreSize / maxHeapSize, m.isTunerOn());
        }
      } finally { cs.shutdown(); }
    }
  }
```

> **A2 (stage-4 audit, 2026-12-10, before any reading).** The B2c code is run with these changes, which leave the
> workload, the knob values, the proposals and the predictions unchanged (code: `harness/O79Probe.snippet.java`):
> (1) the tuner is named `O79ProposalTuner` and records, per proposed block-cache percent Y, the number of `tune()` calls
> that returned Y (`calls`); a `HeapMemoryManager.HeapMemoryTuneObserver` registered on the manager counts the resizes
> actually applied for that Y (`applied`; the observer is called on the chore thread right after `tune()`, only in the
> else-branch of `:381`, `HeapMemoryManager.java:396-411`). So `calls − applied` per (F, Y) is the number of proposals
> refused by `:381 → :242`. (2) The per-(F, Y) lines are printed after `cs.shutdown()` plus 1.5 s, so a chore run in
> progress at shutdown is counted; `bcMax`/`msLimit` are read right after each Y's wait. (3) Sweep A prints the
> exception message of a refusal (`msg=`), the key's value (`key=`) and `xPct`. (4) `UTIL.waitFor` gets an anonymous
> `Waiter.Predicate` (as `waitForTune` does), and the observer type is written `HeapMemoryManager.HeapMemoryTuneObserver`
> (a nested interface). (5) An `O79-ENV` line prints max heap, GC and JVM arguments. (6) No assertions: every line goes to
> stdout and to the file named by `-Do79.out`; `analyze_unit.py` judges them. The HeapMemoryManager log lines
> (`... from HeapMemoryTuner exceeds the allowed heap usage. At least <minFreeHeapFraction> ...` at `:382` and
> `Setting block cache heap size to ...` at `:401`) are read from the surefire `-output.txt` (stderr, DEBUG for
> `org.apache.hadoop.hbase`).

**B2d. Observables and instruments.**
- `O79-A` / `O79-B` lines on stdout, in `hbase-server/target/surefire-reports/*TestHeapMemoryManager-output.txt`.
- Sweep A: OK/THROW per (F, X).
- Sweep B: `bcMax = blockCache.maxSize / H` and `msLimit` per (F, Y), i.e. the applied budgets.
- Also count the log lines "exceeds the allowed heap usage" (from :382) and "Setting block cache heap size to" (from :401) in the same output.
- The internal sum at :242 is not exposed. It is inferred from accept/reject, plus the printed `sum` computed with the same truncation.

**B2e. Procedure.**
1. Copy the tree and build as in B2a.
2. Paste the code into the local test file. No new imports are needed: `UTIL.waitFor` takes a lambda as `Waiter.Predicate`. If the compiler rejects the lambda, write `new Waiter.Predicate<Exception>() {...}` as the existing `waitForTune` (`:611-620`) does.
3. Run `mvn -pl hbase-server test -Dhadoop.profile=3.0 -Dtest='TestHeapMemoryManager#testO79*' -DfailIfNoTests=false`.
4. Run `grep -h '^O79-' hbase-server/target/surefire-reports/*TestHeapMemoryManager-output.txt`. Also count `exceeds the allowed heap usage` per F.
5. As a regression baseline, also run the unmodified `TestHeapMemoryManager` and `TestMemorySizeUtil`. Both should pass.

**B2f. Predictions.**
- Sweep A: `result=OK` iff `X ≤ 0.70 − F/100`:

| F | largest X accepted | first X refused |
|---|---|---|
| 0 | 0.70 | (none in sweep) |
| 10 | 0.60 | 0.65 |
| 20 (unset) | 0.50 | 0.55 |
| 30 | 0.40 | 0.45 |
| 40 | 0.30 | 0.35 |

- So the accepted memstore-max budget falls by 0.10 of heap per +10 points of F, and `sum` > 100 ⇔ THROW for all 45 rows.
- Sweep B: `bcMax` after each Y is `min(Y, 0.70 − F/100)`. Once a Y is refused, `bcMax` stays at the last accepted value. `msLimit` stays 0.3000 ± 1e-4 throughout.

| F | final bcMax (after Y=0.50) | Y values refused | "exceeds" log lines |
|---|---|---|---|
| 0 | 0.50 | none | 0 |
| 10 | 0.50 | none | 0 |
| 20 | 0.50 (sum = 100 accepted) | none | 0 |
| 30 | 0.40 | 0.45, 0.50 | ≥ 4 |
| 40 | 0.30 | 0.35 … 0.50 | ≥ 8 |

- `tunerOn=true` in all rows.

> **A3 (stage-4 audit, 2026-12-10, before any reading). Frozen unit bands.** All quantities are integers or exact
> stub fields, so the instrument resolution is exact (bcMax/msLimit printed to 1e-4 of H; the stub holds
> `(long)(H·fraction)` bytes). H = the surefire JVM's `getMax()` (printed in `O79-ENV`).
> - **U1 (knob landed):** the printed `F` is 0, 10, 20, 30, 40 for the five settings (`key=0`, `(long)(H·0.105)`,
>   unset → `key=null`, `(long)(H·0.305)`, `(long)(H·0.405)`), in both sweeps.
> - **U2 (startup, :193 → :247 → :242):** 45 `O79-A` lines; each printed `sum` = `xPct + 30 + F` with `xPct` = 30, 35, …, 70;
>   `result=OK` iff `sum ≤ 100` (the B2f table: largest accepted X 0.70 / 0.60 / 0.50 / 0.40 / 0.30 for F = 0/10/20/30/40);
>   every `THROW` line's message starts with `Current heap configuration for MemStore and BlockCache exceeds the allowed
>   heap usage` and names `hbase.regionserver.global.memstore.size.max.range` (the `:247-254` exception for the
>   memstore-max + block-cache-min pair at `:193`).
> - **U3 (runtime, :381 → :242):** 25 `O79-B` lines; for each (F, Y): `calls ≥ 1`, `tunerOn=true`; if `30 + 100·Y + F ≤ 100`,
>   `applied = calls`, else `applied = 0`; `bcMax` after Y = the last accepted Y (= `min(Y, 0.70 − F/100)` in this sweep)
>   ± 0.0001; `msLimit` = 0.3000 ± 0.0001. `O79-B-FINAL` bcMax = 0.50 / 0.50 / 0.50 / 0.40 / 0.30 for F = 0/10/20/30/40.
> - **U4 (direct disallow evidence in the log):** per F, the number of `from HeapMemoryTuner exceeds the allowed heap
>   usage. At least <f>` lines with `(int)(100·f)` = F equals Σ over Y of `calls − applied` for that F (exact; 0 for
>   F ≤ 20, ≥ 4 for F = 30, ≥ 8 for F = 40 at ≥ 2 calls per Y); the total number of `Setting block cache heap size to`
>   lines equals Σ `applied` over all (F, Y).
> - Recorded only: the regression run of the whole `TestHeapMemoryManager` and `TestMemorySizeUtil` (B2e step 5) and
>   the `%.2f` value printed in the startup exception.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| Accept/reject in both sweeps matches B2f exactly | Claim confirmed at the mechanism level: the reserve sets how far the budgets can go. |
| A row with `sum > 100` gives OK (A) or a grown `bcMax` (B) | Claim wrong: the check does not bind as traced. |
| A row with `sum ≤ 100` gives THROW or an unchanged `bcMax` | Claim wrong in the other direction, or the truncation is not as traced. Check the printed F. |
| Thresholds do not move with F (same for all F) | Claim wrong: the key is not reaching `minFreeHeapFraction`. Check that `fPct` printed is 0/10/20/30/40. |
| `bcMax` never changes even for F = 0 | Not confirmed: the tuner did not run. Check `tunerOn`, the `calls` count, and the alarm control. |

> **A4 (stage-4 audit, 2026-12-10, before any reading). Unit verdict mapping (literal, used by `analyze_unit.py`).**
> U1–U4 all PASS → row 1, **Confirmed — caps**. Any `O79-A` line with `sum > 100` and `OK`, or any (F, Y) with
> `30 + 100·Y + F > 100` and `applied > 0` → row 2, **Refuted** (does not cap). Any `sum ≤ 100` with `THROW`, or an
> in-limit (F, Y) with `applied < calls` → row 3, **Refuted** (refuses inside the limit). U1 failing (F not as set) →
> **Not confirmed** (the knob did not land; row 4 needs the printed F). `calls = 0` for some (F, Y), `applied = 0`
> throughout F = 0, or `tunerOn=false` → row 5, **Not confirmed**. A missing, duplicated or malformed line, or a U2
> message / U4 count mismatch with U2/U3 otherwise passing → **Not confirmed** (instrument). Refuted rows take precedence
> over Not confirmed only when U1 passes.

**B2h. Controls.**
- F = 0 and F = 10 are positive controls: the same proposals are applied and move `bcMax` to 0.50. So the tuner path works, and the refusals at F = 30/40 come from the reserve.
- The printed `fPct` checks that the knob landed.
- `hbase.heap.occupancy.low_water_mark=1.01` removes the heap-occupancy alarm (`:289`) as a reason for not tuning. `used/committed` cannot exceed 1.
- A fresh `Configuration` and a fresh manager per F remove carry-over. `HeapMemoryManager.doInit` writes normalised range keys back into conf (`:148`, `:157`).
- `ProposalTuner.calls ≥ +2` per step makes sure each Y was evaluated at least once after it was set.

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, ≥ 8 GB RAM, ≥ 15 GB free local disk at `/mydata/o79` (known size; not NFS). JDK 8.
- Build from the local copy:
  - `cd /mydata/o79/src && mvn clean install -DskipTests -Dhadoop.profile=3.0 && mvn package assembly:single -DskipTests -Dhadoop.profile=3.0`
  - `tar xzf hbase-assembly/target/hbase-2.6.7-bin.tar.gz -C /mydata/o79/`
  - `HB=/mydata/o79/hbase-2.6.7`
- Daemons: HBase-managed ZooKeeper, one HMaster, one RegionServer, pseudo-distributed on the local filesystem.
- Two conf dirs:
  - `$R/conf-base` for ZK and master, which never get the test keys.
  - `$R/conf-rs` for the RS, re-made per case. This matters because HMaster also runs the initial check at `HRegionServer.java:637`.
- `R=/mydata/o79/run`. `conf-base/hbase-site.xml`:

```xml
<property><name>hbase.cluster.distributed</name><value>true</value></property>
<property><name>hbase.rootdir</name><value>file:///mydata/o79/run/hbase</value></property>
<property><name>hbase.tmp.dir</name><value>/mydata/o79/run/tmp</value></property>
<property><name>hbase.zookeeper.quorum</name><value>localhost</value></property>
<property><name>hbase.zookeeper.property.clientPort</name><value>22181</value></property>
<property><name>hbase.zookeeper.property.dataDir</name><value>/mydata/o79/run/zk</value></property>
<property><name>hbase.master.port</name><value>26000</value></property>
<property><name>hbase.master.info.port</name><value>26010</value></property>
<property><name>hbase.regionserver.port</name><value>26020</value></property>
<property><name>hbase.regionserver.info.port</name><value>26030</value></property>
<property><name>hbase.unsafe.stream.capability.enforce</name><value>false</value></property>
```

- `conf-base/hbase-env.sh` (plus the default `log4j2.properties` copied from `$HB/conf`):

```sh
export JAVA_HOME=<jdk8>
export HBASE_MANAGES_ZK=true
export HBASE_LOG_DIR=/mydata/o79/run/logs
export HBASE_PID_DIR=/mydata/o79/run/pids
export HBASE_HEAPSIZE=1g
export HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"
export HBASE_CLASSPATH=/mydata/o79/run/tuner/o79-tuner.jar
```

- `conf-rs` = a copy of `conf-base` plus the per-case RS keys (B3b).
- G1 with -Xms=-Xmx makes `getMax()` = 2048 MiB and `committed` = max. Read the actual `H` from JMX (B3d) and recompute every F and threshold from it if it differs.
- Tuner jar. Write `/mydata/o79/run/tuner/src/o79/FixedProposalTuner.java`:

```java
package o79;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.regionserver.HeapMemoryTuner;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerContext;
import org.apache.hadoop.hbase.regionserver.HeapMemoryManager.TunerResult;
public class FixedProposalTuner implements HeapMemoryTuner {
  private Configuration conf; private float m = 0.30f, b = 0.30f;
  public Configuration getConf() { return conf; }
  public void setConf(Configuration c) { conf = c; if (c != null) {
    m = c.getFloat("o79.tuner.memstore", 0.30f); b = c.getFloat("o79.tuner.blockcache", 0.30f); } }
  public TunerResult tune(TunerContext ctx) {
    TunerResult r = new TunerResult(true); r.setMemStoreSize(m); r.setBlockCacheSize(b); return r; }
}
```

  Build it with `javac -cp "$($HB/bin/hbase --config $R/conf-base classpath)" -d $R/tuner/classes $R/tuner/src/o79/FixedProposalTuner.java && jar cf $R/tuner/o79-tuner.jar -C $R/tuner/classes .`. `ReflectionUtils.newInstance` calls `setConf` (`HeapMemoryManager.java:271`). The tuner class key is a documented plug-in point; the jar is only on the RS classpath.

> **A5 (stage-4 audit, 2026-12-10, before any reading). B3a on the shared nodes.** (1) No source build and no
> `mvn install`: the run uses a copy of the node's built distribution (`/mydata/jingsong-s4-hbase/hbase-2.6.7`, built
> 2026-12-08 from the same rel/2.6.7 source with `-Dhadoop.profile=3.0`) at `<run folder>/hbase`; `R` = `<run
> folder>/cluster/<phase>` (phase `instcheck` before the freeze, `main` for run 1). (2) `HBASE_OPTS="-XX:+UseG1GC"` is set
> for every JVM: with `HBASE_OPTS` unset `bin/hbase` adds `-XX:+UseConcMarkSweepGC` on JDK 8, which conflicts with the
> RS's `-XX:+UseG1GC`. RS `HBASE_REGIONSERVER_OPTS="-Xms2g -Xmx2g -XX:+UseG1GC"`; the other JVMs (ZooKeeper, master,
> PE client, shell) `HBASE_HEAPSIZE=1g`. (3) The tuner is compiled against `hbase --internal-classpath classpath` and
> its jar is put into the run copy's `lib/` (`o79-tuner.jar`) instead of `HBASE_CLASSPATH`; the class is used only when
> an RS conf names it. (4) Each RS boot gets its own conf dir `<case>/conf-rs` (conf-base + the case keys) and log dir
> `<case>/logs` (this replaces the log rotation of B3e step 3); ZooKeeper and the master use `conf-base`, which carries no
> test key. (5) `hbase.wal.provider=filesystem` (the local filesystem has no hflush for asyncfs). Script:
> `harness/cluster-run.sh` (`setup`, `S`, `load`, `R`, `stop` steps), run in order by `harness/chain.sh`.

**B3b. Knobs.**
- `hbase.regionserver.free.heap.min.memory.size` in `conf-rs/hbase-site.xml`, with H = 2048 MiB:
  - `0` → F = 0
  - `210m` → 0.1025 → F = 10
  - unset → F = 20
  - `620m` → 0.3027 → F = 30
- Each change needs an RS restart (`hbase-daemon.sh --config $R/conf-rs restart regionserver`).
- Phase S (startup): RS keys `hbase.regionserver.global.memstore.size=0.30`, `hfile.block.cache.size=0.30`, `hbase.regionserver.global.memstore.size.min.range=0.30`, `hfile.block.cache.size.min.range=0.30`, `hfile.block.cache.size.max.range=0.30`, and `hbase.regionserver.global.memstore.size.max.range` = `0.70 − F/100` (boundary) and `0.72 − F/100` (one step over). That gives 8 starts.
- Phase R (runtime):
  - RS keys `memstore.size=0.30`, `hfile.block.cache.size=0.30`, memstore range [0.10, 0.50], block-cache range [0.10, 0.50].
  - `hbase.regionserver.heapmemory.tuner.class=o79.FixedProposalTuner`, `hbase.regionserver.heapmemory.tuner.period=5000`, `o79.tuner.memstore=0.30`, `o79.tuner.blockcache=0.50`.
  - Startup check: 50+10+F ≤ 100 for all F ≤ 40. Runtime proposal: 30+50+F → accepted for F ∈ {0, 10, 20}, refused for F = 30.
- Phase R controls:
  - R-ctl1: F = 30 with `o79.tuner.blockcache=0.40` (30+40+30 = 100 → accepted).
  - R-base: F = 20, no tuner keys and no ranges, so tuning is off and block cache is fixed at 0.30. This is the known LRU cap.

**B3c. Workload.**
- One-time load (with the first Phase R RS up): `$HB/bin/hbase --config $R/conf-base pe --nomapred --presplit=4 --rows=200000 --valueSize=2000 --compress=NONE --blockEncoding=NONE sequentialWrite 4`.
  - That is 800 000 rows × ~2.1 KB ≈ 1.7 GB of HFiles, more than the largest block cache tested (0.50 × 2048 = 1024 MiB).
  - Then `echo "flush 'TestTable'" | $HB/bin/hbase --config $R/conf-base shell -n`.
  - Restart the RS before each Phase R read run, so the cache starts empty and the data is reused.
- Read workload per Phase R case: `$HB/bin/hbase --config $R/conf-base pe --nomapred --rows=200000 randomRead 4` (800 000 random gets).
  - With 64 KB blocks there are about 27 000 data blocks (~1.7 GB), so the cache fills to its capacity and evicts.
  - Expected duration 5–15 min. Repeat once if `blockCacheSize` has not plateaued for 2 min.
- Phase S has no workload: start the RS, wait 90 s, observe.

**B3d. Observables and instruments.**
- Sample every 5 s with `curl -s 'http://localhost:26030/jmx?qry=Hadoop:service=HBase,name=RegionServer,sub=Server'`:
  - `blockCacheSize` and `blockCacheFreeSize`. Capacity = their sum (`LruBlockCache.getFreeSize` = max − current, `LruBlockCache.java:903-904`).
  - `memStoreHeapSize`.
  - `blockCacheEvictionCount`.
- `sub=Memory`: `aboveHeapOccupancyLowWaterMarkCounter`, `tunerDoNothingCounter`.
- `java.lang:type=Memory` → `HeapMemoryUsage.max` (= H), `used`, `committed`.
- Write all of this to `$R/samples-<case>.csv`.
- After each read run, `jcmd <rs-pid> GC.run`, then one `HeapMemoryUsage.used` sample (retained heap) and `jstat -gc <rs-pid>`.
- In the RS log `$R/logs/hbase-*-regionserver-*.log`, count:
  - "Setting block cache heap size to"
  - "exceeds the allowed heap usage"
  - "Region server startup failed" / "Unhandled:"
  - "Starting, tuneOn="
- For Phase S, also check `jps` (HRegionServer present or not after 90 s) and `echo status | hbase shell -n` (live servers).
- Cannot be observed directly: the integer sum at :242 (inferred from the outcome) and the memstore budget (only the startup log `globalMemStoreLimit=` from `MemStoreFlusher.java:130` and the tuner's "memstore heap size to" log).

> **A7 (stage-4 audit, 2026-12-10, before any reading). B3d instruments (measure-lib, `harness/measure-lib.version`).**
> - Capacity at window end: `jvm.py jmx <rs> Hadoop:service=HBase,name=RegionServer,sub=Server blockCacheSize
>   blockCacheFreeSize ...` (attach; the metrics2 value may be up to ~10 s old, which the 30-s window covers; the tune is
>   applied in the chore's first run, `ScheduledChore` initial delay 0, period 5 s). Capacity = `blockCacheSize +
>   blockCacheFreeSize` (= `LruBlockCache.maxSize`, `:903-904`); resolution 1 MiB (the two values are read in one
>   snapshot; the cache holds only a few meta/index blocks before the read).
> - Occupancy during the read: `jvm.py poll <rs> 1000 ...` of `blockCacheSize`, `blockCacheFreeSize`,
>   `blockCacheEvictionCount`, `memStoreHeapSize`; peak = max over the samples (NA samples ignored).
> - Real heap: `jvm.py live-heap` (GC.run + GC.run_finalization + `GC.class_histogram` Total, TLAB-free) at `pre`
>   (after the window, after the discarded W) and `post` (after the read and the 15-s tail); ΔT = Total(post) − Total(pre).
>   This replaces `jcmd GC.run` + `HeapMemoryUsage.used` + `jstat` (TLAB/eden error, orders 16/26). Live instance counts of
>   `LruCachedBlock`, `ExclusiveMemHFileBlock`, `SharedMemHFileBlock`, `[B` are recorded only.
> - Retained-copy trace for ΔT (Hadoop-batch lesson): a block cached by `LruBlockCache` is an on-heap `HFileBlock`
>   (a pooled/shared block is deep-cloned onto the heap, `LruBlockCache.java:357-380`) plus its `LruCachedBlock`, key and
>   map entry, all counted in `blockCacheSize` (heapSize); the RPC response copy is released after each call (the server
>   allocator pool is off-heap by default); the PE client is a separate JVM; no writes, so memstore stays at the few KB
>   of system tables; after a read the LRU sits between its eviction low mark 0.95·cap and the trigger 0.99·cap
>   (`DEFAULT_MIN_FACTOR`, `DEFAULT_ACCEPTABLE_FACTOR`, `:133-134`). Allowance: −10 % of cap for the heapSize estimate
>   vs. live bytes and +64 MiB for JVM/RS noise (orders 7/26: 8–13 MiB per baseline; metrics, scanner and RPC objects).
> - H: `jvm.py jmx <rs> java.lang:type=Memory HeapMemoryUsage` (`max`) in every live RS.
> - Log lines counted from the RS log up to the window-end mark: `Starting, tuneOn=`, `from HeapMemoryTuner exceeds the
>   allowed heap usage. At least <f>`, `Setting block cache heap size to <bytes>`, `above heap occupancy alarm
>   watermark` (the alarm is read from the log line, `:291-293`, not from the counter). Phase S: the RS log lines
>   `Current heap configuration for MemStore and BlockCache exceeds the allowed heap usage. At least <f>`, `Region server
>   startup failed`, `ABORTING`/`Unhandled`, `Starting, tuneOn=`.
> - First attach (`jvm.py direct`) right after T0, before any baseline (measure-lib "Perturbation").

**B3e. Procedure.**
1. Build, unpack, and write `conf-base` and the tuner jar (B3a). Run `mkdir -p $R/{hbase,tmp,zk,logs,pids}`. Note `df -h /mydata`.
2. `$HB/bin/hbase-daemon.sh --config $R/conf-base start zookeeper`, then `$HB/bin/hbase-daemon.sh --config $R/conf-base start master`. Wait for the master UI on 26010.
3. Phase S, for each F in {0, 10, 20, 30} and each X in {0.70−F/100, 0.72−F/100}:
   - Write `conf-rs`.
   - `$HB/bin/hbase-daemon.sh --config $R/conf-rs start regionserver` and wait 90 s.
   - Record jps, the live-server count, and the log grep.
   - `$HB/bin/hbase-daemon.sh --config $R/conf-rs stop regionserver`. A refused RS has already exited.
   - Rotate the log between cases: move it to `$R/logs/S-F<F>-X<X>.log`.
4. Read H from `/jmx` during the first accepted Phase S case. If H ≠ 2048 MiB, recompute F and X per B3b and redo step 3.
5. Phase R: start the RS with F = 10 and load data per B3c (the load is done once).
6. For each case in {R-F0, R-F10, R-F20, R-F30, R-ctl1, R-base}:
   - Write `conf-rs` and restart the RS.
   - Wait 30 s (≥ 5 tuner periods). Record capacity and log counts.
   - Start the 5-s sampler, run the read workload, and wait until plateau.
   - Stop the sampler, run `jcmd GC.run`, take the retained-heap sample, and archive log and CSV.
7. Clean up per B4.

> **A6 (stage-4 audit, 2026-12-10, before any reading). Exact B3c/B3e sequence.** Run 1 runs, one after the other:
> `setup`; Phase S boots (F, X) = (0, 0.70), (0, 0.72), (10, 0.60), (10, 0.62), (20, 0.50), (20, 0.52), (30, 0.40),
> (30, 0.42); `load`; R cases F0, F10, F20, F30, ctl1, base; `stop`.
> - **Phase S boot:** start the RS; check its process every 1 s for 90 s (the exit time is recorded); if alive, read H
>   (`java.lang:type=Memory` `HeapMemoryUsage`) and the master's `numRegionServers` (recorded only); stop it; copy the log.
> - **load (once):** RS with the R-F10 conf; wait `Master has completed initialization`; `pe --nomapred --presplit=4
>   --splitPolicy=org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy --rows=200000 --valueSize=2000
>   --compress=NONE --blockEncoding=NONE sequentialWrite 4`; then `flush 'TestTable'` and `major_compact 'TestTable'`
>   and wait until `compaction_state 'TestTable'` is `NONE`, so that no compaction runs during an R case (the split
>   policy keeps the four regions; one HFile per region after the major compaction); stop the RS.
> - **R case:** write the case conf; start the RS; T0 = the moment the RS log shows `HeapMemoryManager ... Starting,
>   tuneOn=`; attach warm-up (`jvm.py direct`); wait until the log shows the four `Opened TestTable,` regions; at
>   T0 + 30 s ("window end") read capacity by JMX and count the log lines up to that point; live-heap histogram W
>   (discarded warm-up), live-heap `pre`; start a 1-s JMX poll; `pe --nomapred --rows=200000 randomRead 4`; poll 15 s
>   more (metrics2 values step every ~10 s) and stop the poll; live-heap `post`; stop the RS. The B3c "repeat once if
>   `blockCacheSize` has not plateaued for 2 min" is replaced by the limit-reached band CR4 (evictions during the read).
> - **stop:** stop the master and ZooKeeper with `hbase-daemon.sh --config conf-base stop`; `jvm.py leftovers`.

**B3f. Predictions** (H = 2048 MiB).
- Phase S: the boundary X starts (RS live, log `tuneOn=true`). X + 0.02 is refused: RS absent from `jps` within 90 s, and the log has "exceeds the allowed heap usage. At least 0.xx of the heap must remain free" followed by "Region server startup failed". This holds for all four F. The largest accepted memstore-max budget is 1434/1229/1024/819 MiB for F = 0/10/20/30.
- Phase R: capacity = `blockCacheSize + blockCacheFreeSize` measured after 30 s:

| Case | capacity | "exceeds" lines in 30 s | peak `blockCacheSize` during reads | retained heap after GC.run |
|---|---|---|---|---|
| R-F0, R-F10, R-F20 | 1024 MiB (±1) | 0 | 0.95–1.0 × 1024 ≈ 970–1024 MiB (≤ 1.2 × 1014 hard limit) | ≈ baseline + ~1 GB |
| R-F30 | 614 MiB (0.30 × H, unchanged) | ≥ 5 | ≈ 585–614 MiB (≤ 1.2 × 608) | ≈ baseline + ~0.6 GB, about 400 MiB lower than R-F10 |
| R-ctl1 (F=30, propose 0.40) | 819 MiB | 0 | ≈ 780–819 MiB | between the two |
| R-base | 614 MiB (no tuner) | 0 (tuner off) | ≈ 585–614 MiB | ≈ R-F30 |

- Peak `memStoreHeapSize` during reads is near 0 in every case (read-only workload).
- In every accepted case, memstore budget + block-cache capacity ≤ (1 − F/100) × H + 3 % (truncation).
- The claim is wrong if R-F30's capacity exceeds 614 MiB, or R-F30's peak `blockCacheSize` reaches R-F10's.

> **A8 (stage-4 audit, 2026-12-10, before any reading of run 1). Frozen cluster bands** (H = 2,147,483,648 B; predicted
> capacities are the float products the code computes, `(long)(maxHeap·fraction)` in float arithmetic:
> 0.50 → 1,073,741,824 B = 1024.0 MiB; 0.40 → 858,993,472 B = 819.2 MiB; 0.30 → 644,245,120 B = 614.4 MiB).
> **Prediction correction (source, not a reading):** in Phase S the block-cache range is degenerate (min = max =
> initial 0.30), so `doInit` turns tuning off (`HeapMemoryManager.java:181-186`) and an accepted boundary RS logs
> `Starting, tuneOn=false`, not `tuneOn=true` as B3f says; the `Starting` line (logged by `start()` after `doInit`'s
> two `checkHeapMemoryLimits` calls passed) is the evidence that the boundary configuration was checked and accepted.
> - **C0 / CR0:** `HeapMemoryUsage.max` = 2,147,483,648 in every live RS (exact).
> - **CS1 (boundary, X = 0.70 − F/100, F = 0/10/20/30):** RS alive at 90 s, its log has `HeapMemoryManager: Starting,
>   tuneOn=`, and no `exceeds the allowed heap usage` / `Region server startup failed` line.
> - **CS2 (over, X + 0.02):** RS process gone within 90 s; its log has `Current heap configuration for MemStore and
>   BlockCache exceeds the allowed heap usage. At least <f>` with `round(100·f)` ∈ {F, F+1} (the message prints
>   `%.2f`: 0.00 / 0.10 / 0.20 / 0.30), and `Region server startup failed`; no `Starting, tuneOn=` line.
> - **CR1 capacity at window end:** `blockCacheSize + blockCacheFreeSize` = 1024.0 MiB (F0, F10, F20), 614.4 MiB (F30,
>   base), 819.2 MiB (ctl1), each ± 1 MiB.
> - **CR2 tune lines up to window end:** F0/F10/F20/ctl1: exactly one `Starting, tuneOn=true`, ≥ 1 `Setting block cache
>   heap size to <bytes>` with every `<bytes>` = the predicted capacity ± 1 MiB, and no `from HeapMemoryTuner exceeds`
>   line; F30: `tuneOn=true`, ≥ 5 `from HeapMemoryTuner exceeds ... At least <f>` lines with `(int)(100·f)` = 30, and no
>   `Setting` line; base: `tuneOn=false`, neither line.
> - **CR3:** no `above heap occupancy alarm watermark` line up to window end (all cases).
> - **CR4 limit reached:** the polled `blockCacheEvictionCount` max > 0 during the read, and the four PE clients log
>   `Finished TestClient-<i> in <ms>ms over 200000 rows`.
> - **CR5 occupancy:** peak polled `blockCacheSize` during the read ∈ [0.90·cap, 1.188·cap] (the LRU holds between its
>   0.95 eviction low mark and the 0.99 trigger; 1.188 = the hard limit 1.2 × 0.99; −5 % for samples taken right after
>   an eviction and the ~10-s metrics2 cache).
> - **CR6 real heap:** ΔT = live-heap Total(post) − Total(pre) ∈ [0.85·cap, cap + 64 MiB] (A7 allowance).
> - Recorded only: master `numRegionServers`, live counts of `LruCachedBlock` / `ExclusiveMemHFileBlock` / `[B`,
>   `memStoreHeapSize`, the PE throughput, the exit time of a refused RS, the HFile list after the load.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| Phase S boundary starts and +0.02 is refused for every F, with the threshold moving by 0.10 of heap per 10 points of F | Startup branch confirmed on a real RS. |
| A +0.02 case starts, or a boundary case is refused | Claim wrong, or H/F differ from assumed: recompute from the JMX `max`. |
| R-F30 capacity 614 MiB with "exceeds" logs, while R-F10/R-F20 reach 1024 MiB and fill it | Claim confirmed: the reserve decides the block-cache capacity, and actual cache occupancy and retained heap follow it. |
| R-F30 capacity 1024 MiB | Claim wrong: the runtime check did not bind. |
| No case changes capacity (even R-F0) | Not confirmed: the tuner did not run. Check `tuneOn`, `aboveHeapOccupancyLowWaterMarkCounter`, and that the jar is on the classpath (`ClassNotFoundException` in the log). |
| R-base plateau not ≈ 0.30·H | The positive control failed (LRU cap not binding as known); the workload is not filling the cache, so the R readings are not conclusive. |
| R-ctl1 not at 819 MiB | The F = 30 refusal may not be specific to the sum; investigate before concluding. |

> **A9 (stage-4 audit, 2026-12-10, before any reading of run 1). Cluster verdict mapping (literal, used by
> `analyze_cluster.py`).** All of C0, CS1, CS2, CR0–CR6 PASS → rows "Phase S ... confirmed" and "R-F30 capacity
> 614 MiB ... confirmed", **Confirmed — caps**. **Refuted** if any of: a boundary boot is refused (an `exceeds` line,
> or the RS gone with `startup failed`); an over boot starts (alive at 90 s with a `Starting` line and no `exceeds`
> line); R-F30 capacity > 614.4 MiB + 1 MiB or an R-F30 `Setting` line (the runtime check did not bind); R-F30 peak
> `blockCacheSize` ≥ R-F10 peak; F0/F10/F20 show `from HeapMemoryTuner exceeds` lines with the capacity left at
> 614.4 MiB (an in-limit proposal refused). **Not confirmed** for any other band failure, including: H ≠ 2 GiB; no
> `Setting` line or capacity unchanged in F0/F10/F20 (tuner did not run, row "No case changes capacity"); R-base peak not
> ≈ 0.30·H or no evictions (row "R-base plateau not ≈ 0.30·H": the workload did not fill the cache); R-ctl1 capacity
> not 819.2 MiB (row "R-ctl1 not at 819 MiB"); an alarm line in a window; a CR6 heap band failure; a missing,
> unreadable or all-NA input. Refuted takes precedence.

**B3h. Controls.**
- R-F0/F10/F20 vs R-F30 change only the reserve; the same proposal and workload are applied.
- R-ctl1 shows the tuner path works at F = 30 when the sum is ≤ 100.
- R-base shows the workload fills a fixed LRU cap. This is the positive control for "cache occupancy follows its capacity".
- The cache is reset by restarting the RS per case. The same on-disk dataset is used per case.
- `aboveHeapOccupancyLowWaterMarkCounter` must stay 0 during the 30-s tuning window. Otherwise tuning was suppressed by the alarm (`:289-316`), not by the reserve.
- The master gets no test keys (separate conf dir), so a refusal is the RS's own.
- The H read from JMX makes sure the F the code saw is the one assumed.

**B4. Risks and cleanup.**
- Unit tier: build in `/mydata/o79/src` only. Surefire forks JVMs; the test leaves no processes once Maven exits.
- Cluster tier:
  - Disk use is about 2 GB HFiles + ~2 GB WAL + build (~3 GB) + tarball, all under `/mydata/o79` (check `df` before and after).
  - Ports 22181, 26000, 26010, 26020, 26030 (choose others if `ss -ltn` shows them in use).
  - Memory is about 2 GB for the RS, 1 GB for the master, 1 GB for ZK, and 1 GB for the PE client.
- Cleanup:
  - `$HB/bin/hbase-daemon.sh --config $R/conf-rs stop regionserver; $HB/bin/hbase-daemon.sh --config $R/conf-base stop master; $HB/bin/hbase-daemon.sh --config $R/conf-base stop zookeeper`
  - Then `jps` must show no `HRegionServer`, `HMaster`, `HQuorumPeer` or `PerformanceEvaluation`. `kill` any leftover by PID from `$R/pids`.
  - Finally `rm -rf /mydata/o79/run/{hbase,zk,tmp}` after archiving logs and CSVs.
- Nothing is written to shared storage or to the shared source tree.

## C. Sources read

- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryManager.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/util/MemorySizeUtil.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/DefaultHeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HeapMemoryTuner.java
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/HRegionServer.java (lines 620-650, 1040-1135, 1178-1188, 1720-1845, 2330-2365)
- hbase-server/src/main/java/org/apache/hadoop/hbase/regionserver/MemStoreFlusher.java (lines 120-140, 709-720, 835-838)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/LruBlockCache.java (lines 134-141, 405-420, 903-904)
- hbase-server/src/main/java/org/apache/hadoop/hbase/io/hfile/BlockCacheFactory.java (policy default)
- hbase-server/src/main/java/org/apache/hadoop/hbase/master/HMaster.java (class declaration)
- hbase-common/src/main/java/org/apache/hadoop/hbase/HConstants.java (lines 1064-1095, 1557-1562)
- hbase-common/src/main/java/org/apache/hadoop/hbase/StorageSize.java
- hbase-common/src/main/resources/hbase-default.xml
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsHeapMemoryManagerSource.java
- hbase-hadoop-compat/src/main/java/org/apache/hadoop/hbase/regionserver/MetricsRegionServerSource.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/TestHeapMemoryManager.java
- hbase-server/src/test/java/org/apache/hadoop/hbase/io/util/TestMemorySizeUtil.java
- conf/hbase-env.sh, bin/hbase
- ~/writeup-hbase/playbook-autonomous.md, ~/writeup-hbase/_TEMPLATE-autonomous.md

## D. Stage-4 feedback

**2026-12-10, stage 4 run 1 (Jingsong's HBase queue order 79, node `pc82`).** Results:
[`../../../stage4-runtime-verification/jingsong/results/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.md`](../../../stage4-runtime-verification/jingsong/results/hbase.regionserver.free.heap.min.memory.size-isHeapMemoryUsageExceedingLimit-minFreeHeapPercent--autonomous.md).
Audit amendments A1–A9 (2026-12-10, before any reading; frozen sha256
`08a1828f86a20ce4b285bb9aadbcca626b349365c8c330fd8aab9ca904820362`).
- Unit: **Confirmed — caps** (45/45 startup constructions and 25/25 tuner proposals accepted iff the truncated sum ≤ 100;
  the largest accepted memstore-max budget 0.70/0.60/0.50/0.40/0.30 and final block-cache budget 0.50/0.50/0.50/0.40/0.30
  for F = 0/10/20/30/40; every refusal carries the `:248`/`:382` text).
- Cluster: **Confirmed — caps** (boundary boots start, one step over is refused with "Region server startup failed" for
  F = 0/10/20/30; under the same 0.50 proposal R-F30 keeps 614.4 MiB of cache and +583.5 MiB of live heap while
  F = 0/10/20 reach 1024.0 MiB and +972 MiB; ctl1 819.2 MiB).
- Effect: caps. Outcome class: **true positive**.
- For stage 3 (runbook portability, not applied to B as filed): `-am install` / a source build write into a shared
  `~/.m2`; with `HBASE_OPTS` unset `bin/hbase` adds CMS next to G1 on JDK 8; `HeapMemoryTuneObserver` is nested
  (`HeapMemoryManager.HeapMemoryTuneObserver`); B3f's `tuneOn=true` for an accepted Phase-S boot is wrong when the
  block-cache range is degenerate (`HeapMemoryManager.java:181-186` turns tuning off; the range check still runs).
