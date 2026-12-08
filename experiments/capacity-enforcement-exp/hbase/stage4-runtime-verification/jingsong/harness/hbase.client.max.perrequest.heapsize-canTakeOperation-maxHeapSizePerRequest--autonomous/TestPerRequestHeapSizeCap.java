/*
 * Stage-4 harness, case hbase.client.max.perrequest.heapsize-canTakeOperation-maxHeapSizePerRequest--autonomous (o13).
 * B2 of the case file as amended A1-A4 (2026-12-08). Not upstream code; runs from a per-case source copy only.
 * Mini cluster: 1 master, 2 RegionServers, MiniDFS. Table perreq/cf split at "m", one region per RegionServer
 * (balancer off, DisabledRegionSplitPolicy, re-created and re-placed before every run).
 * Every run prints RUN / ROUND / CHECK lines; all assertions are made after all lines of the test are printed.
 */
package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertTrue;

import com.codahale.metrics.Histogram;
import com.codahale.metrics.Snapshot;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.filter.FirstKeyOnlyFilter;
import org.apache.hadoop.hbase.regionserver.DisabledRegionSplitPolicy;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.JVMClusterUtil;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MediumTests.TAG)
@Tag(ClientTests.TAG)
public class TestPerRequestHeapSizeCap {
  private static final HBaseTestingUtility TEST_UTIL = new HBaseTestingUtility();
  static final TableName T = TableName.valueOf("perreq");
  static final byte[] CF = Bytes.toBytes("cf"), Q = Bytes.toBytes("q");
  static final int VLEN = 10000;
  /** A3: serialized cell bytes per Put in the KeyValueCodec cell block (4 + KeyValue without tags), from HCalc */
  static final long CELL = 10035;
  static final long H_FROZEN = 10336;

  @BeforeAll
  public static void setUp() throws Exception {
    TEST_UTIL.startMiniCluster(2);
    StringBuilder gc = new StringBuilder();
    for (GarbageCollectorMXBean b : ManagementFactory.getGarbageCollectorMXBeans()) gc.append(b.getName()).append('/');
    System.out.printf("ENV java=%s maxHeap=%d gc=%s rs=%d%n", System.getProperty("java.version"),
      Runtime.getRuntime().maxMemory(), gc, TEST_UTIL.getMiniHBaseCluster().getLiveRegionServerThreads().size());
  }

  @AfterAll
  public static void tearDown() throws Exception {
    TEST_UTIL.shutdownMiniCluster();
  }

  /** B2c: N Puts, one cell cf:q with a random 10,000-byte value; first half "a%07d", second half "n%07d" */
  static List<Put> puts(int n) {
    Random rnd = new Random(42);
    List<Put> l = new ArrayList<>(n);
    for (int i = 0; i < n; i++) {
      byte[] v = new byte[VLEN];
      rnd.nextBytes(v);
      String key = String.format(i < n / 2 ? "a%07d" : "n%07d", i);
      l.add(new Put(Bytes.toBytes(key)).addColumn(CF, Q, v));
    }
    return l;
  }

  /** A2: drop + create split at "m", place '' on RS 0 and 'm' on RS 1, check 2 distinct servers */
  static void recreateAndPlace(String id) throws Exception {
    Admin ad = TEST_UTIL.getAdmin();
    ad.balancerSwitch(false, true);
    if (ad.tableExists(T)) {
      if (ad.isTableEnabled(T)) ad.disableTable(T);
      ad.deleteTable(T);
    }
    ad.createTable(TableDescriptorBuilder.newBuilder(T).setColumnFamily(ColumnFamilyDescriptorBuilder.of(CF))
      .setRegionSplitPolicyClassName(DisabledRegionSplitPolicy.class.getName()).build(),
      new byte[][] { Bytes.toBytes("m") });
    TEST_UTIL.waitUntilAllRegionsAssigned(T);
    List<ServerName> rs = new ArrayList<>();
    for (JVMClusterUtil.RegionServerThread t : TEST_UTIL.getMiniHBaseCluster().getLiveRegionServerThreads())
      rs.add(t.getRegionServer().getServerName());
    rs.sort(null);
    for (int tries = 0; tries < 60; tries++) {
      boolean ok = true;
      try (RegionLocator rl = TEST_UTIL.getConnection().getRegionLocator(T)) {
        rl.clearRegionLocationCache();
        for (HRegionLocation loc : rl.getAllRegionLocations()) {
          ServerName want = loc.getRegion().getStartKey().length == 0 ? rs.get(0) : rs.get(1);
          if (!want.equals(loc.getServerName())) {
            ok = false;
            ad.move(loc.getRegion().getEncodedNameAsBytes(), want);
          }
        }
      }
      TEST_UTIL.waitUntilNoRegionsInTransition();
      if (ok) break;
      Thread.sleep(1000);
    }
    Set<ServerName> distinct = new HashSet<>();
    try (RegionLocator rl = TEST_UTIL.getConnection().getRegionLocator(T)) {
      rl.clearRegionLocationCache();
      for (HRegionLocation loc : rl.getAllRegionLocations()) {
        distinct.add(loc.getServerName());
        System.out.printf("PLACE run=%s start='%s' server=%s%n", id, Bytes.toStringBinary(loc.getRegion().getStartKey()),
          loc.getServerName());
      }
    }
    assertTrue(distinct.size() == 2, "regions on 2 distinct servers: " + distinct);
  }

  static Configuration conf(long l) {
    Configuration c = new Configuration(TEST_UTIL.getConfiguration());
    c.setLong("hbase.client.max.perrequest.heapsize", l);
    c.setLong("hbase.client.max.submit.heapsize", 1073741824L);
    c.setLong("hbase.client.max.perrequest.rows", 1000000L);
    c.set("hbase.client.request.controller.impl", RecordingRequestController.class.getName());
    c.setBoolean("hbase.client.metrics.enable", true);
    return c;
  }

  static long countRows(Connection conn) throws Exception {
    long n = 0;
    try (Table t = conn.getTable(T);
      ResultScanner s = t.getScanner(new Scan().setFilter(new FirstKeyOnlyFilter()).setCaching(1000))) {
      for (Result r : s) n++;
    }
    return n;
  }

  static long field(Object o, Class<?> c, String name) throws Exception {
    java.lang.reflect.Field f = c.getDeclaredField(name);
    f.setAccessible(true);
    return f.getLong(o);
  }

  static final class R {
    String id; long L, h, k, rounds, mmax, maxRows, heapSkip, otherSkip, pairs, wireMax, wireCount, rows, before;
    double wireMean;
  }

  /** B2c/B2e: one run on a fresh connection; allPath = Table.put(List) instead of the BufferedMutator */
  static R run(String id, long L, int n, boolean allPath) throws Exception {
    recreateAndPlace(id);
    List<Put> l = puts(n);
    RecordingRequestController.clear();
    R r = new R();
    r.id = id; r.L = L; r.h = l.get(0).heapSize();
    long sum = 0;
    for (Put p : l) sum += p.heapSize();
    try (Connection conn = ConnectionFactory.createConnection(conf(L))) {
      ConnectionImplementation ci = (ConnectionImplementation) conn;
      if (allPath) {
        try (Table t = conn.getTable(T)) {
          t.put(l);
        }
        r.before = -1;
      } else {
        BufferedMutatorImpl m =
          (BufferedMutatorImpl) conn.getBufferedMutator(new BufferedMutatorParams(T).writeBufferSize(64L << 20));
        RequestController rc = m.getAsyncProcess().requestController;
        System.out.printf("CONF run=%s controller=%s maxHeapSizePerRequest=%d maxHeapSizeSubmit=%d maxRowsPerRequest=%d"
          + " writeBufferSize=%d metrics=%b%n", id, rc.getClass().getSimpleName(),
          field(rc, SimpleRequestController.class, "maxHeapSizePerRequest"),
          field(rc, SimpleRequestController.class, "maxHeapSizeSubmit"),
          field(rc, SimpleRequestController.class, "maxRowsPerRequest"), m.getWriteBufferSize(),
          ci.getConnectionMetrics() != null);
        m.mutate(l);
        r.before = RecordingRequestController.ROUNDS.size();
        m.flush();
        m.close();
      }
      Histogram hist = ci.getConnectionMetrics().getMultiTracker().reqHist;
      Snapshot s = hist.getSnapshot();
      r.wireMax = s.getMax();
      r.wireMean = s.getMean();
      r.wireCount = hist.getCount();
      r.rows = countRows(conn);
    }
    int i = 0;
    for (int j = 0; j < RecordingRequestController.ROUNDS.size(); j++) {
      Map<ServerName, Long> b = RecordingRequestController.ROUNDS.get(j);
      Map<ServerName, Integer> w = RecordingRequestController.ROWS.get(j);
      Map<ServerName, long[]> sk = RecordingRequestController.SKIPS.get(j);
      if (b.isEmpty()) continue;
      r.rounds++;
      StringBuilder sb = new StringBuilder();
      for (Map.Entry<ServerName, Long> e : b.entrySet()) {
        r.mmax = Math.max(r.mmax, e.getValue());
        r.maxRows = Math.max(r.maxRows, w.get(e.getKey()));
        r.pairs++;
        long[] k = sk.getOrDefault(e.getKey(), new long[2]);
        sb.append(String.format(" %s:heap=%d,rows=%d,heapSkip=%d,otherSkip=%d", e.getKey().getPort(), e.getValue(),
          w.get(e.getKey()), k[0], k[1]));
      }
      for (long[] k : sk.values()) { r.heapSkip += k[0]; r.otherSkip += k[1]; }
      System.out.printf("ROUND run=%s i=%d%s%n", id, i++, sb);
    }
    r.k = r.L >= r.h ? r.L / r.h : 1;
    System.out.printf("RUN run=%s L=%d N=%d h=%d sumHeap=%d k_pred=%d rounds=%d Mmax=%d maxRowsPerReq=%d heapSkip=%d"
      + " otherSkip=%d serverRequests=%d roundsBeforeFlush=%d wireMax=%d wireMean=%.1f wireCount=%d rowCount=%d%n",
      id, L, n, r.h, sum, r.k, r.rounds, r.mmax, r.maxRows, r.heapSkip, r.otherSkip, r.pairs, r.before, r.wireMax,
      r.wireMean, r.wireCount, r.rows);
    return r;
  }

  static void check(List<String> fails, String id, String what, boolean ok) {
    System.out.printf("CHECK run=%s %s %s%n", id, what, ok ? "PASS" : "FAIL");
    if (!ok) fails.add(id + ": " + what);
  }

  static long ceilDiv(long a, long b) { return (a + b - 1) / b; }

  /** B2f as amended A3, for L >= h */
  static void checkCapped(List<String> fails, R r, int n) {
    check(fails, r.id, "h=" + r.h + "==" + H_FROZEN, r.h == H_FROZEN);
    check(fails, r.id, "Mmax=" + r.mmax + "==k*h=" + r.k * r.h + " (<=L, >L-h)", r.mmax == r.k * r.h
      && r.mmax <= r.L && r.mmax > r.L - r.h);
    check(fails, r.id, "maxRowsPerReq=" + r.maxRows + "==k=" + r.k, r.maxRows == r.k);
    check(fails, r.id, "heapSkip=" + r.heapSkip + ">0", r.heapSkip > 0);
    check(fails, r.id, "rounds=" + r.rounds + ">=ceil(N/2/k)=" + ceilDiv(n / 2, r.k), r.rounds >= ceilDiv(n / 2, r.k));
    check(fails, r.id, "wireMax=" + r.wireMax + " in [k*CELL=" + r.k * CELL + ", L+4096=" + (r.L + 4096) + "]",
      r.wireMax >= r.k * CELL && r.wireMax <= r.L + 4096);
    check(fails, r.id, "roundsBeforeFlush=" + r.before + "==0", r.before == 0);
    check(fails, r.id, "rowCount=" + r.rows + "==N=" + n, r.rows == n);
  }

  @Test
  public void capFollowsL() throws Exception {
    List<String> fails = new ArrayList<>();
    List<R> rs = new ArrayList<>();
    for (long L : new long[] { 65536, 262144, 1048576, 4194304 }) {
      R r = run("L" + L, L, 3200, false);
      checkCapped(fails, r, 3200);
      rs.add(r);
    }
    for (int i = 1; i < rs.size(); i++) {
      R a = rs.get(i - 1), b = rs.get(i);
      check(fails, b.id, "scales: k " + a.k + "->" + b.k + ", Mmax " + a.mmax + "->" + b.mmax + ", wireMax " + a.wireMax
        + "->" + b.wireMax, b.k > a.k && b.mmax > a.mmax && b.wireMax > a.wireMax);
    }
    assertTrue(fails.isEmpty(), "failed checks: " + fails);
  }

  @Test
  public void firstRowOvershoot() throws Exception {
    List<String> fails = new ArrayList<>();
    R r = run("L4096", 4096, 400, false);
    check(fails, r.id, "h=" + r.h + "==" + H_FROZEN, r.h == H_FROZEN);
    check(fails, r.id, "Mmax=" + r.mmax + "==h (>L: first-row rule)", r.mmax == r.h && r.mmax > r.L);
    check(fails, r.id, "maxRowsPerReq=" + r.maxRows + "==1", r.maxRows == 1);
    check(fails, r.id, "heapSkip=" + r.heapSkip + ">0", r.heapSkip > 0);
    check(fails, r.id, "rounds=" + r.rounds + ">=200", r.rounds >= 200);
    check(fails, r.id, "wireMax=" + r.wireMax + " in [CELL=" + CELL + ", h+4096=" + (r.h + 4096) + "]",
      r.wireMax >= CELL && r.wireMax <= r.h + 4096);
    check(fails, r.id, "rowCount=" + r.rows + "==400", r.rows == 400);
    assertTrue(fails.isEmpty(), "failed checks: " + fails);
  }

  @Test
  public void allPathBypasses() throws Exception {
    List<String> fails = new ArrayList<>();
    R r = run("ALL65536", 65536, 3200, true);
    check(fails, r.id, "checker rounds=" + RecordingRequestController.ROUNDS.size() + "==0",
      RecordingRequestController.ROUNDS.isEmpty());
    check(fails, r.id, "wireMax=" + r.wireMax + ">=1600*CELL=" + 1600 * CELL + " (>>L)", r.wireMax >= 1600 * CELL);
    check(fails, r.id, "rowCount=" + r.rows + "==3200", r.rows == 3200);
    assertTrue(fails.isEmpty(), "failed checks: " + fails);
  }
}
