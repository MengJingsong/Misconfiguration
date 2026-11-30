package org.apache.hadoop.hdfs.server.namenode;

// Stage-4 harness for MAX_BLOCKS-readBlocks-MAX_BLOCKS--autonomous: the B2e test with amendment A2
// (reflective MAX, absolute N list, s4.extraN, cause class and JVM facts printed).

import static org.junit.Assert.*;
import java.io.*;
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.zip.CRC32;
import org.apache.hadoop.fs.permission.FsPermission;
import org.apache.hadoop.fs.permission.PermissionStatus;
import org.apache.hadoop.hdfs.protocol.Block;
import org.apache.hadoop.io.DataOutputBuffer;
import org.junit.Test;

public class TestReadBlocksMaxBlocks {
  static final long SENTINEL = 0x5A5A5A5A12345678L;
  static final int LV = NameNodeLayoutVersion.CURRENT_LAYOUT_VERSION;
  static final int INLINED_MAX = FSEditLogOp.AddCloseOp.MAX_BLOCKS;   // compile-time inlined (A2a)

  static int reflectiveMax() throws Exception {
    return FSEditLogOp.AddCloseOp.class.getField("MAX_BLOCKS").getInt(null);
  }

  static byte[] craft(int n) throws IOException {
    FSEditLogOp.OpInstanceCache cache = new FSEditLogOp.OpInstanceCache();
    FSEditLogOp.CloseOp op = FSEditLogOp.CloseOp.getInstance(cache);
    op.setInodeId(16386L); op.setPath("/s3/f"); op.setReplication((short) 1);
    op.setModificationTime(1L); op.setAccessTime(1L); op.setBlockSize(SENTINEL);
    op.setBlocks(new Block[0]);
    op.setPermissionStatus(new PermissionStatus("u", "g", FsPermission.getFileDefault()));
    op.setTransactionId(1L);
    DataOutputBuffer buf = new DataOutputBuffer();
    new FSEditLogOp.Writer(buf).writeOp(op, LV);
    byte[] b = Arrays.copyOf(buf.getData(), buf.getLength());
    int s = -1;
    for (int i = 0; i + 8 <= b.length; i++) {
      long v = 0; for (int k = 0; k < 8; k++) v = (v << 8) | (b[i + k] & 0xff);
      if (v == SENTINEL) { s = i; break; }
    }
    assertTrue("sentinel not found", s >= 0);
    putInt(b, s + 8, n);                       // numBlocks follows blockSize
    CRC32 crc = new CRC32(); crc.update(b, 0, b.length - 4);
    putInt(b, b.length - 4, (int) crc.getValue());
    return b;
  }

  static void putInt(byte[] b, int at, int v) {
    b[at] = (byte) (v >>> 24); b[at + 1] = (byte) (v >>> 16);
    b[at + 2] = (byte) (v >>> 8); b[at + 3] = (byte) v;
  }

  @Test
  public void sweep() throws Exception {
    final int MAX = reflectiveMax();
    com.sun.management.ThreadMXBean mx =
        (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
    String coops = ManagementFactory.getPlatformMXBean(
        com.sun.management.HotSpotDiagnosticMXBean.class)
        .getVMOption("UseCompressedOops").getValue();
    long maxHeap = Runtime.getRuntime().maxMemory();
    StringBuilder gcs = new StringBuilder();
    for (GarbageCollectorMXBean g : ManagementFactory.getGarbageCollectorMXBeans()) gcs.append(g.getName()).append(';');
    System.out.println("S3RESULT MAX_BLOCKS=" + MAX + " inlinedMAX=" + INLINED_MAX
        + " UseCompressedOops=" + coops + " maxHeap=" + maxHeap
        + " java=" + System.getProperty("java.version") + " gc=" + gcs
        + " args=" + ManagementFactory.getRuntimeMXBean().getInputArguments());
    int ref = "true".equals(coops) ? 4 : 8;
    {  // instrument known-answer check: one int[1 Mi] = 4,194,320 B with compressed oops
      long tid0 = Thread.currentThread().getId();
      long b0 = mx.getThreadAllocatedBytes(tid0);
      int[] ka = new int[1 << 20];
      long ka1 = mx.getThreadAllocatedBytes(tid0) - b0;
      System.out.println("S3RESULT KNOWNANSWER int[1048576] alloc=" + ka1 + " expected=" + (16L + 4L * (1 << 20)) + " len=" + ka.length);
    }
    List<Integer> ns = new ArrayList<>(Arrays.asList(
        4194304, 16777216, 67108864, 67108865, 134217728, Integer.MAX_VALUE));   // A2b
    String extra = System.getProperty("s4.extraN", "");
    for (String e : extra.split(",")) if (!e.trim().isEmpty()) ns.add(Integer.parseInt(e.trim()));  // A2c
    long tid = Thread.currentThread().getId();
    for (int n : ns) {
      byte[] b = craft(n);
      FSEditLogLoader.PositionTrackingInputStream tracker =
          new FSEditLogLoader.PositionTrackingInputStream(
              new BufferedInputStream(new ByteArrayInputStream(b)));
      FSEditLogOp.Reader r =
          FSEditLogOp.Reader.create(new DataInputStream(tracker), tracker, LV);
      System.gc();
      long before = mx.getThreadAllocatedBytes(tid);
      String outcome; String cause = "-";
      try { r.readOp(false); outcome = "NO_EXCEPTION"; }
      catch (Throwable t) {
        outcome = t.getClass().getName() + ": " + t.getMessage();
        if (t.getCause() != null) cause = t.getCause().getClass().getName();
      }
      long alloc = mx.getThreadAllocatedBytes(tid) - before;
      System.out.println("S3RESULT N=" + n + " alloc=" + alloc
          + " expectedArray=" + (16L + (long) ref * n) + " cause=" + cause + " outcome=" + outcome);
      System.out.flush();
      if ((long) n > MAX) {
        assertTrue(outcome, outcome.contains("invalid number of blocks: " + n));
        assertTrue("alloc=" + alloc, alloc < (1L << 20));
      } else if (16L + (long) ref * n < maxHeap / 2) {
        assertFalse(outcome, outcome.contains("invalid number of blocks"));
        assertTrue("alloc=" + alloc, alloc >= (long) ref * n);
      }
    }
  }
}
