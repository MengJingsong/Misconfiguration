package org.apache.cassandra.db.guardrails;

import java.lang.management.ManagementFactory;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Consumer;

import org.junit.BeforeClass;
import org.junit.Test;

import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.db.Directories;
import org.apache.cassandra.db.marshal.Int32Type;
import org.apache.cassandra.gms.ApplicationState;
import org.apache.cassandra.index.sai.StorageAttachedIndex;
import org.apache.cassandra.service.ClientState;
import org.apache.cassandra.service.StorageService;
import org.apache.cassandra.service.disk.usage.DiskUsageBroadcaster;
import org.apache.cassandra.service.disk.usage.DiskUsageMonitor;
import org.apache.cassandra.service.disk.usage.DiskUsageState;
import org.apache.cassandra.utils.FBUtilities;

public class CapacitySetVerifyTest extends GuardrailTester
{
    @BeforeClass
    public static void noCopies()
    {
        // test/conf has incremental_backups: true; hard links would be double-counted by folderSize
        DatabaseDescriptor.setIncrementalBackupsEnabled(false);
        DatabaseDescriptor.setAutoSnapshot(false);
    }

    private static void out(String s) { System.out.println("VERIFY," + s); }

    private static long threadAllocated()
    {
        return ((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean())
               .getThreadAllocatedBytes(Thread.currentThread().getId());
    }

    private static ByteBuffer ascii(int n)
    {
        byte[] b = new byte[n];
        ThreadLocalRandom r = ThreadLocalRandom.current();
        for (int i = 0; i < n; i++) b[i] = (byte) ('a' + r.nextInt(26));
        return ByteBuffer.wrap(b);
    }

    private static ByteBuffer blob(int n)
    {
        byte[] b = new byte[n];
        ThreadLocalRandom.current().nextBytes(b);
        return ByteBuffer.wrap(b);
    }

    private StorageAttachedIndex sai(String name)
    {
        return (StorageAttachedIndex) getCurrentColumnFamilyStore().indexManager.getIndexByName(name);
    }

    // P1: StorageAttachedIndex.java:823
    @Test
    public void p1TermSize() throws Throwable
    {
        for (String fail : new String[]{ "8KiB", "64KiB", "1MiB" })  // S4-A2: 64KiB added
            for (int size : new int[]{ 4096, 65536 })
            {
                guardrails().setSaiStringTermSizeThreshold("1KiB", fail);
                createTable("CREATE TABLE %s (k int PRIMARY KEY, v text)");
                String idx = createIndex("CREATE INDEX ON %s(v) USING 'sai'");
                disableCompaction();
                ByteBuffer probe = null;
                for (int i = 0; i < 200; i++)
                {
                    ByteBuffer v = ascii(size);
                    if (i == 0) probe = v.duplicate();
                    execute(superClientState, "INSERT INTO %s (k, v) VALUES (" + i + ", ?)", Collections.singletonList(v));
                }
                long memIdx = sai(idx).memtableIndexManager().estimatedMemIndexMemoryUsed();
                int hits = execute("SELECT k FROM %s WHERE v = ?", probe).size();
                flush();
                out("P1,fail=" + fail + ",termBytes=" + size + ",rows=200,memtableIndexBytes=" + memIdx
                    + ",probeHits=" + hits + ",saiDiskBytes=" + sai(idx).diskUsage()
                    + ",baseLiveDiskBytes=" + getCurrentColumnFamilyStore().metric.liveDiskSpaceUsed.getCount());
                if (fail.equals("1MiB") && size == 65536)
                {
                    guardrails().setSaiStringTermSizeThreshold("1KiB", "8KiB");
                    compact();
                    out("P1-compaction,fail=8KiB-after-1MiB,termBytes=65536,saiDiskBytes=" + sai(idx).diskUsage()
                        + ",probeHits=" + execute("SELECT k FROM %s WHERE v = ?", probe).size());
                }
            }
        guardrails().setSaiStringTermSizeThreshold("1KiB", "8KiB");
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v text)");
        createIndex("CREATE INDEX ON %s(v) USING 'sai'");
        String outcome;
        try { execute(userClientState, "INSERT INTO %s (k, v) VALUES (0, ?)", Collections.singletonList(ascii(65536))); outcome = "accepted"; }
        catch (RuntimeException e) { outcome = e.getClass().getSimpleName(); }
        out("P1-client,user=ordinary,fail=8KiB,termBytes=65536,outcome=" + outcome);
    }

    // P2: QueryController.java:331
    @Test
    public void p2IndexesPerQuery() throws Throwable
    {
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v int)");
        String idx = createIndex("CREATE INDEX ON %s(v) USING 'sai'");
        disableCompaction();
        int made = 0;
        for (int checkpoint : new int[]{ 8, 32, 128 })
        {
            while (made < checkpoint)
            {
                for (int j = 0; j < 10; j++)
                    execute("INSERT INTO %s (k, v) VALUES (?, ?)", made * 10 + j, j);
                flush();
                made++;
            }
            long liveDisk = getCurrentColumnFamilyStore().metric.liveDiskSpaceUsed.getCount();
            long saiDisk = sai(idx).diskUsage();
            int viewSize = sai(idx).view().getIndexes().size();
            for (int fail : new int[]{ -1, 16, 64 })  // S4-A2: 64 added
            {
                guardrails().setSaiSSTableIndexesPerQueryThreshold(-1, fail);
                List<Long> allocs = new ArrayList<>();
                String outcome = "ok";
                int rows = -1;
                for (int rep = 0; rep < 70; rep++)
                {
                    long before = threadAllocated();
                    try { rows = execute("SELECT k FROM %s WHERE v = 5").size(); }
                    catch (RuntimeException e) { outcome = e.getClass().getSimpleName() + ":" + e.getMessage(); }
                    long after = threadAllocated();
                    if (rep >= 20) allocs.add(after - before);
                }
                Collections.sort(allocs);
                out("P2,sstables=" + checkpoint + ",viewIndexes=" + viewSize + ",fail=" + fail + ",rows=" + rows
                    + ",medianAllocBytes=" + allocs.get(allocs.size() / 2) + ",baseLiveDiskBytes=" + liveDisk
                    + ",saiDiskBytes=" + saiDisk
                    // S4-A3: disk read again after this fail value's queries
                    + ",liveDiskAfter=" + getCurrentColumnFamilyStore().metric.liveDiskSpaceUsed.getCount()
                    + ",saiDiskAfter=" + sai(idx).diskUsage()
                    + ",outcome=" + outcome.replace(',', ';'));
            }
        }
        guardrails().setSaiSSTableIndexesPerQueryThreshold(32, -1);
    }

    // P3: DiskUsageMonitor.java:194
    @Test
    public void p3DiskUsage() throws Throwable
    {
        Consumer<DiskUsageState> notifier = s -> DiskUsageBroadcaster.instance.onChange(
            FBUtilities.getBroadcastAddressAndPort(), ApplicationState.DISK_USAGE,
            StorageService.instance.valueFactory.diskUsage(s.name()));
        Object[][] variants = { { "user", 50 }, { "super", 50 }, { "user", -1 }, { "user", 70 }, { "user-lwt", 50 } };  // S4-A2: user/70 added
        for (Object[] variant : variants)
        {
            String who = (String) variant[0];
            int fail = (Integer) variant[1];
            ClientState state = who.equals("super") ? superClientState : userClientState;
            createTable("CREATE TABLE %s (k int PRIMARY KEY, v blob) WITH compression = {'enabled': false}");
            disableCompaction();
            guardrails().setDataDiskUsageMaxDiskSize("512MiB");
            guardrails().setDataDiskUsagePercentageThreshold(fail > 0 ? 40 : -1, fail);
            DiskUsageMonitor.instance.updateLocalState(DiskUsageMonitor.instance.getDiskUsage(), notifier);
            String insert = "INSERT INTO %s (k, v) VALUES (?, ?)" + (who.equals("user-lwt") ? " IF NOT EXISTS" : "");
            for (int round = 0; round < 100; round++)
            {
                int ok = 0, rejected = 0;
                String err = "";
                for (int i = 0; i < 1000; i++)
                {
                    try { execute(state, insert, Arrays.asList(Int32Type.instance.decompose(round * 1000 + i), blob(4096))); ok++; }
                    catch (RuntimeException e) { rejected++; err = e.getClass().getSimpleName(); }
                }
                flush();
                double ratio = DiskUsageMonitor.instance.getDiskUsage();
                DiskUsageMonitor.instance.updateLocalState(ratio, notifier);
                long raw = 0;
                for (Directories.DataDirectory d : Directories.dataDirectories.getAllDirectories())
                    raw += d.getRawSize();
                out("P3,who=" + who + ",fail=" + fail + ",round=" + round + ",accepted=" + ok + ",rejected=" + rejected
                    + ",err=" + err + ",ratio=" + ratio + ",state=" + DiskUsageMonitor.instance.state()
                    + ",dataDirRawBytes=" + raw
                    + ",tableLiveBytes=" + getCurrentColumnFamilyStore().metric.liveDiskSpaceUsed.getCount());
                if (rejected == 1000) break;
            }
            execute("DROP TABLE %s");
            guardrails().setDataDiskUsagePercentageThreshold(-1, -1);
            DiskUsageMonitor.instance.updateLocalState(0.0, notifier);
        }
        guardrails().setDataDiskUsageMaxDiskSize(null);
    }
}
