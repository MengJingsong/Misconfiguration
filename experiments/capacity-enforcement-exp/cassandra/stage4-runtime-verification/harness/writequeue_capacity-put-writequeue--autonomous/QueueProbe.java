import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.util.Random;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

import org.apache.cassandra.config.CassandraRelevantProperties;
import org.apache.cassandra.config.Config;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.db.Keyspace;
import org.apache.cassandra.io.sstable.CQLSSTableWriter;
import org.apache.cassandra.io.util.File;

/** args: sizeMiB  stall|free  totalRows  outDir  [holdSeconds=30] */
public class QueueProbe
{
    static long usedAfterGc() throws InterruptedException
    {
        for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
        return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
    }

    static boolean inPut(Thread t)
    {
        Thread.State s = t.getState();
        if (s != Thread.State.TIMED_WAITING && s != Thread.State.WAITING) return false;
        for (StackTraceElement e : t.getStackTrace())
            if (e.getClassName().equals("org.apache.cassandra.io.sstable.SSTableSimpleUnsortedWriter")
                && e.getMethodName().equals("put"))
                return true;
        return false;
    }

    public static void main(String[] args) throws Exception
    {
        final int sizeMiB = Integer.parseInt(args[0]);
        final boolean stall = args[1].equals("stall");
        final long totalRows = Long.parseLong(args[2]);
        final String outDir = args[3];
        final int hold = args.length > 4 ? Integer.parseInt(args[4]) : 30;
        System.out.println("PID=" + ProcessHandle.current().pid());

        File dir = new File(outDir);
        dir.tryCreateDirectories();
        DatabaseDescriptor.clientInitialization(true, () -> {
            Config c = new Config(); c.data_file_directories = new String[]{ outDir }; return c; });
        CassandraRelevantProperties.FORCE_LOAD_LOCAL_KEYSPACES.setBoolean(true);
        DatabaseDescriptor.setPartitionerUnsafe(org.apache.cassandra.dht.Murmur3Partitioner.instance);   // S4-D1
        Keyspace.setInitialized();

        CountDownLatch gate = new CountDownLatch(stall ? 1 : 0);
        AtomicInteger produced = new AtomicInteger();
        CQLSSTableWriter w = CQLSSTableWriter.builder()
            .inDirectory(dir)
            .forTable("CREATE TABLE probe_ks.t (k int PRIMARY KEY, v blob)")
            .using("INSERT INTO probe_ks.t (k, v) VALUES (?, ?)")
            .withMaxSSTableSizeInMiB(sizeMiB)
            .withSSTableProducedListener(s -> {           // runs on the DiskWriter thread (:225)
                produced.incrementAndGet();
                try { gate.await(); } catch (InterruptedException e) { throw new RuntimeException(e); }
            })
            .build();

        Field wf = CQLSSTableWriter.class.getDeclaredField("writer"); wf.setAccessible(true);
        Object inner = wf.get(w);
        Field cs = inner.getClass().getDeclaredField("currentSize"); cs.setAccessible(true);
        Field mx = inner.getClass().getDeclaredField("maxSStableSizeInBytes"); mx.setAccessible(true);
        System.out.println("WRITER=" + inner.getClass().getName() + " maxBytes=" + mx.getLong(inner));

        final long base = usedAfterGc();
        System.out.printf("BASE heapMiB=%.1f%n", base / 1048576.0);
        AtomicLong accepted = new AtomicLong();
        Thread producer = new Thread(() -> {
            Random r = new Random(42);
            byte[] b = new byte[1024];
            try
            {
                for (int i = 0; i < totalRows; i++)
                {
                    r.nextBytes(b);
                    w.addRow(i, ByteBuffer.wrap(b.clone()));
                    accepted.incrementAndGet();
                }
            }
            catch (Exception e) { throw new RuntimeException(e); }
        }, "probe-producer");
        long t0 = System.nanoTime();
        producer.start();

        if (stall)
        {
            int hits = 0;
            while (hits < 3 && producer.isAlive() && System.nanoTime() - t0 < 300_000_000_000L)
            {
                Thread.sleep(100);
                hits = inPut(producer) ? hits + 1 : 0;
            }
            System.out.println("STATE " + (hits >= 3 ? "blocked-in-put" : producer.isAlive() ? "timeout" : "producer-finished"));
            for (int t = 0; t <= hold; t += 5)
            {
                long h = usedAfterGc();
                System.out.printf("HOLD t=%ds accepted=%d currentSize=%d produced=%d inPut=%b heapDeltaMiB=%.1f%n",
                                  t, accepted.get(), cs.getLong(inner), produced.get(), inPut(producer), (h - base) / 1048576.0);
                Thread.sleep(5000);
            }
            gate.countDown();
        }
        else
        {
            while (producer.isAlive())
            {
                long h = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
                System.out.printf("FREE t=%.1fs accepted=%d currentSize=%d produced=%d inPut=%b heapUsedMiB=%.1f%n",
                                  (System.nanoTime() - t0) / 1e9, accepted.get(), cs.getLong(inner), produced.get(), inPut(producer), h / 1048576.0);
                Thread.sleep(1000);
            }
        }
        producer.join();
        w.close();
        System.out.printf("RESULT accepted=%d produced=%d%n", accepted.get(), produced.get());
        System.exit(0);
    }
}
