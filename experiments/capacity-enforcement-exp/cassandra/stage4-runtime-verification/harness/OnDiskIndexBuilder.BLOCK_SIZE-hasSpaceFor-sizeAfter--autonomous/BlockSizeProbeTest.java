package org.apache.cassandra.index.sasi.disk;

import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.List;

import org.junit.BeforeClass;
import org.junit.Test;

import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.db.BufferDecoratedKey;
import org.apache.cassandra.db.DecoratedKey;
import org.apache.cassandra.db.marshal.LongType;
import org.apache.cassandra.db.marshal.UTF8Type;
import org.apache.cassandra.dht.Murmur3Partitioner;
import org.apache.cassandra.io.util.File;
import org.apache.cassandra.utils.ByteBufferUtil;
import org.apache.cassandra.utils.ObjectSizes;

public class BlockSizeProbeTest
{
    static final int B = OnDiskIndexBuilder.BLOCK_SIZE;
    static final String DIR = System.getenv("PROBE_DIR");   // must be set, local disk
    static PrintWriter out;

    @BeforeClass
    public static void setup() throws Exception
    {
        DatabaseDescriptor.daemonInitialization();
        out = new PrintWriter(new FileWriter(DIR + "/probe-B" + B + ".csv", true), true);
        out.println("run,B,L,N,k_first,F_max,F_min_nonfinal,data_blocks,ptr_blocks,levels,block_buf_bytes,est_bytes,deep_bytes,file_bytes");
    }

    static DecoratedKey keyAt(long i)
    {
        return new BufferDecoratedKey(new Murmur3Partitioner.LongToken(i), ByteBufferUtil.bytes(i));
    }

    /** fixed-length, zero-padded decimal string of exactly L bytes; sorted order == numeric order */
    static ByteBuffer term(long i, int L)
    {
        String s = Long.toString(i);
        StringBuilder sb = new StringBuilder(L);
        for (int c = s.length(); c < L; c++) sb.append('0');
        return UTF8Type.instance.decompose(sb.append(s).toString());
    }

    static OnDiskIndexBuilder newBuilder()
    {
        return new OnDiskIndexBuilder(LongType.instance, UTF8Type.instance, OnDiskIndexBuilder.Mode.PREFIX);
    }

    static Object get(Object o, String name) throws Exception
    {
        for (Class<?> c = o.getClass(); c != null; c = c.getSuperclass())
        {
            try { Field f = c.getDeclaredField(name); f.setAccessible(true); return f.get(o); }
            catch (NoSuchFieldException ignore) { }
        }
        throw new NoSuchFieldException(name);
    }

    /** capacity of the DataOutputBufferFixed inside a level's in-process block */
    static int bufCap(Object level) throws Exception
    {
        Object block = get(level, "inProcessBlock");
        Object dob = get(block, "buffer");                 // MutableBlock.buffer (DataOutputBufferFixed)
        return ((ByteBuffer) get(dob, "buffer")).capacity(); // BufferedDataOutputStreamPlus.buffer
    }

    /** footprint as the check counts it: 4 (count) + 2n (offsets) + bytes up to the end of the last term */
    static long footprint(ByteBuffer f, int off, int trailer)
    {
        int n = f.getInt(off);
        int base = off + 4 + 2 * n;
        int last = f.getShort(off + 4 + 2 * (n - 1)) & 0xFFFF;
        int len = f.getShort(base + last) & 0x7FFF;          // VARIABLE term: 2-byte length (+partial bit)
        return 4 + 2L * n + last + 2 + len + trailer;        // trailer: 4 (pointer blockCnt) / 5 (data: 0x0 + int)
    }

    /** {dataBlocks, ptrBlocks, kFirst, Fmax, FminNonFinal} parsed from the written file */
    static long[] parse(String path) throws Exception
    {
        try (FileChannel ch = FileChannel.open(Paths.get(path), StandardOpenOption.READ))
        {
            ByteBuffer f = ch.map(FileChannel.MapMode.READ_ONLY, 0, ch.size());
            int p = (int) f.getLong((int) (ch.size() - 8));   // levelIndexPosition (OnDiskIndexBuilder.java:302-310)
            int numLevels = f.getInt(p); p += 4;
            long ptrBlocks = 0, fMax = 0, fMin = Long.MAX_VALUE, kFirst = -1;
            for (int l = 0; l < numLevels; l++)
            {
                int cnt = f.getInt(p); p += 4;
                for (int b = 0; b < cnt; b++, p += 8)
                    fMax = Math.max(fMax, footprint(f, (int) f.getLong(p), 4));
                ptrBlocks += cnt;
            }
            int dcnt = f.getInt(p); p += 4;
            for (int b = 0; b < dcnt; b++, p += 8)
            {
                int off = (int) f.getLong(p);
                long fp = footprint(f, off, 5);
                if (b == 0) kFirst = f.getInt(off);
                fMax = Math.max(fMax, fp);
                if (b < dcnt - 1) fMin = Math.min(fMin, fp);
            }
            return new long[]{ dcnt, ptrBlocks, kFirst, fMax, fMin == Long.MAX_VALUE ? -1 : fMin };
        }
    }

    void run(String id, int L, long N) throws Exception
    {
        OnDiskIndexBuilder b = newBuilder();
        for (long i = 0; i < N; i++)
            b.add(term(i, L), keyAt(i), i);
        long est = b.estimatedMemoryUse();
        long deep = ObjectSizes.measureDeep(b);
        String path = DIR + "/" + id + "-B" + B + ".db";
        b.finish(new File(path));
        List<?> levels = (List<?>) get(b, "levels");
        long bufBytes = bufCap(get(b, "dataLevel"));
        for (Object l : levels) bufBytes += bufCap(l);
        long size = new java.io.File(path).length();
        long[] r = parse(path);
        out.printf("%s,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d%n",
                   id, B, L, N, r[2], r[3], r[4], r[0], r[1], levels.size(), bufBytes, est, deep, size);
        new java.io.File(path).delete();
    }

    @Test public void r1() throws Exception { run("R1", 16,    10_000); }
    @Test public void r2() throws Exception { run("R2", 16,   100_000); }
    @Test public void r3() throws Exception { run("R3", 16, 1_000_000); }
    @Test public void r4() throws Exception { run("R4", 64,   100_000); }
    @Test public void r5() throws Exception { run("R5", 256,  100_000); }
    @Test public void r6() throws Exception { run("R6", 1000,  10_000); }

    /** positive control: the in-tree segment rule (PerSSTableIndexWriter.java:247) with a 1 MiB cap */
    @Test public void c1() throws Exception
    {
        final long cap = 1L << 20; final int L = 16; final long N = 100_000;
        OnDiskIndexBuilder b = newBuilder();
        int seg = 0; long maxEst = 0, maxDeep = 0;
        for (long i = 0; i < N; i++)
        {
            b.add(term(i, L), keyAt(i), i);
            if (b.estimatedMemoryUse() >= cap)
            {
                maxEst = Math.max(maxEst, b.estimatedMemoryUse());
                maxDeep = Math.max(maxDeep, ObjectSizes.measureDeep(b));
                seg++;
                b = newBuilder();
            }
        }
        if (!b.isEmpty()) { seg++; maxDeep = Math.max(maxDeep, ObjectSizes.measureDeep(b)); }
        out.printf("C1,%d,%d,%d,segments=%d,maxEst=%d,maxDeep=%d%n", B, L, N, seg, maxEst, maxDeep);
    }
}
