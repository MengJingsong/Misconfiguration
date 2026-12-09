/*
 * Stage-4 probe for case hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize-2--autonomous (order 59).
 * Copied into the per-case source copy only (hbase-server/src/test/java/org/apache/hadoop/hbase/mob/).
 * Never in the repository's systems/hbase/source.
 *
 * One test method per cache size C (B2b, amended A2): cap0, cap20, cap50, cap1000, plus instcheck (pre-freeze).
 * Each method is run in its own surefire fork (unit-run.sh) so every arm starts from a fresh JVM.
 * Environment (inherited by the surefire fork): O59_OUT (sample dir), O59_LIB (measure-lib dir),
 * O59_F / O59_K (files / rows per file; default 200 / 2000).
 */
package org.apache.hadoop.hbase.mob;

import java.io.File;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.LocatedFileStatus;
import org.apache.hadoop.fs.RemoteIterator;
import org.apache.hadoop.hbase.HBaseTestingUtility;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.client.ColumnFamilyDescriptorBuilder;
import org.apache.hadoop.hbase.client.Durability;
import org.apache.hadoop.hbase.client.Get;
import org.apache.hadoop.hbase.client.Mutation;
import org.apache.hadoop.hbase.client.Put;
import org.apache.hadoop.hbase.client.RegionInfo;
import org.apache.hadoop.hbase.client.RegionInfoBuilder;
import org.apache.hadoop.hbase.client.Result;
import org.apache.hadoop.hbase.client.TableDescriptor;
import org.apache.hadoop.hbase.client.TableDescriptorBuilder;
import org.apache.hadoop.hbase.regionserver.HMobStore;
import org.apache.hadoop.hbase.regionserver.HRegion;
import org.apache.hadoop.hbase.regionserver.HStoreFile;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Tag(MediumTests.TAG)
public class TestMobFileCacheCap {
  private static final Logger LOG = LoggerFactory.getLogger(TestMobFileCacheCap.class);
  private static final byte[] FAM = Bytes.toBytes("f");
  private static final byte[] QUAL = Bytes.toBytes("q");
  private static final int VLEN = 512;
  private static final String[] CLASSES = { "org.apache.hadoop.hbase.mob.CachedMobFile",
    "org.apache.hadoop.hbase.mob.MobFile", "org.apache.hadoop.hbase.regionserver.HStoreFile",
    "org.apache.hadoop.hbase.regionserver.StoreFileReader",
    "org.apache.hadoop.hbase.io.hfile.HFilePreadReader",
    "org.apache.hadoop.hbase.KeyValue$KeyOnlyKeyValue" };

  private final List<HRegion> regions = new ArrayList<>();
  private final List<MobFileCache> caches = new ArrayList<>();
  private HBaseTestingUtility util;

  @AfterEach
  public void tearDown() throws Exception {
    for (HRegion r : regions) {
      try {
        HBaseTestingUtility.closeRegionAndWAL(r);
      } catch (Exception e) {
        LOG.warn("close", e);
      }
    }
    for (MobFileCache c : caches) {
      c.shutdown();
    }
    if (util != null) {
      util.cleanupTestDir();
    }
  }

  @Test
  public void cap0() throws Exception {
    runCap(0, envInt("O59_F", 200), envInt("O59_K", 2000), false, "cap0");
  }

  @Test
  public void cap20() throws Exception {
    runCap(20, envInt("O59_F", 200), envInt("O59_K", 2000), false, "cap20");
  }

  @Test
  public void cap50() throws Exception {
    runCap(50, envInt("O59_F", 200), envInt("O59_K", 2000), true, "cap50");
  }

  @Test
  public void cap1000() throws Exception {
    runCap(1000, envInt("O59_F", 200), envInt("O59_K", 2000), false, "cap1000");
  }

  /** Pre-freeze instrument check: env O59_IC_C (cache size), small F/K given by O59_F/O59_K. */
  @Test
  public void instcheck() throws Exception {
    int c = envInt("O59_IC_C", 5);
    runCap(c, envInt("O59_F", 30), envInt("O59_K", 200), envInt("O59_IC_CONC", 0) == 1,
      "ic" + c);
  }

  private static int envInt(String k, int d) {
    String v = System.getenv(k);
    return v == null || v.isEmpty() ? d : Integer.parseInt(v);
  }

  private Configuration newConf(int c) {
    Configuration conf = util.getConfiguration();
    conf.setInt(MobConstants.MOB_FILE_CACHE_SIZE_KEY, c);
    conf.setFloat(MobConstants.MOB_CACHE_EVICT_REMAIN_RATIO, 0.5f);
    conf.setLong(MobConstants.MOB_CACHE_EVICT_PERIOD, 3600L);
    conf.setInt("hfile.index.block.max.size", 1048576);
    return conf;
  }

  private static final class Arm {
    HRegion region;
    MobFileCache cache;
    HMobStore store;
    FileSystem fs;
    List<org.apache.hadoop.fs.Path> mobFiles = new ArrayList<>();
  }

  private Arm createAndLoad(Configuration conf, String table, int c, int nFiles, int nRows)
    throws IOException {
    Arm a = new Arm();
    a.cache = new MobFileCache(conf);
    caches.add(a.cache);
    TableDescriptor htd = TableDescriptorBuilder.newBuilder(TableName.valueOf(table))
      .setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(FAM).setMobEnabled(true)
        .setMobThreshold(0).setBlocksize(256).build())
      .build();
    RegionInfo ri = RegionInfoBuilder.newBuilder(htd.getTableName()).build();
    a.region = HBaseTestingUtility.createRegionAndWAL(ri, util.getDataTestDir(table), conf, htd,
      a.cache);
    regions.add(a.region);
    a.store = (HMobStore) a.region.getStore(FAM);
    a.fs = a.region.getFilesystem();
    Random rnd = new Random(59L * 1000 + c);
    for (int b = 0; b < nFiles; b++) {
      Set<String> before = listMob(a);
      List<Mutation> batch = new ArrayList<>(nRows);
      for (int r = 0; r < nRows; r++) {
        byte[] v = new byte[VLEN];
        rnd.nextBytes(v);
        Put p = new Put(Bytes.toBytes(String.format("b%04d-r%05d", b, r)));
        p.addColumn(FAM, QUAL, v);
        p.setDurability(Durability.SKIP_WAL);
        batch.add(p);
        if (batch.size() == 500) {
          a.region.batchMutate(batch.toArray(new Mutation[0]));
          batch.clear();
        }
      }
      if (!batch.isEmpty()) {
        a.region.batchMutate(batch.toArray(new Mutation[0]));
      }
      a.region.flush(true);
      Set<String> after = listMob(a);
      after.removeAll(before);
      if (after.size() != 1) {
        throw new IOException("flush " + b + " created " + after.size() + " mob files: " + after);
      }
      a.mobFiles.add(new org.apache.hadoop.fs.Path(a.store.getPath(), after.iterator().next()));
    }
    return a;
  }

  private static Set<String> listMob(Arm a) throws IOException {
    Set<String> s = new HashSet<>();
    if (!a.fs.exists(a.store.getPath())) {
      return s;
    }
    RemoteIterator<LocatedFileStatus> it = a.fs.listFiles(a.store.getPath(), true);
    while (it.hasNext()) {
      String n = it.next().getPath().getName();
      if (!n.startsWith(".")) {
        s.add(n);
      }
    }
    return s;
  }

  /** Pass 1: end-to-end region.get; returns {maxSize, badValues}. */
  private static int[] pass1(Arm a, int nFiles) throws IOException {
    int max = 0, bad = 0;
    for (int b = 0; b < nFiles; b++) {
      Get g = new Get(Bytes.toBytes(String.format("b%04d-r00000", b)));
      g.setCacheBlocks(false);
      Result res = a.region.get(g);
      byte[] v = res.getValue(FAM, QUAL);
      if (v == null || v.length != VLEN) {
        bad++;
      }
      max = Math.max(max, a.cache.getCacheSize());
    }
    return new int[] { max, bad };
  }

  /** Pass 2: direct openFile/closeFile in b order (the readCell pair). */
  private static int pass2(Arm a) throws IOException {
    int max = 0;
    for (org.apache.hadoop.fs.Path p : a.mobFiles) {
      MobFile m = a.cache.openFile(a.fs, p, a.store.getCacheConfig(), a.store.getStoreContext());
      max = Math.max(max, a.cache.getCacheSize());
      a.cache.closeFile(m);
    }
    return max;
  }

  private void runCap(int c, int nFiles, int nRows, boolean conc, String arm) throws Exception {
    util = new HBaseTestingUtility();
    Configuration conf = newConf(c);
    String out = System.getenv("O59_OUT");
    File outDir = new File(out == null ? "/tmp/o59-out" : out, arm);
    outDir.mkdirs();
    line(arm, c, "START", "F=" + nFiles + " K=" + nRows + " pid=" + pid() + " xmx="
      + Runtime.getRuntime().maxMemory() + " gc=" + gcNames());

    // Main arm: create the region and load nFiles MOB files (one per flush).
    long t0 = System.currentTimeMillis();
    Arm a = createAndLoad(conf, "capt" + c, c, nFiles, nRows);
    line(arm, c, "LOADED", "files=" + a.mobFiles.size() + " ms=" + (System.currentTimeMillis() - t0));

    // Discarded warm-up arm (same workload, small; own region and cache), then closed.
    Arm w = createAndLoad(conf, "warm" + c, c, 3, 50);
    int[] wp1 = pass1(w, 3);
    pass2(w);
    // close the warm-up cache's readers (shutdown() alone leaves them open)
    for (org.apache.hadoop.fs.Path wp : w.mobFiles) {
      w.cache.evictFile(wp.getName());
    }
    HBaseTestingUtility.closeRegionAndWAL(w.region);
    regions.remove(w.region);
    w.cache.shutdown();
    line(arm, c, "WARMUP", "bad=" + wp1[1]);
    w = null;

    sample(arm, c, "before", a, outDir, -1);
    int[] p1 = pass1(a, nFiles);
    line(arm, c, "PASS1", "maxSize=" + p1[0] + " badValues=" + p1[1]);
    sample(arm, c, "p1", a, outDir, p1[0]);
    int max2 = pass2(a);
    line(arm, c, "PASS2", "maxSize=" + max2);
    sample(arm, c, "p2", a, outDir, max2);

    if (conc) {
      // Recorded-only concurrency sub-run (B2c.7): T=16 threads, disjoint 1/16 of the files each.
      final int t = 16;
      final AtomicInteger maxc = new AtomicInteger();
      final AtomicInteger errs = new AtomicInteger();
      final CountDownLatch start = new CountDownLatch(1);
      List<Thread> ths = new ArrayList<>();
      for (int i = 0; i < t; i++) {
        final int id = i;
        Thread th = new Thread(() -> {
          try {
            start.await();
            for (int j = id; j < a.mobFiles.size(); j += t) {
              MobFile m = a.cache.openFile(a.fs, a.mobFiles.get(j), a.store.getCacheConfig(),
                a.store.getStoreContext());
              maxc.accumulateAndGet(a.cache.getCacheSize(), Math::max);
              a.cache.closeFile(m);
            }
          } catch (Throwable e) {
            errs.incrementAndGet();
            LOG.warn("conc", e);
          }
        });
        th.start();
        ths.add(th);
      }
      start.countDown();
      for (Thread th : ths) {
        th.join();
      }
      line(arm, c, "PASS3", "threads=" + t + " maxSize=" + maxc.get() + " errors=" + errs.get());
      sample(arm, c, "p3", a, outDir, maxc.get());
    }
    line(arm, c, "END", "ok");
  }

  private static String gcNames() {
    StringBuilder sb = new StringBuilder();
    ManagementFactory.getGarbageCollectorMXBeans().forEach(b -> sb.append(b.getName()).append('|'));
    return sb.toString().replace(' ', '_');
  }

  private static long pid() {
    return Long.parseLong(ManagementFactory.getRuntimeMXBean().getName().split("@")[0]);
  }

  private static void line(String arm, int c, String phase, String rest) {
    String s = "O59 ARM=" + arm + " CAP=" + c + " PHASE=" + phase + " " + rest;
    LOG.info(s);
    System.out.println(s);
  }

  @SuppressWarnings("unchecked")
  private void sample(String arm, int c, String phase, Arm a, File outDir, int maxSize)
    throws Exception {
    // In-JVM readings first (no allocation-heavy work in between).
    Field mf = MobFileCache.class.getDeclaredField("map");
    mf.setAccessible(true);
    Map<String, CachedMobFile> map = (Map<String, CachedMobFile>) mf.get(a.cache);
    Field sff = MobFile.class.getDeclaredField("sf");
    sff.setAccessible(true);
    long idx = 0;
    int readers = 0;
    int refNot1 = 0;
    for (CachedMobFile cm : new ArrayList<>(map.values())) {
      HStoreFile sf = (HStoreFile) sff.get(cm);
      if (sf != null && sf.getReader() != null) {
        idx += sf.getReader().indexSize();
        readers++;
      }
      if (cm.getReferenceCount() != 1) {
        refNot1++;
      }
    }
    int mobFds = 0, allFds = 0;
    StringBuilder fdList = new StringBuilder();
    try (Stream<Path> st = Files.list(Paths.get("/proc/self/fd"))) {
      for (Path p : (Iterable<Path>) st::iterator) {
        allFds++;
        try {
          String target = Files.readSymbolicLink(p).toString();
          if (target.contains("/mobdir/")) {
            mobFds++;
            fdList.append(p.getFileName()).append(' ').append(target).append('\n');
          }
        } catch (IOException e) {
          // fd closed between list and readlink
        }
      }
    }
    Files.write(new File(outDir, phase + ".mobfds.txt").toPath(),
      fdList.toString().getBytes(StandardCharsets.UTF_8));
    System.gc();
    System.gc();
    long mxUsed = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    // TLAB-free live heap: measure-lib live-heap on this JVM (GC.run + run_finalization + histogram).
    String lib = System.getenv("O59_LIB");
    File json = new File(outDir, phase + ".heap.json");
    String heap = "NA";
    if (lib != null) {
      ProcessBuilder pb = new ProcessBuilder("python3", lib + "/jvm.py", "live-heap",
        String.valueOf(pid()), "--classes", String.join(",", CLASSES), "--top", "80");
      pb.redirectErrorStream(true);
      pb.redirectOutput(json);
      Process pr = pb.start();
      int rc = pr.waitFor();
      String js = new String(Files.readAllBytes(json.toPath()), StandardCharsets.UTF_8);
      java.util.regex.Matcher m =
        java.util.regex.Pattern.compile("\"live_bytes\":\\s*(\\d+)").matcher(js);
      heap = (rc == 0 && m.find()) ? m.group(1) : "NA";
    }
    line(arm, c, "SAMPLE", "at=" + phase + " size=" + a.cache.getCacheSize() + " maxSize="
      + maxSize + " miss=" + a.cache.getMissCount() + " access=" + a.cache.getAccessCount()
      + " evicted=" + a.cache.getEvictedFileCount() + " readers=" + readers + " refNot1=" + refNot1
      + " mobFds=" + mobFds + " allFds=" + allFds + " idxBytes=" + idx + " liveHeap=" + heap
      + " mxUsed=" + mxUsed + " heapJson=" + json.getName());
  }
}
