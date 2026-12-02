package org.apache.cassandra.index.sai;

import java.nio.ByteBuffer;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Random;

import org.junit.Test;

import org.apache.cassandra.db.DecoratedKey;
import org.apache.cassandra.db.guardrails.Guardrails;
import org.apache.cassandra.utils.ByteBufferUtil;

// Stage-4 harness, case order 205 (sai_*_term_size_fail_threshold), case file B2 plus amendments A2/A3 of 2026-12-02.
public class TermSizeCapProbeTest extends SAITester
{
    static final int N = 500;                   // string rows
    static final int S = 12288;                 // 12 KiB string term
    static final int M = 200;                   // vector rows
    static final int D = 4096;                  // 4096 floats = 16384 B vector term
    final Random r = new Random(42);

    String ascii(int len) { char[] c = new char[len]; for (int i = 0; i < len; i++) c[i] = (char) ('a' + r.nextInt(26)); return new String(c); }
    float[] vec() { float[] v = new float[D]; for (int i = 0; i < D; i++) v[i] = 0.01f + r.nextFloat(); return v; }
    StorageAttachedIndex sai(String idx) { return (StorageAttachedIndex) getCurrentColumnFamilyStore().indexManager.getIndexByName(idx); }
    // runbook-defect fix D1 (2026-12-02): one String per line; the test JVM routes System.out through a logger per write call
    void out(String fmt, Object... a) { System.out.println("PROBE " + String.format(fmt, a)); }

    // Boundary of the check itself (operand term.remaining() vs fail threshold)
    @Test
    public void boundary() throws Throwable
    {
        Guardrails.instance.setSaiStringTermSizeThreshold("1KiB", "8KiB");
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v text)");
        String idx = createIndex("CREATE INDEX ON %s(v) USING 'sai'");
        DecoratedKey key = getCurrentColumnFamilyStore().decorateKey(ByteBufferUtil.bytes(0));
        for (int len : new int[]{ 8191, 8192, 8193 })
            out("arm=boundary fail=8KiB len=%d admitted=%b", len, sai(idx).validateTermSize(key, ByteBuffer.allocate(len), false, null));
    }

    // String arm: memtable trie (TrieMemoryIndex:220), flush, and rebuild (SSTableIndexWriter:207)
    void stringArm(String fail, String flipTo, int termBytes) throws Throwable
    {
        Guardrails.instance.setSaiStringTermSizeThreshold("1KiB", fail);
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v text)");
        String idx = createIndex("CREATE INDEX ON %s(v) USING 'sai'");
        String probe = null;
        for (int k = 0; k < N; k++) { String v = ascii(termBytes); if (k == 0) probe = v; execute("INSERT INTO %s (k, v) VALUES (?, ?)", k, v); }
        long mem = sai(idx).memtableIndexManager().estimatedMemIndexMemoryUsed();
        int hitsMem = execute("SELECT k FROM %s WHERE v = ?", probe).size();
        flush();
        long disk = sai(idx).diskUsage();
        int hitsDisk = execute("SELECT k FROM %s WHERE v = ?", probe).size();
        Guardrails.instance.setSaiStringTermSizeThreshold("1KiB", flipTo);
        getCurrentColumnFamilyStore().indexManager.rebuildIndexesBlocking(Collections.singleton(idx));
        long diskRebuilt = sai(idx).diskUsage();
        int hitsRebuilt = execute("SELECT k FROM %s WHERE v = ?", probe).size();
        long dataBytes = getCurrentColumnFamilyStore().metric.liveDiskSpaceUsed.getCount();
        out("arm=string fail=%s S=%d N=%d memIndexBytes=%d hitsMem=%d diskFlush=%d hitsFlush=%d flipTo=%s diskRebuilt=%d hitsRebuilt=%d liveDiskSpaceUsed=%d",
            fail, termBytes, N, mem, hitsMem, disk, hitsDisk, flipTo, diskRebuilt, hitsRebuilt, dataBytes);
    }

    @Test public void stringBelowKnob() throws Throwable { stringArm("8KiB", "16KiB", S); }   // refused, then admitted on rebuild
    @Test public void stringAboveKnob() throws Throwable { stringArm("16KiB", "8KiB", S); }   // admitted, then dropped on rebuild
    @Test public void stringControlSmall() throws Throwable { stringArm("8KiB", "8KiB", 1024); } // positive control

    // Amendment A3: three knob values incl. the default, mixed 4/12/24 KiB terms
    void sweep(String fail) throws Throwable
    {
        Guardrails.instance.setSaiStringTermSizeThreshold("1KiB", fail);
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v text)");
        String idx = createIndex("CREATE INDEX ON %s(v) USING 'sai'");
        int[] sizes = { 4096, 12288, 24576 };
        String[] probes = new String[3];
        int k = 0;
        for (int s = 0; s < 3; s++)
            for (int i = 0; i < 150; i++) { String v = ascii(sizes[s]); if (i == 0) probes[s] = v; execute("INSERT INTO %s (k, v) VALUES (?, ?)", k++, v); }
        long mem = sai(idx).memtableIndexManager().estimatedMemIndexMemoryUsed();
        int[] hm = new int[3];
        for (int s = 0; s < 3; s++) hm[s] = execute("SELECT k FROM %s WHERE v = ?", probes[s]).size();
        flush();
        long disk = sai(idx).diskUsage();
        int[] hd = new int[3];
        for (int s = 0; s < 3; s++) hd[s] = execute("SELECT k FROM %s WHERE v = ?", probes[s]).size();
        long dataBytes = getCurrentColumnFamilyStore().metric.liveDiskSpaceUsed.getCount();
        out("arm=sweep fail=%s rows=450 memIndexBytes=%d hitsMem4k=%d hitsMem12k=%d hitsMem24k=%d diskFlush=%d hitsFlush4k=%d hitsFlush12k=%d hitsFlush24k=%d liveDiskSpaceUsed=%d",
            fail, mem, hm[0], hm[1], hm[2], disk, hd[0], hd[1], hd[2], dataBytes);
    }

    @Test public void stringSweep8() throws Throwable { sweep("8KiB"); }
    @Test public void stringSweep16() throws Throwable { sweep("16KiB"); }
    @Test public void stringSweep32() throws Throwable { sweep("32KiB"); }

    // Amendment A2: frozen arm (sai_frozen_term_size_fail_threshold)
    void frozenArm(String fail, String flipTo, int elemChars) throws Throwable
    {
        Guardrails.instance.setSaiFrozenTermSizeThreshold("1KiB", fail);
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v frozen<list<text>>)");
        String idx = createIndex("CREATE INDEX ON %s(FULL(v)) USING 'sai'");
        List<String> probe = null;
        for (int k = 0; k < N; k++) { List<String> v = Arrays.asList(ascii(elemChars), ascii(elemChars), ascii(elemChars)); if (k == 0) probe = v; execute("INSERT INTO %s (k, v) VALUES (?, ?)", k, v); }
        long mem = sai(idx).memtableIndexManager().estimatedMemIndexMemoryUsed();
        int hitsMem = execute("SELECT k FROM %s WHERE v = ?", probe).size();
        flush();
        long disk = sai(idx).diskUsage();
        int hitsDisk = execute("SELECT k FROM %s WHERE v = ?", probe).size();
        Guardrails.instance.setSaiFrozenTermSizeThreshold("1KiB", flipTo);
        getCurrentColumnFamilyStore().indexManager.rebuildIndexesBlocking(Collections.singleton(idx));
        long diskRebuilt = sai(idx).diskUsage();
        int hitsRebuilt = execute("SELECT k FROM %s WHERE v = ?", probe).size();
        long dataBytes = getCurrentColumnFamilyStore().metric.liveDiskSpaceUsed.getCount();
        out("arm=frozen fail=%s elemChars=%d termBytes=%d N=%d memIndexBytes=%d hitsMem=%d diskFlush=%d hitsFlush=%d flipTo=%s diskRebuilt=%d hitsRebuilt=%d liveDiskSpaceUsed=%d",
            fail, elemChars, 4 + 3 * (4 + elemChars), N, mem, hitsMem, disk, hitsDisk, flipTo, diskRebuilt, hitsRebuilt, dataBytes);
    }

    @Test public void frozenBelowKnob() throws Throwable { frozenArm("8KiB", "16KiB", 4096); }
    @Test public void frozenAboveKnob() throws Throwable { frozenArm("16KiB", "8KiB", 4096); }
    @Test public void frozenControlSmall() throws Throwable { frozenArm("8KiB", "8KiB", 256); }

    // Vector arm: VectorMemoryIndex:90 and the update() bypass
    void vectorArm(String fail, boolean overwrite) throws Throwable
    {
        Guardrails.instance.setSaiVectorTermSizeThreshold("1KiB", fail);
        createTable("CREATE TABLE %s (k int PRIMARY KEY, v vector<float, " + D + ">)");
        String idx = createIndex("CREATE INDEX ON %s(v) USING 'sai'");
        for (int k = 0; k < M; k++) execute("INSERT INTO %s (k, v) VALUES (?, ?)", k, vector(vec()));
        long memInsert = sai(idx).memtableIndexManager().estimatedMemIndexMemoryUsed();
        if (overwrite)
            for (int k = 0; k < M; k++) execute("INSERT INTO %s (k, v) VALUES (?, ?)", k, vector(vec()));
        long memAfter = sai(idx).memtableIndexManager().estimatedMemIndexMemoryUsed();
        int ann = execute("SELECT k FROM %s ORDER BY v ANN OF ? LIMIT 5", vector(vec())).size();
        flush();
        long disk = sai(idx).diskUsage();
        getCurrentColumnFamilyStore().indexManager.rebuildIndexesBlocking(Collections.singleton(idx));
        long diskRebuilt = sai(idx).diskUsage();
        out("arm=vector fail=%s overwrite=%b M=%d bytesPerVec=%d memInsert=%d memAfter=%d annRows=%d diskFlush=%d diskRebuilt=%d",
            fail, overwrite, M, D * 4, memInsert, memAfter, ann, disk, diskRebuilt);
    }

    @Test public void vectorRefused() throws Throwable { vectorArm("8KiB", false); }
    @Test public void vectorAdmitted() throws Throwable { vectorArm("32KiB", false); }
    @Test public void vectorOverwriteBypass() throws Throwable { vectorArm("8KiB", true); }
    @Test public void vectorAtBoundary() throws Throwable { vectorArm("16KiB", false); }   // amendment A3
}
