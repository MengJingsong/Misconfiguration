# I2 (case file §2.8): IndexCache counter made long only (AtomicLong, long getSize); nothing else.
import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a
    s = s.replace(a, b)
rep("import java.util.concurrent.atomic.AtomicInteger;", "import java.util.concurrent.atomic.AtomicInteger;\nimport java.util.concurrent.atomic.AtomicLong;")
rep("private AtomicInteger totalMemoryUsed = new AtomicInteger();", "private AtomicLong totalMemoryUsed = new AtomicLong();")
rep("    int totalSize = 0;", "    long totalSize = 0;")
rep("""    int getSize() {
      return mapSpillRecord == null
        ? 0
        : mapSpillRecord.size() * MapTask.MAP_OUTPUT_INDEX_RECORD_LENGTH;""", """    long getSize() {
      return mapSpillRecord == null
        ? 0
        : (long) mapSpillRecord.size() * MapTask.MAP_OUTPUT_INDEX_RECORD_LENGTH;""")
open(p, "w").write(s)
print("I2 applied")
