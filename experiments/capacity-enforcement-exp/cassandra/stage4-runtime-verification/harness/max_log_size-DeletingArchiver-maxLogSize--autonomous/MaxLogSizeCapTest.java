/*
 * Stage-4 harness, case max_log_size-DeletingArchiver-maxLogSize--autonomous (order 57), unit tier B2.
 * Reviewed 2026-11-25 (attempt on ms0640): adds seen= to U2S (S4-A9).
 * Not upstream. Copied into $W/test/unit/org/apache/cassandra/utils/binlog/ by run-unit.sh.
 *
 * Output lines (stdout -> build/test/output/TEST-*.xml system-out and the test log):
 *   U1,<M>,<k>,<C_k>,<D_k>,<surviving>,<expected C_k>
 *   U2S,<label>,<M>,<t_ms>,<C>,<R>,<A>,<cq4count>,<fifoSize>,<untrackedRolled>,<R_tracked>,<phase>,meta=<b>,seen=<n>  (seen: S4-A9)
 *   U2EV,<label>,<M>,<t_ms>,<C_before>,<C_after>          (counter change seen by the sampler)
 *   U2END,<label>,... summary
 */
package org.apache.cassandra.utils.binlog;

import java.io.File; // checkstyle: permit this import
import java.lang.reflect.Field;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Queue;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

import org.junit.BeforeClass;
import org.junit.Test;

import net.openhft.chronicle.queue.RollCycles;
import net.openhft.chronicle.wire.WireOut;
import org.apache.cassandra.config.DatabaseDescriptor;

import static org.junit.Assert.assertTrue;

public class MaxLogSizeCapTest
{
    static final long F = 1_048_576L;
    static final int U1_FILES = 20;

    static Path base() throws Exception
    {
        Path b = Paths.get(System.getProperty("cap.base", "build/o57-unit")).toAbsolutePath();
        Files.createDirectories(b);
        return b;
    }

    static void out(String s)
    {
        System.out.println(s);
    }

    @BeforeClass
    public static void setup()
    {
        DatabaseDescriptor.daemonInitialization();
    }

    // ---------------------------------------------------------------- U1
    void u1(long M) throws Exception
    {
        Path dir = Files.createTempDirectory(base(), "u1-" + M + "-");
        Random rnd = new Random(57);
        List<File> files = new ArrayList<>();
        for (int i = 0; i < U1_FILES; i++)
        {
            byte[] b = new byte[(int) F];
            rnd.nextBytes(b);
            Path p = dir.resolve(String.format("f%02d.cq4", i + 1));
            Files.write(p, b);
            files.add(p.toFile());
        }
        DeletingArchiver da = new DeletingArchiver(M);
        int bad = 0;
        out("U1H,M,k,C_k,D_k(released files still on disk),surviving released,expected,allFilesOnDisk,kept");
        for (int k = 1; k <= U1_FILES; k++)
        {
            da.onReleased(1, files.get(k - 1));
            long c = da.getBytesInStoreFiles();
            long d = 0;
            int surv = 0;
            StringBuilder kept = new StringBuilder();
            long dAll = 0;
            for (int i = 0; i < files.size(); i++)
            {
                File f = files.get(i);
                if (!f.exists()) continue;
                dAll += f.length();
                if (i < k)   // released so far (S4-D1: D_k counts released files only)
                {
                    d += f.length();
                    surv++;
                    kept.append(f.getName().substring(1, 3)).append(' ');
                }
            }
            long exp = M < F ? 0 : F * Math.min(k, M / F);
            if (c != exp || d != exp || c > M) bad++;
            out("U1," + M + ',' + k + ',' + c + ',' + d + ',' + surv + ',' + exp + ",allFilesOnDisk=" + dAll + ",kept=" + kept.toString().trim());
        }
        out("U1END,M=" + M + ",mismatches=" + bad);
        for (File f : files) f.delete();
        Files.deleteIfExists(dir);
        assertTrue("U1 M=" + M + " mismatches=" + bad, bad == 0);
    }

    @Test public void u1_M1048575() throws Exception { u1(1_048_575L); }
    @Test public void u1_M5MiB() throws Exception { u1(5_242_880L); }
    @Test public void u1_M10_5MiB() throws Exception { u1(11_010_048L); }
    @Test public void u1_M100MiB() throws Exception { u1(104_857_600L); }

    // ---------------------------------------------------------------- U2
    static final int PAYLOAD = 262_144;
    static final int RATE = 40;            // records per second
    static final int SECONDS = 30;

    static class Rec extends BinLog.ReleaseableWriteMarshallable
    {
        final byte[] p;
        Rec(byte[] p) { this.p = p; }
        protected long version() { return 0; }
        protected String type() { return "o57"; }
        protected void writeMarshallablePayload(WireOut wire) { wire.write("p").bytes(p); }
        public void release() { }
    }

    static long cq4Size(File f) { return f.exists() ? f.length() : 0; }

    void u2(String label, long M) throws Exception
    {
        Path dir = base().resolve(label);
        if (Files.exists(dir))
            Files.walk(dir).sorted(Comparator.reverseOrder()).forEach(p -> p.toFile().delete());
        Files.createDirectories(dir);
        out("U2BEGIN," + label + ",M=" + M + ",dir=" + dir + ",epochms=" + System.currentTimeMillis());

        BinLog binLog = new BinLog.Builder().path(dir)
                                            .rollCycle(RollCycles.TEST_SECONDLY.toString())
                                            .blocking(true)
                                            .maxQueueWeight(64 << 20)
                                            .maxLogSize(M)
                                            .build(true);
        Field af = BinLog.class.getDeclaredField("archiver");
        af.setAccessible(true);
        DeletingArchiver da = (DeletingArchiver) af.get(binLog);
        Field qf = DeletingArchiver.class.getDeclaredField("chronicleStoreFiles");
        qf.setAccessible(true);
        @SuppressWarnings("unchecked") Queue<File> fifo = (Queue<File>) qf.get(da);

        final long t0 = System.currentTimeMillis();
        final AtomicBoolean run = new AtomicBoolean(true);
        final AtomicLong maxCAfter = new AtomicLong();
        final AtomicLong violC = new AtomicLong(), violR = new AtomicLong(), violDir = new AtomicLong();
        final String[] phase = { "write" };
        out("U2H,label,M,t_ms,C,R,A,cq4count,fifoSize,untrackedRolled,R_tracked,phase,meta,seen");
        final java.util.Set<String> seenNames = new java.util.HashSet<>();
        Thread sampler = new Thread(() -> {
            long lastC = -1;
            while (run.get())
            {
                try
                {
                    long c; List<File> tracked;
                    synchronized (da) { c = da.getBytesInStoreFiles(); tracked = new ArrayList<>(fifo); }
                    File[] cq = dir.toFile().listFiles((d, n) -> n.endsWith(".cq4"));
                    if (cq == null) cq = new File[0];
                    Arrays.sort(cq, Comparator.comparing(File::getName));
                    for (File f0 : cq) seenNames.add(f0.getName());
                    long R = 0, A = 0, rTracked = 0; int untracked = 0;
                    for (int i = 0; i < cq.length; i++)
                    {
                        long s = cq4Size(cq[i]);
                        if (i == cq.length - 1 && phase[0].equals("write")) { A = s; continue; }
                        R += s;
                        boolean inFifo = false;
                        for (File t : tracked) if (t.getName().equals(cq[i].getName())) { inFifo = true; break; }
                        if (inFifo) rTracked += s; else untracked++;
                    }
                    long meta = 0;
                    File[] mf = dir.toFile().listFiles((d, n) -> n.endsWith(".cq4t"));
                    if (mf != null) for (File m : mf) meta += m.length();
                    long t = System.currentTimeMillis() - t0;
                    if (c != lastC)
                    {
                        out("U2EV," + label + ',' + M + ',' + t + ',' + lastC + ',' + c);
                        lastC = c;
                    }
                    if (c > M) violC.incrementAndGet();
                    if (untracked == 0 && R > c) violR.incrementAndGet();
                    if (R > M && untracked == 0) violDir.incrementAndGet();
                    maxCAfter.accumulateAndGet(c, Math::max);
                    out("U2S," + label + ',' + M + ',' + t + ',' + c + ',' + R + ',' + A + ',' + cq.length + ',' +
                        tracked.size() + ',' + untracked + ',' + rTracked + ',' + phase[0] + ",meta=" + meta + ",seen=" + seenNames.size());
                    Thread.sleep(200);
                }
                catch (InterruptedException e) { return; }
                catch (Throwable e) { out("U2ERR," + e); }
            }
        }, "o57-sampler");
        sampler.setDaemon(true);
        sampler.start();

        Random rnd = new Random(5757);
        byte[][] pool = new byte[16][];
        for (int i = 0; i < pool.length; i++) { pool[i] = new byte[PAYLOAD]; rnd.nextBytes(pool[i]); }
        long start = System.nanoTime();
        long periodNs = TimeUnit.SECONDS.toNanos(1) / RATE;
        int n = RATE * SECONDS;
        for (int i = 0; i < n; i++)
        {
            long target = start + i * periodNs;
            long wait = target - System.nanoTime();
            if (wait > 0) TimeUnit.NANOSECONDS.sleep(wait);
            binLog.put(new Rec(pool[i % pool.length]));
        }
        long writeMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start);
        Thread.sleep(1500);
        phase[0] = "stopped";
        binLog.stop();
        Thread.sleep(1500);
        run.set(false);
        sampler.join(5000);

        long c; int fifoSize;
        synchronized (da) { c = da.getBytesInStoreFiles(); fifoSize = fifo.size(); }
        File[] cq = dir.toFile().listFiles((d, nm) -> nm.endsWith(".cq4"));
        long onDisk = 0; StringBuilder sb = new StringBuilder();
        if (cq != null) { Arrays.sort(cq, Comparator.comparing(File::getName)); for (File f : cq) { onDisk += f.length(); sb.append(f.getName()).append(':').append(f.length()).append(' '); } }
        out("U2END," + label + ",M=" + M + ",records=" + n + ",writeMs=" + writeMs + ",finalC=" + c + ",fifo=" + fifoSize +
            ",cq4=" + (cq == null ? 0 : cq.length) + ",cq4bytes=" + onDisk + ",maxC=" + maxCAfter.get() +
            ",samplesCgtM=" + violC.get() + ",samplesRgtC_whenAllTracked=" + violR.get() + ",samplesRgtM_whenAllTracked=" + violDir.get() + ",files=" + sb.toString().trim());
    }

    static long S()
    {
        String s = System.getProperty("cap.S");
        if (s == null) throw new IllegalStateException("-Dcap.S not set");
        return Long.parseLong(s);
    }

    @Test public void u2_calibrate() throws Exception { u2("u2_calibrate", 1L << 40); }
    @Test public void u2_half() throws Exception { u2("u2_half", Math.round(S() / 2.0)); }
    @Test public void u2_1_5() throws Exception { u2("u2_1_5", Math.round(S() * 1.5)); }
    @Test public void u2_3_5() throws Exception { u2("u2_3_5", Math.round(S() * 3.5)); }
}
