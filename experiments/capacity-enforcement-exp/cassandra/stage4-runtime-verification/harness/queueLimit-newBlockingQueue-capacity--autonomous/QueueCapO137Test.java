package org.apache.cassandra.metrics;

import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

import org.junit.BeforeClass;
import org.junit.Test;

import org.apache.cassandra.concurrent.ExecutorPlus;
import org.apache.cassandra.concurrent.ThreadPoolExecutorBase;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.net.MessagingService;

import static org.apache.cassandra.concurrent.ExecutorFactory.Global.executorFactory;

// Case file B2e step 1, with amendments S4-A2 (printf -> println(String.format)) and S4-A6 (warm MessagingService before h0); otherwise verbatim.
public class QueueCapO137Test
{
    static CountDownLatch latchA = new CountDownLatch(1);

    static final class BlockingSampler extends Sampler<ByteBuffer>
    {
        protected void insert(ByteBuffer item, long value)
        {
            try { latchA.await(10, TimeUnit.MINUTES); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        }
        public boolean isEnabled() { return true; }
        public boolean isActive() { return true; }
        public void beginSampling(int capacity, long durationMillis) {}
        public List<Sample<ByteBuffer>> finishSampling(int count) { return null; }
        public String toString(ByteBuffer value) { return ""; }
    }

    @BeforeClass
    public static void init() { DatabaseDescriptor.daemonInitialization(); }

    static long liveHeap() throws InterruptedException
    {
        for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
        return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    }

    static int dropped() { Integer d = MessagingService.instance().getDroppedMessages().get("_SAMPLE"); return d == null ? 0 : d; }

    @Test
    public void partA_shippedSamplerExecutor() throws Exception
    {
        ThreadPoolExecutorBase ex = (ThreadPoolExecutorBase) Sampler.samplerExecutor;
        BlockingSampler s = new BlockingSampler();
        dropped(); // S4-A6: build MessagingService before the baseline
        long h0 = liveHeap(); int d0 = dropped(); int sent = 0;
        System.out.println(String.format("O137A queueClass=%s capacity=%d", ex.getQueue().getClass().getName(),
                                          ex.getQueue().size() + ex.getQueue().remainingCapacity()));
        for (int target : new int[]{ 500, 1000, 1001, 1002, 2000, 5000 })
        {
            while (sent < target) { s.addSample(ByteBuffer.allocate(60_000), 1); sent++; }
            Thread.sleep(500);
            System.out.println(String.format("O137A N=%d pending=%d active=%d droppedDelta=%d heapDeltaMiB=%.1f",
                                             sent, ex.getPendingTaskCount(), ex.getActiveCount(), dropped() - d0,
                                             (liveHeap() - h0) / 1048576.0));
        }
        latchA.countDown();
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(60);
        while (ex.getPendingTaskCount() > 0 && System.nanoTime() < deadline) Thread.sleep(100);
        System.out.println(String.format("O137A drained pending=%d heapDeltaMiB=%.1f", ex.getPendingTaskCount(), (liveHeap() - h0) / 1048576.0));
    }

    @Test
    public void partB_queueLimitSweep() throws Exception
    {
        final int M = 20_000;
        for (int limit : new int[]{ 100, 1000, 10_000, Integer.MAX_VALUE })
        {
            AtomicLong drops = new AtomicLong();
            ExecutorPlus e = executorFactory().withJmxInternal().configureSequential("CapO137-" + limit)
                                              .withQueueLimit(limit)
                                              .withRejectedExecutionHandler((r, x) -> drops.incrementAndGet())
                                              .build();
            ThreadPoolExecutorBase ex = (ThreadPoolExecutorBase) e;
            CountDownLatch latch = new CountDownLatch(1);
            long h0 = liveHeap();
            e.execute(() -> { try { latch.await(10, TimeUnit.MINUTES); } catch (InterruptedException ie) { Thread.currentThread().interrupt(); } });
            Thread.sleep(200);
            for (int i = 0; i < M; i++)
            {
                final byte[] payload = new byte[16_384];
                e.execute(() -> { if (payload.length == 0) throw new AssertionError(); });
            }
            System.out.println(String.format("O137B L=%d queueClass=%s capacity=%d pending=%d active=%d drops=%d heapDeltaMiB=%.1f",
                                             limit, ex.getQueue().getClass().getName(),
                                             ex.getQueue().size() + ex.getQueue().remainingCapacity(),
                                             ex.getPendingTaskCount(), ex.getActiveCount(), drops.get(),
                                             (liveHeap() - h0) / 1048576.0));
            latch.countDown();
            e.shutdown();
            e.awaitTermination(2, TimeUnit.MINUTES);
            System.out.println(String.format("O137B L=%d afterShutdown heapDeltaMiB=%.1f", limit, (liveHeap() - h0) / 1048576.0));
        }
    }
}
