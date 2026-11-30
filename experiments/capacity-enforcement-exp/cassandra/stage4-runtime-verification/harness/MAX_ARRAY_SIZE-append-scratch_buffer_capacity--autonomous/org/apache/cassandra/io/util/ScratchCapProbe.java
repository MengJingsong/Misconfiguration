package org.apache.cassandra.io.util;

// Stage-4 harness, order 169, unit tier U1 (case file B2c). Must be in this package: capacity() is package-private.
// Usage: ScratchCapProbe <totalMiB>
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.nio.BufferOverflowException;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

public class ScratchCapProbe
{
    static volatile long peak = 0;
    static final List<long[]> levels = new ArrayList<>();

    static BufferPoolMXBean direct()
    {
        for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
            if (b.getName().equals("direct")) return b;
        throw new IllegalStateException("no direct pool");
    }

    public static void main(String[] args) throws Exception
    {
        int totalMiB = Integer.parseInt(args[0]);
        final BufferPoolMXBean d = direct();
        final long t0 = System.currentTimeMillis();
        Thread sampler = new Thread(() -> {
            long last = -1;
            while (true)
            {
                long u = d.getMemoryUsed();
                if (u > peak) peak = u;
                if (last < 0 || Math.abs(u - last) > (1L << 20))
                {
                    synchronized (levels) { levels.add(new long[]{ System.currentTimeMillis() - t0, u }); }
                    last = u;
                }
                try { Thread.sleep(10); } catch (InterruptedException e) { return; }
            }
        });
        sampler.setDaemon(true);
        Thread.sleep(200);
        long baseline = d.getMemoryUsed();
        peak = baseline;
        sampler.start();
        Thread.sleep(100);
        System.out.println("MAX_ARRAY_SIZE=" + DataOutputBuffer.MAX_ARRAY_SIZE + " DOUBLING_THRESHOLD_MB=" + DataOutputBuffer.DOUBLING_THRESHOLD + " totalMiB=" + totalMiB);
        System.out.println("BASELINE_DIRECT=" + baseline);

        byte[] chunk = new byte[1 << 20];
        new Random(169).nextBytes(chunk);
        DataOutputBuffer dob = DataOutputBuffer.scratchBuffer.get();
        long cap = dob.capacity();
        long maxCap = cap;
        System.out.println("CAP chunk=0 capacity=" + cap);
        boolean threw = false;
        try
        {
            for (int i = 1; i <= totalMiB; i++)
            {
                dob.write(chunk);
                long c = dob.capacity();
                if (c != cap) { System.out.println("CAP chunk=" + i + " capacity=" + c); cap = c; maxCap = Math.max(maxCap, c); }
            }
        }
        catch (BufferOverflowException boe)
        {
            threw = true;
            System.out.println("THROW " + boe.getClass().getName() + " position=" + dob.position() + " capacity=" + dob.capacity());
            StackTraceElement[] st = boe.getStackTrace();
            for (int k = 0; k < Math.min(6, st.length); k++) System.out.println("  at " + st[k]);
        }
        maxCap = Math.max(maxCap, dob.capacity());
        Thread.sleep(100);
        long peakBefore = peak;
        System.out.println("NO_THROW=" + !threw + " FINAL_POSITION=" + dob.position() + " MAX_CAPACITY_SEEN=" + maxCap);
        dob.close();
        Thread.sleep(300);
        long after = d.getMemoryUsed();
        System.out.println("AFTER_CLOSE capacity=" + dob.capacity() + " direct=" + after + " deltaFromBaseline=" + (after - baseline));
        System.out.println("PEAK_DIRECT=" + peakBefore + " PEAK_ABOVE_BASELINE=" + (peakBefore - baseline));
        synchronized (levels)
        {
            for (long[] l : levels) System.out.println("LEVEL t_ms=" + l[0] + " direct=" + l[1] + " above=" + (l[1] - baseline));
        }
        System.out.println("RESULT " + (threw ? "BOE" : "ok"));
    }
}
