/*
 * Stage-4 unit probe (order 57, case hbase.master.store.region.flush.size-shouldFlush-flushSize--autonomous).
 * Case B2 as amended (A1-A5): a real MasterRegion (MasterRegionTestBase, MSLAB off) receives N puts of one
 * 1024-byte cell through MasterRegion.update (the production update0 path, including onUpdate() -> shouldFlush).
 * Arms: F in {1, 4, 16, 128} MiB with T = 1 writer, and F = 1 MiB with T = 8 writers; one discarded warm-up rep
 * (4 MiB) then REPS measured reps per arm, each on a fresh MasterRegion (tearDown + setUp).
 * Readings per rep (one CAP line + one FLUSHES line):
 *  - c: heap+offheap accounting of one cell (h after the first put into the empty memstore); every cell has the same
 *    size, so the operand h is (cells in memstore incl. snapshot) x c and W = N x c;
 *  - max(h): sampled by each writer right after every update returns, and by a 1 ms sampler thread;
 *  - per-flush heap = entries of each f1 HFile x c (compaction is off: one HFile per flush), in seq-id order;
 *  - hend, blocked (getBlockedRequestsCount), f1/f2 file counts;
 *  - real heap: live class histogram (DiagnosticCommand gcClassHistogram after gcRun + gcRunFinalization, i.e. the
 *    in-process form of jcmd GC.class_histogram; TLAB-free) at the rep's baseline (fresh region, before writes) and
 *    at quiescence; instances of exactly org.apache.hadoop.hbase.KeyValue and the Total.
 */
package org.apache.hadoop.hbase.master.region;

import java.io.IOException;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Collectors;
import javax.management.MBeanServer;
import javax.management.ObjectName;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.regionserver.HRegion;
import org.apache.hadoop.hbase.regionserver.HStoreFile;
import org.apache.hadoop.hbase.testclassification.MasterTests;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestMethodOrder;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Tag(MasterTests.TAG)
@Tag(MediumTests.TAG)
@TestMethodOrder(MethodOrderer.MethodName.class)
public class TestMasterRegionFlushSizeCap extends MasterRegionTestBase {

  private static final Logger LOG = LoggerFactory.getLogger(TestMasterRegionFlushSizeCap.class);
  private static final long MIB = 1L << 20;
  private static final long TOTAL = Long.getLong("cap.totalBytes", 64L << 20);
  private static final long WARM_TOTAL = Long.getLong("cap.warmBytes", 4L << 20);
  private static final int REPS = Integer.getInteger("cap.reps", 3);
  private static final String OUT = System.getProperty("cap.out", "target/cap");
  private static final byte[] VAL = new byte[1024];

  private long curF = 128 * MIB;

  @Override
  protected void configure(MasterRegionParams p) {
    // only the size disjunct may fire: change count, interval, WAL count, roll period and compaction held out of the way
    p.flushSize(curF).flushPerChanges(1_000_000_000L).flushIntervalMs(TimeUnit.HOURS.toMillis(1))
      .compactMin(100_000).maxWals(100_000).rollPeriodMs(TimeUnit.HOURS.toMillis(1));
  }

  private void recreate(long f) throws IOException {
    tearDown();
    curF = f;
    setUp();
  }

  private static long h(HRegion r) {
    return r.getMemStoreHeapSize() + r.getMemStoreOffHeapSize();
  }

  // ---- live histogram, in-process jcmd GC.class_histogram (after GC.run + GC.run_finalization) ----
  private static String dcmd(String op) throws Exception {
    MBeanServer s = ManagementFactory.getPlatformMBeanServer();
    ObjectName on = new ObjectName("com.sun.management:type=DiagnosticCommand");
    return (String) s.invoke(on, op, new Object[] { new String[0] },
      new String[] { String[].class.getName() });
  }

  /** returns {KeyValue instances, KeyValue bytes, Total instances, Total bytes} */
  static long[] liveHisto() throws Exception {
    dcmd("gcRun");
    dcmd("gcRunFinalization");
    String text = dcmd("gcClassHistogram");
    long kvN = 0, kvB = 0, totN = -1, totB = -1;
    for (String line : text.split("\n")) {
      String[] f = line.trim().split("\\s+");
      if (f.length == 4 && f[0].endsWith(":") && f[3].equals("org.apache.hadoop.hbase.KeyValue")) {
        kvN = Long.parseLong(f[1]);
        kvB = Long.parseLong(f[2]);
      } else if (f.length == 3 && f[0].equals("Total")) {
        totN = Long.parseLong(f[1]);
        totB = Long.parseLong(f[2]);
      }
    }
    if (totB < 0) {
      throw new IllegalStateException("histogram without Total line");
    }
    return new long[] { kvN, kvB, totN, totB };
  }

  private boolean flushRequested() throws Exception {
    Field fr = MasterRegionFlusherAndCompactor.class.getDeclaredField("flushRequest");
    fr.setAccessible(true);
    return fr.getBoolean(region.flusherAndCompactor);
  }

  /** One rep on a fresh region with flush size f, t writers and total value bytes. */
  private void rep(String arm, int repNo, long f, int t, long total) throws Exception {
    recreate(f);
    final HRegion r = region.region;
    long[] base = liveHisto();
    final int n = (int) (total / 1024 / t);
    final long nTotal = (long) n * t;
    final AtomicLong maxW = new AtomicLong();
    final AtomicLong maxS = new AtomicLong();
    final AtomicBoolean stop = new AtomicBoolean();
    final long t0 = System.nanoTime();
    final List<long[]> series = new ArrayList<>(1 << 14);
    Thread sampler = new Thread(() -> {
      while (!stop.get()) {
        long v = h(r);
        maxS.accumulateAndGet(v, Math::max);
        series.add(new long[] { (System.nanoTime() - t0) / 1_000_000L, v });
        try {
          Thread.sleep(1);
        } catch (InterruptedException e) {
          return;
        }
      }
    }, "cap-sampler");
    sampler.setDaemon(true);
    sampler.start();
    // c (heap of one cell) and s (once-per-segment overhead): h1 = h after the first put into the empty memstore,
    // h2 = after the second; c = h2 - h1, s = h1 - c (instcheck 2026-12-08: h1 = 1664 = 1152 + 512)
    final long[] cHolder = new long[2];
    Thread[] ws = new Thread[t];
    final Throwable[] err = new Throwable[1];
    for (int w = 0; w < t; w++) {
      final int tid = w;
      ws[w] = new Thread(() -> {
        try {
          for (int i = 0; i < n; i++) {
            final Put p = new Put(Bytes.toBytes(String.format("t%02d-%010d", tid, i)))
              .addColumn(CF1, QUALIFIER, VAL);
            region.update(x -> x.put(p));
            long v = h(r);
            if (tid == 0 && i < 2 && t == 1) {
              cHolder[i] = v;
            }
            maxW.accumulateAndGet(v, Math::max);
          }
        } catch (Throwable e) {
          err[0] = e;
        }
      }, "cap-writer-" + w);
    }
    if (t > 1) {
      // with T > 1, measure h1, h2 first on two rows of their own (same key length; counted in N below)
      for (int k = 0; k < 2; k++) {
        final Put p0 = new Put(Bytes.toBytes(String.format("t%02d-%010d", 99, k)))
          .addColumn(CF1, QUALIFIER, VAL);
        region.update(x -> x.put(p0));
        cHolder[k] = h(r);
      }
    }
    for (Thread w : ws) {
      w.start();
    }
    for (Thread w : ws) {
      w.join();
    }
    if (err[0] != null) {
      throw new AssertionError("writer failed", err[0]);
    }
    long writeMs = (System.nanoTime() - t0) / 1_000_000L;
    // quiescence: no flush requested and h unchanged for 300 ms (max 60 s)
    long deadline = System.currentTimeMillis() + 60_000;
    long last = -1, stableSince = System.currentTimeMillis();
    while (System.currentTimeMillis() < deadline) {
      long v = h(r);
      boolean req = flushRequested();
      if (v != last || req) {
        last = v;
        stableSince = System.currentTimeMillis();
      } else if (System.currentTimeMillis() - stableSince >= 300) {
        break;
      }
      Thread.sleep(10);
    }
    stop.set(true);
    sampler.join();
    long c = cHolder[1] - cHolder[0];
    long seg = cHolder[0] - c;
    long cells = nTotal + (t > 1 ? 2 : 0);
    long hend = h(r);
    List<HStoreFile> files = new ArrayList<>(r.getStore(CF1).getStorefiles());
    files.sort(Comparator.comparingLong(HStoreFile::getMaxSequenceId));
    List<Long> entries = files.stream().map(sf -> sf.getReader().getEntries())
      .collect(Collectors.toList());
    int f2files = r.getStore(CF2).getStorefilesCount();
    long blocked = r.getBlockedRequestsCount();
    long[] end = liveHisto();
    long max = Math.max(maxW.get(), maxS.get());
    String cap = String.format(
      "CAP arm=%s rep=%d F=%d T=%d N=%d c=%d s=%d W=%d maxW=%d maxS=%d max=%d files=%d f2files=%d hend=%d "
        + "blocked=%d kvBase=%d kvEnd=%d kvDelta=%d totBase=%d totEnd=%d totDelta=%d writeMs=%d samples=%d",
      arm, repNo, f, t, cells, c, seg, cells * c + seg, maxW.get(), maxS.get(), max, files.size(), f2files, hend,
      blocked, base[0], end[0], end[0] - base[0], base[3], end[3], end[3] - base[3], writeMs, series.size());
    String fl = String.format("FLUSHES arm=%s rep=%d entries=%s", arm, repNo,
      entries.stream().map(String::valueOf).collect(Collectors.joining(",")));
    System.out.println(cap);
    System.out.println(fl);
    LOG.info(cap);
    LOG.info(fl);
    Path dir = Paths.get(OUT);
    Files.createDirectories(dir);
    try (PrintWriter pw = new PrintWriter(Files.newBufferedWriter(dir.resolve(arm + "-rep" + repNo + ".csv")))) {
      pw.println("ms,h");
      for (long[] s : series) {
        pw.println(s[0] + "," + s[1]);
      }
    }
    try (PrintWriter pw = new PrintWriter(Files.newBufferedWriter(dir.resolve("readings.txt"),
      java.nio.file.StandardOpenOption.CREATE, java.nio.file.StandardOpenOption.APPEND))) {
      pw.println(cap);
      pw.println(fl);
    }
  }

  private void arm(String arm, long f, int t) throws Exception {
    System.out.println("ARM-BEGIN " + arm);
    rep(arm + "-warm", 0, f, t, WARM_TOTAL);
    for (int i = 1; i <= REPS; i++) {
      rep(arm, i, f, t, TOTAL);
    }
    System.out.println("ARM-END " + arm);
  }

  @Test
  public void a1_F1M_T1() throws Exception {
    arm("F1M-T1", 1 * MIB, 1);
  }

  @Test
  public void a2_F4M_T1() throws Exception {
    arm("F4M-T1", 4 * MIB, 1);
  }

  @Test
  public void a3_F16M_T1() throws Exception {
    arm("F16M-T1", 16 * MIB, 1);
  }

  @Test
  public void a4_F128M_T1() throws Exception {
    arm("F128M-T1", 128 * MIB, 1);
  }

  @Test
  public void a5_F1M_T8() throws Exception {
    arm("F1M-T8", 1 * MIB, 8);
  }
}
