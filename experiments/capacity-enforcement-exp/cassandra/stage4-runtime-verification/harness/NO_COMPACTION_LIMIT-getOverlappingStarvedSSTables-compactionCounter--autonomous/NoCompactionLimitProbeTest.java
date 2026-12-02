package org.apache.cassandra.db.compaction;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;

import org.junit.BeforeClass;
import org.junit.Test;

import org.apache.cassandra.SchemaLoader;
import org.apache.cassandra.db.ColumnFamilyStore;
import org.apache.cassandra.io.sstable.format.SSTableReader;
import org.apache.cassandra.schema.MockSchema;

// Stage-4 probe for case order 235 (B2c of the case file, as written; imports completed).
public class NoCompactionLimitProbeTest
{
    static final int MB = 1 << 20;

    @BeforeClass
    public static void setUp()
    {
        // Runbook defect fix 2026-12-02: MockSchema.newCFS() needs the commit log started
        // (NPE in AbstractCommitLogSegmentManager.getCurrentPosition otherwise); prepareServer() does that.
        SchemaLoader.prepareServer();
        MockSchema.cleanup();
    }

    static int[] counters(LeveledManifest lm) throws Exception
    {
        Field f = LeveledManifest.class.getDeclaredField("compactionCounter");
        f.setAccessible(true);
        return (int[]) f.get(lm);
    }

    void run(String tag, int l1Count, int s3) throws Exception
    {
        ColumnFamilyStore cfs = MockSchema.newCFS();
        LeveledManifest lm = new LeveledManifest(cfs, 1, 10, new SizeTieredCompactionStrategyOptions());
        int gen = 1;
        List<SSTableReader> all = new ArrayList<>();
        for (int k = 0; k < l1Count; k++)
            all.add(MockSchema.sstable(gen++, (int) (1.1 * MB), false, 100L * k, 100L * k + 50, 1, cfs));
        SSTableReader l3 = MockSchema.sstable(gen++, s3, false, 10, 40, 3, cfs);
        all.add(l3);
        lm.addSSTables(all);
        for (int call = 1; call <= 200; call++)
        {
            LeveledManifest.CompactionCandidate c = lm.getCompactionCandidates();
            System.out.printf("PROBE,%s,%d,%d,%s,%d,%d,%d,%b%n", tag, s3, call, c == null ? "null" : String.valueOf(c.level),
                              c == null ? 0 : c.sstables.size(), c == null ? 0 : SSTableReader.getTotalBytes(c.sstables),
                              counters(lm)[3], c != null && c.sstables.contains(l3));
        }
    }

    @Test
    public void probe() throws Exception
    {
        for (int s3 : new int[]{ MB, 4 * MB, 16 * MB })
            run("over", 11, s3);
        run("under", 9, MB);
    }
}
