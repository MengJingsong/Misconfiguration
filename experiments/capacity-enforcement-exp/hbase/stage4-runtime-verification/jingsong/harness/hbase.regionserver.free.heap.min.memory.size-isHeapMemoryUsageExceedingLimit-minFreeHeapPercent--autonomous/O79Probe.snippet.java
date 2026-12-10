
  // ===== Stage-4 order 79 probe (B2c as amended A2, 2026-12-10). Inserted before the class's closing brace. =====
  // No assertions: the readings are judged by analyze_unit.py. Every reading line goes to stdout and to the file
  // named by -Do79.out (appended).
  static class O79ProposalTuner implements HeapMemoryTuner {
    static volatile float memstore = 0.30f, blockCache = 0.30f;
    static final java.util.concurrent.atomic.AtomicInteger calls =
      new java.util.concurrent.atomic.AtomicInteger();
    // per proposed block-cache percent: tuner calls and applied resizes (observer calls)
    static final java.util.concurrent.ConcurrentHashMap<Integer,
      java.util.concurrent.atomic.AtomicInteger> callsByY = new java.util.concurrent.ConcurrentHashMap<>();
    static final java.util.concurrent.ConcurrentHashMap<Integer,
      java.util.concurrent.atomic.AtomicInteger> appliedByY = new java.util.concurrent.ConcurrentHashMap<>();
    static volatile int lastY = -1;

    static void reset() {
      memstore = 0.30f;
      blockCache = 0.30f;
      callsByY.clear();
      appliedByY.clear();
      lastY = -1;
    }

    static int count(java.util.concurrent.ConcurrentHashMap<Integer,
      java.util.concurrent.atomic.AtomicInteger> m, int y) {
      java.util.concurrent.atomic.AtomicInteger a = m.get(y);
      return a == null ? 0 : a.get();
    }

    @Override
    public Configuration getConf() {
      return null;
    }

    @Override
    public void setConf(Configuration c) {
    }

    @Override
    public TunerResult tune(TunerContext ctx) {
      calls.incrementAndGet();
      float y = blockCache;
      int yPct = Math.round(y * 100);
      lastY = yPct;
      callsByY.computeIfAbsent(yPct, k -> new java.util.concurrent.atomic.AtomicInteger())
        .incrementAndGet();
      TunerResult r = new TunerResult(true);
      r.setMemStoreSize(memstore);
      r.setBlockCacheSize(y);
      return r;
    }
  }

  private static final String O79_FH = MemorySizeUtil.HBASE_REGION_SERVER_FREE_HEAP_MIN_MEMORY_SIZE_KEY;
  private static final Double[] O79_FREES = { 0d, 0.10, null, 0.30, 0.40 };

  private Configuration o79ConfWithFreeHeap(Double frac) {
    Configuration conf = HBaseConfiguration.create();
    if (frac == null) {
      conf.unset(O79_FH);
    } else if (frac == 0d) {
      conf.set(O79_FH, "0");
    } else {
      conf.setLong(O79_FH, (long) (maxHeapSize * (frac + 0.005)));
    }
    return conf;
  }

  private static synchronized void o79Out(String line) {
    System.out.println(line);
    String f = System.getProperty("o79.out");
    if (f != null) {
      try (java.io.FileWriter w = new java.io.FileWriter(f, true)) {
        w.write(line + "\n");
      } catch (IOException e) {
        System.out.println("O79-IOERROR " + e);
      }
    }
  }

  @Test
  public void testO79StartupSweep() throws Exception {
    o79Out("O79-ENV maxHeap=" + maxHeapSize + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().get(0).getName() + " input="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
    float[] xs = { 0.30f, 0.35f, 0.40f, 0.45f, 0.50f, 0.55f, 0.60f, 0.65f, 0.70f };
    for (Double f : O79_FREES) {
      for (float x : xs) {
        Configuration conf = o79ConfWithFreeHeap(f);
        conf.setFloat(MemorySizeUtil.MEMSTORE_SIZE_KEY, 0.30f);
        conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.30f);
        conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MIN_RANGE_KEY, 0.30f);
        conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MAX_RANGE_KEY, x);
        conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MIN_RANGE_KEY, 0.30f);
        conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MAX_RANGE_KEY, 0.30f);
        String keyVal = String.valueOf(conf.get(O79_FH));
        int fPct = (int) (MemorySizeUtil.getRegionServerMinFreeHeapFraction(conf) * 100);
        String res;
        String msg = "-";
        try {
          new HeapMemoryManager(new BlockCacheStub((long) (maxHeapSize * 0.3)),
            new MemstoreFlusherStub((long) (maxHeapSize * 0.3)), new RegionServerStub(conf),
            new RegionServerAccountingStub(conf));
          res = "OK";
        } catch (RuntimeException e) {
          res = "THROW";
          msg = String.valueOf(e.getMessage()).replace('\n', ' ');
        }
        o79Out("O79-A key=" + keyVal + " F=" + fPct + " X=" + x + " xPct=" + (int) (x * 100)
          + " sum=" + ((int) (x * 100) + 30 + fPct) + " result=" + res + " msg=" + msg);
      }
    }
    o79Out("O79-A-END");
  }

  @Test
  public void testO79TunerSweep() throws Exception {
    float[] ys = { 0.30f, 0.35f, 0.40f, 0.45f, 0.50f };
    for (Double f : O79_FREES) {
      Configuration conf = o79ConfWithFreeHeap(f);
      conf.setFloat(MemorySizeUtil.MEMSTORE_SIZE_KEY, 0.30f);
      conf.setFloat(HConstants.HFILE_BLOCK_CACHE_SIZE_KEY, 0.30f);
      conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MIN_RANGE_KEY, 0.10f);
      conf.setFloat(HeapMemoryManager.MEMSTORE_SIZE_MAX_RANGE_KEY, 0.50f);
      conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MIN_RANGE_KEY, 0.10f);
      conf.setFloat(HeapMemoryManager.BLOCK_CACHE_SIZE_MAX_RANGE_KEY, 0.50f);
      conf.setLong(HeapMemoryManager.HBASE_RS_HEAP_MEMORY_TUNER_PERIOD, 1000);
      conf.setFloat(HConstants.HEAP_OCCUPANCY_LOW_WATERMARK_KEY, 1.01f);
      conf.setClass(HeapMemoryManager.HBASE_RS_HEAP_MEMORY_TUNER_CLASS, O79ProposalTuner.class,
        HeapMemoryTuner.class);
      String keyVal = String.valueOf(conf.get(O79_FH));
      int fPct = (int) (MemorySizeUtil.getRegionServerMinFreeHeapFraction(conf) * 100);
      O79ProposalTuner.reset();
      final BlockCacheStub bc = new BlockCacheStub((long) (maxHeapSize * 0.30));
      final MemstoreFlusherStub ms = new MemstoreFlusherStub((long) (maxHeapSize * 0.30));
      HeapMemoryManager m = new HeapMemoryManager(bc, ms, new RegionServerStub(conf),
        new RegionServerAccountingStub(conf));
      // Records each applied resize (the else-branch of :381); runs on the chore thread right after tune().
      m.registerTuneObserver(new HeapMemoryManager.HeapMemoryTuneObserver() {
        @Override
        public void onHeapMemoryTune(long newMemstoreSize, long newBlockCacheSize) {
          O79ProposalTuner.appliedByY
            .computeIfAbsent(O79ProposalTuner.lastY, k -> new java.util.concurrent.atomic.AtomicInteger())
            .incrementAndGet();
        }
      });
      ChoreService cs = new ChoreService("O79");
      m.start(cs);
      String[] stepLines = new String[ys.length];
      try {
        for (int i = 0; i < ys.length; i++) {
          final float y = ys[i];
          O79ProposalTuner.blockCache = y;
          final int c0 = O79ProposalTuner.calls.get();
          UTIL.waitFor(15000, new Waiter.Predicate<Exception>() {
            @Override
            public boolean evaluate() throws Exception {
              return O79ProposalTuner.calls.get() >= c0 + 2;
            }
          });
          stepLines[i] = String.format("F=%d Y=%.2f sum=%d bcMax=%.4f msLimit=%.4f tunerOn=%s", fPct, y,
            30 + (int) (y * 100) + fPct, (double) bc.maxSize / maxHeapSize,
            (double) ms.memstoreSize / maxHeapSize, m.isTunerOn());
        }
      } finally {
        cs.shutdown();
      }
      Thread.sleep(1500); // let a chore run that was in progress at shutdown finish before the counts are read
      for (int i = 0; i < ys.length; i++) {
        int yPct = Math.round(ys[i] * 100);
        o79Out("O79-B key=" + keyVal + " " + stepLines[i] + " calls="
          + O79ProposalTuner.count(O79ProposalTuner.callsByY, yPct) + " applied="
          + O79ProposalTuner.count(O79ProposalTuner.appliedByY, yPct));
      }
      o79Out(String.format("O79-B-FINAL F=%d bcMax=%.4f msLimit=%.4f bcMaxBytes=%d", fPct,
        (double) bc.maxSize / maxHeapSize, (double) ms.memstoreSize / maxHeapSize, bc.maxSize));
    }
    o79Out("O79-B-END");
  }
}
