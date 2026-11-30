package org.apache.hadoop.hdfs.server.namenode;

import java.io.File;
import java.io.IOException;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hdfs.DFSConfigKeys;
import org.apache.hadoop.hdfs.DFSTestUtil;
import org.apache.hadoop.hdfs.DistributedFileSystem;
import org.apache.hadoop.hdfs.HdfsConfiguration;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.hdfs.protocol.HdfsConstants.SafeModeAction;
import org.apache.hadoop.hdfs.server.datanode.SimulatedFSDataset;
import org.junit.Test;

/**
 * Stage-4 unit tier (B2, amended 2026-11-25) for
 * dfs.namenode.max.objects-checkFsObjectLimit-maxFsObjects--autonomous.
 * M from -Dcap.max; base dir from -Do37.basedir. Logs only; no assertion stops a run.
 */
public class TestMaxObjectsCap {
  static final String MSG = "Exceeded the configured number of objects";
  static final long M = Long.getLong("cap.max", -1L);
  static final String BASE = System.getProperty("o37.basedir", "target/o37");

  private MiniDFSCluster cluster;
  private FSNamesystem fsn;
  private DistributedFileSystem fs;
  private long refused;
  private String firstRefusal;

  private Configuration conf() {
    Configuration conf = new HdfsConfiguration();
    conf.setLong(DFSConfigKeys.DFS_NAMENODE_MAX_OBJECTS_KEY, M);
    conf.setLong(DFSConfigKeys.DFS_BLOCK_SIZE_KEY, 1024);
    conf.setLong(DFSConfigKeys.DFS_NAMENODE_MIN_BLOCK_SIZE_KEY, 1024);
    // Runbook defect 1 fix (2026-11-25): client completeFile retry delay, timing only.
    conf.setLong("dfs.client.block.write.locateFollowingBlock.initial.delay.ms", 10);
    conf.setInt("dfs.client.block.write.locateFollowingBlock.retries", 10);
    SimulatedFSDataset.setFactory(conf);
    return conf;
  }

  private void start(String sub) throws IOException {
    if (M < 0) {
      throw new IllegalStateException("cap.max not set");
    }
    File dir = new File(BASE, sub);
    cluster = new MiniDFSCluster.Builder(conf(), dir).numDataNodes(1).build();
    cluster.waitActive();
    fsn = cluster.getNamesystem();
    fs = cluster.getFileSystem();
    refused = 0;
    firstRefusal = "";
    System.out.println("SETUP," + sub + "," + M + ",getMaxObjects=" + fsn.getMaxObjects()
        + ",basedir=" + dir + ",blocksize=" + fs.getDefaultBlockSize(new Path("/"))
        + ",maxHeap=" + Runtime.getRuntime().maxMemory()
        + ",T0=" + total());
  }

  private void stop() {
    if (cluster != null) {
      cluster.shutdown();
      cluster = null;
    }
  }

  private long total() {
    return fsn.dir.totalInodes() + fsn.getBlocksTotal();
  }

  private void csv(String sub, long i, boolean ok) {
    long in = fsn.dir.totalInodes();
    long bl = fsn.getBlocksTotal();
    System.out.println("CSV," + sub + "," + M + "," + i + "," + in + "," + bl + "," + (in + bl)
        + "," + ok + "," + refused);
  }

  private void heap(String sub, String when) {
    for (int k = 0; k < 3; k++) {
      System.gc();
    }
    Runtime r = Runtime.getRuntime();
    System.out.println("HEAP," + sub + "," + M + "," + when + "," + (r.totalMemory() - r.freeMemory()));
  }

  interface IOOp {
    void run() throws IOException;
  }

  /** @return true if accepted; false if refused by the cap; rethrows any other IOException. */
  private boolean attempt(String sub, long i, IOOp op) throws IOException {
    try {
      op.run();
      csv(sub, i, true);
      return true;
    } catch (IOException e) {
      String m = String.valueOf(e.getMessage());
      if (m.contains(MSG)) {
        refused++;
        if (firstRefusal.isEmpty()) {
          firstRefusal = m.split("\n")[0];
          System.out.println("FIRSTREFUSAL," + sub + "," + M + "," + i + "," + firstRefusal);
        }
        csv(sub, i, false);
        return false;
      }
      System.out.println("OTHERERROR," + sub + "," + M + "," + i + "," + m.split("\n")[0]);
      throw e;
    }
  }

  private void result(String sub, long ok, long attempts) {
    System.out.println("RESULT," + sub + "," + M + ",attempts=" + attempts + ",ok=" + ok
        + ",refused=" + refused + ",inodes=" + fsn.dir.totalInodes() + ",blocks="
        + fsn.getBlocksTotal() + ",T=" + total() + ",getMaxObjects=" + fsn.getMaxObjects()
        + ",firstRefusal=" + firstRefusal);
  }

  @Test
  public void inodesOnly() throws IOException {
    String sub = "inodesOnly";
    start(sub);
    try {
      heap(sub, "start");
      fs.mkdirs(new Path("/w"));
      csv(sub, -1, true);
      long attempts = M == 0 ? 10000 : 2 * M;
      long ok = 0;
      for (long i = 0; i < attempts; i++) {
        final Path p = new Path("/w/f" + i);
        if (attempt(sub, i, () -> fs.create(p, (short) 1).close())) {
          ok++;
        }
      }
      result(sub, ok, attempts);
      heap(sub, "end");
    } finally {
      stop();
    }
  }

  @Test
  public void inodesAndBlocks() throws IOException {
    String sub = "inodesAndBlocks";
    start(sub);
    try {
      heap(sub, "start");
      fs.mkdirs(new Path("/b"));
      csv(sub, -1, true);
      long attempts = M == 0 ? 10000 : M;
      long ok = 0;
      for (long i = 0; i < attempts; i++) {
        final Path p = new Path("/b/f" + i);
        if (attempt(sub, i, () -> DFSTestUtil.createFile(fs, p, 1024, (short) 1, 0xDEADBEEFL))) {
          ok++;
        }
      }
      result(sub, ok, attempts);
      heap(sub, "end");
    } finally {
      stop();
    }
  }

  @Test
  public void mkdirOvershoot() throws IOException {
    if (M == 0) {
      System.out.println("SKIP,mkdirOvershoot,0");
      return;
    }
    String sub = "mkdirOvershoot";
    start(sub);
    try {
      fs.mkdirs(new Path("/w"));
      long i = 0;
      while (total() < M - 1) {
        final Path p = new Path("/w/f" + i);
        if (!attempt(sub, i, () -> fs.create(p, (short) 1).close())) {
          break;
        }
        i++;
      }
      System.out.println("FILLED,mkdirOvershoot," + M + ",files=" + i + ",T=" + total());
      StringBuilder deep = new StringBuilder("/deep");
      for (int d = 1; d <= 50; d++) {
        deep.append("/d").append(d);
      }
      final Path dp = new Path(deep.toString());
      long before = total();
      boolean okDeep = attempt(sub, -2, () -> {
        if (!fs.mkdirs(dp)) {
          throw new IOException("mkdirs returned false");
        }
      });
      System.out.println("DEEP,mkdirOvershoot," + M + ",ok=" + okDeep + ",Tbefore=" + before
          + ",Tafter=" + total() + ",overshoot=" + (total() - M));
      boolean okAfter = attempt(sub, -3, () -> fs.create(new Path("/w/after"), (short) 1).close());
      System.out.println("AFTER,mkdirOvershoot," + M + ",ok=" + okAfter + ",T=" + total());
      result(sub, i, i);
    } finally {
      stop();
    }
  }

  @Test
  public void reloadBypass() throws Exception {
    if (M == 0) {
      System.out.println("SKIP,reloadBypass,0");
      return;
    }
    String sub = "reloadBypass";
    start(sub);
    try {
      fs.mkdirs(new Path("/w"));
      long i = 0;
      while (total() < M) {
        final Path p = new Path("/w/f" + i);
        if (!attempt(sub, i, () -> fs.create(p, (short) 1).close())) {
          break;
        }
        i++;
      }
      System.out.println("FILLED,reloadBypass," + M + ",files=" + i + ",T=" + total()
          + ",getMaxObjects=" + fsn.getMaxObjects());
      cluster.getConfiguration(0).setLong(DFSConfigKeys.DFS_NAMENODE_MAX_OBJECTS_KEY, M / 2);
      cluster.restartNameNode(true);
      fsn = cluster.getNamesystem();
      fs = cluster.getFileSystem();
      long t0 = System.currentTimeMillis();
      while (fs.setSafeMode(SafeModeAction.SAFEMODE_GET)
          && System.currentTimeMillis() - t0 < 120000) {
        Thread.sleep(500);
      }
      System.out.println("RESTARTED,reloadBypass," + M + ",safemode="
          + fs.setSafeMode(SafeModeAction.SAFEMODE_GET) + ",waitedMs="
          + (System.currentTimeMillis() - t0) + ",getMaxObjects=" + fsn.getMaxObjects()
          + ",inodes=" + fsn.dir.totalInodes() + ",blocks=" + fsn.getBlocksTotal()
          + ",T=" + total());
      refused = 0;
      firstRefusal = "";
      boolean okX = attempt(sub, -4, () -> fs.create(new Path("/w/x"), (short) 1).close());
      System.out.println("AFTERRELOAD,reloadBypass," + M + ",ok=" + okX + ",T=" + total());
      result(sub, i, i);
    } finally {
      stop();
    }
  }
}
