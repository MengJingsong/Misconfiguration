package org.apache.cassandra.db.compaction;

import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;

import org.junit.Test;
import org.mockito.Mockito;

import org.apache.cassandra.db.BufferDecoratedKey;
import org.apache.cassandra.db.DecoratedKey;
import org.apache.cassandra.db.compaction.unified.Controller;
import org.apache.cassandra.io.sstable.format.SSTableReader;
import org.apache.cassandra.utils.Overlaps;
import org.github.jamm.MemoryMeter;

import static org.mockito.ArgumentMatchers.anyDouble;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.Mockito.when;

public class UcsThresholdCapacityTest extends UnifiedCompactionStrategyTest
{
    // L4, T4, T8, T16  ->  t = 2, 4, 8, 16
    static final int[] WS = { -2, 2, 6, 14 };

    @Test
    public void levelListGrowsPastThreshold() throws Exception
    {
        Field elementData = ArrayList.class.getDeclaredField("elementData");
        elementData.setAccessible(true);
        MemoryMeter meter = MemoryMeter.builder().build();
        long base = 2L << 20;   // level-0 base size 2 MiB; sstables are 1 MiB, so all fall in level 0

        System.out.println("RESULT W,t,K,size,capacity,arrayBytes,pickNonNull");
        for (int W : WS)
        {
            int t = UnifiedCompactionStrategy.thresholdFromScalingParameter(W);
            for (int K : new int[]{ 1, Math.max(1, t - 1), t, 4 * t, 2000 })
            {
                Controller c = Mockito.mock(Controller.class);
                when(c.getScalingParameter(anyInt())).thenReturn(W);
                when(c.getFanout(anyInt())).thenCallRealMethod();
                when(c.getThreshold(anyInt())).thenCallRealMethod();
                when(c.getMaxLevelDensity(anyInt(), anyDouble())).thenCallRealMethod();
                when(c.getSurvivalFactor(anyInt())).thenReturn(1.0);
                when(c.getNumShards(anyDouble())).thenReturn(1);
                when(c.getBaseSstableSize(anyInt())).thenReturn((double) base);
                when(c.maxConcurrentCompactions()).thenReturn(1000);
                when(c.maxThroughput()).thenReturn(Double.MAX_VALUE);
                when(c.maxSSTablesToCompact()).thenReturn(1000);
                when(c.overlapInclusionMethod()).thenReturn(Overlaps.InclusionMethod.TRANSITIVE);
                when(c.random()).thenCallRealMethod();

                UnifiedCompactionStrategy s = new UnifiedCompactionStrategy(cfs, new HashMap<>(), c);
                DecoratedKey first = new BufferDecoratedKey(partitioner.getMinimumToken(), ByteBuffer.allocate(0));
                DecoratedKey last  = new BufferDecoratedKey(partitioner.getMaximumToken(), ByteBuffer.allocate(0));
                List<SSTableReader> ss = new ArrayList<>(K);
                for (int i = 0; i < K; i++)
                    ss.add(mockSSTable(1L << 20, System.currentTimeMillis(), first, last)); // all overlap fully

                List<UnifiedCompactionStrategy.Level> levels = s.getLevels(ss, r -> true);
                UnifiedCompactionStrategy.Level l0 = levels.get(0);
                Object[] arr = (Object[]) elementData.get(l0.sstables);
                UnifiedCompactionStrategy.CompactionPick pick =
                    l0.getCompactionPick(new UnifiedCompactionStrategy.SelectionContext(c));
                System.out.printf("RESULT %d,%d,%d,%d,%d,%d,%b%n",
                                  W, l0.threshold, K, l0.getSSTables().size(), arr.length, meter.measure(arr), pick != null);
            }
        }
    }
}
