package org.apache.cassandra.io.util;

// Instrument check for JfrDob: one heap DOB grown by 1 MiB writes to >= 10,000,000 bytes; prints its final capacity.
public class JfrKnownAnswer
{
    public static void main(String[] a) throws Exception
    {
        DataOutputBuffer d = new DataOutputBuffer();
        byte[] chunk = new byte[1 << 20];
        while (d.position() < 10_000_000) d.write(chunk);
        System.out.println("KNOWN_FINAL_CAPACITY=" + d.capacity());
        d.close();
    }
}
