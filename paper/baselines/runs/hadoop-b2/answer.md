I found five OOM paths, plus a few that are already guarded. This was a targeted search of a 15.5k-file tree, not a full audit. I looked for buffers or arrays sized from a length read off the network or disk with no cap, and checked the main network entry points (IPC, DataTransfer, NFS) by reading the code. Nothing was compiled or run.

## Reachable over the network (highest risk)

**1. NFS/portmap TCP fragment decoder: unbounded buffering, no login needed**
- Path: TCP connection → `RpcUtil.RpcFrameDecoder.decode` → `XDR.fragmentSize(header)`, which returns up to `0x7fffffff` (`XDR.java:270`).
- Memory is held at `hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/RpcUtil.java:89-91`. When the length isn't all available yet, the decoder resets and returns. Netty's `ByteToMessageDecoder` then keeps adding incoming bytes to its buffer until `length` bytes have arrived. A client that announces a ~2 GB fragment and keeps sending data grows that buffer until the heap runs out. There is no maximum fragment size.

**2. XDR opaque read: allocates before checking the size**
- Path: any NFS/mount/portmap request that decodes a variable opaque or string: `XDR.readVariableOpaque()` / `readString()` → `readFixedOpaque(size)`.
- Memory is held at `hadoop-common-project/hadoop-nfs/src/main/java/org/apache/hadoop/oncrpc/XDR.java:140` (`new byte[size]`). `size` is an attacker-supplied int (`XDR.java:158`). The array is allocated before `buf.get(r)` can detect that the data is too short. A tiny packet can force an allocation of up to 2 GB, and a negative size throws instead.

**3. Hadoop IPC server, SASL-wrapped RPCs: inner length has no cap**
- Path: `Server.Connection.readAndProcess` → `processOneRpc` → `unwrapPacketAndProcessRpcs`.
- Memory is held at `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/ipc/Server.java:2752` (`ByteBuffer.allocate(unwrappedDataLength)`). The outer frame is checked against `ipc.maximum.data.length` by `checkDataLength` (`Server.java:2446-2458`). The length taken from the unwrapped payload (`Server.java:2751`) is never checked: not against that limit, and not for negative values. An authenticated client using SASL integrity/privacy can send a small packet that triggers a 2 GB allocation in every connection's reader. The fix is to call `checkDataLength(unwrappedDataLength)` before the allocation.

**4. Writable RPC engine: `ObjectWritable` array length**
- Path: `WritableRpcEngine.Invocation.readFields` (`WritableRpcEngine.java:161`) → `ObjectWritable.readObject`.
- Memory is held at `hadoop-common-project/hadoop-common/src/main/java/org/apache/hadoop/io/ObjectWritable.java:298` (`Array.newInstance(componentType, length)`, with `length = in.readInt()` at :297). The outer IPC frame size is capped, but this is an element count, not a byte count. A `long[]` or `Object[]` of 2³¹ elements is 8–16 GB, so a frame of a few bytes can trigger it. `ArrayPrimitiveWritable.java:227` has the same problem: only negative values are rejected (:221).

## Reachable from untrusted files or serialized Writables

**5. Length-prefixed Writable/file decoders that trust the prefix:**

| Path | Allocation site |
|---|---|
| `WritableUtils.readCompressedByteArray` | `hadoop-common/.../io/WritableUtils.java:39` |
| `WritableUtils.readCompressedString` and others | `WritableUtils.java:125` |
| `WritableUtils.readStringArray` / `readCompressedStringArray` | `WritableUtils.java:168`, `:184` |
| `CompressedWritable.readFields` | `hadoop-common/.../io/CompressedWritable.java:50` |
| `bloom.Key.readFields` | `hadoop-common/.../util/bloom/Key.java:166` |
| `JavaKeyStoreProvider` key deserialization | `hadoop-common/.../crypto/key/JavaKeyStoreProvider.java:702` |
| TFile index first-key | `hadoop-common/.../io/file/tfile/TFile.java:2151` |
| TFile index entry key | `TFile.java:2304` |
| BCFile data index (`new ArrayList<>(n)`) | `hadoop-common/.../io/file/tfile/BCFile.java:869` |

In each one, a single int or VInt from the stream sets the size of an array, or the capacity of a list, before any data has been checked. A corrupt or crafted SequenceFile, TFile, keystore or serialized object can crash any process that opens it.

## Checked and already bounded
- `ipc/Client.java:1941`, the RPC response buffer: capped by `maxResponseLength` (:1937). The cap is skipped if `ipc.maximum.response.length` is set to 0, so that setting would make this unbounded.
- `ipc/Server.java:2544`, the outer request buffer: guarded by `checkDataLength`.
- `hdfs/protocol/datatransfer/PacketReceiver.java:282`: guarded by `MAX_PACKET_SIZE` (:166).

## Not covered
I didn't audit memory that builds up slowly in long-running daemons: NameNode/RM in-memory state, caches, log aggregation, or the UI/REST/JSON endpoints in YARN, HDFS-RBF, KMS and HttpFS. I also didn't cover the `hadoop-tools` connectors beyond a quick search, or the native code. Those are where I'd look next. If you have a particular daemon or threat model in mind (for example, unauthenticated network clients only), I can go deeper there.