package org.apache.hadoop.hdfs.server.namenode;

import static org.apache.hadoop.fs.permission.AclEntryScope.ACCESS;
import static org.apache.hadoop.fs.permission.AclEntryScope.DEFAULT;
import static org.apache.hadoop.fs.permission.AclEntryType.GROUP;
import static org.apache.hadoop.fs.permission.AclEntryType.MASK;
import static org.apache.hadoop.fs.permission.AclEntryType.OTHER;
import static org.apache.hadoop.fs.permission.AclEntryType.USER;
import static org.apache.hadoop.hdfs.server.namenode.AclTestHelpers.aclEntry;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.permission.AclEntry;
import org.apache.hadoop.fs.permission.AclEntryScope;
import org.apache.hadoop.fs.permission.FsAction;
import org.apache.hadoop.fs.permission.ScopedAclEntries;
import org.apache.hadoop.hdfs.DFSConfigKeys;
import org.apache.hadoop.hdfs.DistributedFileSystem;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.hdfs.protocol.AclException;
import org.junit.AfterClass;
import org.junit.BeforeClass;
import org.junit.Test;

/**
 * Stage-4 probe for AclTransformation.java:327 (default-scope half of checkMaxEntries),
 * case AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES-2--autonomous, B2c-B2e.
 * Every reading is a line starting with "READING ".
 */
public class TestAclMaxEntriesProbe {
  private static MiniDFSCluster cluster;
  private static DistributedFileSystem fs;

  private static void r(String s) {
    System.out.println("READING " + s);
    System.out.flush();
  }

  private static int maxEntries() throws Exception {
    Field f = AclTransformation.class.getDeclaredField("MAX_ENTRIES");
    f.setAccessible(true);
    return f.getInt(null);
  }

  /** "<method>:<line>" of the checkMaxEntries frame and of its caller. */
  private static String frames(Throwable t) {
    StackTraceElement[] st = t.getStackTrace();
    for (int i = 0; i < st.length; i++) {
      if (st[i].getMethodName().equals("checkMaxEntries")) {
        // Caller chain up to the first non-synthetic frame (a nested class reaches the private
        // static method through AclTransformation.access$NNN).
        StringBuilder caller = new StringBuilder();
        for (int j = i + 1; j < st.length && j <= i + 3; j++) {
          if (caller.length() > 0) {
            caller.append("<-");
          }
          caller.append(st[j].getClassName().replaceAll(".*\\.", "")).append(".")
              .append(st[j].getMethodName()).append(":").append(st[j].getLineNumber());
          if (!st[j].getMethodName().startsWith("access$")) {
            break;
          }
        }
        return "check=checkMaxEntries:" + st[i].getLineNumber() + " from=" + caller;
      }
    }
    return "check=none top=" + (st.length > 0 ? st[0] : "?");
  }

  private static List<AclEntry> baseAccess() {
    List<AclEntry> l = new ArrayList<>();
    l.add(aclEntry(ACCESS, USER, FsAction.ALL));
    l.add(aclEntry(ACCESS, GROUP, FsAction.READ_EXECUTE));
    l.add(aclEntry(ACCESS, OTHER, FsAction.READ_EXECUTE));
    return l;
  }

  private static List<AclEntry> spec(AclEntryScope scope, int k) {
    List<AclEntry> l = new ArrayList<>();
    for (int i = 0; i < k; i++) {
      l.add(aclEntry(scope, USER, "u" + i, FsAction.READ_EXECUTE));
    }
    return l;
  }

  @BeforeClass
  public static void start() throws Exception {
    r("jvm maxHeap=" + Runtime.getRuntime().maxMemory()
        + " java=" + System.getProperty("java.version") + " MAX_ENTRIES=" + maxEntries());
    if (System.getProperty("probe.u1only") != null) {
      return;
    }
    Configuration conf = new Configuration();
    conf.setBoolean(DFSConfigKeys.DFS_NAMENODE_ACLS_ENABLED_KEY, true);
    cluster = new MiniDFSCluster.Builder(conf).numDataNodes(0).build();
    cluster.waitActive();
    fs = cluster.getFileSystem();
    r("cluster up aclsEnabled=" + cluster.getNamesystem().getFSDirectory().isAclsEnabled());
  }

  @AfterClass
  public static void stop() {
    if (cluster != null) {
      cluster.shutdown();
    }
  }

  @Test
  public void u1Sweep() throws Exception {
    int max = maxEntries();
    String[][] runs = {{"DEFAULT", "merge"}, {"DEFAULT", "replace"}, {"ACCESS", "merge"}};
    for (String[] run : runs) {
      AclEntryScope scope = AclEntryScope.valueOf(run[0]);
      if (scope == ACCESS && System.getProperty("probe.u1only") != null) {
        continue;
      }
      for (int k = 1; k <= 40; k++) {
        List<AclEntry> existing = baseAccess();
        List<AclEntry> s = spec(scope, k);
        String head = "U1 max=" + max + " scope=" + run[0] + " op=" + run[1] + " k=" + k
            + " spec=" + s.size();
        try {
          List<AclEntry> res = run[1].equals("merge")
              ? AclTransformation.mergeAclEntries(existing, s)
              : AclTransformation.replaceAclEntries(existing, s);
          ScopedAclEntries sc = new ScopedAclEntries(res);
          r(head + " outcome=accepted defaultSize=" + sc.getDefaultEntries().size()
              + " accessSize=" + sc.getAccessEntries().size());
        } catch (AclException e) {
          r(head + " outcome=rejected " + frames(e) + " msg=\"" + e.getMessage() + "\"");
        }
      }
    }
  }

  private static String featureInfo(String p) throws Exception {
    INode inode = cluster.getNamesystem().getFSDirectory().getINode(p);
    AclFeature f = inode.getAclFeature();
    if (f == null) {
      return "feature=null entriesSize=0 intArrayBytes=0";
    }
    int n = f.getEntriesSize();
    int bytes = ((16 + 4 * n) + 7) / 8 * 8;
    return "feature=present entriesSize=" + n + " intArrayBytes=" + bytes;
  }

  private static int uniq() {
    return AclStorage.getUniqueAclFeatures().getUniqueElementsSize();
  }

  private static long heapUsedAfterGc() {
    for (int i = 0; i < 3; i++) {
      System.gc();
    }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  @Test
  public void u2Cluster() throws Exception {
    int[] ks = {8, 16, 28, 29, 32, 33, 40};
    for (int k : ks) {
      Path p = new Path("/u2/k" + k);
      fs.mkdirs(p);
      int u0 = uniq();
      String head = "U2 k=" + k;
      String outcome;
      try {
        fs.modifyAclEntries(p, spec(DEFAULT, k));
        outcome = "outcome=accepted";
      } catch (IOException e) {
        outcome = "outcome=rejected class=" + e.getClass().getSimpleName()
            + " msg=\"" + e.getMessage().replace('\n', ' ') + "\"";
      }
      int aclStatus = fs.getAclStatus(p).getEntries().size();
      r(head + " " + outcome + " " + featureInfo(p.toString()) + " aclStatusEntries=" + aclStatus
          + " uniqBefore=" + u0 + " uniqAfter=" + uniq());
    }
    // Access-scope single directory (B2f access bullet: accepted getEntriesSize() = k + 1).
    // Added 2026-11-25 by the stage-4 rerun agent before any reading.
    for (int k : ks) {
      Path p = new Path("/u2a/k" + k);
      fs.mkdirs(p);
      int u0 = uniq();
      String outcome;
      try {
        fs.modifyAclEntries(p, spec(ACCESS, k));
        outcome = "outcome=accepted";
      } catch (IOException e) {
        outcome = "outcome=rejected class=" + e.getClass().getSimpleName()
            + " msg=\"" + e.getMessage().replace('\n', ' ') + "\"";
      }
      int aclStatus = fs.getAclStatus(p).getEntries().size();
      r("U2a scope=ACCESS k=" + k + " " + outcome + " " + featureInfo(p.toString())
          + " aclStatusEntries=" + aclStatus + " uniqBefore=" + u0 + " uniqAfter=" + uniq());
    }
    // Distinct-ACL variant, M = 1000 per k.
    final int m = 1000;
    for (int k : ks) {
      for (int j = 0; j < m; j++) {
        fs.mkdirs(new Path("/u2b/k" + k + "/d" + j));
      }
      long h0 = heapUsedAfterGc();
      int u0 = uniq();
      int ok = 0, rej = 0;
      String lastMsg = "";
      for (int j = 0; j < m; j++) {
        List<AclEntry> s = new ArrayList<>();
        for (int i = 0; i < k; i++) {
          FsAction a = i < 4 ? FsAction.values()[(j >> (3 * i)) & 7] : FsAction.READ_EXECUTE;
          s.add(aclEntry(DEFAULT, USER, "u" + i, a));
        }
        try {
          fs.modifyAclEntries(new Path("/u2b/k" + k + "/d" + j), s);
          ok++;
        } catch (IOException e) {
          rej++;
          lastMsg = e.getMessage().replace('\n', ' ');
        }
      }
      int u1 = uniq();
      long h1 = heapUsedAfterGc();
      long sumEntries = 0;
      int withFeature = 0;
      for (int j = 0; j < m; j++) {
        AclFeature f = cluster.getNamesystem().getFSDirectory()
            .getINode("/u2b/k" + k + "/d" + j).getAclFeature();
        if (f != null) {
          withFeature++;
          sumEntries += f.getEntriesSize();
        }
      }
      r("U2b k=" + k + " M=" + m + " accepted=" + ok + " rejected=" + rej
          + " uniqBefore=" + u0 + " uniqAfter=" + u1 + " uniqDelta=" + (u1 - u0)
          + " dirsWithFeature=" + withFeature + " sumEntriesSize=" + sumEntries
          + " heapUsedBefore=" + h0 + " heapUsedAfter=" + h1 + " heapDelta=" + (h1 - h0)
          + " lastMsg=\"" + lastMsg + "\"");
    }
  }

  @Test
  public void u3ReplayBypass() throws Exception {
    fs.mkdirs(new Path("/u3"));
    List<AclEntry> l = new ArrayList<>(baseAccess());
    l.add(aclEntry(DEFAULT, USER, FsAction.ALL));
    List<String> names = new ArrayList<>();
    for (int i = 0; i < 40; i++) {
      names.add("u" + i);
    }
    Collections.sort(names);
    for (String n : names) {
      l.add(aclEntry(DEFAULT, USER, n, FsAction.READ_EXECUTE));
    }
    l.add(aclEntry(DEFAULT, GROUP, FsAction.READ_EXECUTE));
    l.add(aclEntry(DEFAULT, MASK, FsAction.READ_EXECUTE));
    l.add(aclEntry(DEFAULT, OTHER, FsAction.READ_EXECUTE));
    int nDefault = new ScopedAclEntries(l).getDefaultEntries().size();
    FSNamesystem ns = cluster.getNamesystem();
    FSDirectory fsd = ns.getFSDirectory();
    String outcome;
    ns.writeLock();
    try {
      FSDirAclOp.unprotectedSetAcl(fsd,
          fsd.getINodesInPath("/u3", FSDirectory.DirOp.WRITE), l, true);
      outcome = "outcome=accepted";
    } catch (IOException e) {
      outcome = "outcome=rejected " + frames(e) + " msg=\"" + e.getMessage() + "\"";
    } finally {
      ns.writeUnlock();
    }
    r("U3 fromEdits=true listDefault=" + nDefault + " " + outcome + " " + featureInfo("/u3")
        + " getAclStatusEntries=" + fs.getAclStatus(new Path("/u3")).getEntries().size());
    // Same list through the checked path (fromEdits=false) as a contrast.
    fs.mkdirs(new Path("/u3c"));
    ns.writeLock();
    try {
      FSDirAclOp.unprotectedSetAcl(fsd,
          fsd.getINodesInPath("/u3c", FSDirectory.DirOp.WRITE), new ArrayList<>(l), false);
      outcome = "outcome=accepted";
    } catch (IOException e) {
      outcome = "outcome=rejected " + frames(e) + " msg=\"" + e.getMessage() + "\"";
    } finally {
      ns.writeUnlock();
    }
    r("U3c fromEdits=false listDefault=" + nDefault + " " + outcome + " " + featureInfo("/u3c"));
  }
}
