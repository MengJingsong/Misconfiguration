/*
 * Stage-4 probe for case hbase.master.buffer.for.rs.fatals-add-maxSizeBytes-2--autonomous (queue order 61).
 * Unit tier B2 of the frozen case file (amendments A1-A6). Not upstream code.
 *
 * Methods (each run in its own surefire JVM, one mvn invocation per method, A2):
 *   direct        - MemoryBoundedLogMessageBuffer(limit) for limit in {1 MiB, 16 MiB, 256 MiB}, then the oversize edge case
 *   viaMaster1M   - mini cluster with hbase.master.buffer.for.rs.fatals = 1 MiB, reports via MasterRpcServices
 *   viaMaster16M  - same, 16 MiB
 *   viaMaster256M - same, 256 MiB
 *   instcheck     - pre-freeze instrument check only (direct, limits 4 MiB and 64 MiB, 3 waves, edge; not run values)
 *   instcheckMaster4M / instcheckMaster64M - pre-freeze instrument check only (via the mini-cluster master, 3 waves)
 *
 * Every reading is one line starting with "O61 " on stdout. Live heap is read with the shared measurement library
 * (experiments/measure-lib/jvm.py live-heap: GC.run + GC.run_finalization + GC.class_histogram Total, TLAB-free), called
 * on this JVM's own pid while the test thread waits for it (the workload is quiescent during the reading).
 */
package org.apache.hadoop.hbase.monitoring;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.io.Writer;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.master.HMaster;
import org.apache.hadoop.hbase.testclassification.LargeTests;
import org.apache.hadoop.hbase.testclassification.MiscTests;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import org.apache.hadoop.hbase.shaded.protobuf.ProtobufUtil;
import org.apache.hadoop.hbase.shaded.protobuf.generated.HBaseProtos;
import org.apache.hadoop.hbase.shaded.protobuf.generated.RegionServerStatusProtos.ReportRSFatalErrorRequest;

@Tag(MiscTests.TAG)
@Tag(LargeTests.TAG)
public class TestRsFatalsBound {

  static final String LIB = System.getProperty("o61.lib",
    "/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib/jvm.py");
  static final String CLS = "org.apache.hadoop.hbase.monitoring.MemoryBoundedLogMessageBuffer$LogMessage";
  static final String SN_STR = "fatal-load.example,1,1";
  static final String PREFIX = SN_STR + " reported a fatal error:\n";
  static final int PAYLOAD = 65536;
  static final int WARM_PAYLOAD = 1024;
  static final int WAVES = 8;
  static final int PER_WAVE = 250;
  static final int WARM_N = 64;
  static final String XS;
  static {
    StringBuilder sb = new StringBuilder(2 * 1024 * 1024 + 16);
    for (int i = 0; i < 2 * 1024 * 1024; i++) {
      sb.append('x');
    }
    XS = sb.toString();
  }

  static String payload(String tag, int len) {
    return tag + XS.substring(0, len - tag.length());
  }

  static void out(String s) {
    System.out.println("O61 " + s + " epochMs=" + System.currentTimeMillis());
    System.out.flush();
  }

  static String pid() {
    return ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
  }

  /** measure-lib live-heap on this JVM; returns {liveBytes, LogMessage instances}. */
  static long[] liveHeap(String label) throws Exception {
    ProcessBuilder pb = new ProcessBuilder("python3", LIB, "live-heap", pid(), "--classes", CLS);
    pb.redirectErrorStream(true);
    Process p = pb.start();
    StringBuilder sb = new StringBuilder();
    try (BufferedReader r =
      new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
      String line;
      while ((line = r.readLine()) != null) {
        sb.append(line.trim()).append(' ');
      }
    }
    int rc = p.waitFor();
    String json = sb.toString();
    Matcher mb = Pattern.compile("\"live_bytes\": (\\d+)").matcher(json);
    Matcher mi = Pattern.compile("\"instances\": (\\d+)").matcher(json);
    long b = mb.find() ? Long.parseLong(mb.group(1)) : -1;
    long n = mi.find() ? Long.parseLong(mi.group(1)) : -1;
    out("RAWHEAP label=" + label + " rc=" + rc + " json=" + json.replace(' ', '_'));
    return new long[] { b, n };
  }

  /** Scans dumpTo output without keeping it: counts messages, first and last payload tag. */
  static final class TagScanner extends Writer {
    final StringBuilder line = new StringBuilder();
    long count = 0;
    String first = "none";
    String last = "none";

    @Override
    public void write(char[] cbuf, int off, int len) {
      for (int i = off; i < off + len; i++) {
        char c = cbuf[i];
        if (c == '\n') {
          endLine();
        } else if (line.length() < 120) {
          line.append(c);
        }
      }
    }

    void endLine() {
      String l = line.toString();
      if (l.contains(" reported a fatal error:")) {
        count++;
      }
      if (l.startsWith("#")) {
        int j = l.indexOf('#', 1);
        if (j > 0) {
          String tag = l.substring(0, j + 1);
          if ("none".equals(first)) {
            first = tag;
          }
          last = tag;
        }
      }
      line.setLength(0);
    }

    @Override
    public void flush() {
    }

    @Override
    public void close() {
      if (line.length() > 0) {
        endLine();
      }
    }
  }

  static String[] scan(MemoryBoundedLogMessageBuffer buf) {
    TagScanner ts = new TagScanner();
    PrintWriter pw = new PrintWriter(ts);
    buf.dumpTo(pw);
    pw.flush();
    ts.close();
    return new String[] { Long.toString(ts.count), ts.first, ts.last };
  }

  interface Sink {
    void add(String errorText) throws Exception;
  }

  /** One sample: buffer state, dump scan, then live heap (in that order; the scan's garbage is collected by the GC). */
  static void sample(String method, long limit, int wave, int sent, MemoryBoundedLogMessageBuffer buf,
    long maxUsage, long baseLive) throws Exception {
    int count = buf.getMessages().size();
    long usage = buf.estimateHeapUsage();
    String[] d = scan(buf);
    long[] h = liveHeap(method + "-" + limit + "-w" + wave);
    out("SAMPLE method=" + method + " limit=" + limit + " wave=" + wave + " sent=" + sent + " count=" + count
      + " usage=" + usage + " maxUsageAfterAdd=" + maxUsage + " dumpCount=" + d[0] + " first=" + d[1]
      + " last=" + d[2] + " liveBytes=" + h[0] + " logMsgInstances=" + h[1] + " heapDelta="
      + (baseLive < 0 ? 0 : h[0] - baseLive));
  }

  static void env(String method) throws Exception {
    boolean ea = false;
    assert ea = true;
    StringBuilder gcs = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean g : ManagementFactory
      .getGarbageCollectorMXBeans()) {
      gcs.append(g.getName().replace(' ', '_')).append(',');
    }
    com.sun.management.HotSpotDiagnosticMXBean hs =
      ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class);
    out("START method=" + method + " pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory()
      + " gc=" + gcs + " assertions=" + ea + " UseCompressedOops="
      + hs.getVMOption("UseCompressedOops").getValue() + " UseTLAB=" + hs.getVMOption("UseTLAB").getValue()
      + " java=" + System.getProperty("java.version"));
  }

  /** Waves of PER_WAVE reports of the 65,536-char payload; tags #from# .. */
  static void waves(String method, long limit, MemoryBoundedLogMessageBuffer buf, Sink sink, int nWaves)
    throws Exception {
    long base = liveHeap(method + "-" + limit + "-base")[0];
    // wave 0 = baseline sample (after any warm-up)
    sample(method, limit, 0, 0, buf, buf.estimateHeapUsage(), -1);
    out("BASE method=" + method + " limit=" + limit + " baseLive=" + base);
    long maxUsage = 0;
    int i = 0;
    for (int w = 1; w <= nWaves; w++) {
      for (int k = 0; k < PER_WAVE; k++, i++) {
        sink.add(payload("#" + i + "#", PAYLOAD));
        long u = buf.estimateHeapUsage();
        if (u > maxUsage) {
          maxUsage = u;
        }
      }
      sample(method, limit, w, i, buf, maxUsage, base);
    }
  }

  static void directArm(long limit, int nWaves) throws Exception {
    final MemoryBoundedLogMessageBuffer buf = new MemoryBoundedLogMessageBuffer(limit);
    out("ARM method=direct limit=" + limit + " maxSizeBytesField=" + field(buf));
    waves("direct", limit, buf, t -> buf.add(PREFIX + t), nWaves);
  }

  static long field(MemoryBoundedLogMessageBuffer buf) throws Exception {
    Field f = MemoryBoundedLogMessageBuffer.class.getDeclaredField("maxSizeBytes");
    f.setAccessible(true);
    return f.getLong(buf);
  }

  /** Discarded warm-up arm: same workload, small, on a separate buffer that is dropped. */
  static void directWarmup() throws Exception {
    MemoryBoundedLogMessageBuffer w = new MemoryBoundedLogMessageBuffer(1024 * 1024);
    for (int i = 0; i < 50; i++) {
      w.add(PREFIX + payload("#w" + i + "#", PAYLOAD));
    }
    scan(w);
    w.getMessages();
    w = null;
    liveHeap("warmup-1");
    liveHeap("warmup-2");
    out("WARMUP method=direct done");
  }

  @Test
  public void direct() throws Exception {
    env("direct");
    directWarmup();
    for (long limit : new long[] { 1048576L, 16777216L, 268435456L }) {
      directArm(limit, WAVES);
    }
    edge();
    out("END method=direct");
  }

  static void edge() throws Exception {
    // Oversize edge case (B2c): limit 1 MiB, filled with 250 reports, then one report with a 2 MiB payload.
    MemoryBoundedLogMessageBuffer e = new MemoryBoundedLogMessageBuffer(1048576L);
    for (int i = 0; i < PER_WAVE; i++) {
      e.add(PREFIX + payload("#e" + i + "#", PAYLOAD));
    }
    int before = e.getMessages().size();
    long ubefore = e.estimateHeapUsage();
    e.add(PREFIX + payload("#big#", 2 * 1024 * 1024));
    out("EDGE method=direct limit=1048576 countBefore=" + before + " usageBefore=" + ubefore
      + " countAfter=" + e.getMessages().size() + " usageAfter=" + e.estimateHeapUsage());
  }

  @Test
  public void instcheck() throws Exception {
    env("instcheck");
    directWarmup();
    directArm(4194304L, 3);
    directArm(67108864L, 3);
    edge();
    out("END method=instcheck");
  }

  static void viaMaster(long limit) throws Exception {
    viaMaster(limit, WAVES);
  }

  static void viaMaster(long limit, int nWaves) throws Exception {
    String method = "viaMaster";
    env(method);
    HBaseTestingUtility util = new HBaseTestingUtility();
    util.getConfiguration().setLong("hbase.master.buffer.for.rs.fatals", limit);
    util.startMiniCluster(1);
    try {
      HMaster m = util.getMiniHBaseCluster().getMaster();
      final MemoryBoundedLogMessageBuffer buf = m.getRegionServerFatalLogBuffer();
      out("ARM method=" + method + " limit=" + limit + " maxSizeBytesField=" + field(buf)
        + " masterName=" + m.getServerName());
      final HBaseProtos.ServerName sn =
        ProtobufUtil.toServerName(ServerName.valueOf("fatal-load.example", 1, 1));
      Sink sink = t -> m.getMasterRpcServices().reportRSFatalError(null,
        ReportRSFatalErrorRequest.newBuilder().setServer(sn).setErrorMessage(t).build());
      // Warm-up (A2): WARM_N reports of a 1,024-char payload into the master's buffer, one dump, two heap readings.
      for (int i = 0; i < WARM_N; i++) {
        sink.add(payload("#w" + i + "#", WARM_PAYLOAD));
      }
      scan(buf);
      liveHeap("warmup-1");
      liveHeap("warmup-2");
      out("WARMUP method=" + method + " count=" + buf.getMessages().size() + " usage="
        + buf.estimateHeapUsage());
      waves(method, limit, buf, sink, nWaves);
    } finally {
      util.shutdownMiniCluster();
    }
    out("END method=" + method + " limit=" + limit);
  }

  @Test
  public void instcheckMaster4M() throws Exception {
    viaMaster(4194304L, 3);
  }

  @Test
  public void instcheckMaster64M() throws Exception {
    viaMaster(67108864L, 3);
  }

  @Test
  public void viaMaster1M() throws Exception {
    viaMaster(1048576L);
  }

  @Test
  public void viaMaster16M() throws Exception {
    viaMaster(16777216L);
  }

  @Test
  public void viaMaster256M() throws Exception {
    viaMaster(268435456L);
  }
}
