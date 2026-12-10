/*
 * Stage-4 harness, HBase queue order 102 (StoreFileListFile_MAX_FILE_SIZE-load-MAX_FILE_SIZE--autonomous).
 * Not upstream. Copied into the per-case source copy at
 * hbase-server/src/test/java/org/apache/hadoop/hbase/regionserver/storefiletracker/.
 *
 * Records one line per case: RESULT case=<id> L=<L> fileLen=<len> outcome=<...> delta=<bytes> [extra]
 * to target/o102-readings.txt (and the log). No assertion on the readings: check-unit.py
 * applies the frozen bands. Mode: -Do102.mode=instcheck (pre-freeze values) or run (frozen arms).
 */
package org.apache.hadoop.hbase.regionserver.storefiletracker;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.EOFException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.PrintWriter;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Callable;
import java.util.zip.CRC32;
import org.apache.hadoop.fs.FSDataInputStream;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.regionserver.HRegionFileSystem;
import org.apache.hadoop.hbase.regionserver.StoreContext;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import org.apache.hadoop.hbase.shaded.protobuf.generated.StoreFileTrackerProtos.StoreFileEntry;
import org.apache.hadoop.hbase.shaded.protobuf.generated.StoreFileTrackerProtos.StoreFileList;

@Tag(RegionServerTests.TAG)
@Tag(SmallTests.TAG)
public class TestStoreFileListFileMaxSize {

  private static final Logger LOG = LoggerFactory.getLogger(TestStoreFileListFileMaxSize.class);
  private static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  private static final com.sun.management.ThreadMXBean TMX =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();

  private PrintWriter out;
  private FileSystem fs;
  private Path base;

  @AfterAll
  public static void tearDown() {
    UTIL.cleanupTestDir();
  }

  private void rec(String line) {
    out.println(line);
    out.flush();
    LOG.info(line);
  }

  /** header L, then payloadLen zero bytes, then CRC32 of the payload only if payloadLen == L. */
  private Path craft(String name, int L, long payloadLen) throws IOException {
    Path p = new Path(base, name);
    byte[] chunk = new byte[1 << 20];
    CRC32 crc = new CRC32();
    try (FSDataOutputStream o = fs.create(p, true)) {
      o.writeInt(L);
      long left = payloadLen;
      while (left > 0) {
        int n = (int) Math.min(left, chunk.length);
        o.write(chunk, 0, n);
        crc.update(chunk, 0, n);
        left -= n;
      }
      if (payloadLen == L) {
        o.writeInt((int) crc.getValue());
      }
    }
    return p;
  }

  /** Copy of StoreFileListFile.java:111-120 (rel/2.6.7) with the check at :113-116 removed. */
  static byte[] loadUnguarded(FileSystem fs, Path path) throws IOException {
    byte[] data;
    try (FSDataInputStream in = fs.open(path)) {
      int length = in.readInt();
      data = new byte[length];
      in.readFully(data);
      in.readInt();
    }
    return data;
  }

  private static final class M {
    long delta;
    Object result;
    Throwable error;
  }

  private M measure(Callable<Object> c) {
    System.gc();
    System.runFinalization();
    System.gc();
    M m = new M();
    long tid = Thread.currentThread().getId();
    long before = TMX.getThreadAllocatedBytes(tid);
    try {
      m.result = c.call();
    } catch (Throwable t) {
      m.error = t;
    }
    long after = TMX.getThreadAllocatedBytes(tid);
    m.delta = after - before;
    return m;
  }

  private static String outcome(M m) {
    if (m.error == null) {
      if (m.result instanceof StoreFileList) {
        return "OK entries=" + ((StoreFileList) m.result).getStoreFileCount();
      }
      if (m.result instanceof byte[]) {
        return "OK bytes=" + ((byte[]) m.result).length;
      }
      return "OK";
    }
    String msg = String.valueOf(m.error.getMessage()).replace('\n', ' ');
    if (msg.length() > 160) {
      msg = msg.substring(0, 160);
    }
    return m.error.getClass().getName() + ": " + msg;
  }

  private long len(Path p) throws IOException {
    return fs.getFileStatus(p).getLen();
  }

  private void crafted(String id, int L, long payload, boolean unguarded) throws IOException {
    Path p = craft(id, L, payload);
    long fileLen = len(p);
    M m = unguarded ? measure(() -> loadUnguarded(fs, p)) : measure(() -> StoreFileListFile.load(fs, p));
    String o = outcome(m);
    m.result = null;
    rec("RESULT case=" + id + " L=" + L + " fileLen=" + fileLen + " outcome=" + o + " delta="
      + m.delta);
    fs.delete(p, false);
  }

  private StoreFileListFile create(Path dir) throws IOException {
    HRegionFileSystem hfs = mock(HRegionFileSystem.class);
    when(hfs.getFileSystem()).thenReturn(fs);
    StoreContext ctx =
      StoreContext.getBuilder().withFamilyStoreDirectoryPath(dir).withRegionFileSystem(hfs).build();
    return new StoreFileListFile(ctx);
  }

  /** Production path: update() with N entries, then a fresh tracker's load(true). */
  private void production(String id, int n) throws IOException {
    Path dir = new Path(base, id);
    StoreFileListFile writer = create(dir);
    StoreFileListFile reader = create(dir);
    StoreFileList.Builder builder = StoreFileList.newBuilder();
    for (int i = 0; i < n; i++) {
      builder.addStoreFile(
        StoreFileEntry.newBuilder().setName(String.format("%032x", i)).setSize(1_000_000_000L));
    }
    M u = measure(() -> {
      writer.update(builder);
      return null;
    });
    String uo = outcome(u);
    FileStatus[] st = fs.listStatus(new Path(dir, StoreFileListFile.TRACK_FILE_DIR));
    long fileLen = -1;
    int header = -1;
    String fname = "none";
    if (st != null && st.length == 1) {
      fileLen = st[0].getLen();
      fname = st[0].getPath().getName();
      try (FSDataInputStream in = fs.open(st[0].getPath())) {
        header = in.readInt();
      }
    }
    rec("RESULT case=" + id + "-update N=" + n + " files=" + (st == null ? 0 : st.length)
      + " file=" + fname + " fileLen=" + fileLen + " header=" + header + " outcome=" + uo
      + " delta=" + u.delta);
    builder.clear();
    M l = measure(() -> reader.load(true));
    String lo = outcome(l);
    l.result = null;
    rec("RESULT case=" + id + "-load N=" + n + " L=" + header + " fileLen=" + fileLen
      + " outcome=" + lo + " delta=" + l.delta);
    fs.delete(dir, true);
  }

  @Test
  public void testAll() throws Exception {
    String mode = System.getProperty("o102.mode", "run");
    out = new PrintWriter(new OutputStreamWriter(
      new FileOutputStream("target/o102-readings-" + mode + ".txt"), StandardCharsets.UTF_8));
    fs = FileSystem.get(UTIL.getConfiguration());
    base = UTIL.getDataTestDir("o102");
    fs.mkdirs(base);
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) {
      gcs.append(g.getName()).append(',');
    }
    rec("ENV mode=" + mode + " maxMemory=" + Runtime.getRuntime().maxMemory() + " java="
      + System.getProperty("java.version") + " fs=" + fs.getClass().getName() + " gcs=" + gcs
      + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments().toString()
        .replace(' ', '_'));
    rec("ENV threadAllocEnabled=" + TMX.isThreadAllocatedMemoryEnabled());

    // warm-up arm (discarded): same calls, small sizes, every branch once
    for (int i = 0; i < 3; i++) {
      crafted("WARM-valid0-" + i, 4096, 4096, false);
      crafted("WARM-hdr-" + i, 4096, 0, false);
      crafted("WARM-over-" + i, Integer.MAX_VALUE, 0, false);
      crafted("WARM-zero-" + i, 0, 0, false);
      crafted("WARM-unguarded-" + i, 4096, 0, true);
      production("WARM-prod-" + i, 10);
    }

    if ("instcheck".equals(mode)) {
      crafted("I1", 2 * 1024 * 1024, 2 * 1024 * 1024, false);
      crafted("I2", 20 * 1024 * 1024, 20 * 1024 * 1024, false);
      crafted("I3", 4 * 1024 * 1024, 0, false);
      crafted("I4", 1 << 30, 0, false);
      crafted("I5", -5, 0, false);
      production("I6", 1000);
      crafted("I7", 64 * 1024 * 1024, 0, true);
      crafted("I8", 1 << 30, 0, true);
    } else {
      crafted("C1", 1_048_576, 1_048_576, false);
      crafted("C2", 8_388_608, 8_388_608, false);
      crafted("C3", 16_777_215, 16_777_215, false);
      crafted("C4", 16_777_216, 16_777_216, false);
      crafted("C5", 16_777_217, 16_777_217, false);
      crafted("C6", 33_554_432, 33_554_432, false);
      crafted("T1", 16_777_216, 0, false);
      crafted("T2", 1_610_612_736, 0, false);
      crafted("T3", 2_147_483_647, 0, false);
      crafted("T4", 0, 0, false);
      crafted("T5", -1, 0, false);
      production("B1", 399_457);
      production("B2", 399_458);
      production("W", 450_000);
      crafted("P1", 268_435_456, 0, true);
      crafted("P2", 1_610_612_736, 0, true);
    }
    rec("DONE mode=" + mode);
    out.close();
  }
}
