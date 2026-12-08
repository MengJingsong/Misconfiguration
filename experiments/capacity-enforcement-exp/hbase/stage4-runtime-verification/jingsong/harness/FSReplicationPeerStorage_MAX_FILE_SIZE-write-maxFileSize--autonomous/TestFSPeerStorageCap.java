/*
 * Stage-4 harness, case FSReplicationPeerStorage_MAX_FILE_SIZE-write-maxFileSize--autonomous (order 17).
 * B2 unit tier, TestFSPeerStorageCap (B2c + amendments A2-A4). Not upstream code.
 * Placed in hbase-replication/src/test/java/org/apache/hadoop/hbase/replication/ of a per-case
 * source copy. It asserts nothing: every reading is printed as one PEER line, judged by check-unit.py.
 */
package org.apache.hadoop.hbase.replication;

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
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(ReplicationTests.TAG)
@Tag(SmallTests.TAG)
public class TestFSPeerStorageCap {

  private static final HBaseCommonTestingUtility UTIL = new HBaseCommonTestingUtility();
  private static FileSystem FS;
  private static FSReplicationPeerStorage STORAGE;

  @BeforeAll
  public static void setUp() throws Exception {
    Path root = UTIL.getDataTestDir("peers-cap");
    CommonFSUtils.setRootDir(UTIL.getConfiguration(), root);
    FS = FileSystem.get(UTIL.getConfiguration());
    STORAGE = new FSReplicationPeerStorage(FS, UTIL.getConfiguration());
    System.out.println("PEER-ENV\tmaxHeap=" + Runtime.getRuntime().maxMemory() + "\tfs="
      + FS.getClass().getName() + "\troot=" + root);
  }

  @AfterAll
  public static void tearDown() throws IOException {
    UTIL.cleanupTestDir();
  }

  static ReplicationPeerConfig cfg(int n) {
    char[] cs = new char[n];
    Arrays.fill(cs, 'x');
    return ReplicationPeerConfig.newBuilder().setClusterKey("127.0.0.1:2181:/nopeer")
      .putConfiguration("pad", new String(cs)).build();
  }

  /** Iterate n until toByteArray(cfg).length == target (B2c). */
  static ReplicationPeerConfig sized(int target, int[] nOut, int[] lOut) {
    int n = Math.max(0, target - 64);
    ReplicationPeerConfig c = null;
    int len = -1;
    for (int i = 0; i < 20; i++) {
      c = cfg(n);
      len = ReplicationPeerConfigUtil.toByteArray(c).length;
      if (len == target) {
        break;
      }
      n += target - len;
    }
    nOut[0] = n;
    lOut[0] = len;
    return c;
  }

  static String chain(Throwable t) {
    StringBuilder sb = new StringBuilder();
    for (Throwable x = t; x != null; x = x.getCause()) {
      String m = String.valueOf(x.getMessage());
      if (m.length() > 300) {
        m = m.substring(0, 300) + "...(" + m.length() + ")";
      }
      sb.append(x.getClass().getSimpleName()).append(':').append(m).append(" <- ");
      if (x.getCause() == x) {
        break;
      }
    }
    return sb.toString().replace('\t', ' ').replace('\n', ' ');
  }

  static String dirStats(Path dir) throws IOException {
    List<String> names = new ArrayList<>();
    int rotate = 0;
    long rotateBytes = 0, maxRotate = -1, protoLen = -1;
    if (FS.exists(dir)) {
      for (FileStatus st : FS.listStatus(dir)) {
        String name = st.getPath().getName();
        names.add(name + "=" + st.getLen());
        if (name.startsWith("peer_config-")) {
          rotate++;
          rotateBytes += st.getLen();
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
    return "rotateFiles=" + rotate + "\tmaxRotate=" + maxRotate + "\trotateBytes=" + rotateBytes
      + "\tprotoLen=" + protoLen + "\tfiles=" + String.join(",", names);
  }

  static void peerCase(String tag, int target) throws IOException {
    int[] n = new int[1];
    int[] l = new int[1];
    ReplicationPeerConfig c = sized(target, n, l);
    String id = tag.equals("WARMUP") ? "pwarm" + target : "p" + target;
    String add;
    try {
      STORAGE.addPeer(id, c, true);
      add = "ok";
    } catch (ReplicationException e) {
      add = chain(e);
    }
    c = null;
    String stats = dirStats(STORAGE.getPeerDir(id));
    String get;
    try {
      ReplicationPeerConfig back = STORAGE.getPeerConfig(id);
      get = "ok padLen=" + back.getConfiguration().get("pad").length();
    } catch (ReplicationException e) {
      get = chain(e);
    }
    System.out.println("PEER\t" + tag + "\ttarget=" + target + "\tn=" + n[0] + "\tL=" + l[0]
      + "\tadd=" + add + "\t" + stats + "\tget=" + get);
  }

  @Test
  public void testPeerStorageCap() throws IOException {
    peerCase("WARMUP", 4096); // A4: discarded warm-up
    int[] targets = { 8388608, 16777204, 16777216, 16777217, 33554432 };
    for (int t : targets) {
      peerCase("ROW", t);
    }
    System.out.println("PEER-DONE");
  }
}
