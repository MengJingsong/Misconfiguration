package org.apache.cassandra.db.compaction;

import java.nio.ByteBuffer;
import java.util.*;
import org.junit.*;
import org.mockito.*;
import org.apache.cassandra.config.DatabaseDescriptor;
import org.apache.cassandra.db.*;
import org.apache.cassandra.db.compaction.unified.Controller;
import org.apache.cassandra.db.lifecycle.SSTableSet;
import org.apache.cassandra.db.lifecycle.Tracker;
import org.apache.cassandra.db.marshal.AsciiType;
import org.apache.cassandra.dht.*;
import org.apache.cassandra.io.sstable.format.SSTableReader;
import org.apache.cassandra.schema.TableMetadata;
import org.apache.cassandra.utils.*;
import static org.apache.cassandra.io.sstable.format.SSTableReader.UNIQUE_IDENTIFIER_FACTORY;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

public class UcsMaxOverlapOperandTest
{
    static final long MiB = 1L << 20, SST = 20 * MiB;
    @Mock(answer = Answers.RETURNS_SMART_NULLS) ColumnFamilyStore cfs;
    @Mock(answer = Answers.RETURNS_SMART_NULLS) CompactionStrategyManager csm;
    Tracker tracker; IPartitioner p;

    @BeforeClass public static void cls()
    { DatabaseDescriptor.daemonInitialization(); DatabaseDescriptor.setPartitionerUnsafe(Murmur3Partitioner.instance); }

    void fresh()
    {
        MockitoAnnotations.initMocks(this);
        TableMetadata md = TableMetadata.builder("ks", "tbl").addPartitionKeyColumn("pk", AsciiType.instance).build();
        tracker = Tracker.newDummyTracker(); p = DatabaseDescriptor.getPartitioner();
        when(cfs.getPartitioner()).thenReturn(p);
        ColumnFamilyStore.VersionedLocalRanges lr = cfs.fullWeightedRange(0, p);
        when(cfs.metadata()).thenReturn(md); when(cfs.getTableName()).thenReturn("tbl");
        when(cfs.localRangesWeighted()).thenReturn(lr); when(cfs.getTracker()).thenReturn(tracker);
        when(cfs.getLiveSSTables()).thenAnswer(r -> tracker.getView().select(SSTableSet.LIVE));
        when(cfs.getSSTables(any())).thenAnswer(r -> tracker.getView().select(r.getArgument(0)));
        when(cfs.getCompactionStrategyManager()).thenReturn(csm);
        when(cfs.getDiskBoundaries()).thenReturn(new DiskBoundaries(cfs, new Directories.DataDirectory[0], 0));
        when(csm.onlyPurgeRepairedTombstones()).thenReturn(false);
    }

    Controller ctl(int W)
    {
        Controller c = mock(Controller.class);
        when(c.getScalingParameter(anyInt())).thenReturn(W);
        when(c.getFanout(anyInt())).thenCallRealMethod();
        when(c.getThreshold(anyInt())).thenCallRealMethod();
        when(c.getSurvivalFactor(anyInt())).thenReturn(1.0);
        when(c.getMaxLevelDensity(anyInt(), anyDouble())).thenCallRealMethod();
        when(c.getBaseSstableSize(anyInt())).thenReturn((double) (64 * MiB)); // L0 holds the 20 MiB full-range sstables
        when(c.getNumShards(anyDouble())).thenReturn(1);
        when(c.maxSSTablesToCompact()).thenReturn(Integer.MAX_VALUE);       // = fromOptions default "0"
        when(c.maxConcurrentCompactions()).thenReturn(1000);
        when(c.maxThroughput()).thenReturn(Double.MAX_VALUE);
        when(c.overlapInclusionMethod()).thenReturn(Overlaps.InclusionMethod.TRANSITIVE);
        when(c.random()).thenCallRealMethod();
        return c;
    }

    SSTableReader sst(long bytes, long ts, DecoratedKey first, DecoratedKey last)
    {
        SSTableReader r = mock(SSTableReader.class, withSettings().stubOnly().defaultAnswer(RETURNS_SMART_NULLS));
        when(r.onDiskLength()).thenReturn(bytes); when(r.uncompressedLength()).thenReturn(bytes);
        when(r.getMaxTimestamp()).thenReturn(ts); when(r.getMinTimestamp()).thenReturn(ts);
        when(r.getFirst()).thenReturn(first); when(r.getLast()).thenReturn(last);
        when(r.getInterval()).thenReturn(new Interval<>(first, last, r));
        when(r.instanceId()).thenReturn(TimeUUID.Generator.nextTimeUUID(UNIQUE_IDENTIFIER_FACTORY));
        when(r.compareTo(any())).thenCallRealMethod();
        when(r.isMarkedSuspect()).thenReturn(false); when(r.isRepaired()).thenReturn(false);
        when(r.getPendingRepair()).thenReturn(null); when(r.isPendingRepair()).thenReturn(false);
        when(r.getColumnFamilyName()).thenReturn("tbl");
        when(r.getMinLocalDeletionTime()).thenReturn(Long.MAX_VALUE); when(r.getMaxLocalDeletionTime()).thenReturn(Long.MAX_VALUE);
        return r;
    }

    void run(String series, int W, int n, boolean disjoint)
    {
        fresh();
        Controller c = ctl(W);
        int t = UnifiedCompactionStrategy.thresholdFromScalingParameter(W);
        UnifiedCompactionStrategy s = new UnifiedCompactionStrategy(cfs, new HashMap<>(), c);
        ByteBuffer e = ByteBuffer.allocate(0);
        List<SSTableReader> l = new ArrayList<>();
        for (int i = 0; i < n; i++)
        {
            DecoratedKey f, la;
            if (!disjoint) { f = new BufferDecoratedKey(p.getMinimumToken(), e); la = new BufferDecoratedKey(p.getMaximumToken(), e); }
            else { f = new BufferDecoratedKey(p.split(p.getMinimumToken(), p.getMaximumToken(), i * 1.0 / n).nextValidToken(), e);
                   la = new BufferDecoratedKey(p.split(p.getMinimumToken(), p.getMaximumToken(), (i + 1) * 1.0 / n), e); }
            l.add(sst(SST, 1000L + i, f, la));
        }
        s.addSSTables(l); tracker.addInitialSSTables(l);
        for (UnifiedCompactionStrategy.Level lv : s.getLevels())
        {
            UnifiedCompactionStrategy.SelectionContext ctx = new UnifiedCompactionStrategy.SelectionContext(c);
            UnifiedCompactionStrategy.CompactionPick pick = lv.getCompactionPick(ctx);
            long bytes = 0; for (SSTableReader r : lv.getSSTables()) bytes += r.onDiskLength();
            long pickBytes = 0; if (pick != null) for (SSTableReader r : pick) pickBytes += r.onDiskLength();
            String line = String.format("RESULT series=%s W=%d t=%d n=%d level=%d levelSSTables=%d maxOverlap=%d levelBytes=%d pick=%s pickBytes=%d tasks=%d",
                              series, W, t, n, lv.getIndex(), lv.getSSTables().size(), lv.maxOverlap, bytes,
                              pick == null ? "null" : Integer.toString(pick.size()), pickBytes, ctx.estimatedRemainingTasks);
            System.out.println(line);
            out(line);
        }
    }

    // stage-4 amendment 2026-12-02: each RESULT line is also appended, whole, to the file named by env UCS_RESULTS
    // (the test JVM's logger can split stdout into fragments); the printed values are unchanged.
    static void out(String line)
    {
        String f = System.getenv("UCS_RESULTS");
        if (f == null) return;
        try (java.io.FileWriter w = new java.io.FileWriter(f, true)) { w.write(line + "\n"); }
        catch (java.io.IOException ex) { throw new RuntimeException(ex); }
    }

    @Test public void sweep()
    {
        for (int W : new int[]{ 2, 14, -2 })            // T4 (t=4,f=4), T16 (t=16,f=16), L4 (t=2,f=4)
        {
            int t = UnifiedCompactionStrategy.thresholdFromScalingParameter(W);
            for (int n : new int[]{ 1, Math.max(1, t - 1), t, t + 1, 2 * t, 64 })
                run("overlap", W, n, false);
            run("disjoint", W, 64, true);               // control: bytes grow, overlap stays 1
        }
    }
}
