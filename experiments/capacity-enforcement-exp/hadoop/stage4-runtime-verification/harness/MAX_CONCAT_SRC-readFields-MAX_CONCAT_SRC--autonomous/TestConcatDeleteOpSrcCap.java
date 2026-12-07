package org.apache.hadoop.hdfs.server.namenode;

// Stage-4 unit tier (B2, amended A1-A3, A8) for MAX_CONCAT_SRC-readFields-MAX_CONCAT_SRC--autonomous.
// System properties: o36.shapes = comma list of countonly,fullop,framed; o36.arm = stock|nocheck;
// o36.tmp = directory for framed files. Prints READING / MEDIAN / CHECK lines; soft assertions (stock arm only).

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.File;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.ipc.ClientId;
import org.junit.Test;
import static org.junit.Assert.assertTrue;

public class TestConcatDeleteOpSrcCap {
  static final com.sun.management.ThreadMXBean TMX =
      (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
  static final int CAP = FSEditLogOp.ConcatDeleteOp.MAX_CONCAT_SRC;
  static final String SHAPES = System.getProperty("o36.shapes", "countonly");
  static final String ARM = System.getProperty("o36.arm", "stock");
  static final File TMP = new File(System.getProperty("o36.tmp", System.getProperty("java.io.tmpdir")));
  static final int WARM = 3, REPS = 5;
  static final long K64 = 64 * 1024;
  static final int LV = NameNodeLayoutVersion.CURRENT_LAYOUT_VERSION;
  static final List<String> FAIL = new ArrayList<>();
  static int R;
  static long floor = -1;

  static class Res { String outcome = "ok"; String msg = ""; int len = -1; long da; }

  interface Call { FSEditLogOp.ConcatDeleteOp run() throws Throwable; }

  static long alloc() { return TMX.getThreadAllocatedBytes(Thread.currentThread().getId()); }

  static Res measure(Call c) {
    Res r = new Res();
    FSEditLogOp.ConcatDeleteOp op = null;
    long a0 = alloc(), a1;
    try {
      op = c.run();
      a1 = alloc();
    } catch (Throwable t) {
      a1 = alloc();
      r.outcome = t.getClass().getSimpleName();
      String m = String.valueOf(t.getMessage());
      r.msg = m.length() > 160 ? m.substring(0, 160) : m;
    }
    r.da = a1 - a0;
    if (op != null && op.srcs != null) { r.len = op.srcs.length; op.srcs = null; }
    return r;
  }

  static String esc(String s) { return s.replace(',', ';').replace('\n', ' '); }

  /** Warm-up + 5 reps; prints READING lines and a MEDIAN line; returns the median result. */
  static Res series(String shape, String extra, long n, Call c) {
    Res last = null;
    long[] d = new long[REPS];
    for (int i = 0; i < WARM + REPS; i++) {
      Res r = measure(c);
      if (i >= WARM) {
        d[i - WARM] = r.da;
        System.out.println("READING," + ARM + "," + shape + "," + extra + "," + n + ",r=" + R + ",rep=" + (i - WARM)
            + "," + r.outcome + "," + esc(r.msg) + ",len=" + r.len + ",dA=" + r.da);
      }
      last = r;
      if (r.outcome.equals("OutOfMemoryError")) System.gc();
    }
    long[] s = d.clone(); Arrays.sort(s);
    last.da = s[REPS / 2];
    System.out.println("MEDIAN," + ARM + "," + shape + "," + extra + "," + n + ",r=" + R + "," + last.outcome + ","
        + esc(last.msg) + ",len=" + last.len + ",dA=" + last.da + ",floor=" + floor
        + ",dA-floor=" + (floor < 0 ? "na" : String.valueOf(last.da - floor)));
    System.out.flush();
    return last;
  }

  static void check(boolean ok, String what) {
    String line = "CHECK," + ARM + ",r=" + R + "," + (ok ? "PASS" : "FAIL") + "," + what;
    System.out.println(line);
    if (!ok && ARM.equals("stock")) FAIL.add(line);
  }

  static byte[] countOnly(int n) throws Exception {
    ByteArrayOutputStream b = new ByteArrayOutputStream();
    DataOutputStream out = new DataOutputStream(b);
    FSImageSerialization.writeString("/t", out);
    out.writeInt(n);
    out.flush();
    return b.toByteArray();
  }

  static FSEditLogOp.ConcatDeleteOp buildOp(int n) {
    FSEditLogOp.ConcatDeleteOp op = new FSEditLogOp.ConcatDeleteOp();
    op.setTarget("/t");
    String[] s = new String[n];
    for (int i = 0; i < n; i++) s[i] = String.format("/c/x%07d", i);
    op.srcs = s; // bypass setSources (B2c)
    op.setTimestamp(1L);
    op.setRpcClientId(ClientId.getClientId());
    op.setRpcCallId(1);
    return op;
  }

  static byte[] fullOp(int n) throws Exception {
    ByteArrayOutputStream b = new ByteArrayOutputStream();
    DataOutputStream out = new DataOutputStream(b);
    buildOp(n).writeFields(out);
    out.flush();
    return b.toByteArray();
  }

  static Call decode(final byte[] bytes) {
    return () -> {
      DataInputStream in = new DataInputStream(new ByteArrayInputStream(bytes));
      FSEditLogOp.ConcatDeleteOp op = new FSEditLogOp.ConcatDeleteOp();
      op.readFields(in, LV);
      return op;
    };
  }

  static void setup() throws Exception {
    R = "true".equals(ManagementFactory.getPlatformMXBean(com.sun.management.HotSpotDiagnosticMXBean.class)
        .getVMOption("UseCompressedOops").getValue()) ? 4 : 8;
    System.out.println("ENV,arm=" + ARM + ",shapes=" + SHAPES + ",r=" + R + ",maxHeap=" + Runtime.getRuntime().maxMemory()
        + ",gc=" + ManagementFactory.getGarbageCollectorMXBeans().get(0).getName()
        + ",java=" + System.getProperty("java.version") + ",CAP=" + CAP
        + ",allocEnabled=" + TMX.isThreadAllocatedMemoryEnabled());
    // Noise floor: full op N = 3 (B2d, A2)
    Res f = series("floor-fullop", "-", 3, decode(fullOp(3)));
    floor = f.da;
    check(f.outcome.equals("ok") && f.len == 3, "fullop N=3 decodes, len=3 (format control, B2h)");
  }

  @Test
  public void run() throws Exception {
    setup();
    List<String> shapes = Arrays.asList(SHAPES.split(","));
    if (shapes.contains("countonly")) countOnlyShape();
    if (shapes.contains("fullop")) fullOpShape();
    if (shapes.contains("framed")) framedShape();
    System.out.println("SUMMARY," + ARM + ",r=" + R + ",failures=" + FAIL.size());
    for (String s : FAIL) System.out.println("FAILED " + s);
    assertTrue("soft-assertion failures: " + FAIL, FAIL.isEmpty());
  }

  void countOnlyShape() throws Exception {
    int[] ns = {-1, 0, 3, 1048575, 1048576, 1048577, 2097152, 200000000, 2000000000, Integer.MAX_VALUE};
    long d0 = -1;
    for (int n : ns) {
      Res r = series("countonly", "-", n, decode(countOnly(n)));
      if (n == 0) d0 = r.da;
      if (!ARM.equals("stock")) continue;
      if (n < 0) {
        check(r.outcome.equals("IOException") && r.msg.contains("negative number") && r.da - floor < K64,
            "countonly N=" + n + " negative-number IOException, dA-floor<64KiB");
      } else if (n <= CAP) {
        long exp = 16 + (long) R * n;
        check(r.outcome.equals("EOFException") && Math.abs(r.da - floor - exp) < K64,
            "countonly N=" + n + " EOF after check, |dA-floor-(16+rN)|<64KiB exp=" + exp);
        if (n > 0 && d0 >= 0) {
          long slope = r.da - d0;
          check(Math.abs(slope - (long) R * n) <= 1024,
              "countonly N=" + n + " slope dA(N)-dA(0)=" + slope + " vs r*N=" + ((long) R * n) + " +-1KiB (A8)");
        }
      } else {
        check(r.outcome.equals("IOException") && r.msg.contains("can have at most 1048576")
                && r.msg.contains("tried to have -3 sources") && r.da - floor < K64,
            "countonly N=" + n + " cap IOException ('-3 sources'), dA-floor<64KiB");
      }
    }
  }

  void fullOpShape() throws Exception {
    int[] ns = {3, 1048575, 1048576, 1048577};
    for (int n : ns) {
      byte[] b = fullOp(n);
      System.out.println("INFO,fullop,N=" + n + ",bytes=" + b.length);
      Res r = series("fullop", "-", n, decode(b));
      if (n <= CAP) {
        long lo = 16 + (long) R * n + (n > 3 ? (long) n * 40 : 0);
        check(r.outcome.equals("ok") && r.len == n && r.da >= lo,
            "fullop N=" + n + " success len=N, dA>=" + lo + " (array + 40 B/source)");
      } else {
        check(r.outcome.equals("IOException") && r.msg.contains("can have at most 1048576") && r.da - floor < K64,
            "fullop N=" + n + " cap IOException, dA-floor<64KiB (no strings read)");
      }
    }
  }

  void framedShape() throws Exception {
    TMP.mkdirs();
    int[] ns = {1048576, 1048577};
    int[] maxOps = {50 * 1024 * 1024, 1024 * 1024};
    for (int n : ns) {
      File f = new File(TMP, "framed-" + n + ".edits");
      f.delete();
      FSEditLogOp.ConcatDeleteOp op = buildOp(n);
      op.setTransactionId(1);
      EditLogFileOutputStream out = new EditLogFileOutputStream(new Configuration(), f, 1024 * 1024);
      out.create(LV);
      out.write(op);
      out.setReadyToFlush();
      out.flushAndSync(true);
      out.close();
      long opLength = f.length() - 8; // minus header (layout version + flags)
      System.out.println("INFO,framed,N=" + n + ",file=" + f.length() + ",opLength=" + opLength);
      Res[] byMax = new Res[2];
      for (int k = 0; k < 2; k++) {
        final int m = maxOps[k];
        Res r = series("framed", "maxOp=" + m, n, () -> {
          EditLogFileInputStream in = new EditLogFileInputStream(f);
          try {
            in.setMaxOpSize(m);
            FSEditLogOp o = in.readOp();
            if (!(o instanceof FSEditLogOp.ConcatDeleteOp)) throw new IllegalStateException("op " + o);
            return (FSEditLogOp.ConcatDeleteOp) o;
          } finally {
            in.close();
          }
        });
        byMax[k] = r;
        if (m == 1024 * 1024) {
          check(r.outcome.equals("IOException") && r.msg.contains("maxOpSize = 1048576") && r.da - floor < K64,
              "framed maxOp=1MiB N=" + n + " rejected by maxOpSize before readFields, dA-floor<64KiB");
        } else if (n <= CAP) {
          check(r.outcome.equals("ok") && r.len == n, "framed maxOp=50MiB N=" + n + " returns op len=N");
        } else {
          check(r.outcome.equals("IOException") && r.msg.contains("can have at most 1048576")
                  && r.da <= 4 * opLength + K64,
              "framed maxOp=50MiB N=" + n + " cap IOException, dA<=4*opLength+64KiB=" + (4 * opLength + K64) + " (A3)");
        }
      }
      framed50.add(byMax[0]);
      f.delete();
    }
    if (framed50.size() == 2) {
      long diff = framed50.get(0).da - framed50.get(1).da;
      long need = 4194320L + 1048576L * 40;
      check(diff >= need, "framed maxOp=50MiB dA(cap)-dA(cap+1)=" + diff + " >= " + need + " (A3)");
    }
  }

  final List<Res> framed50 = new ArrayList<>();
}
