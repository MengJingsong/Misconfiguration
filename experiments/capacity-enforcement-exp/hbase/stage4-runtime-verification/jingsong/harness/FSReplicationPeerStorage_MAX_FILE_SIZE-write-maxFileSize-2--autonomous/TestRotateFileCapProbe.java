/*
 * Stage-4 harness, case FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous (order 19).
 * B2 unit tier, TestRotateFileCapProbe (B2b/B2c/B2d as amended by A1-A3). Not upstream code.
 * Placed in hbase-client/src/test/java/org/apache/hadoop/hbase/util/ of the per-case source copy.
 * It asserts nothing: every reading is printed as one RF line and judged by check-unit.py (A5).
 * Test data is NOT cleaned up (B2e step 5): unit-run.sh lists it with find/stat, then deletes it.
 */
package org.apache.hadoop.hbase.util;

import java.io.File;
import java.io.IOException;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Random;
import org.apache.hadoop.fs.FSDataInputStream;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.testclassification.MiscTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(MiscTests.TAG)
@Tag(SmallTests.TAG)
public class TestRotateFileCapProbe {

  private static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  private static FileSystem FS;
  private static Path BASE;

  @BeforeAll
  public static void setUp() throws IOException {
    FS = FileSystem.get(UTIL.getConfiguration());
    BASE = UTIL.getDataTestDir("rotate-cap-probe");
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(gc.getName()).append(';');
    }
    long now = EnvironmentEdgeManager.currentTime();
    System.out.println("RF-ENV\tmaxHeap=" + Runtime.getRuntime().maxMemory() + "\tgc=" + gcs
      + "\tfs=" + FS.getClass().getName() + "\tnow=" + now + "\ttsVarint=" + varintLen(now)
      + "\tjava=" + System.getProperty("java.version") + "\tbase=" + BASE);
  }

  static int varintLen(long v) {
    int n = 1;
    while ((v & ~0x7FL) != 0) {
      v >>>= 7;
      n++;
    }
    return n;
  }

  static String oneLine(Throwable t) {
    return (t.getClass().getSimpleName() + ":" + t.getMessage()).replace('\t', ' ').replace('\n',
      ' ');
  }

  /** FileSystem view (hides .crc) and raw java.io.File view (shows .crc) of one directory. */
  static String dirStats(Path dir) throws IOException {
    List<String> names = new ArrayList<>();
    int n = 0;
    long maxLen = -1;
    Path maxPath = null;
    for (FileStatus st : FS.listStatus(dir)) {
      String name = st.getPath().getName();
      names.add(name + "=" + st.getLen());
      if (name.startsWith("f-")) {
        n++;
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
    List<String> raw = new ArrayList<>();
    File[] rawFiles = new File(FS.makeQualified(dir).toUri().getPath()).listFiles();
    if (rawFiles != null) {
      Arrays.sort(rawFiles);
      for (File f : rawFiles) {
        raw.add(f.getName() + "=" + f.length());
      }
    }
    return "nFiles=" + n + "\tmaxFile=" + maxLen + "\tprotoLen=" + protoLen + "\tfiles="
      + String.join(",", names) + "\traw=" + String.join(",", raw);
  }

  /** B2c steps 1-4 for one (L, n), in a fresh directory with a fresh RotateFile. */
  static void probe(long cap, int n, String label) throws IOException {
    Path dir = new Path(BASE, "rf-" + cap + "-" + n);
    FS.mkdirs(dir);
    RotateFile rf = new RotateFile(FS, dir, "f", cap);
    byte[] first = rf.read(); // step 1: null, initialises nextFile
    byte[] payload = new byte[n];
    new Random(n).nextBytes(payload);
    String write;
    try {
      rf.write(payload); // step 2
      write = "ok";
    } catch (IOException e) {
      write = oneLine(e);
    }
    payload = null;
    String stats = dirStats(dir); // step 3
    String read;
    try {
      byte[] got = rf.read(); // step 4
      read = got == null ? "null" : "ok len=" + got.length;
    } catch (IOException e) {
      read = oneLine(e);
    }
    System.out.println("RF\tL=" + cap + "\tn=" + n + "\tlabel=" + label + "\tfirstRead="
      + (first == null ? "null" : "len=" + first.length) + "\twrite=" + write + "\t" + stats
      + "\tread=" + read);
  }

  @Test
  public void testCapProbe() throws IOException {
    long[] caps = { 1024L, 1048576L, 16777216L };
    int[] os = { 10, 11, 12 }; // B2b: o for each L, as filed
    for (int i = 0; i < caps.length; i++) {
      int l = (int) caps[i];
      int o = os[i];
      int[] ns = { l / 2, l - o, l - o + 1, l, l + 1, 2 * l };
      String[] labels = { "L/2", "L-o", "L-o+1", "L", "L+1", "2L" };
      for (int j = 0; j < ns.length; j++) {
        probe(caps[i], ns[j], labels[j]);
      }
    }
    System.out.println("RF-DONE");
  }
}
