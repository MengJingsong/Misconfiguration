/*
 * Stage-4 harness, case FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize-2--autonomous (order 19).
 * B2 unit tier, TestFSPeerStorageCapProbe (B2b/B2c/B2d as amended by A1-A3). Not upstream code.
 * Placed in hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/ of the per-case
 * source copy. It asserts nothing: every reading is printed as one PEER line, judged by
 * check-unit.py (A5). Test data is NOT cleaned up (B2e step 5).
 */
package org.apache.hadoop.hbase.replication;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.apache.hadoop.fs.FSDataInputStream;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseCommonTestingUtility;
import org.apache.hadoop.hbase.client.replication.ReplicationPeerConfigUtil;
import org.apache.hadoop.hbase.testclassification.ReplicationTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ReplicationTests.TAG)
@Tag(SmallTests.TAG)
public class TestFSPeerStorageCapProbe {

  private static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  private static FileSystem FS;
  private static FSReplicationPeerStorage STORAGE;

  @BeforeAll
  public static void setUp() throws Exception {
    Path root = UTIL.getDataTestDir("cap");
    CommonFSUtils.setRootDir(UTIL.getConfiguration(), root);
    FS = FileSystem.get(UTIL.getConfiguration());
    STORAGE = new FSReplicationPeerStorage(FS, UTIL.getConfiguration());
    System.out.println("PEER-ENV\tmaxHeap=" + Runtime.getRuntime().maxMemory() + "\tfs="
      + FS.getClass().getName() + "\troot=" + root);
  }

  static ReplicationPeerConfig cfg(int v) {
    char[] cs = new char[v];
    Arrays.fill(cs, 'x');
    return ReplicationPeerConfig.newBuilder().setClusterKey("localhost:2181:/dummy")
      .putConfiguration("pad", new String(cs)).build();
  }

  /** B2c: start from v = target, set v += target - len and repeat until len == target. */
  static ReplicationPeerConfig sized(int target, int[] vOut, int[] lOut) {
    int v = target;
    ReplicationPeerConfig c = null;
    int len = -1;
    for (int i = 0; i < 10; i++) {
      c = cfg(v);
      len = ReplicationPeerConfigUtil.toByteArray(c).length;
      if (len == target) {
        break;
      }
      v += target - len;
    }
    vOut[0] = v;
    lOut[0] = len;
    return c;
  }

  static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    int depth = 0;
    for (Throwable x = t; x != null && depth < 8; x = x.getCause(), depth++) {
      String m = String.valueOf(x.getMessage());
      if (m.length() > 300) {
        m = m.substring(0, 300) + "...(" + m.length() + " chars)";
      }
      sb.append(x.getClass().getSimpleName()).append(':').append(m).append(" <- ");
    }
    return sb.toString().replace('\t', ' ').replace('\n', ' ');
  }

  static String dirStats(String id) throws IOException {
    Path dir = STORAGE.getPeerDir(id);
    List<String> names = new ArrayList<>();
    long maxRotate = -1, protoLen = -1;
    int rotate = 0;
    if (FS.exists(dir)) {
      for (FileStatus st : FS.listStatus(dir)) {
        String name = st.getPath().getName();
        names.add(name + "=" + st.getLen());
        if (name.startsWith("peer_config-")) {
          rotate++;
          if (st.getLen() > maxRotate) {
            maxRotate = st.getLen();
            try (FSDataInputStream in = FS.open(st.getPath())) {
              protoLen = in.readInt();
            }
          }
        }
      }
    } else {
      names.add("<no peer dir>");
    }
    List<String> raw = new ArrayList<>();
    File[] rawFiles = new File(FS.makeQualified(dir).toUri().getPath()).listFiles();
    if (rawFiles != null) {
      Arrays.sort(rawFiles);
      for (File f : rawFiles) {
        raw.add(f.getName() + "=" + f.length());
      }
    }
    return "rotateFiles=" + rotate + "\tmaxRotate=" + maxRotate + "\tprotoLen=" + protoLen
      + "\tfiles=" + String.join(",", names) + "\traw=" + String.join(",", raw);
  }

  static void add(String id, String label, int target) throws IOException {
    int[] v = new int[1];
    int[] l = new int[1];
    ReplicationPeerConfig c = sized(target, v, l);
    String res;
    try {
      STORAGE.addPeer(id, c, false);
      res = "ok";
    } catch (ReplicationException e) {
      res = chain(e);
    }
    System.out.println("PEER\top=add\tid=" + id + "\tlabel=" + label + "\ttarget=" + target
      + "\tv=" + v[0] + "\tL=" + l[0] + "\tresult=" + res + "\t" + dirStats(id));
  }

  @Test
  public void testPeerStorageCapProbe() throws IOException {
    String[] labels = { "S1", "S2", "S3", "S4", "S5" };
    int[] targets = { 1048576, 16776192, 16778240, 33554432, 16777210 };
    for (int i = 0; i < 5; i++) {
      add(String.valueOf(i + 1), labels[i], targets[i]);
    }
    // over-limit update of an existing peer (B2c)
    int[] v = new int[1];
    int[] l = new int[1];
    ReplicationPeerConfig s3 = sized(16778240, v, l);
    String res;
    try {
      STORAGE.updatePeerConfig("1", s3);
      res = "ok";
    } catch (ReplicationException e) {
      res = chain(e);
    }
    s3 = null;
    System.out.println("PEER\top=update\tid=1\tlabel=S3\ttarget=16778240\tv=" + v[0] + "\tL="
      + l[0] + "\tresult=" + res + "\t" + dirStats("1"));
    try {
      System.out.println("PEER\top=list\tresult=ok ids=" + STORAGE.listPeerIds());
    } catch (ReplicationException e) {
      System.out.println("PEER\top=list\tresult=" + chain(e));
    }
    for (int i = 1; i <= 5; i++) {
      String id = String.valueOf(i);
      String get;
      try {
        ReplicationPeerConfig back = STORAGE.getPeerConfig(id);
        get = "ok padLen=" + back.getConfiguration().get("pad").length() + " L="
          + ReplicationPeerConfigUtil.toByteArray(back).length;
      } catch (ReplicationException e) {
        get = chain(e);
      }
      System.out.println("PEER\top=get\tid=" + id + "\tresult=" + get + "\t" + dirStats(id));
    }
    System.out.println("PEER-DONE");
  }
}
