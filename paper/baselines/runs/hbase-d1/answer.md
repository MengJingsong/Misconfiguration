All 12 agents are still running. Here's what I've found so far in the part I took myself (launcher scripts, `conf/`, POMs, CI scripts):

- **Master limits:** `bin/hbase:184-190` turns `HBASE_HEAPSIZE` into `-Xmx` and `HBASE_OFFHEAPSIZE` into `-XX:MaxDirectMemorySize`, and applies both at `bin/hbase:870`. Every in-process memory setting has to fit inside these two values. The JVM is launched with `-XX:OnOutOfMemoryError="kill -9 %p"` (`bin/hbase:894`, `bin/hbase:897`), so an OOM kills the process outright.
- **Likely Windows bug:** `bin/hbase.cmd:109` emits `-XX:MaxDirectMemory=`, which is not the standard HotSpot flag name (`-XX:MaxDirectMemorySize=`). The intended off-heap cap may never take effect. Line 105 also always appends `m`, so a value like `1G` becomes `-Xmx1Gm`.
- **Build, test and CI heap limits:**
  - `surefire.Xmx` is 2200m (`pom.xml:728`, applied at `pom.xml:739`).
  - `-Dio.netty.eventLoopThreads=3` is set at `pom.xml:743` to cap Netty threads.
  - `failsafe.Xmx` is 4g (`hbase-it/pom.xml:39`).
  - `MAVEN_OPTS` defaults to 3100M (`dev-support/jenkinsEnv.sh:33`).
  - The chaos daemon defaults to `-Xmx4096m` (`bin/chaos-daemon.sh:91`).
- **Reference list:** I pulled about 70 memory-relevant keys from `hbase-default.xml` to check the agents' coverage. Two descriptions spell out the risk directly:
  - The free-heap startup check (`hbase-default.xml:292`) refuses to start the RegionServer if memstore plus block cache leave less free heap than this value (20% by default).
  - The short-circuit read buffer (`hbase-default.xml:1532`) is lowered from 1MB specifically to avoid running out of direct memory.

When the agents finish, I'll merge their findings, spot-check a sample of the file:line references, compare against the reference list, and send any gaps back out.