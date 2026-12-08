
  // ---- Stage-4 harness o11 (hbase.client.max.submit.heapsize-canTakeOperation-maxHeapSizeSubmit--autonomous) ----
  // B2e step 1 of the case file as amended A2/A3 (2026-12-08). Appended to the local copy of TestAsyncProcess only.

  /** A2: delegating controller; counts INCLUDE/SKIP/END per submit (one newChecker() per submit). Changes no decision. */
  public static class SubmitCapCountingController extends SimpleRequestController {
    final List<long[]> perSubmit = Collections.synchronizedList(new ArrayList<>());

    public SubmitCapCountingController(Configuration conf) {
      super(conf);
    }

    @Override
    public Checker newChecker() {
      final Checker d = super.newChecker();
      final long[] c = new long[4]; // INCLUDE, SKIP, END, resets
      perSubmit.add(c);
      return new Checker() {
        @Override
        public ReturnCode canTakeRow(HRegionLocation loc, Row row) {
          ReturnCode rc = d.canTakeRow(loc, row);
          c[rc == ReturnCode.INCLUDE ? 0 : rc == ReturnCode.SKIP ? 1 : 2]++;
          return rc;
        }

        @Override
        public void reset() throws InterruptedIOException {
          c[3]++;
          d.reset();
        }
      };
    }
  }

  private static final long SUBMITCAP_H = 10616; // A2: Put.heapSize() of the B2c Put (pre-freeze HCalc)

  private static long submitCapField(Object o, String name) throws Exception {
    java.lang.reflect.Field f = SimpleRequestController.class.getDeclaredField(name);
    f.setAccessible(true);
    return ((Number) f.get(o)).longValue();
  }

  /** returns rounds as {heap, rows, sn heap, sn2 heap, END, SKIP} */
  private List<long[]> runSubmitCap(String id, long cap, long perReq, long perReqRows) throws Exception {
    CONF.set(RequestControllerFactory.REQUEST_CONTROLLER_IMPL_CONF_KEY,
      SubmitCapCountingController.class.getName());
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_SUBMIT_HEAPSIZE, cap);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_HEAPSIZE, perReq);
    CONF.setLong(SimpleRequestController.HBASE_CLIENT_MAX_PERREQUEST_ROWS, perReqRows);
    ClusterConnection conn = createHConnection();
    MyAsyncProcess ap = new MyAsyncProcess(conn, CONF);
    SubmitCapCountingController rc = (SubmitCapCountingController) ap.requestController;
    LOG.info("CONF {} controller={} maxHeapSizeSubmit={} maxHeapSizePerRequest={} maxRowsPerRequest={}", id,
      rc.getClass().getSimpleName(), submitCapField(rc, "maxHeapSizeSubmit"),
      submitCapField(rc, "maxHeapSizePerRequest"), submitCapField(rc, "maxRowsPerRequest"));
    byte[][] keys = { DUMMY_BYTES_1, DUMMY_BYTES_2, DUMMY_BYTES_3 };
    List<Put> puts = new ArrayList<>();
    long total = 0, h = 0;
    for (int i = 0; i < 3072; i++) {
      Put p = new Put(keys[i % 3]).addColumn(DUMMY_BYTES_1, Bytes.toBytes(i), new byte[10240]);
      h = Math.max(h, p.heapSize());
      total += p.heapSize();
      puts.add(p);
    }
    BufferedMutatorParams bp =
      createBufferedMutatorParams(ap, DUMMY_TABLE).writeBufferSize(256L * 1024 * 1024);
    List<long[]> rounds = new ArrayList<>();
    try (BufferedMutatorImpl m = new BufferedMutatorImpl(conn, bp, ap)) {
      m.mutate(puts);
      assertEquals(0, ap.allReqs.size()); // nothing sent before flush
      m.flush();
      assertEquals(rc.perSubmit.size(), ap.allReqs.size(), "rounds != submits");
      for (int i = 0; i < ap.allReqs.size(); i++) {
        Map<ServerName, List<Long>> bySrv =
          ((MyAsyncRequestFutureImpl<?>) ap.allReqs.get(i)).getRequestHeapSize();
        long s = 0, s1 = 0, s2 = 0;
        for (Map.Entry<ServerName, List<Long>> e : bySrv.entrySet()) {
          for (long x : e.getValue()) {
            s += x;
            if (e.getKey().equals(sn)) s1 += x;
            else if (e.getKey().equals(sn2)) s2 += x;
          }
        }
        long[] c = rc.perSubmit.get(i);
        rounds.add(new long[] { s, c[0], s1, s2, c[2], c[1] });
        LOG.info("ROUND {} i={} heap={} rows={} sn={} sn2={} END={} SKIP={} resets={}", id, i, s, c[0], s1, s2,
          c[2], c[1], c[3]);
      }
    }
    long sum = 0, max = 0;
    StringBuilder sb = new StringBuilder();
    for (long[] r : rounds) {
      sum += r[0];
      max = Math.max(max, r[0]);
      sb.append(r[0]).append('/').append(r[1]).append('/').append(r[4]).append(' ');
    }
    LOG.info("SUBMITCAP {} cap={} perReq={} perReqRows={} h={} total={} R={} max={} rounds(heap/rows/END)={}", id,
      cap, perReq, perReqRows, h, total, rounds.size(), max, sb.toString().trim());
    assertEquals(SUBMITCAP_H, h, "h differs from the frozen value");
    assertEquals(total, sum, "sum of rounds != T");
    return rounds;
  }

  /** A2/A3: END rounds in [C, C+h); END=0 rounds are the last one or raced (SKIP > 0). */
  private void assertSubmitCapped(String id, List<long[]> r, long cap) {
    for (int i = 0; i < r.size(); i++) {
      long[] x = r.get(i);
      assertTrue(x[0] < cap + SUBMITCAP_H, id + " round " + i + " = " + x[0] + " >= C+h");
      if (x[4] == 1) {
        assertTrue(x[0] >= cap, id + " END round " + i + " below C: " + x[0]);
      } else {
        assertTrue(i == r.size() - 1 || x[5] > 0, id + " round " + i + " ended without END or race: " + x[0]);
      }
    }
  }

  private static void submitCapEnv() {
    StringBuilder gcs = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean g : java.lang.management.ManagementFactory
      .getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    LOG.info("ENV java={} maxHeap={} gc={}", System.getProperty("java.version"),
      Runtime.getRuntime().maxMemory(), gcs);
  }

  @Test
  public void testSubmitCap1M() throws Exception {
    submitCapEnv();
    long c = 1L << 20;
    assertSubmitCapped("U1", runSubmitCap("U1", c, 1L << 30, 1000000), c);
  }

  @Test
  public void testSubmitCap4M() throws Exception {
    long c = 4L << 20;
    assertSubmitCapped("U2", runSubmitCap("U2", c, 1L << 30, 1000000), c);
  }

  @Test
  public void testSubmitCap16M() throws Exception {
    long c = 16L << 20;
    assertSubmitCapped("U3", runSubmitCap("U3", c, 1L << 30, 1000000), c);
  }

  @Test
  public void testSubmitCapLifted() throws Exception {
    List<long[]> r = runSubmitCap("U4", 1L << 30, 1L << 30, 1000000);
    assertEquals(1, r.size(), "U4 positive control: more than one round");
  }

  @Test
  public void testSubmitCapMaskedByPerRequest() throws Exception {
    // A3: trace check of A3.8; asserts only what the instrument needs, the readings are checked by analyze.py
    runSubmitCap("U5", 16L << 20, 4L << 20, 1000000);
  }

  @Test
  public void testSubmitCapDefaults() throws Exception {
    long c = 4L << 20;
    assertSubmitCapped("U6", runSubmitCap("U6", c, 4L << 20, 2048), c);
  }
