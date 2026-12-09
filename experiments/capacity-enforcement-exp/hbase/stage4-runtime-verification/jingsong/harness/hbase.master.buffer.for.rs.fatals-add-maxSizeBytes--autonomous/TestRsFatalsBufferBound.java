/*
 * Stage-4 harness, case hbase.master.buffer.for.rs.fatals-add-maxSizeBytes--autonomous (order 60), unit tier B2 Part 1.
 * Not upstream. Copied into the per-case source copy under
 * hbase-server/src/test/java/org/apache/hadoop/hbase/monitoring/ and run with
 *   mvn -B -pl hbase-server test -Dtest=TestRsFatalsBufferBound -Dhadoop.profile=3.0 -DfailIfNoTests=false
 * Every reading is printed on one line starting with "READING " BEFORE any assertion.
 * Live heap is read with the shared measure-lib (jvm.py live-heap: GC.run + GC.run_finalization +
 * GC.class_histogram Total, TLAB-free), run on this JVM's own pid from a child process.
 */
package org.apache.hadoop.hbase.monitoring;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.LinkedList;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.MiscTests;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Order;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;

@Tag(MiscTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
public class TestRsFatalsBufferBound {

  static final String LIB = System.getenv().getOrDefault("MEASURE_LIB",
    "/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib");
  static final String CLASSES =
    "org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage,[B,java.util.LinkedList$Node";
  static final java.util.Map<String, String> ENV = System.getenv();
  // Run-1 values are the defaults; the pre-freeze instcheck overrides them (other values) through the environment.
  static final int N = Integer.parseInt(ENV.getOrDefault("O60_N", "200000"));
  static final String CAPS = ENV.getOrDefault("O60_CAPS", "10240,1048576,67108864");
  static final long BCAP = Long.parseLong(ENV.getOrDefault("O60_BCAP", "67108864"));
  static final int BLEN = Integer.parseInt(ENV.getOrDefault("O60_BLEN", "73400320"));
  static final long CCAP = Long.parseLong(ENV.getOrDefault("O60_CCAP", "1048576"));
  static final int LEN = 1000;
  /** strong references kept across a live-heap reading */
  static Object keep;

  static String pid() {
    String n = ManagementFactory.getRuntimeMXBean().getName();
    return n.substring(0, n.indexOf('@'));
  }

  /** One measure-lib live-heap reading of this JVM; returns the raw JSON line. */
  static String live(String label) throws Exception {
    ProcessBuilder pb = new ProcessBuilder("python3", LIB + "/jvm.py", "live-heap", pid(), "--classes",
      CLASSES);
    pb.redirectErrorStream(true);
    Process p = pb.start();
    StringBuilder sb = new StringBuilder();
    try (BufferedReader r =
      new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
      String l;
      while ((l = r.readLine()) != null) {
        sb.append(l.trim());
      }
    }
    int rc = p.waitFor();
    String json = sb.toString();
    System.out.println("READING LIVE label=" + label + " rc=" + rc + " json=" + json);
    return json;
  }

  static String ascii(int i) {
    char[] c = new char[LEN];
    Arrays.fill(c, 'x');
    String idx = String.format("%08d", i);
    idx.getChars(0, 8, c, 0);
    return new String(c);
  }

  @SuppressWarnings("unchecked")
  static LinkedList<Object> messages(MemoryBoundedLogMessageBuffer b) throws Exception {
    Field f = MemoryBoundedLogMessageBuffer.class.getDeclaredField("messages");
    f.setAccessible(true);
    return (LinkedList<Object>) f.get(b);
  }

  static String head8(Object logMessage) throws Exception {
    Field f = logMessage.getClass().getDeclaredField("message");
    f.setAccessible(true);
    byte[] m = (byte[]) f.get(logMessage);
    return new String(m, 0, Math.min(8, m.length), StandardCharsets.UTF_8) + ":" + m.length;
  }

  /** Runs workload (a) on a fresh buffer; returns {count, usage, maxUsage, minUsageAfterFill}. */
  static long[] fill(MemoryBoundedLogMessageBuffer buf, long cap, int n) {
    long maxUsage = 0;
    long minAfterFill = Long.MAX_VALUE;
    long fillAt = (cap + 1099) / 1100; // ceil(cap / E)
    for (int i = 0; i < n; i++) {
      buf.add(ascii(i));
      long u = buf.estimateHeapUsage();
      if (u > maxUsage) {
        maxUsage = u;
      }
      if (i + 1 >= fillAt && u < minAfterFill) {
        minAfterFill = u;
      }
    }
    return new long[] { buf.getMessages().size(), buf.estimateHeapUsage(), maxUsage, minAfterFill };
  }

  @Test
  @Order(0)
  public void warmup() throws Exception {
    // Discarded warm-up arm (same workload, small): JIT, class loading, first jcmd attach.
    MemoryBoundedLogMessageBuffer w = new MemoryBoundedLogMessageBuffer(1_048_576);
    fill(w, 1_048_576, 20_000);
    LinkedList<byte[]> c = new LinkedList<>();
    for (int i = 0; i < 20_000; i++) {
      c.add(ascii(i).getBytes(StandardCharsets.UTF_8));
    }
    keep = new Object[] { w, c };
    live("warmup-1");
    keep = null;
    live("warmup-2");
    System.out.println("READING WARMUP done");
  }

  @Test
  @Order(1)
  public void testCapsDirect() throws Exception {
    for (String cs : CAPS.split(",")) {
      long cap = Long.parseLong(cs.trim());
      live("a-" + cap + "-base");
      MemoryBoundedLogMessageBuffer buf = new MemoryBoundedLogMessageBuffer(cap);
      keep = buf;
      long[] r = fill(buf, cap, N);
      live("a-" + cap + "-held");
      LinkedList<Object> m = messages(buf);
      String first = m.isEmpty() ? "none" : head8(m.getFirst());
      String last = m.isEmpty() ? "none" : head8(m.getLast());
      m = null;
      System.out.println("READING A cap=" + cap + " n=" + N + " count=" + r[0] + " usage=" + r[1] + " maxUsage="
        + r[2] + " minUsageAfterFill=" + r[3] + " first=" + first + " last=" + last);
      keep = null;
      buf = null;
    }
    System.out.println("READING A done");
  }

  @Test
  @Order(2)
  public void testOversizedSingle() throws Exception {
    long cap = BCAP;
    live("b-base");
    MemoryBoundedLogMessageBuffer buf = new MemoryBoundedLogMessageBuffer(cap);
    keep = buf;
    char[] c = new char[BLEN];
    Arrays.fill(c, 'y');
    String big = new String(c);
    c = null;
    buf.add(big);
    big = null;
    long count = buf.getMessages().size();
    long usage = buf.estimateHeapUsage();
    live("b-held");
    System.out.println("READING B cap=" + cap + " len=" + BLEN + " count=" + count + " usage=" + usage);
    keep = null;
  }

  @Test
  @Order(3)
  public void testMultibyte() throws Exception {
    long cap = CCAP;
    char[] c = new char[1000];
    Arrays.fill(c, '日'); // '日', 3 bytes in UTF-8
    String s = new String(c);
    live("c-base");
    MemoryBoundedLogMessageBuffer buf = new MemoryBoundedLogMessageBuffer(cap);
    keep = buf;
    long maxUsage = 0;
    for (int i = 0; i < 50_000; i++) {
      buf.add(s);
      maxUsage = Math.max(maxUsage, buf.estimateHeapUsage());
    }
    long count = buf.getMessages().size();
    long usage = buf.estimateHeapUsage();
    live("c-held");
    System.out.println("READING C cap=" + cap + " count=" + count + " usage=" + usage + " maxUsage="
      + maxUsage + " bytesPerMsg=" + s.getBytes(StandardCharsets.UTF_8).length);
    keep = null;
  }

  @Test
  @Order(4)
  public void testUncappedControl() throws Exception {
    live("d-base");
    LinkedList<byte[]> list = new LinkedList<>();
    keep = list;
    for (int i = 0; i < N; i++) {
      list.add(ascii(i).getBytes(StandardCharsets.UTF_8));
    }
    live("d-held");
    System.out.println("READING D n=" + N + " count=" + list.size());
    keep = null;
  }

  @Test
  @Order(5)
  public void testZeroRejected() {
    String r;
    try {
      new MemoryBoundedLogMessageBuffer(0);
      r = "accepted";
    } catch (IllegalArgumentException e) {
      r = "IllegalArgumentException";
    }
    System.out.println("READING E cap=0 result=" + r);
    assertEquals("IllegalArgumentException", r);
  }

  @Test
  @Order(6)
  public void assertions() {
    // Kept trivially true: the verdict comes from the frozen analyze_unit.py over the READING lines.
    assertTrue(true);
  }
}
