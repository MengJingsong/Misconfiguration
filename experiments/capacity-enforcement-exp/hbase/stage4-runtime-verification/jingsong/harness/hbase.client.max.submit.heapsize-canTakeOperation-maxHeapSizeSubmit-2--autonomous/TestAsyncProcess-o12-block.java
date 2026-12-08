  // ---- Stage-4 harness o12 (case hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit-2--autonomous),
  // ---- B2e of the case file as amended A1-A3 (2026-12-08). Inserted before the last '}' of TestAsyncProcess in a
  // ---- per-case source copy only; not upstream code.

  /**
   * A1: a delegating controller, plugged in through hbase.client.request.controller.impl, that counts the ReturnCodes
   * the real SimpleRequestController checker returns, one record per newChecker() (= per AsyncProcess.submit on the
   * AT_LEAST_ONE path). It changes no decision: every call goes to super.newChecker()'s checker.
   */
  public static class CountingController extends SimpleRequestController {
    final List<long[]> perChecker = Collections.synchronizedList(new ArrayList<>()); // INCLUDE, SKIP, END

    public CountingController(Configuration conf) {
      super(conf);
    }

    @Override
    public Checker newChecker() {
      final Checker d = super.newChecker();
      final long[] c = new long[3];
      perChecker.add(c);
      return new Checker() {
        @Override
        public RequestController.ReturnCode canTakeRow(HRegionLocation loc, Row row) {
          RequestController.ReturnCode rc = d.canTakeRow(loc, row);
          c[rc == RequestController.ReturnCode.INCLUDE ? 0
            : rc == RequestController.ReturnCode.SKIP ? 1 : 2]++;
          return rc;
        }

        @Override
        public void reset() throws InterruptedIOException {
          d.reset();
        }
      };
    }
  }

  private static long o12Field(Object c, String name) throws Exception {
    java.lang.reflect.Field f = SimpleRequestController.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.getLong(c);
  }

  @Test
  public void testSubmittedHeapSizeCap() throws Exception {
    StringBuilder gc = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean b : java.lang.management.ManagementFactory
      .getGarbageCollectorMXBeans()) {
      gc.append(b.getName()).append('/');
    }
    System.out.println("ENV java=" + System.getProperty("java.version") + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " gc=" + gc);
    for (long cap : new long[] { 256L << 10, 1L << 20, 4L << 20, 64L << 20 }) {
      runSubmitCap(cap, false, false);
      runSubmitCap(cap, true, false);
    }
    runSubmitCap(1L << 20, false, true); // bypass control: SubmittedRows.ALL
  }

  private void runSubmitCap(long cap, boolean twoServers, boolean submitAll) throws Exception {
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE, cap);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE, 1L << 40);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_ROWS, 1L << 30);
    // A1: the counting subclass of SimpleRequestController instead of SimpleRequestController itself
    CONF.set(RequestControllerFactory.REQUEST_CONTROLLER_IMPL_CONF_KEY,
      CountingController.class.getName());
    ClusterConnection conn = createHConnection();
    MyAsyncProcess ap = new MyAsyncProcess(conn, CONF);
    assertTrue(ap.requestController instanceof CountingController, "controller impl");
    CountingController cc = (CountingController) ap.requestController;
    String tag = "cap=" + cap + " twoServers=" + twoServers + " submitAll=" + submitAll;
    System.out.println("CONF " + tag + " controller=" + cc.getClass().getName() + " maxHeapSizeSubmit="
      + o12Field(cc, "maxHeapSizeSubmit") + " maxHeapSizePerRequest="
      + o12Field(cc, "maxHeapSizePerRequest") + " maxRowsPerRequest="
      + o12Field(cc, "maxRowsPerRequest"));
    List<Put> puts = new ArrayList<>();
    long h = 0, total = 0;
    for (int i = 0; i < 800; i++) {
      byte[] row = (twoServers && (i % 2 == 1)) ? DUMMY_BYTES_3 : DUMMY_BYTES_1;
      Put p = new Put(row).addColumn(DUMMY_BYTES_1, Bytes.toBytes(i), new byte[10000]);
      h = Math.max(h, p.heapSize());
      total += p.heapSize();
      puts.add(p);
    }
    long t0 = System.nanoTime();
    if (submitAll) {
      AsyncProcessTask task = AsyncProcessTask.newBuilder().setPool(ap.service)
        .setTableName(DUMMY_TABLE).setRowAccess(puts)
        .setSubmittedRows(AsyncProcessTask.SubmittedRows.ALL).setRpcTimeout(RPC_TIMEOUT)
        .setOperationTimeout(OPERATION_TIMEOUT).build();
      ap.submit(task).waitUntilDone();
    } else {
      BufferedMutatorParams bp =
        createBufferedMutatorParams(ap, DUMMY_TABLE).writeBufferSize(1L << 30);
      try (BufferedMutatorImpl m = new BufferedMutatorImpl(conn, bp, ap)) {
        m.mutate(puts);
        m.flush();
      }
    }
    long ms = (System.nanoTime() - t0) / 1000000;
    List<Long> sizes = new ArrayList<>();
    long perServerMax = 0;
    int idx = 0;
    for (AsyncRequestFuture r : ap.allReqs) {
      if (!(r instanceof MyAsyncRequestFutureImpl)) {
        continue;
      }
      long s = 0, rowsSn = 0, rowsSn2 = 0, sSn = 0, sSn2 = 0;
      for (Map.Entry<ServerName, List<Long>> e : ((MyAsyncRequestFutureImpl<?>) r)
        .getRequestHeapSize().entrySet()) {
        long ps = 0;
        for (long x : e.getValue()) {
          ps += x;
        }
        perServerMax = Math.max(perServerMax, ps);
        s += ps;
        if (e.getKey().equals(sn)) {
          sSn = ps;
        } else if (e.getKey().equals(sn2)) {
          sSn2 = ps;
        }
      }
      long[] codes = idx < cc.perChecker.size() ? cc.perChecker.get(idx) : new long[] { -1, -1, -1 };
      System.out.println("SUBMIT " + tag + " i=" + idx + " S=" + s + " rows=" + (s / h) + " sSn=" + sSn
        + " sSn2=" + sSn2 + " include=" + codes[0] + " skip=" + codes[1] + " end=" + codes[2]);
      idx++;
      sizes.add(s);
    }
    System.out.println("SUBMITCAP " + tag + " h=" + h + " total=" + total + " n=" + sizes.size() + " sizes="
      + sizes + " perServerMax=" + perServerMax + " checkers=" + cc.perChecker.size() + " ms=" + ms);
    long sum = 0;
    for (long s : sizes) {
      sum += s;
    }
    assertEquals(total, sum); // nothing lost or duplicated
    if (!submitAll) {
      for (int i = 0; i < sizes.size(); i++) {
        assertTrue(sizes.get(i) < cap + h, "submission over cap+h: " + sizes.get(i));
        if (i < sizes.size() - 1) {
          assertTrue(sizes.get(i) >= cap, "non-last submission below cap");
        }
      }
    }
  }
