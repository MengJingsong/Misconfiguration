# I1 (case file §2.8): reserve before allocate. readIndexFileToCache reads the file length first, refuses a load whose
# payload exceeds totalMemoryAllowed, refuses if loading reservations alone would exceed the cap, charges the payload
# to the counter before new SpillRecord (evicting loaded entries first), refunds on failure; counter and getSize long.
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)
rep("import java.util.concurrent.atomic.AtomicInteger;", "import java.util.concurrent.atomic.AtomicInteger;\nimport java.util.concurrent.atomic.AtomicLong;\nimport org.apache.hadoop.fs.FileSystem;")
rep("private AtomicInteger totalMemoryUsed = new AtomicInteger();",
    "private AtomicLong totalMemoryUsed = new AtomicLong();\n  private final AtomicLong loadingReserved = new AtomicLong(); // I1")
rep("""    SpillRecord tmp = null;
    try { 
      tmp = new SpillRecord(indexFileName, conf, expectedIndexOwner);
    } catch (Throwable e) { 
      tmp = new SpillRecord(0);
      cache.remove(mapId);
      throw new IOException("Error Reading IndexFile", e);
    } finally { 
      synchronized (newInd) { """, """    SpillRecord tmp = null;
    long reserved = 0; // I1
    try { 
      // I1: reserve before allocate
      long len = FileSystem.getLocal(conf).getRaw().getFileStatus(indexFileName).getLen();
      long payload = (len / MapTask.MAP_OUTPUT_INDEX_RECORD_LENGTH) * MapTask.MAP_OUTPUT_INDEX_RECORD_LENGTH;
      if (payload > totalMemoryAllowed) {
        throw new IOException("index file larger than the cache");
      }
      if (loadingReserved.addAndGet(payload) > totalMemoryAllowed) {
        loadingReserved.addAndGet(-payload);
        throw new IOException("index loads in flight exceed the cache");
      }
      reserved = payload;
      if (totalMemoryUsed.addAndGet(payload) > totalMemoryAllowed) {
        freeIndexInformation();
      }
      tmp = new SpillRecord(indexFileName, conf, expectedIndexOwner);
    } catch (Throwable e) { 
      tmp = new SpillRecord(0);
      cache.remove(mapId);
      if (reserved > 0) {
        totalMemoryUsed.addAndGet(-reserved); // I1: refund
      }
      throw new IOException("Error Reading IndexFile", e);
    } finally { 
      if (reserved > 0) {
        loadingReserved.addAndGet(-reserved);
      }
      synchronized (newInd) { """)
rep("    if (totalMemoryUsed.addAndGet(newInd.getSize()) > totalMemoryAllowed) {",
    "    if (totalMemoryUsed.addAndGet(newInd.getSize() - reserved) > totalMemoryAllowed) { // I1: charge already made")
rep("    while (totalMemoryUsed.get() > totalMemoryAllowed) {", "    while (totalMemoryUsed.get() > totalMemoryAllowed && !queue.isEmpty()) { // I1: loading reservations stay charged")
rep("    int totalSize = 0;", "    long totalSize = 0;")
rep("""    int getSize() {
      return mapSpillRecord == null
        ? 0
        : mapSpillRecord.size() * MapTask.MAP_OUTPUT_INDEX_RECORD_LENGTH;""", """    long getSize() {
      return mapSpillRecord == null
        ? 0
        : (long) mapSpillRecord.size() * MapTask.MAP_OUTPUT_INDEX_RECORD_LENGTH;""")
open(p, "w").write(s)
print("I1 applied")
