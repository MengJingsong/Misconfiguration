package org.apache.cassandra.io.util;

import java.lang.management.*;
import java.nio.BufferOverflowException;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

public class DobCapProbe
{
    static final List<Integer> ALLOCS = new ArrayList<>();

    // heap DOB whose allocate(size) records size == the value that passed line 131
    static class ProbeDOB extends DataOutputBuffer
    {
        @Override protected ByteBuffer allocate(int size) { ALLOCS.add(size); return ByteBuffer.allocate(size); }
    }

    static long direct()
    {
        for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
            if (b.getName().equals("direct")) return b.getTotalCapacity();
        return -1;
    }

    static long heapUsedAfterGc() { System.gc(); return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }

    public static void main(String[] args) throws Exception
    {
        String mode = args[0];                         // heap | direct
        org.apache.cassandra.config.DatabaseDescriptor.clientInitialization();
        int MAX = DataOutputBuffer.class.getDeclaredField("MAX_ARRAY_SIZE").getInt(null);   // reflective: not inlined (amendment D1)
        System.out.printf("MAX_ARRAY_SIZE=%d DOUBLING_THRESHOLD_MB=%d loadedFrom=%s%n", MAX, DataOutputBuffer.DOUBLING_THRESHOLD, DataOutputBuffer.class.getProtectionDomain().getCodeSource().getLocation());
        // sanity: the check at line 131 works when reached directly
        try { DataOutputBuffer.checkedArraySizeCast(MAX + 1L); System.out.println("L131 direct: NO THROW"); }
        catch (IllegalArgumentException e) { System.out.println("L131 direct: IAE as expected"); }

        long heap0 = heapUsedAfterGc(), direct0 = direct();
        DataOutputBuffer dob = mode.equals("heap") ? new ProbeDOB() : DataOutputBuffer.scratchBuffer.get();
        long written = 0, lastCap = dob.capacity();
        System.out.printf("GROW cap=%d written=%d direct=%d%n", lastCap, written, direct() - direct0);
        String outcome = "none";
        try
        {
            while (true)
            {
                dob.write(0);                          // 1 byte; every growth is doFlush(1)
                written++;
                long c = dob.capacity();
                if (c != lastCap) { System.out.printf("GROW cap=%d written=%d direct=%d%n", c, written, direct() - direct0); lastCap = c; }
            }
        }
        catch (BufferOverflowException e) { outcome = "BOE at " + e.getStackTrace()[0]; }
        catch (IllegalArgumentException e) { outcome = "IAE (line 131 fired) at " + e.getStackTrace()[0]; }
        catch (OutOfMemoryError e) { outcome = "OOM " + e.getMessage(); }
        System.out.printf("END outcome=%s written=%d finalCap=%d heapDelta=%d directDelta=%d allocs=%s%n",
                          outcome, written, dob.capacity(), heapUsedAfterGc() - heap0, direct() - direct0, ALLOCS);
        dob.close();
        System.out.printf("AFTER_CLOSE cap=%d directDelta=%d%n", dob.capacity(), direct() - direct0);
    }
}
