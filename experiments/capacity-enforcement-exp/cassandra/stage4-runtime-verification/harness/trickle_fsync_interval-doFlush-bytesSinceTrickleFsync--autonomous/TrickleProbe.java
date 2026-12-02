package org.apache.cassandra.hints;

import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;

import org.apache.cassandra.config.Config;
import org.apache.cassandra.config.DataStorageSpec;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.io.util.File;
import org.apache.cassandra.io.util.SequentialWriter;
import org.apache.cassandra.io.util.SequentialWriterOption;

public class TrickleProbe
{
    // args: mode(sw|hints) trickle(true|false) intervalKiB dir totalMiB
    public static void main(String[] a) throws Exception
    {
        DatabaseDescriptor.toolInitialization();
        Config c = DatabaseDescriptor.getRawConfig();
        c.trickle_fsync = Boolean.parseBoolean(a[1]);
        c.trickle_fsync_interval = new DataStorageSpec.IntKibibytesBound(a[2] + "KiB");
        System.out.printf("CONF trickle=%s intervalKiB=%d intBytes=%d%n", DatabaseDescriptor.getTrickleFsync(),
                          DatabaseDescriptor.getTrickleFsyncIntervalInKiB(), DatabaseDescriptor.getTrickleFsyncIntervalInKiB() * 1024);
        if (a[0].equals("sw")) sw(new File(a[3]), Long.parseLong(a[4])); else hints(new File(a[3]), Long.parseLong(a[4]));
        System.exit(0);
    }

    static void sw(File dir, long totalMiB) throws Exception
    {
        // identical to IOOptions.fromDatabaseDescriptor().writerOptions (IOOptions.java:34-37)
        SequentialWriterOption opt = SequentialWriterOption.newBuilder()
                                     .trickleFsync(DatabaseDescriptor.getTrickleFsync())
                                     .trickleFsyncByteInterval(DatabaseDescriptor.getTrickleFsyncIntervalInKiB() * 1024)
                                     .build();
        Field op = SequentialWriter.class.getDeclaredField("bytesSinceTrickleFsync");
        op.setAccessible(true);
        long[] syncs = {0}, maxAtSync = {0};
        File f = new File(dir, "probe-sw.db");
        SequentialWriter w = new SequentialWriter(f, opt)
        {
            @Override protected void syncDataOnlyInternal()
            {
                try { maxAtSync[0] = Math.max(maxAtSync[0], op.getInt(this)); } catch (IllegalAccessException e) { throw new RuntimeException(e); }
                syncs[0]++;
                super.syncDataOnlyInternal();
            }
        };
        byte[] chunk = new byte[64 << 10];
        ThreadLocalRandom.current().nextBytes(chunk);
        long maxAfterWrite = 0;
        for (long i = 0; i < totalMiB * 16; i++) { w.write(chunk); maxAfterWrite = Math.max(maxAfterWrite, op.getInt(w)); }
        long trickleSyncs = syncs[0];
        w.finish();
        w.close();
        System.out.printf("SW trickleSyncs=%d syncsInclFinish=%d maxOperandAfterWrite=%d maxOperandAtSync=%d fileBytes=%d%n",
                          trickleSyncs, syncs[0], maxAfterWrite, maxAtSync[0], f.length());
    }

    static void hints(File dir, long totalMiB) throws Exception
    {
        HintsDescriptor d = new HintsDescriptor(UUID.randomUUID(), System.currentTimeMillis());
        ByteBuffer agg = ByteBuffer.allocateDirect(256 << 10);       // HintsWriteExecutor.WRITE_BUFFER_SIZE
        byte[] payload = new byte[4096];
        ThreadLocalRandom.current().nextBytes(payload);
        Field ls = HintsWriter.class.getDeclaredField("lastSyncPosition");
        ls.setAccessible(true);
        long sessionBytes = 8L << 20, written = 0;
        try (HintsWriter w = HintsWriter.create(dir, d))
        {
            while (written < (totalMiB << 20))
            {
                long pos;
                try (HintsWriter.Session s = w.newSession(agg))
                {
                    for (long b = 0; b < sessionBytes; b += 4096, written += 4096) s.append(ByteBuffer.wrap(payload));
                    pos = s.position();
                }
                System.out.printf("HINTS position=%d lastSyncPosition=%d%n", pos, ls.getLong(w));
                new ProcessBuilder("fincore", "--bytes", "--noheadings", "-o", "RES,SIZE,FILE", w.getFile().absolutePath())
                    .inheritIO().start().waitFor();
            }
        }
    }
}
