/*
 * Stage-4 harness, capacity-enforcement-exp, case
 * CachePoolInfo_limit-checkLimit-getLimit--autonomous (B2, unit tier, with amendments A1-A6).
 * Not upstream. Copied into hadoop-hdfs-project/hadoop-hdfs/src/test/java/org/apache/hadoop/hdfs/server/namenode/
 * of the case's local source copy. Prints IFCHK lines (admission results and one line per steady reading); makes
 * no assertion on the predictions (selfcheck.py compares them with B2f + A4/A5).
 */
package org.apache.hadoop.hdfs.server.namenode;

import static org.apache.hadoop.hdfs.DFSConfigKeys.DFS_BLOCK_SIZE_KEY;
import static org.apache.hadoop.hdfs.DFSConfigKeys.DFS_CACHEREPORT_INTERVAL_MSEC_KEY;
import static org.apache.hadoop.hdfs.DFSConfigKeys.DFS_DATANODE_MAX_LOCKED_MEMORY_KEY;
import static org.apache.hadoop.hdfs.DFSConfigKeys.DFS_HEARTBEAT_INTERVAL_KEY;
import static org.apache.hadoop.hdfs.DFSConfigKeys.DFS_NAMENODE_MIN_BLOCK_SIZE_KEY;
import static org.apache.hadoop.hdfs.DFSConfigKeys.DFS_NAMENODE_PATH_BASED_CACHE_REFRESH_INTERVAL_MS;

import java.util.ArrayList;
import java.util.EnumSet;
import java.util.Iterator;
import java.util.List;
import java.util.TreeSet;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.apache.hadoop.fs.CacheFlag;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.fs.RemoteIterator;
import org.apache.hadoop.hdfs.DFSTestUtil;
import org.apache.hadoop.hdfs.DistributedFileSystem;
import org.apache.hadoop.hdfs.HdfsConfiguration;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.hdfs.protocol.CacheDirectiveEntry;
import org.apache.hadoop.hdfs.protocol.CacheDirectiveInfo;
import org.apache.hadoop.hdfs.protocol.CachePoolEntry;
import org.apache.hadoop.hdfs.protocol.CachePoolInfo;
import org.apache.hadoop.hdfs.protocol.CachePoolStats;
import org.apache.hadoop.hdfs.server.blockmanagement.CacheReplicationMonitor;
import org.apache.hadoop.hdfs.server.blockmanagement.DatanodeDescriptor.CachedBlocksList.Type;
import org.apache.hadoop.hdfs.server.datanode.DataNode;
import org.apache.hadoop.io.nativeio.NativeIO;
import org.apache.hadoop.io.nativeio.NativeIO.POSIX.CacheManipulator;
import org.apache.hadoop.io.nativeio.NativeIO.POSIX.NoMlockCacheManipulator;
import org.apache.hadoop.test.GenericTestUtils;
import org.apache.hadoop.test.GenericTestUtils.LogCapturer;
import org.apache.hadoop.util.GSet;
import org.junit.After;
import org.junit.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.event.Level;

public class TestO34CachePoolLimit {
  static final long B = 65536;
  static final long DN_CAP = 1048576;         // B2b: 16 blocks per DataNode
  static final long UNL = CachePoolInfo.LIMIT_UNLIMITED;
  static final int NF = 10;
  static final Pattern SKIP = Pattern.compile("not scanning file (\\S+) because");

  static {
    NativeIO.POSIX.setCacheManipulator(new NoMlockCacheManipulator());
  }

  private MiniDFSCluster cluster;
  private DistributedFileSystem dfs;
  private CacheManipulator prev;
  private LogCapturer cap;

  private static String f(int i) {
    return String.format("/o34/f%02d", i);
  }

  private void start(long dnCap) throws Exception {
    HdfsConfiguration conf = new HdfsConfiguration();
    conf.setLong(DFS_BLOCK_SIZE_KEY, B);
    conf.setLong(DFS_NAMENODE_MIN_BLOCK_SIZE_KEY, 0);
    conf.setLong(DFS_DATANODE_MAX_LOCKED_MEMORY_KEY, dnCap);
    conf.setLong(DFS_HEARTBEAT_INTERVAL_KEY, 1);
    conf.setLong(DFS_CACHEREPORT_INTERVAL_MSEC_KEY, 1000);
    conf.setLong(DFS_NAMENODE_PATH_BASED_CACHE_REFRESH_INTERVAL_MS, 1000);
    prev = NativeIO.POSIX.getCacheManipulator();
    NativeIO.POSIX.setCacheManipulator(new NoMlockCacheManipulator());
    Logger crm = LoggerFactory.getLogger(CacheReplicationMonitor.class);
    GenericTestUtils.setLogLevel(crm, Level.DEBUG);
    cap = LogCapturer.captureLogs(crm);
    cluster = new MiniDFSCluster.Builder(conf).numDataNodes(3).build();
    cluster.waitActive();
    dfs = cluster.getFileSystem();
    long capSum = 0;
    for (DataNode d : cluster.getDataNodes()) {
      capSum += d.getFSDataset().getCacheCapacity();
    }
    System.out.println("IFCHK,instr,dnCap=" + dnCap + ",numDn=" + cluster.getDataNodes().size()
        + ",manipulator=" + NativeIO.POSIX.getCacheManipulator().getClass().getSimpleName()
        + ",sumDnCacheCapacity=" + capSum + ",blockSize=" + conf.getLong(DFS_BLOCK_SIZE_KEY, -1));
  }

  private void writeFiles(String fmt, int n) throws Exception {
    for (int i = 1; i <= n; i++) {
      Path p = new Path(String.format(fmt, i));
      DFSTestUtil.createFile(dfs, p, B, (short) 3, 0x3400 + i);
      DFSTestUtil.waitReplication(dfs, p, (short) 3);
    }
    System.out.println("IFCHK,files," + String.format(fmt, 1) + ".." + String.format(fmt, n)
        + ",len=" + dfs.getFileStatus(new Path(String.format(fmt, n))).getLen()
        + ",blocks=" + dfs.getFileBlockLocations(new Path(String.format(fmt, n)), 0, B).length);
  }

  @After
  public void teardown() throws Exception {
    if (cluster != null) {
      RemoteIterator<CacheDirectiveEntry> it = dfs.listCacheDirectives(null);
      List<Long> ids = new ArrayList<>();
      while (it.hasNext()) {
        ids.add(it.next().getInfo().getId());
      }
      for (long id : ids) {
        dfs.removeCacheDirective(id);
      }
      long t0 = System.currentTimeMillis();
      while (sumDn()[0] != 0 && System.currentTimeMillis() - t0 < 60000) {
        Thread.sleep(500);
      }
      System.out.println("IFCHK,teardown,dnCacheUsed=" + sumDn()[0] + ",waitMs="
          + (System.currentTimeMillis() - t0));
      cluster.shutdown();
      cluster = null;
    }
    if (cap != null) {
      cap.stopCapturing();
      cap = null;
    }
    if (prev != null) {
      NativeIO.POSIX.setCacheManipulator(prev);
    }
  }

  private CachePoolStats poolStats(String pool) throws Exception {
    RemoteIterator<CachePoolEntry> it = dfs.listCachePools();
    while (it.hasNext()) {
      CachePoolEntry e = it.next();
      if (e.getInfo().getPoolName().equals(pool)) {
        return e.getStats();
      }
    }
    throw new IllegalStateException("no pool " + pool);
  }

  private int nnCachedReplicas() {
    FSNamesystem ns = cluster.getNamesystem();
    int n = 0;
    ns.readLock();
    try {
      GSet<CachedBlock, CachedBlock> cbs = ns.getCacheManager().getCachedBlocks();
      if (cbs != null) {
        for (Iterator<CachedBlock> i = cbs.iterator(); i.hasNext();) {
          n += i.next().getDatanodes(Type.CACHED).size();
        }
      }
    } finally {
      ns.readUnlock();
    }
    return n;
  }

  /** {sum cacheUsed, sum blocks cached}. */
  private long[] sumDn() {
    long u = 0, b = 0;
    for (DataNode d : cluster.getDataNodes()) {
      u += d.getFSDataset().getCacheUsed();
      b += d.getFSDataset().getNumBlocksCached();
    }
    return new long[] {u, b};
  }

  private String perDn() {
    StringBuilder s = new StringBuilder();
    for (DataNode d : cluster.getDataNodes()) {
      if (s.length() > 0) {
        s.append(';');
      }
      s.append(d.getFSDataset().getCacheUsed());
    }
    return s.toString();
  }

  /** bytesNeeded, bytesCached, bytesOverlimit, filesNeeded, filesCached, sumDnUsed, sumDnBlocks. */
  private long[] read(String pool) throws Exception {
    CachePoolStats s = poolStats(pool);
    long[] d = sumDn();
    return new long[] {s.getBytesNeeded(), s.getBytesCached(), s.getBytesOverlimit(),
        s.getFilesNeeded(), s.getFilesCached(), d[0], d[1]};
  }

  private static String join(TreeSet<String> s) {
    return s.isEmpty() ? "-" : String.join(";", s);
  }

  private static TreeSet<String> skipped(String log) {
    TreeSet<String> s = new TreeSet<>();
    Matcher m = SKIP.matcher(log);
    while (m.find()) {
      s.add(m.group(1));
    }
    return s;
  }

  /** A3: 500-ms polls; steady when unchanged over 11 polls and >= 5 s after the change; 60 s max. */
  private void steady(String test, String phase, String pool, long limit, long changeMs, int logOff)
      throws Exception {
    List<long[]> hist = new ArrayList<>();
    List<Integer> logLen = new ArrayList<>();
    long maxDn = 0;
    boolean settled = false;
    while (true) {
      long[] r = read(pool);
      hist.add(r);
      logLen.add(cap.getOutput().length());
      maxDn = Math.max(maxDn, r[5]);
      long el = System.currentTimeMillis() - changeMs;
      int n = hist.size();
      if (n >= 11 && el >= 5000) {
        boolean same = true;
        for (int i = n - 11; i < n - 1; i++) {
          if (!java.util.Arrays.equals(hist.get(i), r)) {
            same = false;
            break;
          }
        }
        if (same) {
          settled = true;
          break;
        }
      }
      if (el >= 60000) {
        break;
      }
      Thread.sleep(500);
    }
    long[] r = hist.get(hist.size() - 1);
    String all = cap.getOutput();
    int winStart = logLen.get(Math.max(0, logLen.size() - 11));
    String window = all.substring(Math.min(Math.max(winStart, logOff), all.length()));
    String since = all.substring(Math.min(logOff, all.length()));
    System.out.println("IFCHK,row," + test + "," + phase + ",pool=" + pool + ",L="
        + (limit == UNL ? "unlimited" : limit) + ",settled=" + settled + ",elapsedMs="
        + (System.currentTimeMillis() - changeMs) + ",bytesNeeded=" + r[0] + ",bytesCached=" + r[1]
        + ",bytesOverlimit=" + r[2] + ",filesNeeded=" + r[3] + ",filesCached=" + r[4]
        + ",nnCachedReplicas=" + nnCachedReplicas() + ",dnCacheUsed=" + r[5] + ",dnBlocks=" + r[6]
        + ",perDn=" + perDn() + ",maxDnCacheUsed=" + maxDn + ",skipWindow=" + join(skipped(window))
        + ",skipSince=" + join(skipped(since)));
  }

  private static String firstLine(Exception e) {
    String m = String.valueOf(e.getMessage());
    int i = m.indexOf('\n');
    return (i < 0 ? m : m.substring(0, i)).replace(',', ' ');
  }

  private int nDirectives(String pool) throws Exception {
    RemoteIterator<CacheDirectiveEntry> it =
        dfs.listCacheDirectives(new CacheDirectiveInfo.Builder().setPool(pool).build());
    int n = 0;
    while (it.hasNext()) {
      it.next();
      n++;
    }
    return n;
  }

  private CacheDirectiveInfo dir(String pool, String path, int repl) {
    return new CacheDirectiveInfo.Builder().setPool(pool).setPath(new Path(path))
        .setReplication((short) repl).build();
  }

  /** Phase A: add f01..f10 without FORCE until the first rejection. Returns the number accepted. */
  private int phaseA(String test, String pool, long limit) throws Exception {
    dfs.addCachePool(new CachePoolInfo(pool).setLimit(limit));
    int off = cap.getOutput().length();
    long t = System.currentTimeMillis();
    int accepted = 0;
    String reject = "-";
    for (int i = 1; i <= NF; i++) {
      try {
        long id = dfs.addCacheDirective(dir(pool, f(i), 1), EnumSet.noneOf(CacheFlag.class));
        accepted++;
        System.out.println("IFCHK,add," + test + ",A," + f(i) + ",id=" + id + ",accepted");
      } catch (Exception e) {
        reject = e.getClass().getSimpleName() + ":" + firstLine(e);
        System.out.println("IFCHK,add," + test + ",A," + f(i) + ",rejected," + reject);
        break;
      }
    }
    System.out.println("IFCHK,phaseA," + test + ",L=" + (limit == UNL ? "unlimited" : limit)
        + ",accepted=" + accepted + ",directives=" + nDirectives(pool) + ",reject=" + reject);
    steady(test, "A", pool, limit, t, off);
    return accepted;
  }

  private void phaseB(String test, String pool, long limit, int from) throws Exception {
    int off = cap.getOutput().length();
    long t = System.currentTimeMillis();
    for (int i = from; i <= NF; i++) {
      long id = dfs.addCacheDirective(dir(pool, f(i), 1), EnumSet.of(CacheFlag.FORCE));
      System.out.println("IFCHK,add," + test + ",B," + f(i) + ",id=" + id + ",accepted(force)");
    }
    System.out.println("IFCHK,phaseB," + test + ",directives=" + nDirectives(pool));
    steady(test, "B", pool, limit, t, off);
  }

  @Test(timeout = 300000)
  public void testL4Bminus1() throws Exception {
    start(DN_CAP);
    writeFiles("/o34/f%02d", NF);
    int k = phaseA("L4B-1", "p34", 4 * B - 1);
    phaseB("L4B-1", "p34", 4 * B - 1, k + 1);
  }

  @Test(timeout = 300000)
  public void testL4B() throws Exception {
    start(DN_CAP);
    writeFiles("/o34/f%02d", NF);
    int k = phaseA("L4B", "p34", 4 * B);
    phaseB("L4B", "p34", 4 * B, k + 1);
    int off = cap.getOutput().length();
    long t = System.currentTimeMillis();
    dfs.modifyCachePool(new CachePoolInfo("p34").setLimit(2 * B));
    System.out.println("IFCHK,modify,L4B,C,pool=p34,limit=" + (2 * B));
    steady("L4B", "C", "p34", 2 * B, t, off);
  }

  @Test(timeout = 300000)
  public void testL4Bplus1() throws Exception {
    start(DN_CAP);
    writeFiles("/o34/f%02d", NF);
    int k = phaseA("L4B+1", "p34", 4 * B + 1);
    phaseB("L4B+1", "p34", 4 * B + 1, k + 1);
  }

  @Test(timeout = 300000)
  public void testUnlimited() throws Exception {
    start(DN_CAP);
    writeFiles("/o34/f%02d", NF);
    phaseA("unlimited", "p34", UNL);
  }

  @Test(timeout = 300000)
  public void testPhaseD() throws Exception {
    start(DN_CAP);
    dfs.mkdirs(new Path("/o34/grow"));
    dfs.addCachePool(new CachePoolInfo("p34d").setLimit(4 * B));
    String res;
    try {
      long id = dfs.addCacheDirective(dir("p34d", "/o34/grow", 1), EnumSet.noneOf(CacheFlag.class));
      res = "accepted,id=" + id;
    } catch (Exception e) {
      res = "rejected," + e.getClass().getSimpleName() + ":" + firstLine(e);
    }
    System.out.println("IFCHK,add,D,D,/o34/grow," + res + ",bytesNeededAfterAdd="
        + poolStats("p34d").getBytesNeeded());
    int off = cap.getOutput().length();
    long t = System.currentTimeMillis();
    writeFiles("/o34/grow/g%02d", NF);
    steady("D", "D", "p34d", 4 * B, t, off);
  }

  @Test(timeout = 300000)
  public void testPhaseE() throws Exception {
    start(DN_CAP);
    writeFiles("/o34/f%02d", 1);
    dfs.addCachePool(new CachePoolInfo("p34r").setLimit(2 * B));
    String r1;
    try {
      long id = dfs.addCacheDirective(dir("p34r", f(1), 3), EnumSet.noneOf(CacheFlag.class));
      r1 = "accepted,id=" + id;
    } catch (Exception e) {
      r1 = "rejected," + e.getClass().getSimpleName() + ":" + firstLine(e);
    }
    System.out.println("IFCHK,add,E,E2B," + f(1) + ",repl=3," + r1 + ",directives=" + nDirectives("p34r"));
    dfs.modifyCachePool(new CachePoolInfo("p34r").setLimit(3 * B));
    int off = cap.getOutput().length();
    long t = System.currentTimeMillis();
    String r2;
    try {
      long id = dfs.addCacheDirective(dir("p34r", f(1), 3), EnumSet.noneOf(CacheFlag.class));
      r2 = "accepted,id=" + id;
    } catch (Exception e) {
      r2 = "rejected," + e.getClass().getSimpleName() + ":" + firstLine(e);
    }
    System.out.println("IFCHK,add,E,E3B," + f(1) + ",repl=3," + r2 + ",directives=" + nDirectives("p34r"));
    steady("E", "E3B", "p34r", 3 * B, t, off);
  }

  @Test(timeout = 300000)
  public void testDnCapControl() throws Exception {
    start(131072);
    writeFiles("/o34/f%02d", NF);
    phaseA("dncap", "p34u", UNL);
  }
}
