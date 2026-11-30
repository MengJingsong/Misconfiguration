/*
 * Stage-4 unit tier (B2, as amended D1-1..D1-5, 2026-11-25) for
 * dfs.namenode.resource.du.reserved-isResourceAvailable-duReserved--autonomous (queue order 38, Jingsong).
 * Lives only in the per-case source copy, never in the repository's systems/hadoop/source.
 * Records readings as lines starting "O38," (no assertions: the analysis reads the lines against B2f/B2g).
 * System properties: nnres.base (fallback env NNRES_BASE) = directory on the loop-mounted test volume,
 *                    nnres.delta.mb = D (default 32).
 */
package org.apache.hadoop.hdfs.server.namenode;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.net.URI;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hdfs.DFSConfigKeys;
import org.apache.hadoop.hdfs.HdfsConfiguration;
import org.apache.hadoop.hdfs.MiniDFSCluster;
import org.apache.hadoop.ipc.RemoteException;
import org.junit.FixMethodOrder;
import org.junit.Test;
import org.junit.runners.MethodSorters;

@FixMethodOrder(MethodSorters.NAME_ASCENDING)
public class TestNNDuReservedBoundary {
  static final long MIB = 1048576L;
  static final String BASE = System.getProperty("nnres.base", System.getenv("NNRES_BASE"));
  static final long D = Long.getLong("nnres.delta.mb", 32L) * MIB;
  static final long FILLER = D - 8 * MIB;          // 24 MiB for D = 32 MiB
  static final long N_MAX = 2000000L;
  static final long T0 = System.currentTimeMillis();
  static long opsTrip = -1;                          // from the tripped run, for the control
  static double bTrip = -1;

  static void out(String s) {
    System.out.println("O38," + (System.currentTimeMillis() - T0) + "," + s);
    System.out.flush();
  }

  static long usable() { return new File(BASE).getUsableSpace(); }

  /** Allocated edit-log bytes: sum of lengths of edits_* files in each edits dir. */
  static long editLen(Collection<URI> dirs) {
    long s = 0;
    for (URI u : dirs) {
      File[] fs = new File(new File(u.getPath()), "current").listFiles();
      if (fs == null) continue;
      for (File f : fs) if (f.getName().startsWith("edits_")) s += f.length();
    }
    return s;
  }

  /** Written (valid) edit bytes: in-progress files up to the last byte that is not the OP_INVALID fill (0xFF). */
  static long editValid(Collection<URI> dirs) throws IOException {
    long s = 0;
    for (URI u : dirs) {
      File[] fs = new File(new File(u.getPath()), "current").listFiles();
      if (fs == null) continue;
      for (File f : fs) {
        if (!f.getName().startsWith("edits_")) continue;
        if (!f.getName().startsWith("edits_inprogress_")) { s += f.length(); continue; }
        try (RandomAccessFile r = new RandomAccessFile(f, "r")) {
          long len = r.length();
          byte[] buf = new byte[65536];
          long end = len;
          long valid = 0;
          outer:
          while (end > 0) {
            int n = (int) Math.min(buf.length, end);
            r.seek(end - n);
            r.readFully(buf, 0, n);
            for (int i = n - 1; i >= 0; i--) {
              if (buf[i] != (byte) 0xFF) { valid = end - n + i + 1; break outer; }
            }
            end -= n;
          }
          s += valid;
        }
      }
    }
    return s;
  }

  static void writeFiller(File f, long bytes) throws IOException {
    byte[] b = new byte[(int) MIB];
    for (int i = 0; i < b.length; i++) b[i] = (byte) (i * 31 + 7);
    try (FileOutputStream o = new FileOutputStream(f)) {
      long left = bytes;
      while (left > 0) { int n = (int) Math.min(b.length, left); o.write(b, 0, n); left -= n; }
      o.getChannel().force(true);
    }
  }

  static boolean isSafeModeEx(IOException e) {
    if (e instanceof SafeModeException) return true;
    if (e instanceof RemoteException
        && ((RemoteException) e).getClassName().endsWith("SafeModeException")) return true;
    return e.getCause() instanceof SafeModeException;
  }

  /** Background U sampler (D1-3): every 50 ms, kept in memory and printed at the end. */
  static class USampler extends Thread {
    final List<long[]> rows = new ArrayList<>();
    volatile boolean stop = false;
    final String tag;
    USampler(String tag) { this.tag = tag; setDaemon(true); }
    public void run() {
      while (!stop) {
        long t = System.currentTimeMillis();
        long u = usable();
        synchronized (rows) { rows.add(new long[] {t, u}); }
        try { Thread.sleep(50); } catch (InterruptedException e) { return; }
      }
    }
    void dump() {
      synchronized (rows) {
        for (long[] r : rows) System.out.println("O38U," + tag + "," + r[0] + "," + r[1]);
      }
      System.out.flush();
    }
  }

  @Test
  public void a_checkerOperand() throws Exception {
    out("start,checkerOperand,base=" + BASE);
    File n1 = new File(BASE, "n1");
    n1.mkdirs();
    Configuration c = new HdfsConfiguration();
    c.set(DFSConfigKeys.DFS_NAMENODE_EDITS_DIR_KEY, BASE + "/n1");
    long u0 = usable();
    out("checker,U0," + u0);
    long[] rs = {0L, u0 - 64 * MIB, u0 + 64 * MIB, Long.MAX_VALUE};
    String[] names = {"R=0", "R=U0-64MiB", "R=U0+64MiB", "R=MAX"};
    for (int i = 0; i < rs.length; i++) {
      c.setLong(DFSConfigKeys.DFS_NAMENODE_DU_RESERVED_KEY, rs[i]);
      NameNodeResourceChecker chk = new NameNodeResourceChecker(c);
      long u = usable();
      out("checker," + names[i] + ",R=" + rs[i] + ",U=" + u + ",avail=" + chk.hasAvailableDiskSpace());
    }
    long r = u0 - 64 * MIB;
    c.setLong(DFSConfigKeys.DFS_NAMENODE_DU_RESERVED_KEY, r);
    NameNodeResourceChecker chk = new NameNodeResourceChecker(c);
    out("checker,before-filler,R=" + r + ",U=" + usable() + ",avail=" + chk.hasAvailableDiskSpace());
    File f = new File(BASE, "filler-checker");
    try {
      writeFiller(f, 128 * MIB);
      out("checker,filler-written,R=" + r + ",U=" + usable() + ",avail=" + chk.hasAvailableDiskSpace());
    } finally {
      f.delete();
    }
    out("checker,filler-deleted,R=" + r + ",U=" + usable() + ",avail=" + chk.hasAvailableDiskSpace());
  }

  @Test
  public void b_monitorStopsEditGrowth() throws Exception {
    runMonitor(true);
  }

  @Test
  public void c_controlR0() throws Exception {
    runMonitor(false);
  }

  void row(String tag, String what, long i, FSNamesystem fsn, Collection<URI> dirs, long filler,
      NameNodeResourceChecker probe) throws IOException {
    out(tag + "," + what + ",i=" + i + ",U=" + usable() + ",E=" + editLen(dirs) + ",V=" + editValid(dirs)
        + ",txid=" + fsn.getLastWrittenTransactionId() + ",safe=" + fsn.isInSafeMode()
        + ",avail=" + (probe == null ? "na" : String.valueOf(probe.hasAvailableDiskSpace()))
        + ",filler=" + filler);
  }

  void runMonitor(boolean tripped) throws Exception {
    String tag = tripped ? "trip" : "ctl";
    File dir = new File(BASE, "cluster-" + tag);
    Configuration conf = new HdfsConfiguration();
    conf.set(MiniDFSCluster.HDFS_MINIDFS_BASEDIR, dir.getAbsolutePath());
    conf.setLong(DFSConfigKeys.DFS_NAMENODE_RESOURCE_CHECK_INTERVAL_KEY, 200);
    conf.setLong(DFSConfigKeys.DFS_NAMENODE_DU_RESERVED_KEY, 0);
    MiniDFSCluster cluster = null;
    File filler = new File(BASE, "filler-" + tag);
    USampler us = new USampler(tag);
    try {
      cluster = new MiniDFSCluster.Builder(conf).numDataNodes(1)
          .enableManagedDfsDirsRedundancy(false).build();
      cluster.waitActive();
      FSNamesystem fsn = cluster.getNamesystem();
      FileSystem fs = cluster.getFileSystem();
      Collection<URI> dirs = cluster.getNameEditsDirs(0);
      out(tag + ",editsDirs," + dirs + ",nameDirs=" + cluster.getConfiguration(0).get("dfs.namenode.name.dir")
          + ",interval=" + cluster.getConfiguration(0).get("dfs.namenode.resource.check.interval"));
      us.start();
      // calibration: 20,000 mkdirs
      long e0 = editLen(dirs), v0 = editValid(dirs), x0 = fsn.getLastWrittenTransactionId();
      long t0 = System.nanoTime();
      for (int i = 0; i < 20000; i++) fs.mkdirs(new Path("/cal/d" + (i / 1000) + "/" + i));
      long t1 = System.nanoTime();
      long e1 = editLen(dirs), v1 = editValid(dirs), x1 = fsn.getLastWrittenTransactionId();
      double b = (double) (v1 - v0) / (x1 - x0);
      double rate = 20000.0 / ((t1 - t0) / 1e9);
      out(tag + ",calib,ops=20000,dE=" + (e1 - e0) + ",dV=" + (v1 - v0) + ",dtxid=" + (x1 - x0)
          + ",b=" + String.format("%.2f", b) + ",rate=" + String.format("%.1f", rate)
          + ",ops_per_200ms=" + String.format("%.1f", rate * 0.2));
      long u1 = usable();
      NameNodeResourceChecker probe;
      long r;
      if (tripped) {
        Configuration c2 = new Configuration(cluster.getConfiguration(0));
        r = u1 - D;
        c2.setLong(DFSConfigKeys.DFS_NAMENODE_DU_RESERVED_KEY, r);
        fsn.setNNResourceChecker(new NameNodeResourceChecker(c2));
        probe = new NameNodeResourceChecker(c2);
      } else {
        r = 0;
        probe = new NameNodeResourceChecker(new Configuration(cluster.getConfiguration(0)));
      }
      out(tag + ",setup,U1=" + u1 + ",R=" + r + ",D=" + D + ",fillerBytes=" + FILLER);
      out(tag + ",filler-start");
      writeFiller(filler, FILLER);
      out(tag + ",filler-end");
      row(tag, "after-filler", 0, fsn, dirs, FILLER, probe);
      long limit = N_MAX;
      if (!tripped) {
        limit = (long) Math.ceil(1.5 * opsTrip);
        long room = u1 - FILLER - 64 * MIB;
        if (bTrip > 0 && bTrip * limit > room) limit = (long) (room / bTrip);
        out(tag + ",control-ops," + limit + ",opsTrip=" + opsTrip + ",bTrip=" + bTrip);
      }
      long i = 0;
      boolean trippedNow = false;
      long lastOkMs = -1;
      for (; i < limit; i++) {
        try {
          fs.mkdirs(new Path("/t/d" + (i / 1000) + "/" + i));
          lastOkMs = System.currentTimeMillis();
        } catch (IOException e) {
          if (isSafeModeEx(e)) {
            out(tag + ",first-SafeModeException,i=" + i + ",lastOkMs=" + lastOkMs + ",msg="
                + String.valueOf(e.getMessage()).replace('\n', ' ').replace(',', ';'));
            row(tag, "trip", i, fsn, dirs, FILLER, probe);
            trippedNow = true;
            break;
          }
          out(tag + ",other-exception,i=" + i + "," + e);
          throw e;
        }
        if ((i + 1) % 1000 == 0) row(tag, "op", i + 1, fsn, dirs, FILLER, probe);
      }
      if (!trippedNow) row(tag, "end-no-trip", i, fsn, dirs, FILLER, probe);
      if (tripped) {
        opsTrip = i;
        bTrip = b;
        // post-trip: 30 s, a mkdirs every 200 ms
        long end = System.currentTimeMillis() + 30000;
        int k = 0, ok = 0, fail = 0;
        while (System.currentTimeMillis() < end) {
          String res;
          try { fs.mkdirs(new Path("/post/" + k)); res = "ok"; ok++; }
          catch (IOException e) { res = isSafeModeEx(e) ? "SafeModeException" : e.getClass().getSimpleName(); fail++; }
          row(tag, "post,k=" + k + ",res=" + res, i, fsn, dirs, FILLER, probe);
          k++;
          Thread.sleep(200);
        }
        out(tag + ",post-summary,calls=" + k + ",ok=" + ok + ",fail=" + fail);
        // recovery
        filler.delete();
        long tDel = System.currentTimeMillis();
        out(tag + ",filler-deleted,U=" + usable());
        long tOff = -1;
        while (System.currentTimeMillis() - tDel < 5000) {
          if (!fsn.isInSafeMode()) { tOff = System.currentTimeMillis(); break; }
          Thread.sleep(100);
        }
        String after;
        try { after = String.valueOf(fs.mkdirs(new Path("/after"))); }
        catch (IOException e) { after = e.getClass().getSimpleName(); }
        out(tag + ",recovery,safeOffAfterMs=" + (tOff < 0 ? "none" : String.valueOf(tOff - tDel))
            + ",mkdirsAfter=" + after);
        row(tag, "after-recovery", i, fsn, dirs, 0, probe);
      } else {
        // control: keep sampling for 2 s after the ops
        Thread.sleep(2000);
        row(tag, "ctl-end", i, fsn, dirs, FILLER, probe);
      }
    } finally {
      us.stop = true;
      us.join(1000);
      us.dump();
      filler.delete();
      if (cluster != null) cluster.shutdown();
      out(tag + ",done");
    }
  }
}
