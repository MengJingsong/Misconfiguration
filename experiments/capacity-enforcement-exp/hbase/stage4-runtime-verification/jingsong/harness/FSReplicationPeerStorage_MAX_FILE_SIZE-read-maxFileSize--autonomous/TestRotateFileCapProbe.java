/*
 * Stage-4 probe (capacity-enforcement-exp, HBase, order 18):
 * FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous, unit tier B2 (as amended A1-A4).
 * Not upstream code. Copied into hbase-client/src/test/java/org/apache/hadoop/hbase/util/ of a per-case source copy.
 *
 * Measures the bytes the test thread allocates during one RotateFile.read() (ThreadMXBean, exact on JDK 8) for
 * header-only files whose 4-byte length header L is around maxFileSize M, and for the write/read framing boundary.
 * One line per case on stdout: "ROW <section> M=<M> L=<L|D> outcome=<...> delta=<bytes> ..." (read by analyze.py).
 */
package org.apache.hadoop.hbase.util;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.testclassification.MiscTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MiscTests.TAG)
@Tag(SmallTests.TAG)
public class TestRotateFileCapProbe {

  private static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  private static FileSystem FS;
  private static final com.sun.management.ThreadMXBean TMX =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
  private static int seq = 0;

  private static final long MIB = 1024L * 1024;
  private static final long[] MS = { 1 * MIB, 16 * MIB, 64 * MIB };

  @BeforeAll
  public static void setUp() throws IOException {
    FS = FileSystem.get(UTIL.getConfiguration());
    Runtime rt = Runtime.getRuntime();
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(';');
    }
    System.out.println("ENV java.version=" + System.getProperty("java.version") + " vm="
      + System.getProperty("java.vm.name") + " maxHeap=" + rt.maxMemory() + " gc=" + gcs
      + " fs=" + FS.getClass().getName() + " tmxAllocSupported="
      + TMX.isThreadAllocatedMemorySupported() + " enabled=" + TMX.isThreadAllocatedMemoryEnabled()
      + " inputArgs=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
  }

  @AfterAll
  public static void tearDown() {
    UTIL.cleanupTestDir();
  }

  private static long alloc() {
    return TMX.getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  private static Path freshDir(String tag) throws IOException {
    Path dir = UTIL.getDataTestDir("probe-" + (seq++) + "-" + tag);
    if (!FS.mkdirs(dir)) {
      throw new IOException("Can not create dir " + dir);
    }
    return dir;
  }

  /** header-only file: 4 bytes, big-endian int L, as DataInputStream.readInt expects. */
  private static void headerOnly(Path file, int l) throws IOException {
    try (FSDataOutputStream out = FS.create(file, true)) {
      out.writeInt(l);
    }
  }

  private static void quiesce() {
    System.runFinalization();
    System.gc();
    System.runFinalization();
    System.gc();
  }

  /** Result of one measured read(). */
  private static final class R {
    String outcome;
    String msg = "";
    long delta;
    int len = -1;
    boolean allZero = true;
  }

  private static R measuredRead(RotateFile rf) {
    R r = new R();
    byte[] got = null;
    Throwable err = null;
    long a0 = alloc();
    try {
      got = rf.read();
    } catch (Throwable t) {
      err = t;
    }
    long a1 = alloc();
    r.delta = a1 - a0;
    if (err != null) {
      r.outcome = err.getClass().getSimpleName();
      r.msg = String.valueOf(err.getMessage());
    } else if (got == null) {
      r.outcome = "null";
    } else {
      r.outcome = "bytes";
      r.len = got.length;
      for (byte b : got) {
        if (b != 0) {
          r.allZero = false;
          break;
        }
      }
    }
    return r;
  }

  private static void print(String section, long m, long l, R r, String extra) {
    System.out.println("ROW " + section + " M=" + m + " L=" + l + " outcome=" + r.outcome + " delta="
      + r.delta + " len=" + r.len + " allZero=" + r.allZero + " " + extra + " msg=[" + r.msg + "]");
  }

  /** One header-only case: fresh dir, fresh RotateFile(M), file <name>-0 with header L, no -1 file. */
  private static R headerCase(String section, long m, long l, boolean printIt) throws IOException {
    Path dir = freshDir(section);
    RotateFile rf = new RotateFile(FS, dir, "probe", m);
    headerOnly(new Path(dir, "probe-0"), (int) l);
    quiesce();
    R r = measuredRead(rf);
    if (printIt) {
      print(section, m, l, r, "fileLen=" + FS.getFileStatus(new Path(dir, "probe-0")).getLen());
    }
    return r;
  }

  /** Discarded warm-up arm (A2): same code paths, small sizes, run twice, nothing printed as a ROW. */
  private static void warmUp() throws IOException {
    for (int rep = 0; rep < 2; rep++) {
      Path d0 = freshDir("warm-empty");
      measuredRead(new RotateFile(FS, d0, "probe", MIB));
      headerCase("warm-hdr", MIB, 1024, false);
      headerCase("warm-rej", MIB, MIB + 1, false);
      Path d1 = freshDir("warm-rw");
      RotateFile rf = new RotateFile(FS, d1, "probe", MIB);
      rf.read();
      rf.write(new byte[1024]);
      measuredRead(rf);
      Path d2 = freshDir("warm-rw-rej");
      RotateFile rf2 = new RotateFile(FS, d2, "probe", 2048);
      rf2.read();
      rf2.write(new byte[2048]);
      measuredRead(rf2);
      try {
        rf2.write(new byte[2049]);
      } catch (IOException e) {
        // expected
      }
    }
    quiesce();
    System.out.println("WARMUP done");
  }

  @Test
  public void testHeaderOnlyAndBoundary() throws IOException {
    warmUp();

    // B2h baseline: read() on an empty directory (both files missing), three repeats.
    for (int i = 0; i < 3; i++) {
      Path d = freshDir("baseline");
      quiesce();
      R r = measuredRead(new RotateFile(FS, d, "probe", 16 * MIB));
      print("BASE", 16 * MIB, 0, r, "rep=" + i);
    }

    // B2c-1: header-only files, three M values.
    List<String> failures = new ArrayList<>();
    for (long m : MS) {
      long[] ls = { m - 1, m, m + 1, Math.min(4 * m, 1073741824L), Integer.MAX_VALUE };
      for (long l : ls) {
        R r = headerCase("HDR", m, l, true);
        boolean accept = l <= m;
        if (accept && !"null".equals(r.outcome)) {
          failures.add("HDR M=" + m + " L=" + l + " expected null, got " + r.outcome);
        }
        if (!accept && !r.msg.startsWith("Invalid file length " + l + ",")) {
          failures.add("HDR M=" + m + " L=" + l + " expected Invalid file length, got " + r.outcome
            + " " + r.msg);
        }
      }
    }
    // Positive control: M = Long.MAX_VALUE, L = 256 MiB.
    R c = headerCase("CTRL", Long.MAX_VALUE, 268435456L, true);
    if (!"null".equals(c.outcome)) {
      failures.add("CTRL expected null, got " + c.outcome + " " + c.msg);
    }

    // B2c-2: write/read boundary at M = 16 MiB through the public path.
    long m = 16 * MIB;
    long[] ds = { m - 12, m - 11, m, m + 1 };
    for (long d : ds) {
      Path dir = freshDir("BND");
      RotateFile rf = new RotateFile(FS, dir, "probe", m);
      rf.read();
      String w = "ok";
      try {
        rf.write(new byte[(int) d]);
      } catch (IOException e) {
        w = "IOException:" + e.getMessage();
      }
      Path f0 = new Path(dir, "probe-0");
      Path f1 = new Path(dir, "probe-1");
      long len0 = FS.exists(f0) ? FS.getFileStatus(f0).getLen() : -1;
      long len1 = FS.exists(f1) ? FS.getFileStatus(f1).getLen() : -1;
      quiesce();
      R r = measuredRead(rf);
      print("BND", m, d, r, "write=[" + w + "] len0=" + len0 + " len1=" + len1);
    }

    for (String f : failures) {
      System.out.println("FAIL " + f);
    }
    System.out.println("DONE failures=" + failures.size());
    assertTrue(failures.isEmpty(), String.valueOf(failures));
  }
}
