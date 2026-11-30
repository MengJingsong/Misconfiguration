package org.apache.cassandra.db.guardrails;

import java.nio.ByteBuffer;
import java.util.*;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Consumer;

import com.google.common.collect.ImmutableList;
import com.google.common.collect.ImmutableSet;
import org.junit.*;

import org.apache.cassandra.db.marshal.*;
import org.apache.cassandra.diag.DiagnosticEventService;
import org.apache.cassandra.io.sstable.format.SSTableReader;

public class O208SSTableWriteGuardrailTest extends GuardrailTester
{
    static final int ROWS = 160, VALUE = 64 * 1024;   // one partition: 160 x 64 KiB = 10,485,760 B of values
    static final int ITEMS = 200, ITEM = 16 * 1024;   // one list:      200 x 16 KiB =  3,276,800 B of values
    final List<String> failed = new CopyOnWriteArrayList<>();
    final List<String> warned = new CopyOnWriteArrayList<>();
    final Consumer<GuardrailEvent> sink = e -> {
        String m = e.toMap().get("name") + " | " + e.toMap().get("message");
        if (e.getType() == GuardrailEvent.GuardrailEventType.FAILED) failed.add(m); else warned.add(m);
    };
    final Random rnd = new Random(208);

    @Before public void sub()   { DiagnosticEventService.instance().subscribe(GuardrailEvent.class, sink); }
    @After  public void unsub() {
        DiagnosticEventService.instance().unsubscribe(sink);
        Guardrails g = guardrails();
        g.setPartitionSizeThreshold(null, null); g.setColumnValueSizeThreshold(null, null);
        g.setCollectionSizeThreshold(null, null); g.setItemsPerCollectionThreshold(-1, -1);
        g.setPartitionTombstonesThreshold(-1, -1); g.setWriteConsistencyLevelsDisallowed(Collections.emptySet()); // S4-A3
    }

    ByteBuffer blob(int n) { byte[] b = new byte[n]; rnd.nextBytes(b); return ByteBuffer.wrap(b); }

    void report(String tag, String knob, int rejected, long readable) {
        long disk = 0, raw = 0; int n = 0;
        for (SSTableReader r : getCurrentColumnFamilyStore().getLiveSSTables()) { disk += r.onDiskLength(); raw += r.uncompressedLength(); n++; }
        System.out.printf("O208 %s knob=%s sstables=%d dataOnDisk=%d dataUncompressed=%d rejected=%d readable=%d failed=%s warned=%s%n",
                          tag, knob, n, disk, raw, rejected, readable, failed, warned);
        failed.clear(); warned.clear();
    }

    long rows() throws Throwable { return execute("SELECT count(*) FROM %s WHERE k = 1").one().getLong("count"); }

    int insertRows(int from, int to) {
        int rejected = 0;
        for (int c = from; c < to; c++)
            try { execute(userClientState, "INSERT INTO %s (k, c, v) VALUES (1, ?, ?)",
                          Arrays.asList(Int32Type.instance.decompose(c), blob(VALUE))); }
            catch (RuntimeException e) { rejected++; }
        return rejected;
    }

    void partitionRun(String fail) throws Throwable {
        guardrails().setPartitionSizeThreshold(null, fail);
        createTable("CREATE TABLE %s (k int, c int, v blob, PRIMARY KEY (k, c)) WITH compression = {'enabled':'false'}");
        disableCompaction();
        int rej = insertRows(0, ROWS);
        failed.clear(); warned.clear();
        flush();   report("P-flush",   String.valueOf(fail), rej, rows());
        compact(); report("P-compact", String.valueOf(fail), rej, rows());
    }

    @Test public void p0_disabled() throws Throwable { partitionRun(null); }
    @Test public void p1_8MiB()     throws Throwable { partitionRun("8MiB"); }
    @Test public void p2_4MiB()     throws Throwable { partitionRun("4MiB"); }
    @Test public void p3_2MiB()     throws Throwable { partitionRun("2MiB"); }

    // partition split over two sstables of ~5 MiB each: invisible at flush, seen at compaction
    @Test public void p4_split8MiB() throws Throwable {
        guardrails().setPartitionSizeThreshold(null, "8MiB");
        createTable("CREATE TABLE %s (k int, c int, v blob, PRIMARY KEY (k, c)) WITH compression = {'enabled':'false'}");
        disableCompaction();
        int rej = insertRows(0, ROWS / 2); failed.clear(); flush();
        rej += insertRows(ROWS / 2, ROWS); flush();
        report("S-flushx2", "8MiB", rej, rows());
        compact(); report("S-compact", "8MiB", rej, rows());
    }

    // POSITIVE CONTROL: same rows, a cap that binds (query-time column_value_size, ordinary user)
    @Test public void pc_columnValueSize() throws Throwable {
        guardrails().setColumnValueSizeThreshold(null, "32KiB");
        partitionRun("2MiB");
    }

    void collectionRun(String tag, String sizeFail, int itemsFail, boolean whole) throws Throwable {
        guardrails().setCollectionSizeThreshold(null, sizeFail);
        guardrails().setItemsPerCollectionThreshold(-1, itemsFail);
        createTable("CREATE TABLE %s (k int PRIMARY KEY, l list<blob>) WITH compression = {'enabled':'false'}");
        disableCompaction();
        int rej = 0;
        if (whole) {
            List<ByteBuffer> all = new ArrayList<>();
            for (int i = 0; i < ITEMS; i++) all.add(blob(ITEM));
            try { execute(userClientState, "INSERT INTO %s (k, l) VALUES (1, ?)",
                          Collections.singletonList(ListType.getInstance(BytesType.instance, true).decompose(all))); }
            catch (RuntimeException e) { rej++; }
        } else {
            for (int i = 0; i < ITEMS; i++)
                try { execute(userClientState, "UPDATE %s SET l = l + ? WHERE k = 1",
                              Collections.singletonList(ListType.getInstance(BytesType.instance, true).decompose(ImmutableList.of(blob(ITEM))))); }
                catch (RuntimeException e) { rej++; }
        }
        failed.clear(); warned.clear();
        flush();
        List<?> l = execute("SELECT l FROM %s WHERE k = 1").isEmpty() ? null
                  : execute("SELECT l FROM %s WHERE k = 1").one().getList("l", BytesType.instance);
        report(tag + "-flush", sizeFail + "/" + itemsFail, rej, l == null ? 0 : l.size());
    }

    @Test public void c0_disabled()   throws Throwable { collectionRun("C0", null,   -1,  false); }
    @Test public void c1_enabled()    throws Throwable { collectionRun("C1", "1MiB", 100, false); }
    // POSITIVE CONTROL: the same 200 x 16 KiB in ONE statement is checked at query time with the user's state
    @Test public void cc_wholeInsert() throws Throwable { collectionRun("CC", "1MiB", 100, true); }

    // S4-A2 (2026-11-29): third collection knob value
    @Test public void c2_loose()      throws Throwable { collectionRun("C2", "2MiB", 150, false); }

    // S4-A3 (2026-11-29): partition_tombstones arm
    static final int TOMBS = 5000;
    void tombRun(String tag, long fail, boolean clDisallowed) throws Throwable {
        guardrails().setPartitionTombstonesThreshold(-1, fail);
        if (clDisallowed) guardrails().setWriteConsistencyLevelsDisallowed(ImmutableSet.of("ONE"));
        createTable("CREATE TABLE %s (k int, c int, v blob, PRIMARY KEY (k, c)) WITH compression = {'enabled':'false'}");
        disableCompaction();
        int rej = 0;
        for (int c = 0; c < TOMBS; c++)
            try { execute(userClientState, "DELETE FROM %s WHERE k = 1 AND c = ?", Arrays.asList(Int32Type.instance.decompose(c))); }
            catch (RuntimeException e) { rej++; }
        failed.clear(); warned.clear();
        flush();   report(tag + "-flush",   String.valueOf(fail), rej, sstRows());
        compact(); report(tag + "-compact", String.valueOf(fail), rej, sstRows());
    }
    long sstRows() { long n = 0; for (SSTableReader r : getCurrentColumnFamilyStore().getLiveSSTables()) n += r.getTotalRows(); return n; }
    @Test public void t0_disabled() throws Throwable { tombRun("T0", -1, false); }
    @Test public void t1_4000()     throws Throwable { tombRun("T1", 4000, false); }
    @Test public void t2_1000()     throws Throwable { tombRun("T2", 1000, false); }
    @Test public void tc_writeCL()  throws Throwable { tombRun("TC", 1000, true); }
}
