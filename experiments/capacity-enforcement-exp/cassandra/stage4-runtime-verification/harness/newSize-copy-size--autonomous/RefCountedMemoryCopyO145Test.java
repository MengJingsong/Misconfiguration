package org.apache.cassandra.cache;

import java.io.IOException;
import java.nio.file.*;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.*;
import org.junit.runner.RunWith;
import org.jboss.byteman.contrib.bmunit.BMRule;
import org.jboss.byteman.contrib.bmunit.BMUnitRunner;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.io.ISerializer;
import org.apache.cassandra.io.util.*;
import static org.junit.Assert.*;

@RunWith(BMUnitRunner.class)
public class RefCountedMemoryCopyO145Test
{
    static final long MiB = 1L << 20;
    public static final AtomicLong COPIES = new AtomicLong();

    @BeforeClass public static void init() { DatabaseDescriptor.daemonInitialization(); }

    static long rssKiB() throws IOException
    {
        for (String l : Files.readAllLines(Paths.get("/proc/self/status")))
            if (l.startsWith("VmRSS:")) return Long.parseLong(l.replaceAll("\\D+", ""));
        throw new IllegalStateException();
    }

    @Test
    public void copyAllocatesNewSize() throws Exception
    {
        long S = 128 * MiB;
        RefCountedMemory src = new RefCountedMemory(S);
        src.setMemory(0, S, (byte) 0x11);
        for (long n : new long[]{ 16 * MiB, 64 * MiB, 128 * MiB, 512 * MiB, 4096 * MiB })
        {
            System.gc(); Thread.sleep(200);
            long r0 = rssKiB();
            RefCountedMemory c = src.copy(n);
            long r1 = rssKiB();
            long copied = Math.min(S, n);
            assertEquals(0x11, c.getByte(copied - 1));
            long size = c.size();
            c.setMemory(0, n, (byte) 0x5A);
            long r2 = rssKiB();
            c.unreference();
            long r3 = rssKiB();
            System.out.printf("O145 unit n=%d size=%d copied=%d dRssCopyKiB=%d dRssTouchKiB=%d dRssFreeKiB=%d%n",
                              n, size, copied, r1 - r0, r2 - r0, r3 - r0);
            assertEquals(n, size);
        }
        try { src.copy(0); fail(); } catch (AssertionError e) { System.out.println("O145 unit n=0 AssertionError"); }
        try { RefCountedMemory h = src.copy(1L << 40); System.out.println("O145 unit n=1TiB size=" + h.size()); h.unreference(); }
        catch (OutOfMemoryError e) { System.out.println("O145 unit n=1TiB OutOfMemoryError"); }
        src.unreference();
    }

    static final ISerializer<byte[]> BYTES = new ISerializer<byte[]>()
    {
        public void serialize(byte[] b, DataOutputPlus out) throws IOException { out.writeInt(b.length); out.write(b); }
        public byte[] deserialize(DataInputPlus in) throws IOException { byte[] b = new byte[in.readInt()]; in.readFully(b); return b; }
        public long serializedSize(byte[] b) { return 4 + b.length; }
    };

    @Test
    @BMRule(name = "o145-count-copy",
            targetClass = "org.apache.cassandra.cache.RefCountedMemory",
            targetMethod = "copy(long)",
            targetLocation = "AT ENTRY",
            action = "org.apache.cassandra.cache.RefCountedMemoryCopyO145Test.COPIES.incrementAndGet()")
    public void positiveControlCacheCapBinds() throws Exception
    {
        byte[] v = new byte[(int) MiB];
        java.util.Arrays.fill(v, (byte) 0x33);
        for (long C : new long[]{ 32 * MiB, 128 * MiB })
        {
            COPIES.set(0);
            System.gc(); Thread.sleep(200);
            long r0 = rssKiB(), peak = 0;
            SerializingCache<Integer, byte[]> cache = SerializingCache.create(C, BYTES);
            for (int k = 0; k < 512; k++)
            {
                cache.put(k, v);
                peak = Math.max(peak, rssKiB() - r0);
                if (k % 64 == 63)
                    System.out.printf("O145 ctl C=%d k=%d entries=%d weighted=%d dRssKiB=%d%n",
                                      C, k, cache.size(), cache.weightedSize(), rssKiB() - r0);
            }
            System.out.printf("O145 ctl C=%d final entries=%d weighted=%d peakDRssKiB=%d copies=%d%n",
                              C, cache.size(), cache.weightedSize(), peak, COPIES.get());
            assertTrue(cache.weightedSize() <= C);
            assertEquals(0, COPIES.get());
            cache.clear();
        }
    }
}
