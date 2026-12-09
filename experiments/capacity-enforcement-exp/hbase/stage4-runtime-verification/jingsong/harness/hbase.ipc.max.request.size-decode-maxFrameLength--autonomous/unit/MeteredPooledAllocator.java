/*
 * Stage-4 probe, order 48 (hbase.ipc.max.request.size-decode-maxFrameLength--autonomous), unit tier B2a.
 * Not upstream code. As filed in B2a, plus pinned() (amendment A2): pinnedDirectMemory()+pinnedHeapMemory() counts the
 * bytes held by live buffers (huge allocations exactly, pooled runs by size class), without the 4 MiB chunk
 * granularity of usedDirectMemory() (a chunk per event-loop arena touched).
 */
package org.apache.hadoop.hbase.ipc;

import org.apache.hbase.thirdparty.io.netty.buffer.PooledByteBufAllocator;

public class MeteredPooledAllocator extends PooledByteBufAllocator {
  public static volatile MeteredPooledAllocator INSTANCE;

  public MeteredPooledAllocator() {
    super(true); // direct, like the production default
    INSTANCE = this;
  }

  /** As filed (B2a): chunk-granular usage of this private allocator. Recorded only (A2). */
  public long used() {
    return metric().usedDirectMemory() + metric().usedHeapMemory();
  }

  /** Banded instrument (A2): bytes pinned by live buffers of this private allocator. */
  public long pinned() {
    return pinnedDirectMemory() + pinnedHeapMemory();
  }
}
