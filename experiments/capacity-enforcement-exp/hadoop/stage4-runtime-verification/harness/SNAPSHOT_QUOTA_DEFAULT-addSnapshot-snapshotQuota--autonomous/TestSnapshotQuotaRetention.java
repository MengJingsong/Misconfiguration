package org.apache.hadoop.hdfs.server.namenode.snapshot;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.apache.commons.io.FileUtils;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.ContentSummary;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hdfs.DFSConfigKeys;
import org.apache.hadoop.hdfs.DFSTestUtil;
import org.apache.hadoop.hdfs.DistributedFileSystem;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.hdfs.protocol.HdfsConstants;
import org.apache.hadoop.hdfs.protocol.SnapshottableDirectoryStatus;
import org.apache.hadoop.hdfs.server.namenode.FSNamesystem;
import org.junit.After;
import org.junit.Assert;
import org.junit.Before;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runners.MethodSorters;

/**
 * Stage-4 harness, order 39 (SNAPSHOT_QUOTA_DEFAULT, DirectorySnapshottableFeature.java:188).
 * T1 count to the cap, T2 retained bytes over (q, S) with controls, T3 retained inodes over N with C2.
 * Every reading is one line starting with "READING". Predictions are checked at the end of each
 * method (all readings are logged first).
 */
@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class TestSnapshotQuotaRetention {
  static final long MIB = 1024L * 1024L;
  static final String JCMD = "/usr/lib/jvm/java-8-openjdk-amd64/bin/jcmd";
  static final String[] HCLASSES = {
      "org.apache.hadoop.hdfs.server.namenode.snapshot.Snapshot",
      "org.apache.hadoop.hdfs.server.namenode.snapshot.Snapshot$Root",
      "org.apache.hadoop.hdfs.server.namenode.INodeFile",
      "org.apache.hadoop.hdfs.server.blockmanagement.BlockInfoContiguous",
      "org.apache.hadoop.hdfs.server.namenode.snapshot.DirectoryWithSnapshotFeature$DirectoryDiff"};

  private MiniDFSCluster cluster;
  private DistributedFileSystem hdfs;
  private FSNamesystem fsn;
  private final List<String> failures = new ArrayList<>();

  static void log(String s) {
    System.out.println("READING " + s);
    System.out.flush();
  }

  void expect(boolean ok, String what) {
    log("CHECK " + (ok ? "ok " : "FAIL ") + what);
    if (!ok) {
      failures.add(what);
    }
  }

  @Before
  public void setUp() throws Exception {
    Configuration conf = new Configuration();
    conf.setInt(DFSConfigKeys.DFS_REPLICATION_KEY, 1);
    conf.setLong(DFSConfigKeys.DFS_BLOCK_SIZE_KEY, MIB);
    conf.setInt(DFSConfigKeys.DFS_NAMENODE_SNAPSHOT_MAX_LIMIT, 200000);
    conf.setInt(DFSConfigKeys.DFS_NAMENODE_SNAPSHOT_FILESYSTEM_LIMIT, 200000);
    conf.setBoolean(DFSConfigKeys.DFS_NAMENODE_SNAPSHOT_CAPTURE_OPENFILES, false);
    conf.setLong(DFSConfigKeys.DFS_HEARTBEAT_INTERVAL_KEY, 1);
    conf.setInt(DFSConfigKeys.DFS_NAMENODE_REDUNDANCY_INTERVAL_SECONDS_KEY, 1);
    cluster = new MiniDFSCluster.Builder(conf).numDataNodes(1).build();
    cluster.waitActive();
    hdfs = cluster.getFileSystem();
    fsn = cluster.getNamesystem();
    log("setup pid=" + pid() + " maxHeap=" + Runtime.getRuntime().maxMemory()
        + " SNAPSHOT_QUOTA_DEFAULT=" + DirectorySnapshottableFeature.SNAPSHOT_QUOTA_DEFAULT);
  }

  @After
  public void tearDown() {
    if (cluster != null) {
      cluster.shutdown();
      cluster = null;
    }
  }

  static String pid() {
    return ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
  }

  void setQ(Path dir, int q) throws Exception {
    fsn.writeLock();
    try {
      fsn.getFSDirectory().getINode4Write(dir.toString()).asDirectory().setSnapshotQuota(q);
    } finally {
      fsn.writeUnlock();
    }
  }

  DirectorySnapshottableFeature sf(Path dir) throws Exception {
    return fsn.getFSDirectory().getINode(dir.toString()).asDirectory()
        .getDirectorySnapshottableFeature();
  }

  int listingQuota(Path dir) throws IOException {
    SnapshottableDirectoryStatus[] l = hdfs.getSnapshottableDirListing();
    if (l != null) {
      for (SnapshottableDirectoryStatus s : l) {
        if (s.getFullPath().toUri().getPath().equals(dir.toString())) {
          return s.getSnapshotQuota();
        }
      }
    }
    return -1;
  }

  /** Histogram instance counts (forces a full GC). */
  static Map<String, Long> histo() throws IOException, InterruptedException {
    Map<String, Long> m = new HashMap<>();
    for (String c : HCLASSES) {
      m.put(c, 0L);
    }
    Process p = new ProcessBuilder(JCMD, pid(), "GC.class_histogram").redirectErrorStream(true).start();
    try (BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()))) {
      String line;
      while ((line = r.readLine()) != null) {
        String[] f = line.trim().split("\\s+");
        if (f.length >= 4 && m.containsKey(f[3])) {
          m.put(f[3], Long.parseLong(f[1]));
        }
      }
    }
    p.waitFor();
    return m;
  }

  static String hs(Map<String, Long> m) {
    return "Snapshot=" + m.get(HCLASSES[0]) + " SnapshotRoot=" + m.get(HCLASSES[1])
        + " INodeFile=" + m.get(HCLASSES[2]) + " BlockInfoContiguous=" + m.get(HCLASSES[3])
        + " DirectoryDiff=" + m.get(HCLASSES[4]);
  }

  /** DataNode storage, retried while the DataNode deletes files under the walk. */
  long[] dn() throws InterruptedException {
    for (int i = 0; ; i++) {
      try {
        return dnOnce();
      } catch (RuntimeException e) {
        if (i >= 50) {
          throw e;
        }
        Thread.sleep(100);
      }
    }
  }

  /** DataNode storage: [blk data files, total bytes of all files]. */
  long[] dnOnce() {
    long files = 0;
    long bytes = 0;
    for (int d = 0; d < 2; d++) {
      File s = cluster.getInstanceStorageDir(0, d);
      if (!s.exists()) {
        continue;
      }
      bytes += FileUtils.sizeOfDirectory(s);
      for (File f : FileUtils.listFiles(s, null, true)) {
        String n = f.getName();
        if (n.startsWith("blk_") && !n.endsWith(".meta")) {
          files++;
        }
      }
    }
    return new long[] {files, bytes};
  }

  /** S4-A2: settled when blk file count == BlocksTotal and two readings 500 ms apart agree. */
  String settle() throws Exception {
    long[] prev = null;
    long t0 = System.currentTimeMillis();
    while (System.currentTimeMillis() - t0 < 60000) {
      cluster.triggerHeartbeats();
      long bt = fsn.getBlocksTotal();
      long[] cur = dn();
      if (cur[0] == bt && prev != null && prev[0] == cur[0] && prev[1] == cur[1]) {
        return "settled";
      }
      prev = cur;
      Thread.sleep(500);
    }
    return "UNSETTLED";
  }

  String state(Path dir) throws Exception {
    String st = settle();
    long[] d = dn();
    long qsc = hdfs.getQuotaUsage(dir).getSpaceConsumed();
    ContentSummary cs = hdfs.getContentSummary(dir);
    return "spaceConsumed=" + qsc + " csSpaceConsumed=" + cs.getSpaceConsumed()
        + " csSnapshotSpaceConsumed=" + cs.getSnapshotSpaceConsumed()
        + " blocksTotal=" + fsn.getBlocksTotal() + " filesTotal=" + fsn.getFilesTotal()
        + " dnBlkFiles=" + d[0] + " dnBytes=" + d[1] + " " + st;
  }

  // ---------------------------------------------------------------- T1
  @Test(timeout = 3000000)
  public void testQuotaCount() throws Exception {
    for (int q : new int[] {4, 16, 65536}) {
      Path dir = new Path("/t1_" + q);
      hdfs.mkdirs(dir);
      DFSTestUtil.createFile(hdfs, new Path(dir, "one"), 1, (short) 1, 1L);
      hdfs.allowSnapshot(dir);
      if (q != DirectorySnapshottableFeature.SNAPSHOT_QUOTA_DEFAULT) {
        setQ(dir, q);
      }
      int qr = sf(dir).getSnapshotQuota();
      int ql = listingQuota(dir);
      log("T1 q=" + q + " quotaReadBack=" + qr + " listingQuota=" + ql);
      expect(qr == q && ql == q, "T1 q=" + q + " quota read back " + qr + "/" + ql);
      Map<String, Long> h0 = histo();
      long t0 = System.currentTimeMillis();
      int accepted = 0;
      String msg = null;
      String cls = null;
      for (int i = 1; i <= q + 5; i++) {
        try {
          hdfs.createSnapshot(dir, String.format("s%06d", i));
          accepted++;
          if (accepted % 8192 == 0) {
            log("T1 progress q=" + q + " accepted=" + accepted + " ms=" + (System.currentTimeMillis() - t0));
          }
        } catch (IOException e) {
          msg = e.getMessage();
          cls = e.getClass().getName();
          break;
        }
      }
      long ms = System.currentTimeMillis() - t0;
      int n = sf(dir).getNumSnapshots();
      Map<String, Long> h1 = histo();
      long dS = h1.get(HCLASSES[0]) - h0.get(HCLASSES[0]);
      long dR = h1.get(HCLASSES[1]) - h0.get(HCLASSES[1]);
      long dD = h1.get(HCLASSES[4]) - h0.get(HCLASSES[4]);
      log("T1 q=" + q + " accepted=" + accepted + " n=" + n + " ms=" + ms + " exception=" + cls
          + " message=[" + msg + "] dSnapshot=" + dS + " dSnapshotRoot=" + dR + " dDirectoryDiff=" + dD
          + " | before " + hs(h0) + " | after " + hs(h1));
      expect(accepted == q && n == q, "T1 q=" + q + " accepted " + accepted + " n " + n);
      String want = "Failed to add snapshot: there are already " + q
          + " snapshot(s) and the snapshot quota is " + q;
      expect(msg != null && msg.contains(want), "T1 q=" + q + " refusal message from line 188");
      expect(dS == q && dR == q, "T1 q=" + q + " Snapshot/Snapshot$Root delta " + dS + "/" + dR);
    }
    Assert.assertTrue("failures: " + failures, failures.isEmpty());
  }

  // ---------------------------------------------------------------- T2
  @Test(timeout = 3000000)
  public void testRetainedBytes() throws Exception {
    int[][] arms = {{4, 1}, {4, 8}, {16, 1}};
    for (int[] a : arms) {
      int q = a[0];
      long s = a[1] * MIB;
      Path dir = new Path("/t2_" + q + "_" + a[1]);
      hdfs.mkdirs(dir);
      hdfs.allowSnapshot(dir);
      setQ(dir, q);
      log("T2 q=" + q + " S=" + s + " quotaReadBack=" + sf(dir).getSnapshotQuota()
          + " listingQuota=" + listingQuota(dir));
      log("T2 q=" + q + " S=" + s + " round=0 " + state(dir));
      for (int r = 1; r <= q + 2; r++) {
        for (int k = 1; k <= 4; k++) {
          DFSTestUtil.createFile(hdfs, new Path(dir, "f_" + r + "_" + k), s, (short) 1, r * 100L + k);
        }
        String snap;
        try {
          hdfs.createSnapshot(dir, "s" + r);
          snap = "ok";
        } catch (IOException e) {
          snap = "refused " + e.getClass().getSimpleName() + " [" + e.getMessage() + "]";
        }
        for (int k = 1; k <= 4; k++) {
          hdfs.delete(new Path(dir, "f_" + r + "_" + k), false);
        }
        log("T2 q=" + q + " S=" + s + " round=" + r + " snapshot=" + snap + " n="
            + sf(dir).getNumSnapshots() + " " + state(dir));
      }
      log("T2 q=" + q + " S=" + s + " histoAtPlateau " + hs(histo()));
      // Release control.
      for (int i = 1; i <= q; i++) {
        hdfs.deleteSnapshot(dir, "s" + i);
      }
      log("T2rel q=" + q + " S=" + s + " n=" + sf(dir).getNumSnapshots() + " " + state(dir));
      log("T2rel q=" + q + " S=" + s + " histoAfterRelease " + hs(histo()));
    }

    // No-snapshot control.
    Path plain = new Path("/t2_plain");
    hdfs.mkdirs(plain);
    log("T2plain S=" + 8 * MIB + " round=0 " + state(plain));
    for (int r = 1; r <= 6; r++) {
      for (int k = 1; k <= 4; k++) {
        DFSTestUtil.createFile(hdfs, new Path(plain, "f_" + r + "_" + k), 8 * MIB, (short) 1, r * 100L + k);
      }
      for (int k = 1; k <= 4; k++) {
        hdfs.delete(new Path(plain, "f_" + r + "_" + k), false);
      }
      log("T2plain S=" + 8 * MIB + " round=" + r + " " + state(plain));
    }

    // C1 positive control: storage-space quota 40 MiB, q=4, S=8 MiB.
    Path ctl = new Path("/t2_ctrl");
    hdfs.mkdirs(ctl);
    hdfs.allowSnapshot(ctl);
    setQ(ctl, 4);
    hdfs.setQuota(ctl, HdfsConstants.QUOTA_DONT_SET, 40L * MIB);
    log("C1 round=0 quotaReadBack=" + sf(ctl).getSnapshotQuota() + " " + state(ctl));
    for (int r = 1; r <= 6; r++) {
      String writes = "";
      int made = 0;
      for (int k = 1; k <= 4; k++) {
        try {
          DFSTestUtil.createFile(hdfs, new Path(ctl, "f_" + r + "_" + k), 8 * MIB, (short) 1, r * 100L + k);
          made++;
        } catch (Exception e) {
          // DFSTestUtil.createFile can surface the quota error as IllegalArgumentException
          // ("Self-suppression not permitted") with the DSQuotaExceededException as its cause.
          Throwable c = e;
          while (c.getCause() != null && !(c instanceof org.apache.hadoop.hdfs.protocol.QuotaExceededException)) {
            c = c.getCause();
          }
          e = (c instanceof Exception) ? (Exception) c : e;
          writes = "file" + k + "Failed " + e.getClass().getSimpleName() + " ["
              + String.valueOf(e.getMessage()).split("\n")[0] + "]";
          break;
        }
      }
      String snap;
      try {
        hdfs.createSnapshot(ctl, "s" + r);
        snap = "ok";
      } catch (IOException e) {
        snap = "refused " + e.getClass().getSimpleName() + " [" + e.getMessage() + "]";
      }
      for (int k = 1; k <= 4; k++) {
        Path p = new Path(ctl, "f_" + r + "_" + k);
        if (hdfs.exists(p)) {
          hdfs.delete(p, false);
        }
      }
      log("C1 round=" + r + " filesWritten=" + made + " " + writes + " snapshot=" + snap + " n="
          + sf(ctl).getNumSnapshots() + " " + state(ctl));
    }
    Assert.assertTrue("failures: " + failures, failures.isEmpty());
  }

  // ---------------------------------------------------------------- T3
  @Test(timeout = 3000000)
  public void testRetainedInodes() throws Exception {
    for (int nFiles : new int[] {1000, 10000}) {
      Path dir = new Path("/t3_" + nFiles);
      hdfs.mkdirs(dir);
      hdfs.allowSnapshot(dir);
      setQ(dir, 4);
      long base = fsn.getFilesTotal();
      Path sub = new Path(dir, "sub");
      hdfs.mkdirs(sub);
      for (int i = 0; i < nFiles; i++) {
        hdfs.create(new Path(sub, "f" + i)).close();
      }
      long created = fsn.getFilesTotal();
      Map<String, Long> h0 = histo();
      hdfs.createSnapshot(dir, "s1");
      boolean del = hdfs.delete(sub, true);
      long after = fsn.getFilesTotal();
      Map<String, Long> h1 = histo();
      log("T3 N=" + nFiles + " q=" + sf(dir).getSnapshotQuota() + " n=" + sf(dir).getNumSnapshots()
          + " base=" + base + " afterCreate=" + created + " afterDelete=" + after + " deleteRc=" + del
          + " dFilesTotal=" + (after - base) + " exists(sub)=" + hdfs.exists(sub)
          + " | beforeSnapshot " + hs(h0) + " | afterDelete " + hs(h1));
      expect(Math.abs((after - base) - (nFiles + 1)) <= 5, "T3 N=" + nFiles + " dFilesTotal " + (after - base));
    }
    // C2: namespace quota 502 (dir + sub + 500 files).
    Path ctl = new Path("/t3_ctrl");
    long base = fsn.getFilesTotal();
    hdfs.mkdirs(ctl);
    hdfs.allowSnapshot(ctl);
    setQ(ctl, 4);
    hdfs.setQuota(ctl, 502, HdfsConstants.QUOTA_DONT_SET);
    Path sub = new Path(ctl, "sub");
    hdfs.mkdirs(sub);
    int made = 0;
    String refusal = null;
    for (int i = 0; i < 1000; i++) {
      try {
        hdfs.create(new Path(sub, "f" + i)).close();
        made++;
      } catch (IOException e) {
        refusal = e.getClass().getSimpleName() + " [" + String.valueOf(e.getMessage()).split("\n")[0] + "]";
        break;
      }
    }
    long created = fsn.getFilesTotal();
    hdfs.createSnapshot(ctl, "s1");
    hdfs.delete(sub, true);
    long after = fsn.getFilesTotal();
    log("C2 made=" + made + " refusal=" + refusal + " base=" + base + " afterCreate=" + created
        + " afterDelete=" + after + " dFilesTotal=" + (after - base));
    Assert.assertTrue("failures: " + failures, failures.isEmpty());
  }
}
