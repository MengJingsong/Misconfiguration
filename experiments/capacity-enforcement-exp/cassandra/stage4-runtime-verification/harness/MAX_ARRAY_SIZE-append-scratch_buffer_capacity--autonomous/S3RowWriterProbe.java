// Stage-4 harness, order 169, unit tier U2 (case file B2c, with the 2026-11-29 key amendment).
// Usage: S3RowWriterProbe <N> <outDir>
import java.io.File;
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;

import org.apache.cassandra.io.sstable.CQLSSTableWriter;

public class S3RowWriterProbe
{
    static volatile long peakDirect = 0, peakHeap = 0;
    static final List<long[]> levels = new ArrayList<>();

    public static void main(String[] args) throws Exception
    {
        int n = Integer.parseInt(args[0]);
        String outDir = args[1];
        BufferPoolMXBean dtmp = null;
        for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
            if (b.getName().equals("direct")) dtmp = b;
        final BufferPoolMXBean d = dtmp;
        final MemoryMXBean mem = ManagementFactory.getMemoryMXBean();
        final long t0 = System.currentTimeMillis();

        System.out.println("N=" + n + " outDir=" + outDir + " allocate_type=" + System.getProperty("cassandra.dob.allocate_type") +
                           " DOB_DOUBLING_THRESHOLD_MB=" + System.getProperty("cassandra.DOB_DOUBLING_THRESHOLD_MB") +
                           " maxHeap=" + Runtime.getRuntime().maxMemory() +
                           " jvmArgs=" + ManagementFactory.getRuntimeMXBean().getInputArguments());

        CQLSSTableWriter w = CQLSSTableWriter.builder().inDirectory(outDir)
            .forTable("CREATE TABLE ks.t (pk int PRIMARY KEY, m map<int, blob>) WITH compression = {'enabled':'false'}")
            .using("UPDATE ks.t SET m = m + ? WHERE pk = ?").sorted().build();

        Random rnd = new Random(169);
        int key = 0;
        int calls = 0;
        while (key < n)
        {
            Map<Integer, ByteBuffer> map = new HashMap<>();
            for (int j = 0; j < 14 && key < n; j++, key++)
            {
                byte[] v = new byte[1 << 20];
                rnd.nextBytes(v);
                map.put(key, ByteBuffer.wrap(v));
            }
            w.addRow(map, 1);
            calls++;
        }
        System.out.println("ADDED entries=" + key + " calls=" + calls);

        System.gc();
        Thread.sleep(500);
        long baseline = d.getMemoryUsed();
        long heapBase = mem.getHeapMemoryUsage().getUsed();
        peakDirect = baseline; peakHeap = heapBase;
        Thread sampler = new Thread(() -> {
            long last = -1;
            while (true)
            {
                long u = d.getMemoryUsed();
                long h = mem.getHeapMemoryUsage().getUsed();
                if (u > peakDirect) peakDirect = u;
                if (h > peakHeap) peakHeap = h;
                if (last < 0 || Math.abs(u - last) > (1L << 20))
                {
                    synchronized (levels) { levels.add(new long[]{ System.currentTimeMillis() - t0, u }); }
                    last = u;
                }
                try { Thread.sleep(10); } catch (InterruptedException e) { return; }
            }
        });
        sampler.setDaemon(true);
        sampler.start();
        Thread.sleep(100);
        System.out.println("BASELINE_DIRECT=" + baseline + " BASELINE_HEAP=" + heapBase);

        String result;
        try
        {
            w.close(); // writes the single partition -> SortedTableWriter.append
            result = "ok";
        }
        catch (Throwable t)
        {
            result = "fail " + t.getClass().getName();
            System.out.println("EXCEPTION " + t.getClass().getName() + ": " + t.getMessage());
            for (Throwable c = t.getCause(); c != null; c = c.getCause())
                System.out.println("CAUSE " + c.getClass().getName() + ": " + c.getMessage());
            t.printStackTrace(System.out);
        }
        Thread.sleep(300);
        long pd = peakDirect, ph = peakHeap;
        long after = d.getMemoryUsed();
        System.out.println("PEAK_DIRECT=" + pd + " PEAK_DIRECT_ABOVE_BASELINE=" + (pd - baseline));
        System.out.println("PEAK_HEAP=" + ph + " PEAK_HEAP_ABOVE_BASELINE=" + (ph - heapBase));
        System.out.println("AFTER_DIRECT=" + after + " AFTER_ABOVE_BASELINE=" + (after - baseline));
        synchronized (levels)
        {
            for (long[] l : levels) System.out.println("LEVEL t_ms=" + l[0] + " direct=" + l[1] + " above=" + (l[1] - baseline));
        }
        File[] files = new File(outDir).listFiles();
        if (files != null)
            for (File f : files) System.out.println("FILE " + f.getName() + " " + f.length());
        System.out.println("RESULT " + result);
        System.exit(0);
    }
}
