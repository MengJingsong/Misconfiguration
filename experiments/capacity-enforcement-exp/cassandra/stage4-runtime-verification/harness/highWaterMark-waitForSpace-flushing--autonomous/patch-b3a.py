#!/usr/bin/env python3
# B3a patch for order 180, applied to the local copy only (argv[1] = source root).
import sys
root = sys.argv[1] + '/src/java/org/apache/cassandra/net/'
def edit(fn, old, new):
    p = root + fn; s = open(p).read()
    assert s.count(old) == 1, (fn, old)
    open(p, 'w').write(s.replace(old, new))
# 1. knob
edit('AsyncStreamingOutputPlus.java',
     "        this.defaultLowWaterMark = waterMark.low();\n        this.defaultHighWaterMark = waterMark.high();\n",
     "        this.defaultLowWaterMark  = Integer.getInteger(\"s4.stream.lowWaterMark\",  waterMark.low());\n        this.defaultHighWaterMark = Integer.getInteger(\"s4.stream.highWaterMark\", waterMark.high());\n")
# 2. operand instrument
edit('AsyncChannelOutputPlus.java',
     "    private volatile Thread waiting; // updated only by writer\n",
     "    private volatile Thread waiting; // updated only by writer\n    protected long s4PeakInFlight, s4PoolUsedAtPeak; // S4 instrument, written only by writer\n")
edit('AsyncChannelOutputPlus.java',
     "        waitUntilFlushed(max(lowWaterMark, wakeUpWhenFlushing), lowWaterMark);\n        flushing += bytesToWrite;\n",
     "        waitUntilFlushed(max(lowWaterMark, wakeUpWhenFlushing), lowWaterMark);\n        flushing += bytesToWrite;\n        long s4 = flushing - flushed;\n        if (s4 > s4PeakInFlight) { s4PeakInFlight = s4; s4PoolUsedAtPeak = org.apache.cassandra.utils.memory.BufferPools.forNetworking().usedSizeInBytes(); }\n")
# 3. close() log
edit('AsyncStreamingOutputPlus.java',
     "    private void allocateBuffer()\n",
     "    @Override public void close() throws IOException\n    {\n        try { super.close(); }\n        finally { logger.info(\"S4 stream out to {} low={} high={} peakInFlight={} poolUsedAtPeak={}\",\n                              channel.remoteAddress(), defaultLowWaterMark, defaultHighWaterMark, s4PeakInFlight, s4PoolUsedAtPeak); }\n    }\n\n    private void allocateBuffer()\n")
print("patched")
