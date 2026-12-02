package org.apache.cassandra.db.compaction;

import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.List;

import org.junit.BeforeClass;
import org.junit.Test;

import org.apache.cassandra.SchemaLoader;
import org.apache.cassandra.db.ColumnFamilyStore;
import org.apache.cassandra.db.PartitionPosition;
import org.apache.cassandra.dht.Range;
import org.apache.cassandra.io.sstable.format.SSTableReader;
import org.apache.cassandra.schema.MockSchema;

// Diagnostic for case 235, unit tier (B2g row "hasL3 never true": check token ranges). Same fixture as the probe, S3 = 1 MiB.
public class NoCompactionLimitDiagTest
{
    static final int MB = 1 << 20;

    @BeforeClass
    public static void setUp() { SchemaLoader.prepareServer(); MockSchema.cleanup(); }

    static void p(String s) { System.out.println("DIAG " + s); }

    @Test
    public void diag() throws Exception
    {
        ColumnFamilyStore cfs = MockSchema.newCFS();
        LeveledManifest lm = new LeveledManifest(cfs, 1, 10, new SizeTieredCompactionStrategyOptions());
        int gen = 1;
        List<SSTableReader> all = new ArrayList<>();
        for (int k = 0; k < 11; k++)
            all.add(MockSchema.sstable(gen++, (int) (1.1 * MB), false, 100L * k, 100L * k + 50, 1, cfs));
        SSTableReader l3 = MockSchema.sstable(gen++, MB, false, 10, 40, 3, cfs);
        all.add(l3);
        lm.addSSTables(all);
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 9; i++) sb.append(lm.getLevelSize(i)).append(' ');
        p("levelSizes " + sb);
        p("l3 level=" + l3.getSSTableLevel() + " first=" + l3.getFirst() + " last=" + l3.getLast() + " onDiskLength=" + l3.onDiskLength());
        for (SSTableReader s : all) p("sstable " + s.descriptor.id + " level=" + s.getSSTableLevel() + " first=" + s.getFirst().getToken() + " last=" + s.getLast().getToken());
        Field f = LeveledManifest.class.getDeclaredField("compactionCounter"); f.setAccessible(true);
        for (int call = 1; call <= 30; call++)
        {
            LeveledManifest.CompactionCandidate c = lm.getCompactionCandidates();
            PartitionPosition min = null, max = null;
            StringBuilder cs = new StringBuilder();
            for (SSTableReader s : c.sstables)
            {
                cs.append(s.descriptor.id).append('[').append(s.getFirst().getToken()).append(',').append(s.getLast().getToken()).append("] L").append(s.getSSTableLevel()).append(' ');
                if (min == null || s.getFirst().compareTo(min) < 0) min = s.getFirst();
                if (max == null || s.getLast().compareTo(max) > 0) max = s.getLast();
            }
            boolean contains = new Range<>(min, max).contains(new Range<>(l3.getFirst(), l3.getLast()));
            boolean compacting = cfs.getTracker().getCompacting().contains(l3);
            p("call=" + call + " level=" + c.level + " cands=" + cs + " counter3=" + ((int[]) f.get(lm))[3]
              + " spanContainsL3=" + contains + " l3compacting=" + compacting + " hasL3=" + c.sstables.contains(l3));
        }
    }
}
