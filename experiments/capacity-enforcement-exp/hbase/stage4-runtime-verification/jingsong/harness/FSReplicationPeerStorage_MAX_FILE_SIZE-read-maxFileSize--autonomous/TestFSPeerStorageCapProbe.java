/*
 * Stage-4 probe (capacity-enforcement-exp, HBase, order 18):
 * FSReplicationPeerStorage_MAX_FILE_SIZE-read-maxFileSize--autonomous, unit tier B2c-3 (as amended A1-A4).
 * Not upstream code. Copied into hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/ of a per-case
 * source copy. Uses the real FSReplicationPeerStorage (stock MAX_FILE_SIZE = 16 MiB) on the local file system.
 * One line per case on stdout: "ROW <section> ..." (read by analyze.py).
 */
package org.apache.hadoop.hbase.replication;

import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.client.replication.ReplicationPeerConfigUtil;
import org.apache.hadoop.hbase.testclassification.ReplicationTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ReplicationTests.TAG)
@Tag(SmallTests.TAG)
public class TestFSPeerStorageCapProbe {

  private static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  private static final com.sun.management.ThreadMXBean TMX =
    (com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean();
  private static final long M = 16L * 1024 * 1024;
  private static int seq = 0;

  @BeforeAll
  public static void setUp() {
    System.out.println("ENV java.version=" + System.getProperty("java.version") + " maxHeap="
      + Runtime.getRuntime().maxMemory() + " inputArgs="
      + ManagementFactory.getRuntimeMXBean().getInputArguments());
  }

  @AfterAll
  public static void tearDown() {
    UTIL.cleanupTestDir();
  }

  private static long alloc() {
    return TMX.getThreadAllocatedBytes(Thread.currentThread().getId());
  }

  private static void quiesce() {
    System.runFinalization();
    System.gc();
    System.runFinalization();
    System.gc();
  }

  /** A fresh root dir and a fresh storage instance per case, so one crafted dir cannot affect another case. */
  private static FSReplicationPeerStorage freshStorage(String tag, Path[] rootOut) throws IOException {
    Configuration conf = new Configuration(UTIL.getConfiguration());
    Path root = UTIL.getDataTestDir("peerroot-" + (seq++) + "-" + tag);
    CommonFSUtils.setRootDir(conf, root);
    FileSystem fs = FileSystem.get(conf);
    rootOut[0] = root;
    return new FSReplicationPeerStorage(fs, conf);
  }

  private static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    for (Throwable c = t; c != null; c = c.getCause()) {
      sb.append(c.getClass().getSimpleName()).append(": ").append(c.getMessage()).append(" | ");
    }
    return sb.toString();
  }

  private static ReplicationPeerConfig padded(int n) {
    StringBuilder sb = new StringBuilder(n);
    for (int i = 0; i < n; i++) {
      sb.append('a');
    }
    return ReplicationPeerConfig.newBuilder().setClusterKey("localhost:2181:/hbase")
      .putConfiguration("pad", sb.toString()).build();
  }

  private static void warmUp(FileSystem fs) throws Exception {
    for (int rep = 0; rep < 2; rep++) {
      Path[] root = new Path[1];
      FSReplicationPeerStorage s = freshStorage("warm", root);
      s.listPeerIds();
      s.addPeer("w1", padded(10), true);
      s.listPeerIds();
      s.getPeerConfig("w1");
      Path[] root2 = new Path[1];
      FSReplicationPeerStorage s2 = freshStorage("warmrej", root2);
      Path pd = new Path(new Path(root2[0], "peers"), "wr");
      fs.mkdirs(pd);
      try (FSDataOutputStream out = fs.create(new Path(pd, "peer_config-0"), true)) {
        out.writeInt((int) (M + 1));
      }
      try {
        s2.listPeerIds();
      } catch (ReplicationException e) {
        // expected
      }
    }
    quiesce();
    System.out.println("WARMUP done");
  }

  @Test
  public void testPeerStorageCap() throws Exception {
    FileSystem fs = FileSystem.get(UTIL.getConfiguration());
    warmUp(fs);
    List<String> failures = new ArrayList<>();

    // (a) crafted header-only peer files, real constant M = 16 MiB.
    long[] ls = { 16777215L, 16777217L, 1073741824L };
    for (long l : ls) {
      Path[] root = new Path[1];
      FSReplicationPeerStorage s = freshStorage("hdr", root);
      Path pd = new Path(new Path(root[0], "peers"), "p" + l);
      fs.mkdirs(pd);
      try (FSDataOutputStream out = fs.create(new Path(pd, "peer_config-0"), true)) {
        out.writeInt((int) l);
      }
      quiesce();
      String outcome;
      List<String> ids = null;
      Throwable err = null;
      long a0 = alloc();
      try {
        ids = s.listPeerIds();
      } catch (Throwable t) {
        err = t;
      }
      long delta = alloc() - a0;
      outcome = err == null ? "list=" + ids : "EXC " + chain(err);
      System.out.println("ROW PSHDR L=" + l + " delta=" + delta + " outcome=[" + outcome + "]");
      if (l <= M && (err != null || !ids.isEmpty())) {
        failures.add("PSHDR L=" + l + " expected [] got " + outcome);
      }
      if (l > M && (err == null || !outcome.contains("Cannot get the list of peers")
        || !outcome.contains("Invalid file length " + l + ","))) {
        failures.add("PSHDR L=" + l + " expected Cannot get the list of peers / Invalid file length, got "
          + outcome);
      }
    }

    // (b) a real peer whose serialized config D lies in [M-11, M]: write check passes, read check fails.
    int base = ReplicationPeerConfigUtil.toByteArray(padded(0)).length;
    int n = (int) (M - base - 32);
    int size = ReplicationPeerConfigUtil.toByteArray(padded(n)).length;
    // size grows by one byte per char once the varint widths are fixed; step to the middle of the window.
    n += (int) ((M - 6) - size);
    size = ReplicationPeerConfigUtil.toByteArray(padded(n)).length;
    while (size < M - 11) {
      n++;
      size = ReplicationPeerConfigUtil.toByteArray(padded(n)).length;
    }
    System.out.println("ROW PSBIG-SIZE base=" + base + " n=" + n + " D=" + size + " window=[" + (M - 11)
      + "," + M + "]");
    if (size < M - 11 || size > M) {
      failures.add("PSBIG D=" + size + " outside window");
    }
    Path[] root = new Path[1];
    FSReplicationPeerStorage s = freshStorage("big", root);
    String add;
    try {
      s.addPeer("big", padded(n), true);
      add = "ok";
    } catch (Throwable t) {
      add = "EXC " + chain(t);
    }
    Path pd = new Path(new Path(root[0], "peers"), "big");
    Path f0 = new Path(pd, "peer_config-0");
    Path f1 = new Path(pd, "peer_config-1");
    long len0 = fs.exists(f0) ? fs.getFileStatus(f0).getLen() : -1;
    long len1 = fs.exists(f1) ? fs.getFileStatus(f1).getLen() : -1;
    quiesce();
    String list;
    long a0 = alloc();
    try {
      list = "list=" + s.listPeerIds();
    } catch (Throwable t) {
      list = "EXC " + chain(t);
    }
    long delta = alloc() - a0;
    String get;
    try {
      get = "ok size=" + ReplicationPeerConfigUtil.toByteArray(s.getPeerConfig("big")).length;
    } catch (Throwable t) {
      get = "EXC " + chain(t);
    }
    System.out.println("ROW PSBIG D=" + size + " add=[" + add + "] len0=" + len0 + " len1=" + len1
      + " listDelta=" + delta + " list=[" + list + "] get=[" + get + "]");

    for (String f : failures) {
      System.out.println("FAIL " + f);
    }
    System.out.println("DONE failures=" + failures.size());
    assertTrue(failures.isEmpty(), String.valueOf(failures));
  }
}
