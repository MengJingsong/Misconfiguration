/*
 * o110 stage-4 unit tier (case hbase.regionserver.hlog.splitlog.buffersize-getChunkToWrite-maxHeapUsage--autonomous,
 * B2 as amended A1-A4). Not upstream; lives only in the per-case source copy.
 *
 * mechanism: real OutputSink.WriterThread loop + real (Bounded)EntryBuffers, stub sink.
 * realSplit: real WALSplitter.splitWAL on a MiniDFSCluster WAL, bounded recovered-edits sink.
 *
 * maxTB = max(sampler reading of totalBuffered under controller.dataAvailable every 100 us,
 *             every "Used {} bytes of buffered edits" DEBUG parameter, captured exactly by an in-JVM log4j appender).
 * One line per arm "O110 ..." goes to target/o110-readings-<mode>.txt.
 */
package org.apache.hadoop.hbase.wal;

import java.io.File;
import java.io.FileWriter;
import java.io.IOException;
import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.LockSupport;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.HConstants;
import org.apache.hadoop.hbase.KeyValue;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.testclassification.RegionServerTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.apache.hadoop.hbase.util.ClassSize;
import org.apache.hadoop.hbase.util.CommonFSUtils;
import org.apache.hadoop.hbase.util.EnvironmentEdgeManager;
import org.apache.logging.log4j.Level;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.core.LogEvent;
import org.apache.logging.log4j.core.appender.AbstractAppender;
import org.apache.logging.log4j.core.config.Property;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag(RegionServerTests.TAG)
@Tag(MediumTests.TAG)
public class TestBoundedEntryBuffersCap {

  static final int M = Integer.getInteger("o110.M", 65536);
  static final int NREG = 10;
  static final int VLEN = 1000;
  static final long MiB = 1024L * 1024L;
  static final long[] CAPS = { 1 * MiB, 8 * MiB, 32 * MiB, 256 * MiB };
  static final TableName T = TableName.valueOf("t");
  static final byte[] F = Bytes.toBytes("f");
  static final byte[] Q = Bytes.toBytes("q");
  static final String MODE = System.getProperty("o110.mode", "run");

  static final HBaseTestingUtility TEST_UTIL = new HBaseTestingUtility();
  static PrintWriter out;

  // exact capture of EntryBuffers "Used {} bytes of buffered edits" parameters
  static final AtomicLong logMax = new AtomicLong();
  static final AtomicLong logCount = new AtomicLong();
  static AbstractAppender appender;

  @BeforeAll
  public static void setUp() throws Exception {
    File f = new File("target/o110-readings-" + MODE + ".txt");
    out = new PrintWriter(new FileWriter(f, true), true);
    emit("O110-START mode=" + MODE + " M=" + M + " jvmMaxHeap=" + Runtime.getRuntime().maxMemory()
      + " java=" + System.getProperty("java.version") + " gc=" + gcNames());
    appender = new AbstractAppender("o110", null, null, true, Property.EMPTY_ARRAY) {
      @Override
      public void append(LogEvent e) {
        String fmt = e.getMessage().getFormat();
        if (fmt != null && fmt.startsWith("Used {} bytes of buffered edits")) {
          Object p = e.getMessage().getParameters()[0];
          long v = ((Number) p).longValue();
          logCount.incrementAndGet();
          logMax.accumulateAndGet(v, Math::max);
        }
      }
    };
    appender.start();
    org.apache.logging.log4j.core.Logger lg =
      (org.apache.logging.log4j.core.Logger) LogManager.getLogger(EntryBuffers.class.getName());
    lg.addAppender(appender);
    lg.setLevel(Level.DEBUG);
    emit("O110-LOGGER level=" + lg.getLevel() + " debugEnabled="
      + org.slf4j.LoggerFactory.getLogger(EntryBuffers.class).isDebugEnabled());
  }

  @AfterAll
  public static void tearDown() throws Exception {
    emit("O110-END");
    out.close();
    TEST_UTIL.shutdownMiniDFSCluster();
  }

  static String gcNames() {
    StringBuilder sb = new StringBuilder();
    for (java.lang.management.GarbageCollectorMXBean b : java.lang.management.ManagementFactory
      .getGarbageCollectorMXBeans()) {
      sb.append(b.getName().replace(' ', '_')).append(',');
    }
    return sb.toString();
  }

  static synchronized void emit(String s) {
    System.out.println(s);
    out.println(s);
  }

  static byte[] region(int i) {
    return Bytes.toBytes("r" + (i % NREG));
  }

  static WAL.Entry entry(int i) {
    KeyValue kv = new KeyValue(Bytes.toBytes(i), F, Q, 1000L + i, KeyValue.Type.Put, new byte[VLEN]);
    WALEdit edit = new WALEdit();
    edit.add(kv);
    return new WAL.Entry(new WALKeyImpl(region(i), T, i + 1L, 1000L + i,
      HConstants.DEFAULT_CLUSTER_ID), edit);
  }

  /** accounted heap of one entry, exactly as EntryBuffers.RegionEntryBuffer.appendEntry computes it */
  static long accounted(WAL.Entry e) {
    return e.getEdit().heapSize() + ClassSize.align(2 * ClassSize.REFERENCE);
  }

  /** Sampler of totalBuffered under the lock it is written under. */
  static final class Sampler extends Thread {
    final Object lock;
    final EntryBuffers eb;
    final AtomicBoolean stop = new AtomicBoolean();
    long max = 0;
    long samples = 0;

    Sampler(Object lock, EntryBuffers eb) {
      super("o110-sampler");
      this.lock = lock;
      this.eb = eb;
      setDaemon(true);
    }

    @Override
    public void run() {
      while (!stop.get()) {
        long v;
        synchronized (lock) {
          v = eb.totalBuffered;
        }
        if (v > max) {
          max = v;
        }
        samples++;
        LockSupport.parkNanos(100_000L);
      }
      synchronized (lock) {
        long v = eb.totalBuffered;
        if (v > max) {
          max = v;
        }
      }
    }
  }

  static long median(List<Long> l) {
    if (l.isEmpty()) {
      return -1;
    }
    List<Long> c = new ArrayList<>(l);
    Collections.sort(c);
    return c.get(c.size() / 2);
  }

  static long min(List<Long> l) {
    long m = Long.MAX_VALUE;
    for (long v : l) {
      m = Math.min(m, v);
    }
    return l.isEmpty() ? -1 : m;
  }

  void mechanism(boolean bounded, long cap, long delayMs) throws Exception {
    final WALSplitter.PipelineController ctl = new WALSplitter.PipelineController();
    final EntryBuffers eb = bounded ? new BoundedEntryBuffers(ctl, cap) : new EntryBuffers(ctl, cap);
    final AtomicBoolean readDone = new AtomicBoolean(false);
    final AtomicLong chunksBeforeEnd = new AtomicLong();
    final AtomicLong chunksTotal = new AtomicLong();
    final AtomicLong maxChunk = new AtomicLong();
    final List<Long> tbAtTake = Collections.synchronizedList(new ArrayList<>());
    OutputSink sink = new OutputSink(ctl, eb, 3) {
      @Override
      protected int getNumOpenWriters() {
        return 0;
      }

      @Override
      protected void append(EntryBuffers.RegionEntryBuffer buf) throws IOException {
        long tb;
        synchronized (ctl.dataAvailable) {
          tb = eb.totalBuffered;
        }
        tbAtTake.add(tb);
        chunksTotal.incrementAndGet();
        if (!readDone.get()) {
          chunksBeforeEnd.incrementAndGet();
        }
        maxChunk.accumulateAndGet(buf.heapSize(), Math::max);
        if (delayMs > 0) {
          try {
            Thread.sleep(delayMs);
          } catch (InterruptedException ie) {
            throw new IOException(ie);
          }
        }
      }

      @Override
      protected List<Path> close() throws IOException {
        finishWriterThreads(false);
        return new ArrayList<>();
      }

      @Override
      protected Map<String, Long> getOutputCounts() {
        return Collections.emptyMap();
      }

      @Override
      protected int getNumberOfRecoveredRegions() {
        return 0;
      }

      @Override
      protected boolean keepRegionEvent(WAL.Entry entry) {
        return false;
      }
    };
    // build entries first so that the producer loop is only appendEntry
    List<WAL.Entry> entries = new ArrayList<>(M);
    long C = 0;
    long e0 = -1;
    boolean uniform = true;
    for (int i = 0; i < M; i++) {
      WAL.Entry en = entry(i);
      long a = accounted(en);
      if (e0 < 0) {
        e0 = a;
      } else if (a != e0) {
        uniform = false;
      }
      C += a;
      entries.add(en);
    }
    logMax.set(0);
    logCount.set(0);
    sink.startWriterThreads();
    Sampler s = new Sampler(ctl.dataAvailable, eb);
    s.start();
    long t0 = System.nanoTime();
    for (WAL.Entry en : entries) {
      eb.appendEntry(en);
    }
    readDone.set(true);
    long tRead = System.nanoTime() - t0;
    sink.close();
    s.stop.set(true);
    s.join();
    sink.closeThreadPool.shutdownNow();
    long endTB;
    synchronized (ctl.dataAvailable) {
      endTB = eb.totalBuffered;
    }
    long maxTB = Math.max(s.max, logMax.get());
    emit(String.format(
      "O110 test=mechanism bounded=%s cap=%d delayMs=%d e=%d uniform=%s M=%d C=%d maxTB=%d samplerMax=%d"
        + " logMax=%d logBlocks=%d samples=%d chunksBeforeEnd=%d chunksTotal=%d maxChunk=%d"
        + " tbAtTakeMin=%d tbAtTakeMedian=%d endTB=%d readMs=%d",
      bounded, cap, delayMs, e0, uniform, M, C, maxTB, s.max, logMax.get(), logCount.get(),
      s.samples, chunksBeforeEnd.get(), chunksTotal.get(), maxChunk.get(), min(tbAtTake),
      median(tbAtTake), endTB, tRead / 1_000_000L));
  }

  @Test
  public void testMechanism() throws Exception {
    // warm-up arm (discarded): same code path, small
    mechanism(true, 1 * MiB, 0);
    emit("O110-WARMUP-DONE");
    for (long cap : CAPS) {
      for (boolean bounded : new boolean[] { true, false }) {
        for (long d : new long[] { 0, 2 }) {
          mechanism(bounded, cap, d);
        }
      }
    }
  }

  @Test
  public void testRealSplit() throws Exception {
    Configuration conf = TEST_UTIL.getConfiguration();
    conf.set(WALFactory.WAL_PROVIDER, "filesystem");
    TEST_UTIL.startMiniDFSCluster(1);
    FileSystem fs = TEST_UTIL.getDFSCluster().getFileSystem();
    Path rootDir = TEST_UTIL.createRootDir();
    Path walRootDir = TEST_UTIL.createWALRootDir();
    WALFactory wals = new WALFactory(conf, "o110");
    Path walDir = new Path(walRootDir, AbstractFSWALProvider.getWALDirectoryName(
      ServerName.valueOf("o110", 16010, EnvironmentEdgeManager.currentTime()).toString()));
    fs.mkdirs(walDir);
    Path walPath = new Path(walDir, "wal.o110.0");
    long C = 0;
    long e0 = -1;
    try (WALProvider.Writer w = wals.createWALWriter(fs, walPath)) {
      for (int i = 0; i < M; i++) {
        WAL.Entry en = entry(i);
        long a = accounted(en);
        if (e0 < 0) {
          e0 = a;
        }
        C += a;
        w.append(en);
        if (i % 4096 == 4095) {
          w.sync(false);
        }
      }
      w.sync(false);
    }
    emit("O110-WAL path=" + walPath + " len=" + fs.getFileStatus(walPath).getLen() + " e=" + e0
      + " C=" + C);
    boolean warm = true;
    long[] caps = { 256 * MiB, 1 * MiB, 8 * MiB, 32 * MiB, 256 * MiB }; // first arm (256 MiB) is the discarded warm-up (fast: no per-chunk files)
    for (long cap : caps) {
      // fresh region dirs (recovered.edits from the previous arm removed)
      for (int r = 0; r < NREG; r++) {
        Path rd = CommonFSUtils.getRegionDir(rootDir, T, "r" + r);
        fs.delete(rd, true);
        fs.mkdirs(rd);
      }
      Configuration c = new Configuration(conf);
      c.setLong(WALSplitter.SPLIT_WAL_BUFFER_SIZE, cap);
      c.setBoolean(WALSplitter.SPLIT_WRITER_CREATION_BOUNDED, true);
      WALSplitter s = new WALSplitter(wals, c, walRootDir, fs, rootDir, fs);
      Field ebF = WALSplitter.class.getDeclaredField("entryBuffers");
      ebF.setAccessible(true);
      Field ctlF = EntryBuffers.class.getDeclaredField("controller");
      ctlF.setAccessible(true);
      final AtomicBoolean stop = new AtomicBoolean();
      final long[] smax = { 0, 0 };
      final String[] ebClass = { "none" };
      Thread sampler = new Thread(() -> {
        EntryBuffers eb = null;
        Object lock = null;
        while (!stop.get()) {
          try {
            if (eb == null) {
              eb = (EntryBuffers) ebF.get(s);
              if (eb != null) {
                lock = ((WALSplitter.PipelineController) ctlF.get(eb)).dataAvailable;
                ebClass[0] = eb.getClass().getSimpleName();
              }
            } else {
              long v;
              synchronized (lock) {
                v = eb.totalBuffered;
              }
              smax[0] = Math.max(smax[0], v);
              smax[1]++;
            }
          } catch (IllegalAccessException ex) {
            throw new RuntimeException(ex);
          }
          LockSupport.parkNanos(100_000L);
        }
      }, "o110-split-sampler");
      sampler.setDaemon(true);
      logMax.set(0);
      logCount.set(0);
      sampler.start();
      long t0 = System.nanoTime();
      WALSplitter.SplitWALResult res = s.splitWAL(fs.getFileStatus(walPath), null);
      long ms = (System.nanoTime() - t0) / 1_000_000L;
      stop.set(true);
      sampler.join();
      long sum = 0;
      for (long v : s.outputSink.getOutputCounts().values()) {
        sum += v;
      }
      long maxTB = Math.max(smax[0], logMax.get());
      emit(String.format(
        "O110 test=realSplit%s cap=%d e=%d M=%d C=%d maxTB=%d samplerMax=%d logMax=%d logBlocks=%d"
          + " samples=%d outputCount=%d regions=%d files=%d corrupt=%s finished=%s ebClass=%s ms=%d",
        warm ? "-WARMUP" : "", cap, e0, M, C, maxTB, smax[0], logMax.get(), logCount.get(), smax[1],
        sum, s.outputSink.getNumberOfRecoveredRegions(), s.outputSink.splits.size(),
        res.isCorrupt(), res.isFinished(), ebClass[0], ms));
      warm = false;
    }
  }
}
