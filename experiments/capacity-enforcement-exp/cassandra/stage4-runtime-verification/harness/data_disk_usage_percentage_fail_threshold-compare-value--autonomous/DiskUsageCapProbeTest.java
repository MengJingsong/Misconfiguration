package org.apache.cassandra.db.guardrails;

import java.io.FileWriter;
import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Consumer;
import org.junit.Test;
import org.apache.cassandra.config.DatabaseDescriptor;          // stage-4 fix D1, 2026-11-29
import org.apache.cassandra.db.Directories;
import org.apache.cassandra.db.marshal.Int32Type;
import org.apache.cassandra.gms.ApplicationState;
import org.apache.cassandra.locator.InetAddressAndPort;
import org.apache.cassandra.service.StorageService;
import org.apache.cassandra.service.disk.usage.*;
import org.apache.cassandra.utils.FBUtilities;
import static org.junit.Assert.*;

public class DiskUsageCapProbeTest extends GuardrailTester
{
    static final long MiB = 1L << 20;
    final DiskUsageMonitor m = new DiskUsageMonitor();
    final InetAddressAndPort self = FBUtilities.getBroadcastAddressAndPort();
    final Consumer<DiskUsageState> notifier = s -> DiskUsageBroadcaster.instance.onChange(
        self, ApplicationState.DISK_USAGE, StorageService.instance.valueFactory.diskUsage(s.name()));

    long rawUsed() { long u = 0; for (Directories.DataDirectory d : Directories.dataDirectories.getAllDirectories()) u += d.getRawSize(); return u; }

    void run(String name, int warn, int fail) throws Throwable
    {
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v blob) WITH compression = {'enabled': false}");
        getCurrentColumnFamilyStore().disableAutoCompaction();   // stage-4 fix D1, 2026-11-29
        DatabaseDescriptor.setIncrementalBackupsEnabled(false);    // stage-4 fix D1, 2026-11-29
        flush();
        long used0 = rawUsed() + m.getAllMemtableSize();
        long M = Math.max((used0 + 100 * MiB + MiB - 1) / MiB, (10 * used0 + MiB - 1) / MiB);
        guardrails().setDataDiskUsageMaxDiskSize(M + "MiB");
        guardrails().setDataDiskUsagePercentageThreshold(warn, fail);
        m.updateLocalState(m.getDiskUsage(), notifier);
        long n = (long) Math.ceil((0.95 * M * MiB - used0) / MiB) + 20;
        byte[] blob = new byte[(int) MiB];
        try (FileWriter out = new FileWriter("build/test/probe-" + name + ".tsv", true))
        {
            out.write(String.format("# used0=%d M_MiB=%d warn=%d fail=%d%n", used0, M, warn, fail));
            for (int i = 0; i < n; i++)
            {
                ThreadLocalRandom.current().nextBytes(blob);
                String outcome = "ACCEPT";
                try { execute(userClientState, "INSERT INTO %s (k, v) VALUES (?, ?)",
                              Arrays.asList(Int32Type.instance.decompose(i), ByteBuffer.wrap(blob))); }
                catch (GuardrailViolatedException e) { assertTrue(e.getMessage().contains("disk usage exceeds failure threshold")); outcome = "REJECT"; }
                if (i % 8 == 7) flush();
                double ratio = m.getDiskUsage();
                m.updateLocalState(ratio, notifier);          // stands in for the 30 s task
                String line = String.format("PROBE %s %d %d %d %d %d %s %s%n", name, i, rawUsed() + m.getAllMemtableSize(),
                                            m.getAllMemtableSize(), M * MiB, (long) Math.ceil(ratio * 100), m.state(), outcome);
                System.out.print(line); out.write(line);
            }
            if (fail > 0)
            {
                assertEquals(DiskUsageState.FULL, m.state());
                String[] q = { "INSERT INTO %s (k, v) VALUES (100001, 0x00) IF NOT EXISTS" };
                for (String[] c : new String[][]{ {"user-LWT", q[0]}, {"super", "INSERT INTO %s (k, v) VALUES (100002, 0x00)"},
                                                 {"user-batch", "BEGIN BATCH INSERT INTO %1$s (k, v) VALUES (100003, 0x00); INSERT INTO %1$s (k, v) VALUES (100004, 0x00); APPLY BATCH"} })
                {
                    String r;
                    try { execute(c[0].equals("super") ? superClientState : userClientState, c[1]); r = "ACCEPT"; }
                    catch (GuardrailViolatedException e) { r = "REJECT"; }
                    String line = String.format("BYPASS %s %s%n", c[0], r); System.out.print(line); out.write(line);
                }
                try { execute(systemClientState, "INSERT INTO %s (k, v) VALUES (100005, 0x00)"); out.write("BYPASS system ACCEPT\n"); }
                catch (GuardrailViolatedException e) { out.write("BYPASS system REJECT\n"); }
            }
        }
    }

    @Test public void probeFail50() throws Throwable { run("fail50", 40, 50); }
    @Test public void probeFail80() throws Throwable
    {
        guardrails().setDataDiskUsagePercentageThreshold(70, 80);
        assertFalse(Guardrails.localDataDiskUsage.failsOn(79, null));
        assertFalse(Guardrails.localDataDiskUsage.failsOn(80, null));   // value > threshold, strict
        assertTrue (Guardrails.localDataDiskUsage.failsOn(81, null));
        assertEquals(DiskUsageState.STUFFED, m.getState(80));
        assertEquals(DiskUsageState.FULL,    m.getState(81));
        guardrails().setDataDiskUsagePercentageThreshold(50, 55);
        m.updateLocalState(0.55, s -> {});                               // float edge: ceil(0.55*100) == 56
        System.out.println("EDGE fail55 ratio0.55 state=" + m.state());
        m.updateLocalState(0.80, s -> {});
        run("fail80", 70, 80);
    }
    @Test public void probeDisabled() throws Throwable { run("disabled", -1, -1); }
}
