#!/usr/bin/env python3
# o181 probe patch for AsyncStreamingInputPlus (test build only). Usage: python3 -I patch_asip.py <path/to/AsyncStreamingInputPlus.java>
import sys
p = sys.argv[1]
s = open(p).read()
R = [
("import static org.apache.cassandra.utils.concurrent.BlockingQueues.newBlockingQueue;\n",
 "import static org.apache.cassandra.utils.concurrent.BlockingQueues.newBlockingQueue;\n"
 "import java.util.concurrent.atomic.AtomicInteger; // o181 probe\n"
 "import java.util.concurrent.atomic.AtomicLong; // o181 probe\n"),
("    private boolean isConsumerClosed = false;\n",
 "    private boolean isConsumerClosed = false;\n\n"
 "    // ---- o181 probe (test build only); with no -Dasip.test.* property the behaviour equals stock 5.0.9 ----\n"
 "    private static final org.slf4j.Logger PROBE_LOG = org.slf4j.LoggerFactory.getLogger(\"ASIP-PROBE\");\n"
 "    private static final int PROBE_CAPACITY = Integer.getInteger(\"asip.test.capacity\", 0); // 0 = stock newBlockingQueue()\n"
 "    private static final boolean PROBE_AUTOREAD = Boolean.getBoolean(\"asip.test.autoread\"); // false = stock\n"
 "    private static final long PROBE_SLEEP_MS = Long.getLong(\"asip.test.rebuffer_sleep_ms\", 0L); // 0 = stock\n"
 "    static final AtomicLong PROBE_QUEUED = new AtomicLong();\n"
 "    static final AtomicLong PROBE_MAX_QUEUED = new AtomicLong();\n"
 "    static final AtomicInteger PROBE_MAX_SIZE = new AtomicInteger();\n"
 "    static final AtomicInteger PROBE_LIVE = new AtomicInteger();\n"
 "    static final AtomicLong PROBE_ISE = new AtomicLong();\n"
 "    static\n"
 "    {\n"
 "        Thread t = new Thread(() -> {\n"
 "            while (true)\n"
 "            {\n"
 "                try { Thread.sleep(1000); } catch (InterruptedException e) { return; }\n"
 "                PROBE_LOG.info(\"live={} queued_bytes={} max_queued_bytes={} max_queue_size={} ise={} capacity={} autoread={} sleep_ms={}\",\n"
 "                               PROBE_LIVE.get(), PROBE_QUEUED.get(), PROBE_MAX_QUEUED.get(), PROBE_MAX_SIZE.get(), PROBE_ISE.get(),\n"
 "                               PROBE_CAPACITY == 0 ? \"default\" : String.valueOf(PROBE_CAPACITY), PROBE_AUTOREAD, PROBE_SLEEP_MS);\n"
 "            }\n"
 "        }, \"asip-probe\");\n"
 "        t.setDaemon(true);\n"
 "        t.start();\n"
 "    }\n"
 "    // ---- end o181 probe ----\n"),
("        queue = newBlockingQueue();\n\n        this.channel = channel;\n        channel.config().setAutoRead(false);\n",
 "        queue = PROBE_CAPACITY > 0 ? newBlockingQueue(PROBE_CAPACITY) : newBlockingQueue(); // o181 probe\n\n"
 "        this.channel = channel;\n"
 "        channel.config().setAutoRead(PROBE_AUTOREAD); // o181 probe; stock: false\n"
 "        PROBE_LIVE.incrementAndGet(); // o181 probe\n"),
("        queue.add(buf);\n\n        return true;\n",
 "        int probeN = buf.readableBytes(); // o181 probe\n"
 "        long probeQ = PROBE_QUEUED.addAndGet(probeN);\n"
 "        try\n"
 "        {\n"
 "            queue.add(buf);\n"
 "        }\n"
 "        catch (IllegalStateException e)\n"
 "        {\n"
 "            PROBE_QUEUED.addAndGet(-probeN);\n"
 "            PROBE_ISE.incrementAndGet();\n"
 "            throw e;\n"
 "        }\n"
 "        PROBE_MAX_QUEUED.accumulateAndGet(probeQ, Math::max);\n"
 "        PROBE_MAX_SIZE.accumulateAndGet(queue.size(), Math::max);\n\n"
 "        return true;\n"),
("        if (isConsumerClosed)\n            throw new ClosedChannelException();\n\n        if (queue.isEmpty())\n",
 "        if (isConsumerClosed)\n            throw new ClosedChannelException();\n\n"
 "        if (PROBE_SLEEP_MS > 0) // o181 probe: slow consumer\n"
 "        {\n"
 "            try { Thread.sleep(PROBE_SLEEP_MS); } catch (InterruptedException e) { /* ignore */ }\n"
 "        }\n\n"
 "        if (queue.isEmpty())\n"),
("        if (next == Unpooled.EMPTY_BUFFER) // the indicator that the input is closed\n",
 "        if (next != Unpooled.EMPTY_BUFFER) // o181 probe\n"
 "            PROBE_QUEUED.addAndGet(-next.readableBytes());\n\n"
 "        if (next == Unpooled.EMPTY_BUFFER) // the indicator that the input is closed\n"),
("                if (buf == Unpooled.EMPTY_BUFFER)\n                    break;\n                buf.release();\n",
 "                if (buf == Unpooled.EMPTY_BUFFER)\n                    break;\n"
 "                PROBE_QUEUED.addAndGet(-buf.readableBytes()); // o181 probe\n"
 "                buf.release();\n"),
("            queue.add(Unpooled.EMPTY_BUFFER);\n            isProducerClosed = true;\n",
 "            queue.add(Unpooled.EMPTY_BUFFER);\n            isProducerClosed = true;\n"
 "            PROBE_LIVE.decrementAndGet(); // o181 probe\n"),
]
for old, new in R:
    n = s.count(old)
    if n != 1:
        sys.exit("patch anchor found %d times (expected 1): %r" % (n, old[:60]))
    s = s.replace(old, new)
open(p, "w").write(s)
print("patched", p)
