/*
 * Stage-4 probe for case hbase.mob.file.cache.size-openFile-mobFileMaxCacheSize--autonomous (queue order 58).
 * Not upstream code. Copied into the per-case source copy at
 * hbase-server/src/test/java/org/apache/hadoop/hbase/mob/TestMobFileCacheBound.java and run with
 *   mvn -B -pl hbase-server test -Dhadoop.profile=3.0 -Dtest=TestMobFileCacheBound#<method> -DfailIfNoTests=false
 * Knob: env MOBCACHE_SIZE (or -Dmobcache.size) = hbase.mob.file.cache.size for both caches of the fork.
 * Output: env O58_OUT (directory): summary-<mode>-S<S>.txt, trajectory, live-heap JSON files.
 * Every reading line starts with "O58-"; markers "O58-MARK" bracket the measured window in the log.
 */
package org.apache.hadoop.hbase.mob;

import java.io.BufferedReader;
import java.io.File;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FileStatus;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.hbase.Cell;
import org.apache.hadoop.hbase.CellUtil;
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
import org.apache.hadoop.hbase.regionserver.BloomType;
import org.apache.hadoop.hbase.regionserver.HMobStore;
import org.apache.hadoop.hbase.regionserver.HRegion;
import org.apache.hadoop.hbase.testclassification.MediumTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

@Tag(MediumTests.TAG)
public class TestMobFileCacheBound {
  private static final Logger LOG = LoggerFactory.getLogger(TestMobFileCacheBound.class);
  private static final byte[] FAM = Bytes.toBytes("f");
  private static final byte[] QUAL = Bytes.toBytes("q");
  private static final int VALUE_LEN = 1100;
  private static final int K = intProp("O58_K", "o58.k", 1000); // rows (= MOB cells) per MOB file
  private static final int F = intProp("O58_F", "o58.f", 200); // measured MOB files
  private static final int FW = intProp("O58_FW", "o58.fw", 12); // warm-up MOB files (own cache)
  private static final int T = 32; // concurrent threads
  private static final int ROUNDS = intProp("O58_ROUNDS", "o58.rounds", 6); // T x ROUNDS <= F
  private static final String LIB = System.getenv().getOrDefault("O58_LIB",
    "/proj/misconfiguration-PG0/git-repos/Misconfiguration/experiments/measure-lib");
  private static final String[] CLASSES = { "org.apache.hadoop.hbase.mob.CachedMobFile",
    "org.apache.hadoop.hbase.io.hfile.HFilePreadReader",
    "org.apache.hadoop.hbase.regionserver.HStoreFile",
    "org.apache.hadoop.hbase.regionserver.StoreFileReader" };

  private static int intProp(String env, String prop, int dflt) {
    String v = System.getProperty(prop);
    if (v == null || v.isEmpty()) {
      v = System.getenv(env);
    }
    return (v == null || v.isEmpty()) ? dflt : Integer.parseInt(v.trim());
  }

  private final int s = intProp("MOBCACHE_SIZE", "mobcache.size", 1000);
  private final File out = new File(System.getenv().getOrDefault("O58_OUT", "target/o58"));
  private PrintWriter sum;

  private void emit(String line) {
    LOG.info(line);
    sum.println(line);
    sum.flush();
  }

  private static TableDescriptor td(String name) {
    return TableDescriptorBuilder.newBuilder(TableName.valueOf(name))
      .setColumnFamily(ColumnFamilyDescriptorBuilder.newBuilder(FAM).setMobEnabled(true)
        .setMobThreshold(1000).setBlocksize(1024).setBloomFilterType(BloomType.ROW).build())
      .build();
  }

  private static String row(String p, int r, int k) {
    return String.format("%s%03d-k%04d", p, r, k);
  }

  /** rounds x K puts (each a MOB cell), one flush per round = one MOB file per round. */
  private static void load(HRegion region, String p, int rounds, Random rnd) throws IOException {
    for (int r = 0; r < rounds; r++) {
      Mutation[] batch = new Mutation[K];
      for (int k = 0; k < K; k++) {
        byte[] v = new byte[VALUE_LEN];
        rnd.nextBytes(v);
        Put put = new Put(Bytes.toBytes(row(p, r, k)));
        put.setDurability(Durability.SKIP_WAL);
        put.addColumn(FAM, QUAL, v);
        batch[k] = put;
      }
      region.batchMutate(batch);
      region.flush(true);
    }
  }

  private static int mobFileCount(HRegion region) throws IOException {
    HMobStore store = (HMobStore) region.getStore(FAM);
    FileSystem fs = store.getFileSystem();
    FileStatus[] st = fs.listStatus(store.getPath());
    int n = 0;
    for (FileStatus f : st) {
      if (f.isFile() && !f.getPath().getName().startsWith(".")) {
        n++;
      }
    }
    return n;
  }

  /** [data fds, .crc fds] of this JVM pointing into the MOB dir of table tn. */
  private static int[] mobFds(String tn) {
    int data = 0, crc = 0;
    File[] fds = new File("/proc/self/fd").listFiles();
    if (fds == null) {
      return new int[] { -1, -1 };
    }
    for (File fd : fds) {
      try {
        String t = Files.readSymbolicLink(fd.toPath()).toString();
        if (t.contains("/mobdir/") && t.contains("/" + tn + "/")) {
          if (t.endsWith(".crc")) {
            crc++;
          } else {
            data++;
          }
        }
      } catch (IOException | UnsupportedOperationException e) {
        // fd closed meanwhile
      }
    }
    return new int[] { data, crc };
  }

  private static String pid() {
    return ManagementFactory.getRuntimeMXBean().getName().split("@")[0];
  }

  /** measure-lib live-heap of this JVM (GC + finalization + class histogram Total). */
  private long[] liveHeap(String tag) throws Exception {
    List<String> cmd = new ArrayList<>();
    cmd.add("python3");
    cmd.add(LIB + "/jvm.py");
    cmd.add("live-heap");
    cmd.add(pid());
    cmd.add("--classes");
    cmd.add(String.join(",", CLASSES));
    ProcessBuilder pb = new ProcessBuilder(cmd).redirectErrorStream(true);
    Process p = pb.start();
    StringBuilder sb = new StringBuilder();
    try (BufferedReader br =
      new BufferedReader(new InputStreamReader(p.getInputStream(), StandardCharsets.UTF_8))) {
      String l;
      while ((l = br.readLine()) != null) {
        sb.append(l).append('\n');
      }
    }
    p.waitFor();
    String json = sb.toString();
    Files.write(Paths.get(out.getPath(), "livheap-" + tag + ".json"),
      json.getBytes(StandardCharsets.UTF_8));
    long[] r = new long[1 + CLASSES.length];
    Matcher m = Pattern.compile("\"live_bytes\"\\s*:\\s*(\\d+)").matcher(json);
    r[0] = m.find() ? Long.parseLong(m.group(1)) : -1;
    for (int i = 0; i < CLASSES.length; i++) {
      Matcher mc = Pattern.compile(Pattern.quote("\"" + CLASSES[i] + "\"")
        + "\\s*:\\s*\\{\\s*\"instances\"\\s*:\\s*(\\d+)").matcher(json);
      r[1 + i] = mc.find() ? Long.parseLong(mc.group(1)) : -1;
    }
    return r;
  }

  private static String heapStr(long[] h) {
    return "live=" + h[0] + " CachedMobFile=" + h[1] + " HFilePreadReader=" + h[2] + " HStoreFile="
      + h[3] + " StoreFileReader=" + h[4];
  }

  private static boolean okValue(Result res) {
    Cell c = res.getColumnLatestCell(FAM, QUAL);
    return c != null && c.getValueLength() == VALUE_LEN && CellUtil.cloneValue(c).length == VALUE_LEN;
  }

  private Configuration conf(HBaseTestingUtility util) {
    Configuration conf = util.getConfiguration();
    conf.setInt(MobConstants.MOB_FILE_CACHE_SIZE_KEY, s);
    conf.setLong(MobConstants.MOB_CACHE_EVICT_PERIOD, 86400L);
    conf.setFloat(MobConstants.MOB_CACHE_EVICT_REMAIN_RATIO, 0.5f);
    return conf;
  }

  private HRegion region(HBaseTestingUtility util, Configuration conf, String name,
    MobFileCache cache) throws IOException {
    TableDescriptor td = td(name);
    RegionInfo ri = RegionInfoBuilder.newBuilder(td.getTableName()).build();
    return HBaseTestingUtility.createRegionAndWAL(ri, util.getDataTestDir(), conf, td, cache);
  }

  /** Common set-up: measured region (F files) + warm-up region (FW files, own cache), warm reads. */
  private Object[] setUp(String mode) throws Exception {
    out.mkdirs();
    sum = new PrintWriter(Files.newBufferedWriter(Paths.get(out.getPath(),
      "summary-" + mode + "-S" + s + ".txt"), StandardCharsets.UTF_8));
    HBaseTestingUtility util = HBaseTestingUtility.createLocalHTU();
    Configuration conf = conf(util);
    emit("O58-CONF mode=" + mode + " S=" + s + " K=" + K + " F=" + F + " FW=" + FW + " xmx="
      + Runtime.getRuntime().maxMemory() + " gc="
      + ManagementFactory.getGarbageCollectorMXBeans().get(0).getName() + " pid=" + pid()
      + " confSize=" + conf.getInt(MobConstants.MOB_FILE_CACHE_SIZE_KEY, -1));
    Random rnd = new Random(58);
    MobFileCache cache = new MobFileCache(conf);
    HRegion region = region(util, conf, "mobbound", cache);
    long t0 = System.currentTimeMillis();
    load(region, "r", F, rnd);
    int files = mobFileCount(region);
    emit("O58-LOAD table=mobbound mobFiles=" + files + " loadMs=" + (System.currentTimeMillis() - t0)
      + " cacheSize=" + cache.getCacheSize());
    // discarded warm-up arm: same workload, small, separate region and cache of the same size
    MobFileCache warmCache = new MobFileCache(conf);
    HRegion warm = region(util, conf, "mobwarm", warmCache);
    load(warm, "w", FW, rnd);
    int wbad = 0;
    for (int r = 0; r < FW; r++) {
      if (!okValue(warm.get(new Get(Bytes.toBytes(row("w", r, 0)))))) {
        wbad++;
      }
    }
    emit("O58-WARM mobFiles=" + mobFileCount(warm) + " gets=" + FW + " bad=" + wbad
      + " warmCacheSize=" + warmCache.getCacheSize() + " measuredCacheSize=" + cache.getCacheSize());
    return new Object[] { util, region, cache, warm, warmCache };
  }

  private void tearDown(Object[] st) throws IOException {
    HBaseTestingUtility util = (HBaseTestingUtility) st[0];
    HBaseTestingUtility.closeRegionAndWAL((HRegion) st[1]);
    HBaseTestingUtility.closeRegionAndWAL((HRegion) st[3]);
    ((MobFileCache) st[2]).shutdown();
    ((MobFileCache) st[4]).shutdown();
    util.cleanupTestDir();
    sum.close();
  }

  @Test
  public void serialBound() throws Exception {
    Object[] st = setUp("serial");
    HRegion region = (HRegion) st[1];
    MobFileCache cache = (MobFileCache) st[2];
    long[] h0 = liveHeap("serial-S" + s + "-base");
    int[] fd0 = mobFds("mobbound");
    emit("O58-BASE " + heapStr(h0) + " mobFds=" + fd0[0] + " crcFds=" + fd0[1] + " cacheSize="
      + cache.getCacheSize());
    emit("O58-MARK measured-start");
    int max = 0, bad = 0, fdMax = 0;
    try (PrintWriter tr = new PrintWriter(Files.newBufferedWriter(
      Paths.get(out.getPath(), "trajectory-serial-S" + s + ".tsv"), StandardCharsets.UTF_8))) {
      tr.println("i\tcacheSize\tevicted\tmiss\tmobFds\tcrcFds");
      for (int r = 0; r < F; r++) {
        if (!okValue(region.get(new Get(Bytes.toBytes(row("r", r, 0)))))) {
          bad++;
        }
        int c = cache.getCacheSize();
        int[] fd = mobFds("mobbound");
        max = Math.max(max, c);
        fdMax = Math.max(fdMax, fd[0]);
        tr.println(r + "\t" + c + "\t" + cache.getEvictedFileCount() + "\t" + cache.getMissCount()
          + "\t" + fd[0] + "\t" + fd[1]);
      }
    }
    emit("O58-MARK measured-end");
    int fin = cache.getCacheSize();
    int[] fd1 = mobFds("mobbound");
    long[] h1 = liveHeap("serial-S" + s + "-end");
    emit("O58-END " + heapStr(h1) + " mobFds=" + fd1[0] + " crcFds=" + fd1[1]);
    emit("O58-RESULT mode=serial S=" + s + " F=" + F + " gets=" + F + " bad=" + bad + " maxSize=" + max
      + " finalSize=" + fin + " evicted=" + cache.getEvictedFileCount() + " miss="
      + cache.getMissCount() + " access=" + cache.getAccessCount() + " mobFdsEnd=" + fd1[0]
      + " mobFdsMax=" + fdMax + " crcFdsEnd=" + fd1[1] + " dCached=" + (h1[1] - h0[1]) + " dPread="
      + (h1[2] - h0[2]) + " dHStoreFile=" + (h1[3] - h0[3]) + " dSFReader=" + (h1[4] - h0[4])
      + " dLive=" + (h1[0] - h0[0]));
    tearDown(st);
  }

  @Test
  public void concurrentOvershoot() throws Exception {
    Object[] st = setUp("concurrent");
    final HRegion region = (HRegion) st[1];
    final MobFileCache cache = (MobFileCache) st[2];
    long[] h0 = liveHeap("concurrent-S" + s + "-base");
    int[] fd0 = mobFds("mobbound");
    emit("O58-BASE " + heapStr(h0) + " mobFds=" + fd0[0] + " crcFds=" + fd0[1] + " cacheSize="
      + cache.getCacheSize());
    final AtomicBoolean stop = new AtomicBoolean(false);
    final AtomicInteger maxSize = new AtomicInteger(0);
    final AtomicInteger maxFd = new AtomicInteger(0);
    final AtomicInteger samples = new AtomicInteger(0);
    // two samplers: cache size (map.size(), spin with yield) and MOB data fds (every ~1 ms)
    Thread sampler = new Thread(() -> {
      while (!stop.get()) {
        maxSize.accumulateAndGet(cache.getCacheSize(), Math::max);
        samples.incrementAndGet();
        Thread.yield();
      }
    }, "o58-sampler-size");
    final AtomicInteger fdSamples = new AtomicInteger(0);
    Thread fdSampler = new Thread(() -> {
      while (!stop.get()) {
        maxFd.accumulateAndGet(mobFds("mobbound")[0], Math::max);
        fdSamples.incrementAndGet();
        try {
          Thread.sleep(1);
        } catch (InterruptedException e) {
          return;
        }
      }
    }, "o58-sampler-fd");
    final CyclicBarrier barrier = new CyclicBarrier(T);
    final AtomicInteger bad = new AtomicInteger(0);
    final AtomicInteger errors = new AtomicInteger(0);
    List<Thread> ts = new ArrayList<>();
    emit("O58-MARK measured-start");
    sampler.start();
    fdSampler.start();
    Thread.sleep(50);
    for (int t = 0; t < T; t++) {
      final int tt = t;
      Thread th = new Thread(() -> {
        try {
          for (int round = 0; round < ROUNDS; round++) {
            barrier.await();
            int r = round * T + tt;
            if (!okValue(region.get(new Get(Bytes.toBytes(row("r", r, 0)))))) {
              bad.incrementAndGet();
            }
          }
        } catch (Throwable e) {
          errors.incrementAndGet();
          LOG.error("O58-ERROR reader " + tt, e);
        }
      }, "o58-reader-" + t);
      ts.add(th);
      th.start();
    }
    for (Thread th : ts) {
      th.join();
    }
    Thread.sleep(50);
    stop.set(true);
    sampler.join();
    fdSampler.join();
    emit("O58-MARK measured-end");
    int fin = cache.getCacheSize();
    int[] fd1 = mobFds("mobbound");
    long[] h1 = liveHeap("concurrent-S" + s + "-end");
    emit("O58-END " + heapStr(h1) + " mobFds=" + fd1[0] + " crcFds=" + fd1[1]);
    emit("O58-RESULT mode=concurrent S=" + s + " T=" + T + " rounds=" + ROUNDS + " gets="
      + (T * ROUNDS) + " bad=" + bad.get() + " errors=" + errors.get() + " sampledMaxSize="
      + maxSize.get() + " samples=" + samples.get() + " fdSamples=" + fdSamples.get() + " finalSize=" + fin + " evicted="
      + cache.getEvictedFileCount() + " miss=" + cache.getMissCount() + " mobFdsEnd=" + fd1[0]
      + " sampledMaxFds=" + maxFd.get() + " crcFdsEnd=" + fd1[1] + " dCached=" + (h1[1] - h0[1])
      + " dPread=" + (h1[2] - h0[2]) + " dLive=" + (h1[0] - h0[0]));
    tearDown(st);
  }
}
