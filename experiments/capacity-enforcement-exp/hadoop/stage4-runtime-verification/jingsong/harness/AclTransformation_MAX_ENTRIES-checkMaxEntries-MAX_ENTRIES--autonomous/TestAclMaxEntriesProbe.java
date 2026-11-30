/*
 * Stage-4 unit tier (B2) for AclTransformation_MAX_ENTRIES-checkMaxEntries-MAX_ENTRIES--autonomous.
 * Prints READING lines only; it asserts nothing about the cap (the readings are matched to B2f/B2g
 * afterwards). Placed in org.apache.hadoop.hdfs.server.namenode to reach package-private classes.
 * Test data base dir: env O32_BASEDIR (MiniDFSCluster hdfs.minidfs.basedir).
 */
package org.apache.hadoop.hdfs.server.namenode;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.permission.AclEntry;
import org.apache.hadoop.fs.permission.AclEntryScope;
import org.apache.hadoop.fs.permission.AclEntryType;
import org.apache.hadoop.fs.permission.FsAction;
import org.apache.hadoop.hdfs.DFSConfigKeys;
import org.apache.hadoop.hdfs.DistributedFileSystem;
import org.apache.hadoop.hdfs.HdfsConfiguration;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.hdfs.server.namenode.FSDirectory.DirOp;
import org.junit.AfterClass;
import org.junit.BeforeClass;
import org.junit.Test;

public class TestAclMaxEntriesProbe {
  private static MiniDFSCluster cluster;
  private static DistributedFileSystem fs;
  private static FSNamesystem fsn;
  private static FSDirectory fsd;
  private static final int[] KS = {1, 27, 28, 29, 30, 60, 1000};

  private static void out(String s) {
    System.out.println("READING " + s);
    System.out.flush();
  }

  private static String clean(Throwable t) {
    if (t == null) {
      return "-";
    }
    String m = t.getClass().getSimpleName() + ": " + t.getMessage();
    m = m.replace('\n', ' ');
    return m.length() > 300 ? m.substring(0, 300) : m;
  }

  private static AclEntry e(AclEntryScope s, AclEntryType t, String name, FsAction a) {
    AclEntry.Builder b = new AclEntry.Builder().setScope(s).setType(t).setPermission(a);
    if (name != null) {
      b.setName(name);
    }
    return b.build();
  }

  /** user::rwx + k x user:u<i>:r-- + group::r-x + other::--- (+ same shape in default scope). */
  static List<AclEntry> spec(int k, int kDefault, String uniqueName) {
    List<AclEntry> l = new ArrayList<>();
    l.add(e(AclEntryScope.ACCESS, AclEntryType.USER, null, FsAction.ALL));
    int shared = uniqueName == null ? k : k - 1;
    for (int i = 0; i < shared; i++) {
      l.add(e(AclEntryScope.ACCESS, AclEntryType.USER, "u" + i, FsAction.READ));
    }
    if (uniqueName != null) {
      l.add(e(AclEntryScope.ACCESS, AclEntryType.USER, uniqueName, FsAction.READ));
    }
    l.add(e(AclEntryScope.ACCESS, AclEntryType.GROUP, null, FsAction.READ_EXECUTE));
    l.add(e(AclEntryScope.ACCESS, AclEntryType.OTHER, null, FsAction.NONE));
    if (kDefault > 0) {
      l.add(e(AclEntryScope.DEFAULT, AclEntryType.USER, null, FsAction.ALL));
      for (int i = 0; i < kDefault; i++) {
        l.add(e(AclEntryScope.DEFAULT, AclEntryType.USER, "u" + i, FsAction.READ));
      }
      l.add(e(AclEntryScope.DEFAULT, AclEntryType.GROUP, null, FsAction.READ_EXECUTE));
      l.add(e(AclEntryScope.DEFAULT, AclEntryType.OTHER, null, FsAction.NONE));
    }
    return l;
  }

  static int stored(String path) throws IOException {
    INode n = fsd.getINode(path);
    AclFeature f = n == null ? null : n.getAclFeature();
    return f == null ? 0 : f.getEntriesSize();
  }

  static int uniq() {
    return AclStorage.getUniqueAclFeatures().getUniqueElementsSize();
  }

  static int maxEntries() throws Exception {
    Field f = AclTransformation.class.getDeclaredField("MAX_ENTRIES");
    f.setAccessible(true);
    return f.getInt(null);
  }

  /** jmap -histo:live of this JVM: returns "AclFeature instances,bytes [I instances,bytes". */
  static String histo(String label) {
    String pid = ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
    String jmap = System.getProperty("java.home") + "/../bin/jmap";
    String acl = "0,0";
    String ints = "0,0";
    try {
      Process p = new ProcessBuilder(jmap, "-histo:live", pid).redirectErrorStream(true).start();
      BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream()));
      String line;
      while ((line = r.readLine()) != null) {
        String[] c = line.trim().split("\\s+");
        if (c.length >= 4) {
          if (c[3].equals("org.apache.hadoop.hdfs.server.namenode.AclFeature")) {
            acl = c[1] + "," + c[2];
          } else if (c[3].equals("[I")) {
            ints = c[1] + "," + c[2];
          }
        }
      }
      p.waitFor();
    } catch (Exception ex) {
      return "ERROR " + clean(ex);
    }
    out("part=4h label=" + label + " pid=" + pid + " AclFeature=" + acl + " intArr=" + ints);
    return acl + " " + ints;
  }

  @BeforeClass
  public static void setUp() throws Exception {
    Configuration conf = new HdfsConfiguration();
    conf.setBoolean(DFSConfigKeys.DFS_NAMENODE_ACLS_ENABLED_KEY, true);
    String base = System.getenv("O32_BASEDIR");
    if (base != null) {
      conf.set(MiniDFSCluster.HDFS_MINIDFS_BASEDIR, base);
    }
    cluster = new MiniDFSCluster.Builder(conf).numDataNodes(0).build();
    cluster.waitActive();
    fs = cluster.getFileSystem();
    fsn = cluster.getNamesystem();
    fsd = fsn.getFSDirectory();
    out("part=setup aclsEnabled=" + fsd.isAclsEnabled() + " MAX_ENTRIES=" + maxEntries()
        + " basedir=" + base + " pid=" + ManagementFactory.getRuntimeMXBean().getName()
        + " uniq=" + uniq());
  }

  @AfterClass
  public static void tearDown() {
    if (cluster != null) {
      cluster.shutdown();
    }
  }

  /** Part 1: AclTransformation directly, replace and merge, minimal existing ACL. */
  @Test
  public void part1Direct() throws Exception {
    for (int k : KS) {
      for (String op : new String[] {"replace", "merge"}) {
        List<AclEntry> existing = new ArrayList<>();
        existing.add(e(AclEntryScope.ACCESS, AclEntryType.USER, null, FsAction.ALL));
        existing.add(e(AclEntryScope.ACCESS, AclEntryType.GROUP, null, FsAction.READ_EXECUTE));
        existing.add(e(AclEntryScope.ACCESS, AclEntryType.OTHER, null, FsAction.NONE));
        List<AclEntry> s = spec(k, 0, null);
        int specSize = s.size();
        try {
          List<AclEntry> r = op.equals("replace") ? AclTransformation.replaceAclEntries(existing, s)
              : AclTransformation.mergeAclEntries(existing, s);
          out("part=1 op=" + op + " k=" + k + " specSize=" + specSize + " accepted=true resultSize="
              + r.size() + " msg=-");
        } catch (Exception ex) {
          out("part=1 op=" + op + " k=" + k + " specSize=" + specSize + " accepted=false resultSize=-"
              + " msg=" + clean(ex));
        }
      }
    }
  }

  /** Part 2: MiniDFSCluster client path: files, directories, incremental, inheritance. */
  @Test
  public void part2MiniCluster() throws Exception {
    fs.mkdirs(new Path("/p"));
    for (int k : KS) {
      for (String kind : new String[] {"file", "dir"}) {
        String path = kind.equals("file") ? "/p/f_" + k : "/p/d_" + k;
        Path p = new Path(path);
        if (kind.equals("file")) {
          fs.create(p, (short) 1).close();  // MiniDFSCluster with 0 DataNodes sets dfs.replication=0
        } else {
          fs.mkdirs(p);
        }
        int before = stored(path);
        int ub = uniq();
        boolean ok;
        String msg = "-";
        try {
          fs.setAcl(p, spec(k, kind.equals("dir") ? k : 0, null));
          ok = true;
        } catch (IOException ex) {
          ok = false;
          msg = clean(ex);
        }
        int ua = uniq();
        int st = stored(path);
        int as = fs.getAclStatus(p).getEntries().size();
        out("part=2 kind=" + kind + " k=" + k + " path=" + path + " accepted=" + ok
            + " storedBefore=" + before + " stored=" + st + " aclStatus=" + as + " uniqBefore=" + ub
            + " uniqAfter=" + ua + " msg=" + msg);
      }
    }
    // Incremental: one named entry per modifyAclEntries call, 40 calls.
    Path inc = new Path("/p/inc");
    fs.mkdirs(inc);
    for (int i = 1; i <= 40; i++) {
      List<AclEntry> one = new ArrayList<>();
      one.add(e(AclEntryScope.ACCESS, AclEntryType.USER, "v" + i, FsAction.READ));
      int ub = uniq();
      boolean ok;
      String msg = "-";
      try {
        fs.modifyAclEntries(inc, one);
        ok = true;
      } catch (IOException ex) {
        ok = false;
        msg = clean(ex);
      }
      out("part=2inc call=" + i + " accepted=" + ok + " stored=" + stored("/p/inc") + " aclStatus="
          + fs.getAclStatus(inc).getEntries().size() + " uniqBefore=" + ub + " uniqAfter=" + uniq()
          + " msg=" + msg);
    }
    // Inheritance under /p/d_28 (full default with 28 named).
    fs.mkdirs(new Path("/p/d_28/child"));
    fs.create(new Path("/p/d_28/childfile"), (short) 1).close();
    out("part=2inh parent=/p/d_28 parentStored=" + stored("/p/d_28") + " childDirStored="
        + stored("/p/d_28/child") + " childFileStored=" + stored("/p/d_28/childfile")
        + " childDirAclStatus=" + fs.getAclStatus(new Path("/p/d_28/child")).getEntries().size()
        + " childFileAclStatus=" + fs.getAclStatus(new Path("/p/d_28/childfile")).getEntries().size());
  }

  /** Part 3: edit-replay path (fromEdits=true) skips AclTransformation: positive control. */
  @Test
  public void part3EditPathControl() throws Exception {
    fs.mkdirs(new Path("/p3/ctl"));
    List<AclEntry> acl = new ArrayList<>();
    acl.add(e(AclEntryScope.ACCESS, AclEntryType.USER, null, FsAction.ALL));
    for (int i = 0; i < 1000; i++) {
      acl.add(e(AclEntryScope.ACCESS, AclEntryType.USER, "c" + i, FsAction.READ));
    }
    acl.add(e(AclEntryScope.ACCESS, AclEntryType.GROUP, null, FsAction.READ_EXECUTE));
    acl.add(e(AclEntryScope.ACCESS, AclEntryType.MASK, null, FsAction.READ_EXECUTE));
    acl.add(e(AclEntryScope.ACCESS, AclEntryType.OTHER, null, FsAction.NONE));
    Collections.sort(acl, AclTransformation.ACL_ENTRY_COMPARATOR);
    boolean ok;
    String msg = "-";
    int ub = uniq();
    fsn.writeLock();
    try {
      FSDirAclOp.unprotectedSetAcl(fsd, fsd.getINodesInPath("/p3/ctl", DirOp.WRITE), acl, true);
      ok = true;
    } catch (Exception ex) {
      ok = false;
      msg = clean(ex);
    } finally {
      fsn.writeUnlock();
    }
    out("part=3 k=1000 specSize=" + acl.size() + " accepted=" + ok + " stored=" + stored("/p3/ctl")
        + " aclStatus=" + fs.getAclStatus(new Path("/p3/ctl")).getEntries().size() + " uniqBefore="
        + ub + " uniqAfter=" + uniq() + " msg=" + msg);
  }

  /** Part 4: 2,000 unique full ACLs; unique-feature delta, sum of stored ints, heap histogram. */
  @Test
  public void part4HeapPerAcl() throws Exception {
    fs.mkdirs(new Path("/h"));
    for (int i = 0; i < 2000; i++) {
      fs.mkdirs(new Path("/h/d" + i));
    }
    histo("before");
    int ub = uniq();
    int accepted = 0;
    int rejected = 0;
    long sum = 0;
    int max = 0;
    String first = "-";
    for (int i = 0; i < 2000; i++) {
      Path p = new Path("/h/d" + i);
      try {
        fs.setAcl(p, spec(28, 28, "x" + i));
        accepted++;
      } catch (IOException ex) {
        rejected++;
        if (first.equals("-")) {
          first = clean(ex);
        }
      }
      int s = stored("/h/d" + i);
      sum += s;
      max = Math.max(max, s);
    }
    int ua = uniq();
    histo("after");
    out("part=4 D=2000 accepted=" + accepted + " rejected=" + rejected + " uniqBefore=" + ub
        + " uniqAfter=" + ua + " uniqDelta=" + (ua - ub) + " sumStored=" + sum + " maxStored=" + max
        + " firstMsg=" + first);
  }
}
