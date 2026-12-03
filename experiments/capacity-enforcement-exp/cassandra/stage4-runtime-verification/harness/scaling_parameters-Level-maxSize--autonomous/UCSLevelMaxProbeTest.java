package org.apache.cassandra.db.compaction;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;

import org.junit.Test;
import org.mockito.Mockito;

import org.apache.cassandra.db.BufferDecoratedKey;
import org.apache.cassandra.db.DecoratedKey;
import org.apache.cassandra.db.compaction.unified.Controller;
import org.apache.cassandra.dht.IPartitioner;
import org.apache.cassandra.io.sstable.format.SSTableReader;
import org.apache.cassandra.utils.Overlaps;

import static org.mockito.ArgumentMatchers.anyDouble;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.when;

public class UCSLevelMaxProbeTest extends UnifiedCompactionStrategyTest
{
    private Controller controller(int W, int maxToCompact)
    {
        Controller c = Mockito.mock(Controller.class);
        when(c.getScalingParameter(anyInt())).thenReturn(W);
        when(c.getFanout(anyInt())).thenCallRealMethod();
        when(c.getThreshold(anyInt())).thenCallRealMethod();
        when(c.getSurvivalFactor(anyInt())).thenReturn(1.0);
        when(c.getFlushSizeBytes()).thenReturn(1L << 20);                 // flush size 1 MiB
        when(c.getBaseSstableSize(anyInt())).thenCallRealMethod();        // real Controller.java:665
        when(c.getMaxLevelDensity(anyInt(), anyDouble())).thenCallRealMethod(); // real Controller.java:668
        when(c.getNumShards(anyDouble())).thenReturn(1);
        when(c.maxSSTablesToCompact()).thenReturn(maxToCompact);
        when(c.maxConcurrentCompactions()).thenReturn(1000);
        when(c.maxThroughput()).thenReturn(Double.MAX_VALUE);
        when(c.overlapInclusionMethod()).thenReturn(Overlaps.InclusionMethod.TRANSITIVE);
        when(c.random()).thenCallRealMethod();
        return c;
    }

    private DecoratedKey[] fullRange()
    {
        IPartitioner p = cfs.getPartitioner();
        return new DecoratedKey[]{ new BufferDecoratedKey(p.getMinimumToken(), ByteBuffer.allocate(0)),
                                   new BufferDecoratedKey(p.getMaximumToken(), ByteBuffer.allocate(0)) };
    }

    @Test
    public void probeLevelMax()
    {
        for (int W : new int[]{ 0, 2, 14 })           // F = 2, 4, 16
        {
            setUp(1);
            UnifiedCompactionStrategy s = new UnifiedCompactionStrategy(cfs, new HashMap<>(), controller(W, 1000));
            DecoratedKey[] r = fullRange();
            List<SSTableReader> in = new ArrayList<>();
            double inBytes = 0;
            for (int k = 0; k <= 62; k++)             // sizes 1 B .. 2^62 B (4 EiB), one SSTable each
            {
                long size = 1L << k;
                in.add(mockSSTable(size, 1000L + k, r[0], r[1]));
                inBytes += size;
            }
            s.addSSTables(in);
            dataTracker.addInitialSSTables(in);

            List<UnifiedCompactionStrategy.Level> levels = s.getLevels();
            int placed = 0, violations = 0;
            double placedBytes = 0, maxDensity = 0;
            for (UnifiedCompactionStrategy.Level l : levels)
            {
                for (SSTableReader x : l.getSSTables())
                {
                    double d = s.getShardManager().density(x);
                    if (!(d >= l.min && d < l.max)) violations++;
                    placed++; placedBytes += x.onDiskLength(); maxDensity = Math.max(maxDensity, d);
                }
                System.out.printf("PROBE W=%d F=%d T=%d level=%d min=%.0f max=%.0f n=%d%n",
                                  W, l.fanout, l.threshold, l.index, l.min, l.max, l.getSSTables().size());
            }
            UnifiedCompactionStrategy.Level top = levels.get(levels.size() - 1);
            System.out.printf("PROBE-SUM W=%d levels=%d placed=%d/%d bytes=%.0f/%.0f violations=%d maxDensity=%.0f topMin=%.0f topMax=%.0f%n",
                              W, levels.size(), placed, in.size(), placedBytes, inBytes, violations, maxDensity, top.min, top.max);
        }
    }

    @Test
    public void controlPickCap()
    {
        for (int cap : new int[]{ 1000, 8 })
        {
            setUp(1);
            UnifiedCompactionStrategy s = new UnifiedCompactionStrategy(cfs, new HashMap<>(), controller(2, cap)); // F=T=4
            DecoratedKey[] r = fullRange();
            List<SSTableReader> in = new ArrayList<>();
            for (int i = 0; i < 12; i++)
                in.add(mockSSTable(1L << 20, 1000L + i, r[0], r[1]));                 // 12 x 1 MiB, all overlapping, L0
            s.addSSTables(in);
            dataTracker.addInitialSSTables(in);
            UnifiedCompactionStrategy.Level l0 = s.getLevels().get(0);
            UnifiedCompactionStrategy.CompactionPick pick =
                l0.getCompactionPick(new UnifiedCompactionStrategy.SelectionContext(s.getController()));
            System.out.printf("CONTROL cap=%d l0n=%d l0max=%.0f pick=%d%n",
                              cap, l0.getSSTables().size(), l0.max, pick == null ? 0 : pick.size());
        }
    }
}
