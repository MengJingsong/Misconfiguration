package org.apache.cassandra.db.compaction;

import java.nio.ByteBuffer;
import java.util.*;
import org.junit.Test;
import org.mockito.Mockito;
import org.apache.cassandra.db.BufferDecoratedKey;
import org.apache.cassandra.db.DecoratedKey;
import org.apache.cassandra.db.compaction.unified.Controller;
import org.apache.cassandra.io.sstable.format.SSTableReader;
import org.apache.cassandra.utils.Overlaps;
import static org.mockito.ArgumentMatchers.anyDouble;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.when;

public class UcsMaxOverlapProbeTest extends UnifiedCompactionStrategyTest
{
    static final long MiB = 1L << 20;

    private Controller controller(int[] ws, int maxToCompact)
    {
        Controller c = Mockito.mock(Controller.class);
        when(c.getNumShards(anyDouble())).thenReturn(1);
        when(c.getBaseSstableSize(anyInt())).thenReturn((double) (512 * MiB)); // L0 upper bound = 512MiB*f
        when(c.maxSSTablesToCompact()).thenReturn(maxToCompact);
        when(c.getScalingParameter(anyInt())).thenAnswer(a -> { int i = a.getArgument(0); return ws[Math.min(i, ws.length - 1)]; });
        when(c.getFanout(anyInt())).thenCallRealMethod();
        when(c.getThreshold(anyInt())).thenCallRealMethod();
        when(c.getMaxLevelDensity(anyInt(), anyDouble())).thenCallRealMethod();
        when(c.getSurvivalFactor(anyInt())).thenReturn(1.0);
        when(c.random()).thenCallRealMethod();
        when(c.overlapInclusionMethod()).thenReturn(Overlaps.InclusionMethod.TRANSITIVE);
        return c;
    }

    private void report(String arm, int w, int mtc, long size, int n, UnifiedCompactionStrategy s, Controller c)
    {
        for (UnifiedCompactionStrategy.Level l : s.getLevels())
        {
            if (l.getSSTables().isEmpty()) continue;
            UnifiedCompactionStrategy.CompactionPick p = l.getCompactionPick(new UnifiedCompactionStrategy.SelectionContext(c));
            long bytes = 0; for (SSTableReader r : l.getSSTables()) bytes += r.onDiskLength();
            System.out.printf("PROBE arm=%s w=%d t=%d f=%d mtc=%d size=%d n=%d level=%d count=%d levelBytes=%d maxOverlap=%d pick=%s pickSize=%d%n",
                              arm, w, l.threshold, l.fanout, mtc, size, n, l.getIndex(), l.getSSTables().size(), bytes,
                              l.maxOverlap, p != null, p == null ? 0 : p.size());
        }
    }

    @Test
    public void probeMaxOverlap()
    {
        int[] ws = { 0, 2, 6, 14, -8 };                  // T2, T4, T8, T16, L10
        long[] sizes = { 1 * MiB, 64 * MiB };
        int[] mtcs = { Integer.MAX_VALUE, 32 };
        for (int w : ws) for (long size : sizes) for (int mtc : mtcs)
        {
            // Arm A: n fully overlapping SSTables (full token range), same level
            for (int n = 1; n <= 40; n++)
            {
                setUp();
                Controller c = controller(new int[]{ w }, mtc);
                UnifiedCompactionStrategy s = new UnifiedCompactionStrategy(cfs, new HashMap<>(), c);
                DecoratedKey first = new BufferDecoratedKey(partitioner.getMinimumToken(), ByteBuffer.allocate(0));
                DecoratedKey last = new BufferDecoratedKey(partitioner.getMaximumToken(), ByteBuffer.allocate(0));
                List<SSTableReader> l = new ArrayList<>();
                long ts = System.currentTimeMillis();
                for (int i = 0; i < n; i++) l.add(mockSSTable(0, size, ts + i, 0, first, last));
                s.addSSTables(l); dataTracker.addInitialSSTables(l);
                report("A", w, mtc, size, n, s, c);
            }
        }
        // Arm B: n pairwise non-overlapping SSTables (equal density, one level)
        for (int w : ws) for (int n : new int[]{ 1, 10, 100, 1000 })
        {
            setUp();
            Controller c = controller(new int[]{ w }, Integer.MAX_VALUE);
            UnifiedCompactionStrategy s = new UnifiedCompactionStrategy(cfs, new HashMap<>(), c);
            List<SSTableReader> l = mockNonOverlappingSSTables(n, 0, 64 * MiB);
            s.addSSTables(l); dataTracker.addInitialSSTables(l);
            report("B", w, Integer.MAX_VALUE, 64 * MiB, n, s, c);
        }
        // Arm Q: per-level thresholds T4,T16. L0 gets n overlapping 64MiB, L1 gets 10 overlapping 4GiB SSTables
        for (int n = 1; n <= 14; n++)
        {
            setUp();
            Controller c = controller(new int[]{ 2, 14 }, Integer.MAX_VALUE);
            UnifiedCompactionStrategy s = new UnifiedCompactionStrategy(cfs, new HashMap<>(), c);
            DecoratedKey first = new BufferDecoratedKey(partitioner.getMinimumToken(), ByteBuffer.allocate(0));
            DecoratedKey last = new BufferDecoratedKey(partitioner.getMaximumToken(), ByteBuffer.allocate(0));
            List<SSTableReader> l = new ArrayList<>();
            long ts = System.currentTimeMillis();
            for (int i = 0; i < 10; i++) l.add(mockSSTable(0, 4096 * MiB, ts - 1000 + i, 0, first, last));
            for (int i = 0; i < n; i++) l.add(mockSSTable(0, 64 * MiB, ts + i, 0, first, last));
            s.addSSTables(l); dataTracker.addInitialSSTables(l);
            UnifiedCompactionStrategy.CompactionPick p = s.getNextCompactionPick(0);
            System.out.printf("PROBE arm=Q n=%d strategyPick=%s pickLevel=%d pickSize=%d%n",
                              n, p != null, p == null ? -1 : p.level, p == null ? 0 : p.size());
            report("Q", 2, Integer.MAX_VALUE, 64 * MiB, n, s, c);
        }
    }
}
