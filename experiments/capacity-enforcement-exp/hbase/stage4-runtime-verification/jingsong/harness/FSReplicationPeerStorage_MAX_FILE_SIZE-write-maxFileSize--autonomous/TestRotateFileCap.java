/*
 * Stage-4 harness, case FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous (order 17).
 * B2 unit tier, TestRotateFileCap (B2c/B2d + amendments A2-A4). Not upstream code.
 * Placed in hbase-client/src/test/java/org/apache/hadoop/hbase/util/ of a per-case source copy.
 * It asserts nothing: every reading is printed as one ROW line and judged by check-unit.py.
 */
package org.apache.hadoop.hbase.util;

import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.fs.FSDataInputStream;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileStatus;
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
public class TestRotateFileCap {

  private static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  private static FileSystem FS;
  private static Path BASE;

  private static final com.sun.management.ThreadMXBean TMX =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

  @BeforeAll
  public static void setUp() throws IOException {
    FS = FileSystem.get(UTIL.getConfiguration());
    BASE = UTIL.getDataTestDir("rotate-cap");
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(gc.getName()).append(';');
    }
    System.out.println("CAP-ENV\tmaxHeap=" + Runtime.getRuntime().maxMemory() + "\tgc=" + gcs
      + "\tfs=" + FS.getClass().getName() + "\tnow=" + EnvironmentEdgeManager.currentTime()
      + "\ttsVarint=" + varintLen(EnvironmentEdgeManager.currentTime()) + "\tallocEnabled="
      + TMX.isThreadAllocatedMemoryEnabled() + "\tjava=" + System.getProperty("java.version")
      + "\tbase=" + BASE);
  }

  @AfterAll
  public static void tearDown() {
    UTIL.cleanupTestDir();
  }

  static int varintLen(long v) {
    int n = 1;
    while ((v & ~0x7FL) != 0) {
      v >>>= 7;
      n++;
    }
    return n;
  }

  static long alloc() {
    return TMX.getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  static String oneLine(Throwable t) {
    String m = t.getClass().getSimpleName() + ":" + t.getMessage();
    return m.replace('\t', ' ').replace('\n', ' ');
  }

  /** files / maxLen / totalNoCrc / totalWithCrc / protoLen of the largest non-crc file. */
  static String dirStats(Path dir) throws IOException {
    int files = 0;
    long maxLen = -1, totalNoCrc = 0, totalWithCrc = 0;
    Path maxPath = null;
    List<String> names = new ArrayList<>();
    if (FS.exists(dir)) {
      for (FileStatus st : FS.listStatus(dir)) {
        String name = st.getPath().getName();
        names.add(name + "=" + st.getLen());
        totalWithCrc += st.getLen();
        if (name.startsWith(".") && name.endsWith(".crc")) {
          continue;
        }
        files++;
        totalNoCrc += st.getLen();
        if (st.getLen() > maxLen) {
          maxLen = st.getLen();
          maxPath = st.getPath();
        }
      }
    }
    long protoLen = -1;
    if (maxPath != null && maxLen >= 4) {
      try (FSDataInputStream in = FS.open(maxPath)) {
        protoLen = in.readInt();
      }
    }
    return files + "\t" + maxLen + "\t" + totalNoCrc + "\t" + totalWithCrc + "\t" + protoLen + "\t"
      + String.join(",", names);
  }

  /** Write side: L bytes written five times through one RotateFile, then a fresh read-back. */
  static void writeCase(String tag, long c, int l) throws IOException {
    Path dir = new Path(BASE, tag + "-w-" + c + "-" + l);
    FS.mkdirs(dir);
    RotateFile rf = new RotateFile(FS, dir, "f", c);
    rf.read();
    String outcome = "ok";
    int written = 0;
    byte[] payload = new byte[l];
    for (int i = 0; i < 5; i++) {
      try {
        rf.write(payload);
        written++;
      } catch (IOException e) {
        outcome = oneLine(e);
        break;
      }
    }
    payload = null;
    System.out.println(tag + "\t" + c + "\t" + l + "\twrite5\t" + outcome + "\twritten=" + written
      + "\t" + dirStats(dir));
    String rb;
    long a0 = alloc();
    try {
      byte[] got = new RotateFile(FS, dir, "f", c).read();
      rb = got == null ? "null" : "ok len=" + got.length;
    } catch (IOException e) {
      rb = oneLine(e);
    }
    long a1 = alloc();
    System.out.println(tag + "\t" + c + "\t" + l + "\treadback\t" + rb + "\talloc=" + (a1 - a0)
      + "\t" + dirStats(dir));
  }

  /** Read side: hand-crafted f-0 = writeInt(H) + 16 zero bytes; one read() measured. */
  static void readCase(String tag, long c, int h) throws IOException {
    Path dir = new Path(BASE, tag + "-r-" + c + "-" + h);
    FS.mkdirs(dir);
    try (FSDataOutputStream out = FS.create(new Path(dir, "f-0"), true)) {
      out.writeInt(h);
      out.write(new byte[16]);
    }
    RotateFile rf = new RotateFile(FS, dir, "f", c);
    String outcome;
    long a0 = alloc();
    try {
      byte[] got = rf.read();
      outcome = got == null ? "null" : "ok len=" + got.length;
    } catch (IOException e) {
      outcome = oneLine(e);
    }
    long a1 = alloc();
    System.out.println(tag + "\t" + c + "\t" + h + "\treadH\t" + outcome + "\talloc=" + (a1 - a0)
      + "\t" + dirStats(dir));
  }

  static int overhead(long c) {
    // 1 (tag 1) + varint(timestamp) + 1 (tag 2) + varint(len); len taken at C (same width for
    // every L used per C, A3)
    return 2 + varintLen(EnvironmentEdgeManager.currentTime()) + varintLen(c);
  }

  @Test
  public void testCap() throws IOException {
    // A4: discarded warm-up arm (same code paths, small), before any measured row
    writeCase("WARMUP", 1024, 512);
    readCase("WARMUP", 1024, 1014);
    readCase("WARMUP", 1024, 1025);
    writeCase("WARMUP", 1024, 2048);
    long[] caps = { 1024L, 1048576L, 16777216L };
    for (long c : caps) {
      int o = overhead(c);
      System.out.println("CAP-O\t" + c + "\t" + o);
      int ci = (int) c;
      int[] ls = { ci / 2, ci - o, ci - o + 1, ci, ci + 1, 2 * ci };
      for (int l : ls) {
        writeCase("ROW", c, l);
      }
      int[] hs = { ci - o, ci + 1, Integer.MAX_VALUE };
      for (int h : hs) {
        readCase("ROW", c, h);
      }
    }
    System.out.println("CAP-DONE");
  }
}
