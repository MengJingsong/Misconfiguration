# nfs.rtmax — verification solution  <!-- file: cases/nfs.rtmax-read-rtmax--autonomous.md -->

| Field | Value |
|---|---|
| Entry pointer | [`RpcProgramNfs3.java:781`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L781). This is `int buffSize = Math.min(rtmax, count);` in `RpcProgramNfs3.read(XDR, SecurityHandler, SocketAddress)`. The check is a `Math.min` clamp, not an `if`. It is the main enforcement point for the READ path. |
| Pinned source | `rel/release-3.4.2` |
| Session / date | autonomous agent, 2026-12-07 |
| Estimate | `positive`. In the NFS gateway, the heap buffer allocated for each NFSv3 READ is `new byte[min(nfs.rtmax, count)]` (lines 781-782). Without the clamp, a READ whose `count` the client chose freely (up to 2^31-1) would allocate that many bytes. With the clamp, the allocation is at most `nfs.rtmax`. When `count > nfs.rtmax`, the read then fails with an unchecked `IndexOutOfBoundsException` instead of giving a short read, but no allocation above `rtmax` happens. |
| Ground | — |

## A. Constraint trace

**A1. The constraint.**
- Name: `nfs.rtmax`. Kind: configuration key.
- Declared as `DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY` at [`NfsConfigKeys.java:34`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java#L34). Its Java default `DFS_NFS_MAX_READ_TRANSFER_SIZE_DEFAULT = 1024 * 1024` is at `NfsConfigKeys.java:35`.
- `hdfs-default.xml` entry: `hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml:2291-2299`, value `1048576`, documented as "the maximum size in bytes of a READ request supported by the NFS gateway".
- Unit: bytes, as an `int`.
- Default: 1 MiB. The Java constant and the xml value are equal. When the key is absent, `NfsConfiguration` (which extends `HdfsConfiguration`, so it loads `hdfs-default.xml` and `hdfs-site.xml`) returns the xml value 1048576. When the key is set, the value in `hdfs-site.xml` wins. Either way the result is the same 1 MiB.
- Deprecated alias: `dfs.nfs.rtmax` (`NfsConfiguration.java:66-67`).
- How to set it: `hdfs-site.xml` on the NFS gateway host. The gateway reads it with `config.getInt(...)` on every READ (`RpcProgramNfs3.java:779-780`), from the `NfsConfiguration` object the daemon built at start-up (`RpcProgramNfs3.java:153`, `:182` `this.config = config`). There is no reconfiguration or refresh path for the nfs3 daemon, so a change needs a restart of the `nfs3` daemon. In a unit test, `config.setInt(...)` on the same object takes effect at once.
- Reader: the HDFS NFS gateway daemon (`hdfs --daemon start nfs3`, class `org.apache.hadoop.hdfs.nfs.nfs3.Nfs3`). The gateway also advertises the value to clients as FSINFO `rtmax`/`rtpref` (`RpcProgramNfs3.java:1986-1988`, `:2006`).

**A2. What it caps.**
- Resource: NFS gateway JVM heap. Specifically, the per-request `byte[] readbuffer` allocated for each NFSv3 READ (`RpcProgramNfs3.java:782`). The response serialization copies that buffer once more (A3, step 7).
- Quantity compared against the limit: the client-supplied `count` field of the READ3 request. `count` is an XDR `int` taken from the wire (`READ3Request.java:37`), and the client is free to choose it.

**A3. Mechanism.**
1. `RpcProgramNfs3.handleInternal` dispatches NFSPROC3.READ to `read(xdr, info)` (`RpcProgramNfs3.java:2233-2237`). This runs synchronously on a Netty worker thread of `SimpleTcpServer`. The `workerCount` is 0 (`Nfs3Base.java:65-66`), which gives Netty's default of 2 x cores (`SimpleTcpServer.java:65`).
2. `READ3Request.deserialize` reads `offset` (hyper) and `count` (int) (`READ3Request.java:34-38`). No bound is checked here. A request is about 120 bytes whatever `count` it carries.
3. If `count == 0`, the gateway only checks access and returns an empty buffer (`RpcProgramNfs3.java:743-767`).
4. `writeManager.commitBeforeRead(dfsClient, handle, offset + count)` runs (`:772`).
5. `rtmax = config.getInt("nfs.rtmax", 1 MiB)` (`:779-780`).
6. **The check:** [`int buffSize = Math.min(rtmax, count);`](https://github.com/apache/hadoop/blob/rel/release-3.4.2/hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java#L781) is followed by `byte[] readbuffer = new byte[buffSize];` (`:782`). The two outcomes:
   - **`count <= rtmax`:** the buffer is `count` bytes. `fis.read(offset, readbuffer, 0, count)` (`:797`) is a positional read: `FSDataInputStream.read` (`FSDataInputStream.java:99-102`), then `DFSInputStream.read` (`DFSInputStream.java:1456-1464`) or `CryptoInputStream.read` (`CryptoInputStream.java:333-347`, which delegates the same call), then `pread`, which clips to the file length (`DFSInputStream.java:1474-1481`). The response wraps the whole buffer (`:823-824`).
   - **`count > rtmax`:** the buffer is `rtmax` bytes. `fis.read(offset, readbuffer, 0, count)` asks for more bytes than the buffer holds. `validatePositionedReadArgs` throws `IndexOutOfBoundsException("Requested more bytes than destination buffer size: request length=<count>, with offset =0; buffer capacity =<rtmax>")` (`FSInputStream.java:102-115`, called at `DFSInputStream.java:1458`). This is unchecked, so neither `catch (IOException)` at `:799` nor `:826` catches it. It propagates out of `read()` and `handleInternal()` into the Netty pipeline, and no RPC reply is sent. The client sees no reply, not the RFC 1813 short read that the FSINFO comment promises (`FSINFO3Response.java:31-35`). Memory is still capped: at most `rtmax` bytes were allocated.
7. Response: `READ3Response.serialize` writes `count = readCount` bytes of the buffer into an `XDR` output buffer, `out.writeFixedOpaque(data.array(), count)` (`READ3Response.java:86-97`). That buffer starts at 256 bytes and grows by doubling (`XDR.java:43`, `:146-150`, `:204-220`). So a successful READ transiently holds the read buffer (<= rtmax) plus an XDR buffer of at most the next power of two above `readCount` plus the header, together about 3 x `min(rtmax, count)`. `Unpooled.wrappedBuffer` does not copy (`RpcProgramNfs3.java:2295-2297`).

Bypasses and overshoots:
- A negative `count` gives a negative `buffSize` and a `NegativeArraySizeException`. No memory is allocated.
- The cap is per request. Concurrent READs on different Netty worker threads each hold up to about 3 x rtmax, so the aggregate is bounded by workers x 3 x rtmax, not by rtmax alone.
- Well-behaved kernel clients never send `count > rtmax`. They negotiate `rsize <= rtmax` from FSINFO, and the Linux client also caps `rsize` at 1 MiB. So with a kernel client, values of `nfs.rtmax` above 1 MiB change nothing.

**A4. Other consumers.**
Other uses of gateway heap that this constraint does not control:
- The inbound RPC frame. `RpcFrameDecoder` accumulates a fragment of any length up to 2^31-1 with no limit (`RpcUtil.java:75-97`), and `handleInternal` copies it into a `byte[]` (`RpcProgramNfs3.java:2165-2166`).
- WRITE data, controlled by `nfs.wtmax` (FSINFO only) and by the write-manager buffers (`WriteManager`, `OpenFileCtx`).
- READDIR/READDIRPLUS responses, sized by `nfs.dtmax` and the client's `count`.
- The `DFSInputStream` cache (`nfs.max.open.files`-style limits in `DFSClientCache`), and the DFSClient read buffers.
- The Netty outbound queue when the client reads slowly.
- READLINK reuses `nfs.rtmax` as a length check on the symlink target (`RpcProgramNfs3.java:682-689`). The target string is already in memory there, so this does not bound an allocation.

**A5. Evidence beyond the source.**
- HDFS-6080, "Improve NFS gateway performance by making rtmax and wtmax configurable" (https://issues.apache.org/jira/browse/HDFS-6080). Cited from `hadoop-common-project/hadoop-common/src/site/markdown/release/2.4.0/CHANGELOG.2.4.0.md:91`.
- `HdfsNfsGateway.md:282`: "By default, NFS gateway supports 1MB as the maximum transfer size. For larger data transfer size, one needs to update nfs.rtmax and nfs.wtmax".
- RFC 1813 §3.3.19 (FSINFO): `rtmax` is the "maximum size in bytes of a READ request supported by the server. Any READ with a number greater than rtmax will result in a short read of rtmax bytes or less" (https://www.rfc-editor.org/rfc/rfc1813#section-3.3.19).
- Linux `nfs(5)`: the largest `rsize` the Linux client supports is 1,048,576, and the client negotiates down to the server's maximum (https://man7.org/linux/man-pages/man5/nfs.5.html).
- Existing test harness: `TestRpcProgramNfs3.java:124-167` (setup) and `:320-342` (`testRead`).

## B. Verification solution

**B1. Claim under test.**
Shared by both tiers: for an NFSv3 READ with requested `count`, the NFS gateway allocates a read buffer of exactly `min(nfs.rtmax, count)` bytes. Raising `count` above `nfs.rtmax` does not raise the allocation; the request fails instead. Lifting `nfs.rtmax` to `Integer.MAX_VALUE` makes the allocation follow `count`, and is a positive control that can exhaust the heap.

### B2. Unit tier

**B2a. Environment and build.**
- JDK 8 and Maven 3.3+ on Linux.
- Copy the tree to local disk: `rsync -a ~/hadoop-3.4.2/ $RUN/src/`, where `$RUN` is a local-disk directory with at least 10 GiB free. Never build in the shared copy.
- Build: `cd $RUN/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs -am install -DskipTests -Dmaven.javadoc.skip=true`.
- New test file: `$RUN/src/hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRtmaxReadBuffer.java`. It must be in the same package, because `read(XDR, SecurityHandler, SocketAddress)` is package-private and annotated `@VisibleForTesting`.
- JVM: override the surefire heap (default `-Xmx2048m -XX:+HeapDumpOnOutOfMemoryError`, `hadoop-project/pom.xml:187`) with `-Dmaven-surefire-plugin.argLine="-Xmx1024m -XX:+UseParallelGC -XX:-HeapDumpOnOutOfMemoryError"`.

**B2b. Knobs.**
`nfs.rtmax` is varied by `config.setInt(NfsConfigKeys.DFS_NFS_MAX_READ_TRANSFER_SIZE_KEY, v)` on the same `NfsConfiguration` passed to `new Nfs3(config)`. It is read on every request, so no restart is needed. Values:
- 65536: small, below the default.
- 1048576: the default.
- 4194304: above the default.
- 2147483647 (`Integer.MAX_VALUE`): the cap removed; this is the positive control.

The second variable is the request `count`, set per rtmax value:
- `rtmax/2`, `rtmax`: under or at the cap.
- `rtmax+1`: just over.
- 268435456 (256 MiB): far over.

**B2c. Workload.**
- Setup, as in `TestRpcProgramNfs3.setup()` lines 124-162 without the KMS/encryption parts: a MiniDFSCluster with 1 DN, `nfs.server.port=0`, `nfs.mountd.port=0`, `nfs.exports.allowed.hosts="* rw"`, the proxyuser `*` for the current user, `nfs = new Nfs3(config); nfs.startServiceInternal(false)`, and a Mockito `SecurityHandler` returning `user.name`.
- Create `/rt/f` of 8 MiB with `DFSTestUtil.createFile(hdfs, path, 8L<<20, (short)1, 0)`.
- For each (rtmax, count): build `new READ3Request(new FileHandle(fileId, Nfs3Utils.getNamenodeId(config)), 0, count)`, serialize it to an `XDR`, and call `nfsd.read(xdr.asReadOnlyWrap(), securityHandler, new InetSocketAddress("localhost",1234))` inside `try/catch (Throwable t)`. If it returns, also call `resp.serialize(new XDR(), 1, new VerifierNone())` so that the response copy is counted.
- Arithmetic: the 256 MiB request is 4096 x the 64 KiB cap and 256 x the 1 MiB cap. In the control, 256 MiB is about 25% of a 1 GiB heap, so it is visible and does not trigger OOM.

**B2d. Observables and instruments.**
- (1) **Allocated bytes on the calling thread** around the call: `((com.sun.management.ThreadMXBean) ManagementFactory.getThreadMXBean()).getThreadAllocatedBytes(Thread.currentThread().getId())`, read before and after. This counts the read buffer, the DFS pread internals and the XDR copy. It does not count DataNode threads, which are separate threads.
- (2) **The operand itself:**
  - On success, `resp.getData().array().length`, which equals `buffSize` because the response wraps `readbuffer`.
  - On `IndexOutOfBoundsException`, parse the `buffer capacity =N` from the message. That N equals `buffSize`.
- (3) The response status and `resp.getCount()`.
- Warm up with 3 calls before measuring, then take the median of 5 calls per cell.
- Not observable directly: the transient peak of live heap. The thread allocation delta is used as its proxy.

**B2e. Procedure.**
1. Write `TestRtmaxReadBuffer` with one `@Test` that loops over the knob grid from B2b. For each cell it prints a CSV line: `rtmax,count,outcome,buffSizeObserved,allocDeltaBytes,respCount`.
2. Run `cd $RUN/src && mvn -pl hadoop-hdfs-project/hadoop-hdfs-nfs test -Dtest=TestRtmaxReadBuffer -Dmaven-surefire-plugin.argLine="-Xmx1024m -XX:+UseParallelGC -XX:-HeapDumpOnOutOfMemoryError" | tee $RUN/unit.log`.
3. Collect the CSV lines from `target/surefire-reports/*-output.txt`.
4. Optional: add an extra cell with rtmax=`Integer.MAX_VALUE` and count=1073741824 (1 GiB) under `-Xmx512m`, run in a separate test method. It should hit `OutOfMemoryError: Java heap space` at `RpcProgramNfs3.read` (line 782).

**B2f. Predictions.** Stated before any run.

| rtmax | count | outcome | buffSize observed | alloc delta |
|---|---|---|---|---|
| r | r/2 or r | NFS3_OK, `respCount = min(count, 8 MiB)` | `count` | ≈ `count` + XDR (≤ 2·pow2(readCount)) + < 256 KiB overhead |
| r | r+1 | `IndexOutOfBoundsException`, "buffer capacity =r" | r | ≈ r + < 256 KiB |
| 65536 | 256 MiB | IOOBE | 65536 | < 1 MiB |
| 1048576 | 256 MiB | IOOBE | 1048576 | < 2 MiB |
| 4194304 | 256 MiB | IOOBE | 4194304 | < 5 MiB |
| 2147483647 | 256 MiB | NFS3_OK, respCount = 8388608 | 268435456 | ≥ 256 MiB (+ about 16 MiB XDR) |

The key relation is that the alloc delta for count=256 MiB scales with rtmax (64 KiB, 1 MiB, 4 MiB) and not with count. It jumps to at least 256 MiB only when the cap is lifted.

**B2g. Readings.**

| Observation | Meaning |
|---|---|
| buffSize = min(rtmax,count) in every cell, and the alloc delta follows it | Claim confirmed: rtmax caps the per-READ buffer |
| For count=256 MiB under a finite rtmax, alloc delta ≥ 256 MiB or buffSize = count | Claim wrong: the cap is bypassed |
| count > rtmax returns NFS3_OK with a short read of rtmax | The mechanism differs from the trace (RFC behaviour), but the cap still holds; note it |
| Control (rtmax = MAX) alloc delta does not reach about 256 MiB | Instrument is broken (for example, allocation is on another thread); the result is not confirmed |
| Alloc delta for a capped cell much larger than buffSize (for example, > 4 x rtmax) | Another allocation is count-driven (for example, in commitBeforeRead or the DFS read); investigate before concluding |

**B2h. Controls.**
- The positive control (rtmax = MAX, same count, same file) shows that the instrument sees a count-sized allocation when the clamp does not bind.
- `count=0` cells allocate about 0, which gives a baseline.
- The same file and offset are used across cells. 5 repetitions are taken and the median is used. A warm-up excludes class loading and first-open costs.
- `getThreadAllocatedBytes` is checked as enabled (`isThreadAllocatedMemoryEnabled()`).

### B3. Cluster tier

**B3a. Environment and build.**
- One Linux host, pseudo-distributed, running NN, DN, Hadoop portmap and the NFS gateway (nfs3). Workload A also needs a kernel NFS client.
- Distribution: `cd $RUN/src && mvn package -Pdist -DskipTests -Dtar -Dmaven.javadoc.skip=true`, then unpack `hadoop-dist/target/hadoop-3.4.2.tar.gz` to `$RUN/hadoop`.
- `core-site.xml`:
  - `fs.defaultFS=hdfs://localhost:9000`
  - `hadoop.tmp.dir=$RUN/tmp`
  - `hadoop.proxyuser.$USER.hosts=*`
  - `hadoop.proxyuser.$USER.groups=*`
- `hdfs-site.xml`:
  - `dfs.replication=1`
  - `dfs.namenode.name.dir=$RUN/nn`
  - `dfs.datanode.data.dir=$RUN/dn`
  - `nfs.server.port=12049`, so it does not clash with a system nfsd on 2049
  - `nfs.mountd.port=14242`
  - `nfs.dump.dir=$RUN/nfsdump`
  - `nfs.exports.allowed.hosts=* rw`
  - `nfs.rtmax` per knob
- `hadoop-env.sh`:
  - `HADOOP_LOG_DIR=$RUN/logs`
  - `HADOOP_PID_DIR=$RUN/pids`
  - `HDFS_NFS3_OPTS="-Xms1g -Xmx1g -XX:+UseParallelGC -XX:-HeapDumpOnOutOfMemoryError"`
  - Optional, on a JDK with JFR (OpenJDK 8u272+ or 11): append `-XX:StartFlightRecording=settings=profile,filename=$RUN/nfs3-<run>.jfr,dumponexit=true`
- Portmap: Hadoop's portmap needs UDP/TCP port 111 and root. If `ss -lunp | grep ':111 '` shows a system rpcbind, record its state, then run `sudo systemctl stop rpcbind.socket rpcbind` for the run and restore it at cleanup.
- Disk: about 2 GiB under `$RUN` beyond the build.

**B3b. Knobs.** `nfs.rtmax` is set in `hdfs-site.xml` and needs an `nfs3` daemon restart; for Workload A also umount and remount. Values:
- Workload A (kernel client): 65536, 1048576, 4194304.
- Workload B (crafted RPC client): 1048576 and 2147483647 (control). Requested `count` ∈ {524288, 268435456, 805306368}.

**B3c. Workload.**
- **A (normal client path):**
  - `hdfs dfs -mkdir /rt; head -c 268435456 /dev/urandom > $RUN/f256; hdfs dfs -put $RUN/f256 /rt/f256` (256 MiB).
  - Mount: `sudo mount -t nfs -o vers=3,proto=tcp,nolock,noacl,sync,port=12049,mountport=14242,rsize=1048576 localhost:/ $RUN/mnt`.
  - Read: `dd if=$RUN/mnt/rt/f256 of=/dev/null bs=1M`. This is about 256 READs at 1 MiB or 4096 READs at 64 KiB.
- **B (crafted READ, about 120 bytes on the wire):**
  - Small file: `hdfs dfs -put` an 8 MiB file to `/rt/f8`.
  - fileId: `curl -s "http://localhost:9870/webhdfs/v1/rt/f8?op=GETFILESTATUS"`, field `fileId`.
  - Compile the probe below against `$(hadoop classpath)` and run it per count.

```java
// $RUN/probe/NfsReadProbe.java  — args: host port fileId count uid gid
import java.io.*; import java.net.*;
import org.apache.hadoop.hdfs.nfs.conf.NfsConfiguration;
import org.apache.hadoop.hdfs.nfs.nfs3.Nfs3Utils;
import org.apache.hadoop.nfs.nfs3.*; import org.apache.hadoop.nfs.nfs3.request.READ3Request;
import org.apache.hadoop.oncrpc.*; import org.apache.hadoop.oncrpc.security.*;
public class NfsReadProbe {
  public static void main(String[] a) throws Exception {
    int nnId = Nfs3Utils.getNamenodeId(new NfsConfiguration());
    CredentialsSys c = new CredentialsSys(); c.setUID(Integer.parseInt(a[4])); c.setGID(Integer.parseInt(a[5]));
    XDR x = new XDR();
    RpcCall.getInstance(0x5151, Nfs3Constant.PROGRAM, Nfs3Constant.VERSION,
        Nfs3Constant.NFSPROC3.READ.getValue(), c, new VerifierNone()).write(x);
    new READ3Request(new FileHandle(Long.parseLong(a[2]), nnId), 0L, Integer.parseInt(a[3])).serialize(x);
    byte[] body = x.getBytes();
    try (Socket s = new Socket(a[0], Integer.parseInt(a[1]))) {
      s.setSoTimeout(20000);
      DataOutputStream o = new DataOutputStream(s.getOutputStream());
      o.writeInt(0x80000000 | body.length); o.write(body); o.flush();
      DataInputStream in = new DataInputStream(s.getInputStream());
      try { int len = in.readInt() & 0x7fffffff; byte[] r = new byte[len]; in.readFully(r);
            int nfsStat = java.nio.ByteBuffer.wrap(r).getInt(24);   // xid,mtype,rstat,verf(2),astat,status
            System.out.println("REPLY len=" + len + " nfsstat=" + nfsStat);
      } catch (SocketTimeoutException e) { System.out.println("NO_REPLY"); }
    }
  }
}
```

The probe is built with `javac -cp $(hadoop classpath) -d $RUN/probe $RUN/probe/NfsReadProbe.java` and run with `java -cp $RUN/probe:$(hadoop classpath) NfsReadProbe localhost 12049 <fileId> <count> $(id -u) $(id -g)`.

Arithmetic: the gateway heap is 1 GiB with ParallelGC, so old gen is about 683 MiB and eden about 256 MiB. A single 768 MiB (805306368) array cannot be allocated, so it gives OOM. A 256 MiB array fits.

**B3d. Observables and instruments.**
- (1) Gateway log `$RUN/logs/hadoop-$USER-nfs3-*.log` (and `.out`). Look for the Netty "exceptionCaught" warning carrying `IndexOutOfBoundsException ... buffer capacity =N` (N = buffSize), and for `java.lang.OutOfMemoryError: Java heap space` with `RpcProgramNfs3.read`.
- (2) Probe output: `REPLY ... nfsstat=0`, or `NO_REPLY`.
- (3) For A, the negotiated `rsize=` in `/proc/mounts`, and the gateway metrics at `curl -s http://localhost:50079/jmx?qry=Hadoop:service=Nfs3,*`: `BytesRead`, `ReadNumOps`. Bytes per READ = ΔBytesRead/ΔReadNumOps.
- (4) Optional: JFR `jdk.ObjectAllocationOutsideTLAB` and `jdk.ObjectAllocationInNewTLAB` events for `byte[]` with `RpcProgramNfs3.read` in the stack. Print with `jfr print --events jdk.ObjectAllocationOutsideTLAB,jdk.ObjectAllocationInNewTLAB $RUN/nfs3-<run>.jfr` (JDK 11 `jfr` tool). Take the max `allocationSize` from that frame.
- (5) `jstat -gc <nfs3 pid> 200` during B, for OU/EU steps.
- Not observable directly: the instantaneous peak heap per request. The allocation size from JFR or the log message stands in for it.

**B3e. Procedure.**
1. Build and unpack the distribution. Write the configs. Run `hdfs namenode -format`, `start-dfs.sh`, and `jps` to check NN and DN.
2. Start portmap: `sudo -E $RUN/hadoop/bin/hdfs --daemon start portmap` (after stopping a system rpcbind if present).
3. For each rtmax in A:
   - set `nfs.rtmax`
   - `hdfs --daemon start nfs3`
   - mount
   - `grep $RUN/mnt /proc/mounts`
   - JMX snapshot
   - the `dd` read
   - JMX snapshot
   - `sudo umount $RUN/mnt`
   - `hdfs --daemon stop nfs3`
4. For rtmax=1048576, then 2147483647, in B: start nfs3, then run the probe for count = 524288, 268435456, 805306368. Wait 20 s between probes. After each probe, `grep -E "IndexOutOfBounds|OutOfMemoryError|Partial read" <nfs3 log> | tail`, plus jstat. Then stop nfs3.
5. Clean up (B4).

**B3f. Predictions.** Stated before any run.
- **A:**

  | rtmax | rsize in /proc/mounts | ReadNumOps for 256 MiB | bytes/READ | JFR max byte[] |
  |---|---|---|---|---|
  | 65536 | 65536 | ≈ 4096 | ≤ 65536 | 65536 |
  | 1048576 | 1048576 | ≈ 256 | ≤ 1048576 | 1048576 |
  | 4194304 | 1048576 (Linux client max) | ≈ 256 | ≤ 1048576 | 1048576 |

  The first two rows show the per-READ buffer following rtmax. The third shows the client cap binding above 1 MiB.
- **B, rtmax = 1 MiB:**
  - count 524288: `REPLY nfsstat=0`.
  - count 256 MiB and 768 MiB: `NO_REPLY`, and the log shows `IndexOutOfBoundsException ... buffer capacity =1048576`.
  - No OOM, and the gateway stays up. jstat shows no step at or above 256 MiB.
- **B, rtmax = MAX (control):**
  - count 256 MiB: `REPLY nfsstat=0`. JFR shows a 268435456-byte `byte[]` from `RpcProgramNfs3.read`, and/or jstat shows a step of about 256 MiB.
  - count 768 MiB: `OutOfMemoryError: Java heap space` at `RpcProgramNfs3.read`, and `NO_REPLY`.

**B3g. Readings.**

| Observation | Meaning |
|---|---|
| B capped: IOOBE with capacity = rtmax and no OOM; control: OOM at 768 MiB and a 256 MiB allocation | Claim confirmed |
| B capped: OOM, or an allocation ≥ count | Claim wrong: the cap does not bind |
| B control: no OOM and no large allocation | The control failed (for example, the probe was rejected for auth or access; check `nfsstat` and the log); not confirmed |
| A: bytes/READ or JFR max follows rtmax for 64 KiB vs 1 MiB | Supports the claim on the normal client path |
| A: rsize does not change with rtmax | The client ignored FSINFO; workload A is inconclusive, so rely on B |

**B3h. Controls.**
- The rtmax = MAX run is the positive control: the same probe, file and heap, with the clamp removed.
- `count=524288` (under every cap) shows the probe path works end to end.
- Each run uses a fresh daemon restart, and the cache is dropped through umount and remount.
- The same file and offsets are used throughout.
- The JMX deltas are taken around the read only.

**B4. Risks and cleanup.**
- Unit tier: build only in `$RUN/src`. After the run, `jps` should show no surefire JVM left. Remove `$RUN/src/.../target` when done.
- Cluster tier:
  - All data and logs are under `$RUN`, on local disk.
  - Ports used: 9000, 9870, DN ports, 12049, 14242, 111, 50079. Check that each is free first with `ss -ltnup`.
  - Cleanup:
    - `sudo umount $RUN/mnt` if still mounted.
    - `hdfs --daemon stop nfs3`.
    - `sudo -E hdfs --daemon stop portmap`.
    - `stop-dfs.sh`.
    - Restore the system rpcbind if it was stopped (`sudo systemctl start rpcbind.socket rpcbind`).
    - Check that `jps` lists no NameNode, DataNode, Nfs3 or Portmap, and that `ps aux | grep -i portmap` is empty.
    - `rm -rf $RUN/{nn,dn,tmp,nfsdump,f256}`.
  - The 768 MiB OOM is confined to the 1 GiB gateway heap. Heap dumps are disabled.

## C. Sources read

- `~/ablation-codeql/kit/playbook-autonomous.md`
- `~/ablation-codeql/kit/_TEMPLATE-autonomous.md`
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/RpcProgramNfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfigKeys.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/conf/NfsConfiguration.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/DFSClientCache.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Utils.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/main/java/org/apache/hadoop/hdfs/nfs/nfs3/Nfs3Metrics.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/nfs3/TestRpcProgramNfs3.java
- hadoop-hdfs-project/hadoop-hdfs-nfs/src/test/java/org/apache/hadoop/hdfs/nfs/TestOutOfOrderWrite.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/request/READ3Request.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/READ3Response.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/response/FSINFO3Response.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Base.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/Nfs3Constant.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/nfs/nfs3/FileHandle.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcProgram.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/SimpleTcpServer.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcCall.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/CredentialsSys.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/security/SysSecurityHandler.java
- hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/mount/MountdBase.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSInputStream.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/FSDataInputStream.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/crypto/CryptoInputStream.java
- hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/fs/CommonConfigurationKeys.java
- hadoop-common-project/hadoop-common/src/main/conf/hadoop-env.sh
- hadoop-common-project/hadoop-common/src/site/markdown/release/2.4.0/CHANGELOG.2.4.0.md
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSInputStream.java
- hadoop-hdfs-project/hadoop-hdfs-client/src/main/java/org/apache/hadoop/hdfs/DFSClient.java
- hadoop-hdfs-project/hadoop-hdfs/src/main/resources/hdfs-default.xml
- hadoop-hdfs-project/hadoop-hdfs/src/site/markdown/HdfsNfsGateway.md
- hadoop-project/pom.xml
- https://issues.apache.org/jira/browse/HDFS-6080 (cited via in-tree CHANGELOG, not fetched)
- https://www.rfc-editor.org/rfc/rfc1813#section-3.3.19 (cited, not fetched; text matches FSINFO3Response.java:31-35)
- https://man7.org/linux/man-pages/man5/nfs.5.html (cited, not fetched)

## D. Stage-4 feedback

none yet
