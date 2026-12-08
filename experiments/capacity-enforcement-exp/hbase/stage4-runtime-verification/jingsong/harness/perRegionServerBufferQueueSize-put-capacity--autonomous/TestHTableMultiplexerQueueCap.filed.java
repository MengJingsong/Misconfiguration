package org.apache.hadoop.hbase.client;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.lang.management.ManagementFactory;
import java.lang.reflect.Field;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadLocalRandom;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.hbase.HBaseConfiguration;
import org.apache.hadoop.hbase.HRegionLocation;
import org.apache.hadoop.hbase.ServerName;
import org.apache.hadoop.hbase.TableName;
import org.apache.hadoop.hbase.testclassification.ClientTests;
import org.apache.hadoop.hbase.testclassification.SmallTests;
import org.apache.hadoop.hbase.util.Bytes;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@Tag(SmallTests.TAG)
@Tag(ClientTests.TAG)
public class TestHTableMultiplexerQueueCap {
  static final TableName T = TableName.valueOf("mtx");
  static final byte[] F = Bytes.toBytes("f"), Q = Bytes.toBytes("q");
  static final int M = 200000, V = 1024;
  static final RegionInfo RI = RegionInfoBuilder.newBuilder(T).build();
  static final HRegionLocation LOC =
    new HRegionLocation(RI, ServerName.valueOf("rs1.example", 16020, 1L));

  static HTableMultiplexer newMux(Configuration conf, int n) throws Exception {
    ClusterConnection conn = mock(ClusterConnection.class);
    when(conn.getConnectionConfiguration()).thenReturn(new ConnectionConfiguration(conf));
    when(conn.getRegionLocation(any(TableName.class), any(byte[].class), anyBoolean()))
      .thenReturn(LOC);
    return new HTableMultiplexer(conn, conf, n);
  }

  static Put newPut(int i) {
    byte[] v = new byte[V];
    ThreadLocalRandom.current().nextBytes(v);
    return new Put(Bytes.toBytes(String.format("r%09d", i))).addColumn(F, Q, v);
  }

  static long usedAfterGc() throws InterruptedException {
    for (int i = 0; i < 3; i++) { System.gc(); Thread.sleep(200); }
    return ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
  }

  static void release(HTableMultiplexer mux) throws Exception {
    for (String name : new String[] { "executor", "pool" }) {
      Field f = HTableMultiplexer.class.getDeclaredField(name);
      f.setAccessible(true);
      ((ExecutorService) f.get(mux)).shutdownNow();
    }
  }

  @ParameterizedTest
  @ValueSource(ints = { 1000, 10000, 50000, Integer.MAX_VALUE })
  public void queueCapBoundsRetainedPuts(int n) throws Exception {
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    long base = usedAfterGc();
    HTableMultiplexer mux = newMux(conf, n);
    long accepted = 0, rejected = 0, s0 = newPut(0).heapSize();
    for (int i = 0; i < M; i++) {
      if (mux.put(T, newPut(i))) accepted++; else rejected++;
    }
    long buffered = mux.getHTableMultiplexerStatus().getTotalBufferedCounter();
    long delta = usedAfterGc() - base;
    System.out.printf("MTX-U1 n=%d M=%d accepted=%d rejected=%d buffered=%d s0=%d deltaHeap=%d%n",
      n, M, accepted, rejected, buffered, s0, delta);
    assertEquals(Math.min((long) n, M), accepted);
    assertEquals(accepted, buffered);
    release(mux);
  }

  @Test
  public void resubmitBacklogIsNotBoundedByQueueCap() throws Exception {
    int n = 1000, attempts = 50000;
    Configuration conf = HBaseConfiguration.create();
    conf.setLong(HTableMultiplexer.TABLE_MULTIPLEXER_FLUSH_PERIOD_MS, 3_600_000L);
    conf.setInt(HTableMultiplexer.TABLE_MULTIPLEXER_MAX_RETRIES_IN_QUEUE, 20000);
    long base = usedAfterGc();
    HTableMultiplexer mux = newMux(conf, n);
    mux.put(T, newPut(-1)); // creates the worker
    Field f = HTableMultiplexer.class.getDeclaredField("serverToFlushWorkerMap");
    f.setAccessible(true);
    @SuppressWarnings("unchecked")
    HTableMultiplexer.FlushWorker w =
      ((Map<HRegionLocation, HTableMultiplexer.FlushWorker>) f.get(mux)).get(LOC);
    long scheduled = 0;
    for (int i = 0; i < attempts; i++) {
      // maxAttempCount 16 -> retryCount 15; delay = 3600000 ms * RETRY_BACKOFF[0] -> stays queued
      if (w.resubmitFailedPut(new HTableMultiplexer.PutStatus(RI, newPut(i), 16), LOC)) scheduled++;
    }
    long delta = usedAfterGc() - base;
    System.out.printf("MTX-U2 n=%d attempts=%d scheduled=%d retryInQueue=%d deltaHeap=%d%n",
      n, attempts, scheduled, w.getRetryInQueue().get(), delta);
    assertEquals(20000, scheduled);
    release(mux);
  }
}
