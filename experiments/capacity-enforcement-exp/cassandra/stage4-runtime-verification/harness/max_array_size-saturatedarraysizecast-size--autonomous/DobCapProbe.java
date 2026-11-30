package org.apache.cassandra.io.util;

import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.nio.BufferOverflowException;
import java.nio.ByteBuffer;

import org.apache.cassandra.config.DatabaseDescriptor;

public class DobCapProbe
{
    static long heapUsed() { System.gc(); return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed(); }
    static long directUsed()
    {
        for (BufferPoolMXBean b : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class))
            if (b.getName().equals("direct")) return b.getMemoryUsed();
        return -1;
    }

    public static void main(String[] args) throws Exception
    {
        DatabaseDescriptor.clientInitialization();
        String mode = args[0];                    // heap | scratch | fixed
        long total = Long.parseLong(args[1]);     // bytes to attempt
        int chunk = Integer.parseInt(args[2]);    // bytes per write call
        System.out.printf("MAX_ARRAY_SIZE=%d mode=%s total=%d chunk=%d%n", DataOutputBuffer.MAX_ARRAY_SIZE, mode, total, chunk);
        System.out.printf("BASELINE heapUsed=%d directUsed=%d%n", heapUsed(), directUsed());
        DataOutputBuffer dob = mode.equals("heap")    ? new DataOutputBuffer()
                             : mode.equals("scratch") ? DataOutputBuffer.scratchBuffer.get()
                             : new DataOutputBufferFixed(ByteBuffer.allocate(64 << 20));
        byte[] b = new byte[chunk];
        long lastCap = dob.capacity();
        System.out.printf("CAP %d at position=0%n", lastCap);
        long written = 0;
        String outcome = "COMPLETED";
        try
        {
            while (written < total)
            {
                int n = (int) Math.min(chunk, total - written);
                dob.write(b, 0, n);
                written += n;
                long cap = dob.capacity();
                if (cap != lastCap) { System.out.printf("CAP %d at position=%d%n", cap, dob.position()); lastCap = cap; }
            }
        }
        catch (BufferOverflowException e) { outcome = "OVERFLOW"; e.printStackTrace(System.out); }
        catch (OutOfMemoryError e)        { outcome = "OOM " + e.getMessage(); }
        System.out.printf("RESULT outcome=%s position=%d capacity=%d heapUsed=%d directUsed=%d%n",
                          outcome, dob.position(), dob.capacity(), heapUsed(), directUsed());
        dob.close();
        System.out.printf("AFTER_CLOSE capacity=%d heapUsed=%d directUsed=%d%n",
                          dob.buffer == null ? -1 : dob.capacity(), heapUsed(), directUsed());
    }
}
