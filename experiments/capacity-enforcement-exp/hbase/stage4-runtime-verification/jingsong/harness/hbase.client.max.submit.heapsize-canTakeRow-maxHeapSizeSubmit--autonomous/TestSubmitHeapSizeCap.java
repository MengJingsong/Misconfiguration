/*
 * Stage-4 harness, case hbase.client.max.submit.heapsize-canTakeRow-maxHeapSizeSubmit--autonomous (o10).
 * B2 of the case file as amended A1-A6 (2026-12-08). Not upstream code; runs from a per-case source copy only.
 */
package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.io.InterruptedIOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.HRegionInfo;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.RegionLocations;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.RequestController.ReturnCode;
import org.apache.hadoop.hbase.ipc.RpcControllerFactory;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

@Tag(ClientTests.TAG)
@Tag(SmallTests.TAG)
public class TestSubmitHeapSizeCap {
  static final TableName T = TableName.valueOf("capprobe");
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final long MiB = 1L << 20;
  static final long GiB = 1L << 30;
  static final int N = 26000, N9 = 8160, VLEN = 10000;

  static final AsyncRequestFuture DONE = new AsyncRequestFuture() {
    public boolean hasError() { return false; }
    public RetriesExhaustedWithDetailsException getErrors() { return null; }
    public List<? extends Row> getFailedOperations() { return Collections.emptyList(); }
    public Object[] getResults() { return new Object[0]; }
    public void waitUntilDone() { }
  };

  /**
   * A1 (2026-12-08): a delegating controller, plugged in through hbase.client.request.controller.impl, that counts the
   * ReturnCodes the real SimpleRequestController checker returns per submit (direct evidence of the END arm at
   * SimpleRequestController.java:173-177). It changes no decision: every call goes to super.newChecker().
   */
  public static class CountingController extends SimpleRequestController {
    volatile long[] last = new long[3]; // INCLUDE, SKIP, END returned by the current submit's checker
    public CountingController(Configuration conf) { super(conf); }
    @Override
    public Checker newChecker() {
      final Checker d = super.newChecker();
      final long[] c = new long[3];
      last = c;
      return new Checker() {
        @Override
        public ReturnCode canTakeRow(HRegionLocation loc, Row row) {
          ReturnCode rc = d.canTakeRow(loc, row);
          c[rc == ReturnCode.INCLUDE ? 0 : rc == ReturnCode.SKIP ? 1 : 2]++;
          return rc;
        }
        @Override
        public void reset() throws InterruptedIOException { d.reset(); }
      };
    }
  }

  static final class Recorder extends AsyncProcess {
    final List<long[]> subs = new ArrayList<>(); // {heap, rows, servers, maxServerHeap, END, SKIP}
    Recorder(ClusterConnection c, Configuration conf) {
      super(c, conf, new RpcRetryingCallerFactory(conf, c.getConnectionConfiguration()),
        new RpcControllerFactory(conf));
    }
    @Override
    <CResult> AsyncRequestFuture submitMultiActions(AsyncProcessTask task, List<Action> retained,
      long ng, List<Exception> le, List<Integer> ler, Map<ServerName, MultiAction> byServer) {
      long heap = 0, maxS = 0;
      for (Action a : retained) heap += ((Mutation) a.getAction()).heapSize();
      for (MultiAction ma : byServer.values()) {
        long s = 0;
        for (List<Action> l : ma.actions.values()) for (Action a : l) s += ((Mutation) a.getAction()).heapSize();
        maxS = Math.max(maxS, s);
      }
      long[] codes = ((CountingController) requestController).last;
      subs.add(new long[] { heap, retained.size(), byServer.size(), maxS, codes[2], codes[1] });
      return DONE;
    }
  }

  /** A1: stubOnly mocks, so Mockito keeps no invocation (and no row argument) reachable. */
  static ClusterConnection conn(Configuration conf, int servers) throws IOException {
    ClusterConnection hc = Mockito.mock(ClusterConnection.class, Mockito.withSettings().stubOnly());
    NonceGenerator ng = Mockito.mock(NonceGenerator.class, Mockito.withSettings().stubOnly());
    Mockito.when(ng.getNonceGroup()).thenReturn(HConstants.NO_NONCE);
    Mockito.when(hc.getNonceGenerator()).thenReturn(ng);
    Mockito.when(hc.getConfiguration()).thenReturn(conf);
    Mockito.when(hc.getConnectionConfiguration()).thenReturn(new ConnectionConfiguration(conf));
    final RegionLocations[] locs = new RegionLocations[servers];
    for (int s = 0; s < servers; s++) {
      locs[s] = new RegionLocations(new HRegionLocation(
        new HRegionInfo(T, new byte[] { (byte) s }, new byte[] { (byte) (s + 1) }),
        ServerName.valueOf("rs" + s, 16020, 1L)));
    }
    Mockito.when(hc.locateRegion(Mockito.eq(T), Mockito.any(byte[].class), Mockito.anyBoolean(),
      Mockito.anyBoolean(), Mockito.anyInt()))
      .thenAnswer(inv -> locs[((byte[]) inv.getArgument(1))[0]]);
    return hc;
  }

  static Put put(int i, int servers, int valueLen) {
    byte[] row = Bytes.add(new byte[] { (byte) (i % servers) }, Bytes.toBytes(i));
    return new Put(row).addColumn(F, Q, new byte[valueLen]);
  }

  static List<Put> puts(int n, int servers) {
    List<Put> l = new ArrayList<>(n);
    for (int i = 0; i < n; i++) l.add(put(i, servers, VLEN));
    return l;
  }

  static Configuration conf(long c, long perReq, long perRows) {
    Configuration conf = HBaseConfiguration.create();
    if (c > 0) conf.setLong("hbase.client.max.submit.heapsize", c);
    if (perReq > 0) conf.setLong("hbase.client.max.perrequest.heapsize", perReq);
    if (perRows > 0) conf.setLong("hbase.client.max.perrequest.rows", perRows);
    return conf;
  }

  /** returns the per-submit records; flushMode true = mutate(list)+flush, false = mutate one by one */
  static List<long[]> run(String id, long c, long perReq, long perRows, int servers, long w,
    List<Put> puts, boolean flushMode) throws Exception {
    Configuration conf = conf(c, perReq, perRows);
    conf.set(RequestControllerFactory.REQUEST_CONTROLLER_IMPL_CONF_KEY, CountingController.class.getName());
    ClusterConnection hc = conn(conf, servers);
    Recorder ap = new Recorder(hc, conf);
    assertTrue(ap.requestController instanceof CountingController);
    SimpleRequestController src = (SimpleRequestController) ap.requestController;
    System.out.printf("CONF run=%s maxHeapSizeSubmit=%d maxHeapSizePerRequest=%d maxRowsPerRequest=%d servers=%d W=%d n=%d h=%d flushMode=%b%n",
      id, field(src, "maxHeapSizeSubmit"), field(src, "maxHeapSizePerRequest"), field(src, "maxRowsPerRequest"), servers, w, puts.size(),
      puts.get(puts.size() - 1).heapSize(), flushMode);
    ExecutorService pool = Executors.newFixedThreadPool(2);
    BufferedMutatorParams p = new BufferedMutatorParams(T).pool(pool).writeBufferSize(w);
    long t0 = System.nanoTime();
    try (BufferedMutatorImpl m = new BufferedMutatorImpl(hc, p, ap)) {
      if (flushMode) { m.mutate(puts); m.flush(); } else { for (Put x : puts) m.mutate(x); }
    }
    pool.shutdownNow();
    int k = 0;
    long rowsTotal = 0;
    for (long[] s : ap.subs) {
      rowsTotal += s[1];
      System.out.printf("SUBMIT run=%s i=%d heap=%d rows=%d servers=%d maxServerHeap=%d end=%d skip=%d%n",
        id, k++, s[0], s[1], s[2], s[3], s[4], s[5]);
    }
    System.out.printf("DONE run=%s submits=%d rowsTotal=%d ms=%d%n", id, ap.subs.size(), rowsTotal,
      (System.nanoTime() - t0) / 1000000);
    return ap.subs;
  }

  static void env() {
    StringBuilder gc = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) gc.append(b.getName()).append('/');
    System.out.printf("ENV java=%s maxHeap=%d gc=%s%n", System.getProperty("java.version"),
      Runtime.getRuntime().maxMemory(), gc);
  }

  /** reads a private limit of the live controller (print-only, to confirm the configured value reached it) */
  static long field(SimpleRequestController c, String name) throws Exception {
    java.lang.reflect.Field f = SimpleRequestController.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.getLong(c);
  }

  static long ceilDiv(long a, long b) { return (a + b - 1) / b; }

  /** U1-U4 / U6 / U8 shared assertions (B2f as amended A3): full submits exactly r rows; last the remainder. */
  static void assertSweep(List<long[]> subs, int n, long r, long h, long lo, long hiExcl, long end) {
    long k = ceilDiv(n, r);
    assertEquals(k, subs.size(), "submit count");
    for (int i = 0; i < subs.size(); i++) {
      long[] s = subs.get(i);
      if (i < subs.size() - 1) {
        assertEquals(r, s[1], "rows of full submit " + i);
        assertTrue(s[0] >= lo && s[0] < hiExcl, "heap of full submit " + i + " = " + s[0]);
        assertEquals(end, s[4], "END count of full submit " + i);
      } else {
        assertEquals(n - (k - 1) * r, s[1], "rows of last submit");
        assertEquals(0, s[4], "END count of last submit");
      }
    }
  }

  @Test
  public void u0Checker() throws Exception {
    env();
    Configuration conf = conf(1 * MiB, GiB, 10_000_000L);
    RequestController.Checker ck = new SimpleRequestController(conf).newChecker();
    HRegionLocation loc0 = new HRegionLocation(new HRegionInfo(T, new byte[] { 0 }, new byte[] { 1 }),
      ServerName.valueOf("rs0", 16020, 1L));
    List<Put> l = puts(200, 1);
    long h = l.get(0).heapSize();
    StringBuilder sb = new StringBuilder();
    ReturnCode prev = null;
    int runLen = 0, firstEnd = -1;
    List<ReturnCode> codes = new ArrayList<>();
    for (int i = 0; i < l.size(); i++) {
      ReturnCode rc = ck.canTakeRow(loc0, l.get(i));
      codes.add(rc);
      if (rc == ReturnCode.END && firstEnd < 0) firstEnd = i;
      if (rc != prev && prev != null) { sb.append(prev).append('x').append(runLen).append(' '); runLen = 0; }
      prev = rc;
      runLen++;
    }
    sb.append(prev).append('x').append(runLen);
    long r = ceilDiv(MiB, h);
    System.out.printf("U0 h=%d C=%d r=%d firstEnd=%d codes=%s%n", h, MiB, r, firstEnd, sb);
    for (int i = 0; i < codes.size(); i++) {
      assertEquals(i < r ? ReturnCode.INCLUDE : ReturnCode.END, codes.get(i), "code " + i);
    }
  }

  void sweep(String id, long c) throws Exception {
    env();
    List<Put> l = puts(N, 1);
    long h = l.get(0).heapSize();
    long r = ceilDiv(c, h);
    List<long[]> subs = run(id, c, GiB, 10_000_000L, 1, GiB, l, true);
    assertSweep(subs, N, r, h, c, c + h, 1);
  }

  @Test public void u1() throws Exception { sweep("U1", 1 * MiB); }
  @Test public void u2() throws Exception { sweep("U2", 4 * MiB); }
  @Test public void u3() throws Exception { sweep("U3", 16 * MiB); }
  @Test public void u4() throws Exception { sweep("U4", 64 * MiB); }

  @Test
  public void u5() throws Exception {
    env();
    List<Put> l = new ArrayList<>();
    Put big = new Put(Bytes.add(new byte[] { 0 }, Bytes.toBytes(-1)));
    for (int k = 0; k < 8; k++) big.addColumn(F, Bytes.toBytes("q" + k), new byte[1048576]);
    l.add(big);
    l.addAll(puts(200, 1));
    long h = l.get(1).heapSize();
    System.out.printf("U5 bigHeap=%d h=%d%n", big.heapSize(), h);
    List<long[]> subs = run("U5", 1 * MiB, GiB, 10_000_000L, 1, GiB, l, true);
    long r = ceilDiv(MiB, h);
    assertEquals(3, subs.size());
    assertEquals(1, subs.get(0)[1]);
    assertEquals(big.heapSize(), subs.get(0)[0]);
    assertEquals(1, subs.get(0)[4]);
    assertEquals(r, subs.get(1)[1]);
    assertEquals(200 - r, subs.get(2)[1]);
  }

  @Test
  public void u6() throws Exception {
    env();
    List<Put> l = puts(N, 4);
    long h = l.get(0).heapSize();
    long c = 8 * MiB, r = ceilDiv(c, h);
    List<long[]> subs = run("U6", c, 0, 0, 4, GiB, l, true);
    assertSweep(subs, N, r, h, c, c + h, 1);
    for (int i = 0; i < subs.size() - 1; i++) {
      assertEquals(4, subs.get(i)[2]);
      assertTrue(subs.get(i)[3] <= 4 * MiB);
    }
  }

  @Test
  public void u7() throws Exception {
    env();
    List<Put> l = puts(N, 4);
    long h = l.get(0).heapSize();
    long perServer = (4 * MiB) / h, r = 4 * perServer;
    List<long[]> subs = run("U7", 64 * MiB, 0, 0, 4, GiB, l, true);
    assertSweep(subs, N, r, h, r * h, r * h + 1, 0);
    for (int i = 0; i < subs.size() - 1; i++) assertTrue(subs.get(i)[3] <= 4 * MiB);
  }

  @Test
  public void u8() throws Exception {
    env();
    List<Put> l = puts(N, 1);
    long h = l.get(0).heapSize();
    long r = (4 * MiB) / h;
    List<long[]> subs = run("U8", 0, 0, 0, 1, GiB, l, true);
    assertSweep(subs, N, r, h, r * h, r * h + 1, 0);
    for (long[] s : subs) assertTrue(s[0] < 4 * MiB);
  }

  void control(String id, long w) throws Exception {
    env();
    List<Put> l = puts(N9, 1);
    long h = l.get(0).heapSize();
    long r = w / h + 1;
    List<long[]> subs = run(id, GiB, GiB, 10_000_000L, 1, w, l, false);
    assertSweep(subs, N9, r, h, w + 1, w + h + 1, 0);
  }

  @Test public void u9a() throws Exception { control("U9a", 2 * MiB); }
  @Test public void u9b() throws Exception { control("U9b", 8 * MiB); }
}
