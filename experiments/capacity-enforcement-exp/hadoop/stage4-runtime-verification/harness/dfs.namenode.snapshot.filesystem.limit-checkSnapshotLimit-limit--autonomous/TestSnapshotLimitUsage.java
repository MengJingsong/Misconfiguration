package org.apache.hadoop.hdfs.server.namenode.snapshot;

import java.util.ArrayList;
import java.util.List;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.permission.FsPermission;
import org.apache.hadoop.hdfs.DFSConfigKeys;
import org.apache.hadoop.hdfs.DistributedFileSystem;
import org.apache.hadoop.hdfs.HdfsConfiguration;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.hdfs.protocol.SnapshotException;
import org.apache.hadoop.hdfs.server.namenode.FSDirectory;
import org.apache.hadoop.hdfs.server.namenode.INodeFile;
import org.junit.Test;

public class TestSnapshotLimitUsage {
  static final int DIRS = 4, FILES = 50, ROUNDS = 20, UNSET = -1;

  static final class Run {
    int ok, failed, maxNum, firstFailAttempt = -1; long fileDiffs; String firstMsg;
    final List<Integer> perRound = new ArrayList<>();
    @Override public String toString() {
      return "ok=" + ok + " failed=" + failed + " maxNumSnapshots=" + maxNum
          + " firstFailAttempt=" + firstFailAttempt + " fileDiffs=" + fileDiffs
          + " perRound=" + perRound + " firstMsg=" + firstMsg;
    }
  }

  static MiniDFSCluster start(int fsLimit, int dirLimit) throws Exception {
    Configuration conf = new HdfsConfiguration();
    if (fsLimit != UNSET) conf.setInt(DFSConfigKeys.DFS_NAMENODE_SNAPSHOT_FILESYSTEM_LIMIT, fsLimit);
    if (dirLimit != UNSET) conf.setInt(DFSConfigKeys.DFS_NAMENODE_SNAPSHOT_MAX_LIMIT, dirLimit);
    conf.setBoolean(DFSConfigKeys.DFS_NAMENODE_ENABLE_RETRY_CACHE_KEY, false);
    MiniDFSCluster c = new MiniDFSCluster.Builder(conf).numDataNodes(1).build();
    c.waitActive();
    DistributedFileSystem fs = c.getFileSystem();
    for (int d = 0; d < DIRS; d++) {
      Path dir = new Path("/t/d" + d);
      fs.mkdirs(dir);
      for (int f = 0; f < FILES; f++) fs.create(new Path(dir, "f" + f)).close();
      fs.allowSnapshot(dir);
    }
    return c;
  }

  static long fileDiffs(MiniDFSCluster c) throws Exception {
    FSDirectory fsd = c.getNamesystem().getFSDirectory();
    long n = 0;
    for (int d = 0; d < DIRS; d++)
      for (int f = 0; f < FILES; f++) {
        INodeFile file = fsd.getINode("/t/d" + d + "/f" + f).asFile();
        FileDiffList l = file.getDiffs();
        n += (l == null) ? 0 : l.asList().size();
      }
    return n;
  }

  static Run drive(MiniDFSCluster c, int rounds) throws Exception {
    DistributedFileSystem fs = c.getFileSystem();
    SnapshotManager sm = c.getNamesystem().getSnapshotManager();
    Run run = new Run();
    int attempt = 0;
    for (int r = 0; r < rounds; r++) {
      for (int d = 0; d < DIRS; d++) {
        attempt++;
        try {
          fs.createSnapshot(new Path("/t/d" + d), "s" + r);
          run.ok++;
        } catch (SnapshotException e) {
          run.failed++;
          if (run.firstMsg == null) { run.firstMsg = e.getMessage(); run.firstFailAttempt = attempt; }
        }
        run.maxNum = Math.max(run.maxNum, sm.getNumSnapshots());
      }
      FsPermission p = new FsPermission((short) (r % 2 == 0 ? 0600 : 0644));
      for (int d = 0; d < DIRS; d++)
        for (int f = 0; f < FILES; f++) fs.setPermission(new Path("/t/d" + d + "/f" + f), p);
      run.perRound.add(sm.getNumSnapshots());
    }
    run.fileDiffs = fileDiffs(c);
    return run;
  }

  @Test(timeout = 900000) public void t1FsLimit() throws Exception {
    MiniDFSCluster c = start(40, 40);
    try { System.out.println("RESULT T1 " + drive(c, ROUNDS)); } finally { c.shutdown(); }
  }

  @Test(timeout = 900000) public void t2Control() throws Exception {
    MiniDFSCluster c = start(UNSET, UNSET);
    try { System.out.println("RESULT T2 " + drive(c, ROUNDS)); } finally { c.shutdown(); }
  }

  @Test(timeout = 900000) public void t3PerDirLimit() throws Exception {
    MiniDFSCluster c = start(UNSET, 8);
    try { System.out.println("RESULT T3 " + drive(c, ROUNDS)); } finally { c.shutdown(); }
  }

  @Test(timeout = 900000) public void t4RestartLowered() throws Exception {
    MiniDFSCluster c = start(40, 40);
    try {
      System.out.println("RESULT T4-before " + drive(c, ROUNDS));
      c.getNameNode().getConf().setInt(DFSConfigKeys.DFS_NAMENODE_SNAPSHOT_FILESYSTEM_LIMIT, 20);
      c.getNameNode().getConf().setInt(DFSConfigKeys.DFS_NAMENODE_SNAPSHOT_MAX_LIMIT, 5);
      c.restartNameNodes();
      c.waitActive();
      SnapshotManager sm = c.getNamesystem().getSnapshotManager();
      String msg = "none";
      try { c.getFileSystem().createSnapshot(new Path("/t/d0"), "after"); }
      catch (SnapshotException e) { msg = e.getMessage(); }
      System.out.println("RESULT T4-after numSnapshots=" + sm.getNumSnapshots()
          + " fsLimitNow=" + 20 + " fileDiffs=" + fileDiffs(c) + " createMsg=" + msg);
    } finally { c.shutdown(); }
  }
}
