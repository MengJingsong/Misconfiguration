import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;

/**
 * V3 heap-dump analysis (design §2.6 "U, holder"): a streaming HPROF reader (no in-memory object graph, so it handles
 * multi-GiB dumps that jhat cannot load). It finds every byte[] of length --len (default 134217728), then walks the
 * referrers up to --depth levels (one pass over the dump per level), including GC-root records, and classifies each
 * array by its chain:
 *   D1  ... <- Server$RpcCall <- LinkedBlockingQueue$Node        (queued call; the claimed holder)
 *   D2  ... <- Server$RpcCall <- a JAVA_FRAME / ThreadLocalMap$Entry root (call a handler is running)
 *   D3  [B <- HeapByteBuffer <- Server$Connection                (frame being read; C1's holder)
 *   U6  ... <- Server$RpcCall <- LinkedList$Node                 (responseQueue)
 *   U31 ... <- SelectionKeyImpl                                  (write-selector attachment)
 * Also prints a shallow-size histogram (compressed oops assumed, heap < 32 GiB), the total, and byte[] >= 1 MiB by length.
 * Usage: java -Xmx8g HprofChain <dump> [--len N] [--depth 6]
 */
public class HprofChain {
  static int idSize;
  static Map<Long, String> strings = new HashMap<>();
  static Map<Long, Long> classNameId = new HashMap<>();
  static Map<Long, long[]> classInfo = new HashMap<>();   // class id -> {superId, instanceSize}
  static Map<Long, byte[]> fieldTypes = new HashMap<>();  // class id -> declared instance field types
  static Map<Long, long[]> fieldNames = new HashMap<>();  // class id -> declared instance field name ids
  static Map<Long, int[]> refOffsets = new HashMap<>();   // class id -> offsets of object refs in instance data (all levels)
  static Map<Long, String[]> refNames = new HashMap<>();
  static Map<Long, Long> shallow = new HashMap<>();       // class id -> shallow size (compressed oops)

  // reader
  static FileChannel ch; static ByteBuffer buf = ByteBuffer.allocateDirect(64 << 20); static long bufBase; static long fileLen;
  static void open(String f) throws IOException {
    ch = FileChannel.open(Paths.get(f), StandardOpenOption.READ); fileLen = ch.size(); seek(0);
  }
  static void seek(long pos) throws IOException { buf.clear(); ch.position(pos); bufBase = pos; ch.read(buf); buf.flip(); }
  static long pos() { return bufBase + buf.position(); }
  static void need(int n) throws IOException {
    if (buf.remaining() >= n) return;
    long p = pos(); seek(p);
    if (buf.remaining() < n) throw new EOFException("at " + p);
  }
  static int u1() throws IOException { need(1); return buf.get() & 0xff; }
  static int u2() throws IOException { need(2); return buf.getShort() & 0xffff; }
  static long u4() throws IOException { need(4); return buf.getInt() & 0xffffffffL; }
  static long u8() throws IOException { need(8); return buf.getLong(); }
  static long id() throws IOException { return idSize == 4 ? u4() : u8(); }
  static void skip(long n) throws IOException {
    if (n <= buf.remaining()) { buf.position(buf.position() + (int) n); return; }
    seek(pos() + n);
  }
  static int tsize(int t) {
    switch (t) { case 2: return idSize; case 4: case 8: return 1; case 5: case 9: return 2; case 6: case 10: return 4;
      case 7: case 11: return 8; default: throw new RuntimeException("type " + t); }
  }
  static int hsize(int t) { return t == 2 ? 4 : tsize(t); } // in-heap size with compressed oops

  interface Visitor {
    void instance(long id, long cls, byte[] data, int nbytes) throws IOException;
    void objArray(long id, long cls, int n, long dataPos) throws IOException;
    void primArray(long id, int type, int n) throws IOException;
    void root(int kind, long id, long extra) throws IOException;
  }

  static String header;
  static void scan(Visitor v, boolean pass1) throws IOException {
    seek(0);
    StringBuilder sb = new StringBuilder(); int c; while ((c = u1()) != 0) sb.append((char) c);
    header = sb.toString(); idSize = (int) u4(); u8();
    while (pos() < fileLen) {
      int tag = u1(); u4(); long len = u4(); long start = pos();
      if (tag == 0x01 && pass1) { long sid = id(); byte[] b = new byte[(int) (len - idSize)]; for (int i = 0; i < b.length; i++) b[i] = (byte) u1(); strings.put(sid, new String(b, "UTF-8")); }
      else if (tag == 0x02 && pass1) { u4(); long cid = id(); u4(); long nid = id(); classNameId.put(cid, nid); }
      else if (tag == 0x0C || tag == 0x1C) { heap(start + len, v, pass1); }
      if (pos() != start + len) seek2(start + len);
    }
  }
  static void heap(long end, Visitor v, boolean pass1) throws IOException {
    while (pos() < end) {
      int st = u1();
      switch (st) {
        case 0xFF: v.root(st, id(), 0); break;
        case 0x01: { long o = id(); id(); v.root(st, o, 0); break; }
        case 0x02: case 0x03: { long o = id(); long th = u4(); u4(); v.root(st, o, th); break; }
        case 0x04: case 0x06: { long o = id(); long th = u4(); v.root(st, o, th); break; }
        case 0x05: case 0x07: v.root(st, id(), 0); break;
        case 0x08: { long o = id(); long th = u4(); u4(); v.root(st, o, th); break; }
        case 0x20: {
          long cid = id(); u4(); long sup = id(); id(); id(); id(); id(); id(); long isz = u4();
          int cp = u2(); for (int i = 0; i < cp; i++) { u2(); int t = u1(); skip(tsize(t)); }
          int ns = u2(); for (int i = 0; i < ns; i++) { id(); int t = u1(); skip(tsize(t)); }
          int nf = u2(); byte[] ft = new byte[nf]; long[] fn = new long[nf];
          for (int i = 0; i < nf; i++) { fn[i] = id(); ft[i] = (byte) u1(); }
          if (pass1) { classInfo.put(cid, new long[] {sup, isz}); fieldTypes.put(cid, ft); fieldNames.put(cid, fn); }
          break;
        }
        case 0x21: { long oid = id(); u4(); long cid = id(); int nb = (int) u4();
          if (pass1) { skip(nb); v.instance(oid, cid, null, nb); }
          else { if (ibuf.length < nb) ibuf = new byte[nb * 2]; readBytes(ibuf, nb); v.instance(oid, cid, ibuf, nb); }
          break; }
        case 0x22: { long oid = id(); u4(); int n = (int) u4(); long cid = id();
          if (pass1) { skip((long) n * idSize); v.objArray(oid, cid, n, 0); } else v.objArray(oid, cid, n, -1);
          break; }
        case 0x23: { long oid = id(); u4(); int n = (int) u4(); int t = u1(); v.primArray(oid, t, n); skip((long) n * tsize(t)); break; }
        default: throw new RuntimeException("subtag " + st + " at " + pos());
      }
    }
  }
  static byte[] ibuf = new byte[1 << 16];
  static void readBytes(byte[] b, int n) throws IOException {
    int off = 0;
    while (off < n) { if (!buf.hasRemaining()) seek(pos()); int k = Math.min(n - off, buf.remaining()); buf.get(b, off, k); off += k; }
  }
  static long getId(byte[] b, int off) {
    long r = 0; for (int i = 0; i < idSize; i++) r = (r << 8) | (b[off + i] & 0xff); return r;
  }
  static long mismatch = 0;
  static void seek2(long p) throws IOException { long d = p - pos(); if (d >= 0) skip(d); else seek(p); }

  static String cname(long cid) {
    Long nid = classNameId.get(cid); String s = nid == null ? null : strings.get(nid);
    return s == null ? ("class@" + Long.toHexString(cid)) : s.replace('/', '.');
  }
  static void layout(long cid) {
    if (refOffsets.containsKey(cid)) return;
    List<Integer> offs = new ArrayList<>(); List<String> names = new ArrayList<>();
    int off = 0; long hs = 0; long c = cid;
    while (c != 0 && classInfo.containsKey(c)) {
      byte[] ft = fieldTypes.get(c); long[] fn = fieldNames.get(c);
      for (int i = 0; i < ft.length; i++) {
        if (ft[i] == 2) { offs.add(off); names.add(strings.getOrDefault(fn[i], "?")); }
        off += tsize(ft[i]); hs += hsize(ft[i]);
      }
      c = classInfo.get(c)[0];
    }
    int[] a = new int[offs.size()]; for (int i = 0; i < a.length; i++) a[i] = offs.get(i);
    refOffsets.put(cid, a); refNames.put(cid, names.toArray(new String[0]));
    shallow.put(cid, align(12 + hs));
  }
  static long align(long x) { return (x + 7) & ~7L; }
  static String tname(int t) {
    switch (t) { case 4: return "boolean[]"; case 5: return "char[]"; case 6: return "float[]"; case 7: return "double[]";
      case 8: return "byte[]"; case 9: return "short[]"; case 10: return "int[]"; case 11: return "long[]"; default: return "?[]"; }
  }

  // referrer graph restricted to the chains of the target arrays
  static Map<Long, List<long[]>> refs = new HashMap<>();   // target -> list of {referrer id, kind(0 obj,1 root), fieldIdx/rootKind}
  static Map<Long, String> objClass = new HashMap<>();     // id -> class name for every object in the chains
  static Map<Long, String> refField = new HashMap<>();     // "referrer->target" field names (stored by key)
  static Map<String, String> edgeField = new HashMap<>();

  public static void main(String[] args) throws Exception {
    String f = args[0]; long want = 134217728; int depth = 6;
    for (int i = 1; i < args.length; i++) {
      if (args[i].equals("--len")) want = Long.parseLong(args[++i]);
      else if (args[i].equals("--depth")) depth = Integer.parseInt(args[++i]);
    }
    open(f);
    final long W = want;
    final Set<Long> targets = new HashSet<>();
    final Map<String, long[]> histo = new HashMap<>();
    final TreeMap<Integer, Integer> bigArrays = new TreeMap<>();
    final long[] tot = new long[2];
    long t0 = System.currentTimeMillis();
    // pass 1: strings, classes, the target arrays, shallow histogram
    final List<long[]> instHisto = new ArrayList<>();
    final Map<Long, long[]> instCount = new HashMap<>();
    final Map<Long, long[]> oaCount = new HashMap<>();
    scan(new Visitor() {
      public void instance(long id, long cls, byte[] dd, int nb) { long[] x = instCount.computeIfAbsent(cls, k -> new long[1]); x[0]++; }
      public void objArray(long id, long cls, int n, long dp) { long[] x = oaCount.computeIfAbsent(cls, k -> new long[2]); x[0]++; x[1] += align(16 + 4L * n); }
      public void primArray(long id, int t, int n) {
        long sz = align(16 + (long) n * tsize(t));
        long[] x = histo.computeIfAbsent(tname(t), k -> new long[2]); x[0]++; x[1] += sz;
        if (t == 8 && n >= (1 << 20)) bigArrays.merge(n, 1, Integer::sum);
        if (t == 8 && n == W) { targets.add(id); objClass.put(id, "byte[]"); }
      }
      public void root(int k, long id, long e) { }
    }, true);
    for (Map.Entry<Long, long[]> e : instCount.entrySet()) {
      layout(e.getKey()); long sz = shallow.get(e.getKey());
      long[] x = histo.computeIfAbsent(cname(e.getKey()), k -> new long[2]); x[0] += e.getValue()[0]; x[1] += e.getValue()[0] * sz;
    }
    for (Map.Entry<Long, long[]> e : oaCount.entrySet()) {
      long[] x = histo.computeIfAbsent(cname(e.getKey()) + "[]", k -> new long[2]); x[0] += e.getValue()[0]; x[1] += e.getValue()[1];
    }
    for (long[] x : histo.values()) { tot[0] += x[0]; tot[1] += x[1]; }
    System.out.println("dump " + f + " size " + fileLen + " header " + header + " idSize " + idSize + " pass1_s " + (System.currentTimeMillis() - t0) / 1000);
    System.out.println("objects " + tot[0] + " shallow_bytes " + tot[1] + " (" + tot[1] / 1048576 + " MiB)");
    System.out.println("--- histogram top 15 by shallow bytes");
    histo.entrySet().stream().sorted((x, y) -> Long.compare(y.getValue()[1], x.getValue()[1])).limit(15)
        .forEach(e -> System.out.println(String.format("%14d %10d %s", e.getValue()[1], e.getValue()[0], e.getKey())));
    System.out.println("--- byte[] >= 1 MiB by length: " + bigArrays);
    System.out.println("target byte[" + W + "] count " + targets.size() + " bytes " + targets.size() * align(16 + W));

    // referrer passes
    Set<Long> level = new HashSet<>(targets); Set<Long> seen = new HashSet<>(targets);
    for (int d = 1; d <= depth && !level.isEmpty(); d++) {
      final Set<Long> cur = level; final Set<Long> next = new HashSet<>();
      long tp = System.currentTimeMillis();
      scan(new Visitor() {
        public void instance(long id, long cls, byte[] dd, int nb) throws IOException {
          layout(cls); int[] offs = refOffsets.get(cls); if (offs.length == 0) return;
          for (int i = 0; i < offs.length; i++) {
            if (offs[i] + idSize > nb) { mismatch++; break; }
            long r = getId(dd, offs[i]);
            if (r != 0 && cur.contains(r)) {
              refs.computeIfAbsent(r, k -> new ArrayList<>()).add(new long[] {id, 0, 0});
              edgeField.put(id + ">" + r, refNames.get(cls)[i]);
              objClass.put(id, cname(cls)); next.add(id);
            }
          }
        }
        public void objArray(long id, long cls, int n, long dp) throws IOException {
          for (int i = 0; i < n; i++) {
            long r = id();
            if (r != 0 && cur.contains(r)) {
              refs.computeIfAbsent(r, k -> new ArrayList<>()).add(new long[] {id, 0, 0});
              edgeField.put(id + ">" + r, "[" + i + "]");
              objClass.put(id, cname(cls) + "[]"); next.add(id);
            }
          }
        }
        public void primArray(long id, int t, int n) { }
        public void root(int k, long id, long e) {
          if (cur.contains(id)) refs.computeIfAbsent(id, x -> new ArrayList<>()).add(new long[] {-1, 1, k});
        }
      }, false);
      next.removeAll(seen); seen.addAll(next); level = next;
      System.out.println("level " + d + ": new referrers " + next.size() + " layout_mismatch " + mismatch + " pass_s " + (System.currentTimeMillis() - tp) / 1000);
    }

    // classify
    Map<String, Integer> chains = new TreeMap<>(); Map<String, Integer> cls = new TreeMap<>();
    for (long t : targets) {
      Set<String> paths = new TreeSet<>(); walk(t, "byte[]", depth, paths, new HashSet<>());
      String c = classify(paths);
      cls.merge(c, 1, Integer::sum);
      for (String p : paths) chains.merge(c + " | " + p, 1, Integer::sum);
    }
    System.out.println("--- classification of the " + targets.size() + " arrays: " + cls);
    System.out.println("--- chains (count | class | chain from the array up)");
    for (Map.Entry<String, Integer> e : chains.entrySet()) System.out.println(String.format("%5d  %s", e.getValue(), e.getKey()));
    System.out.println("total_s " + (System.currentTimeMillis() - t0) / 1000);
  }
  static final String[] ROOT = new String[256];
  static { ROOT[0xFF] = "ROOT_UNKNOWN"; ROOT[1] = "ROOT_JNI_GLOBAL"; ROOT[2] = "ROOT_JNI_LOCAL"; ROOT[3] = "ROOT_JAVA_FRAME";
    ROOT[4] = "ROOT_NATIVE_STACK"; ROOT[5] = "ROOT_STICKY_CLASS"; ROOT[6] = "ROOT_THREAD_BLOCK"; ROOT[7] = "ROOT_MONITOR_USED";
    ROOT[8] = "ROOT_THREAD_OBJECT"; }
  static void walk(long o, String sofar, int left, Set<String> out, Set<Long> vis) {
    List<long[]> rs = refs.get(o);
    if (rs == null || rs.isEmpty() || left == 0 || !vis.add(o)) { out.add(sofar + (rs == null || rs.isEmpty() ? "" : " <- ...")); return; }
    for (long[] r : rs) {
      if (r[1] == 1) { out.add(sofar + " <- " + ROOT[(int) r[2]]); continue; }
      String f = edgeField.get(r[0] + ">" + o);
      walk(r[0], sofar + " <-(" + f + ") " + short_(objClass.get(r[0])), left - 1, out, new HashSet<>(vis));
    }
  }
  static String short_(String c) { if (c == null) return "?"; int i = c.lastIndexOf('.'); return i < 0 ? c : c.substring(i + 1); }
  static String classify(Set<String> paths) {
    boolean d1 = false, d2 = false, d3 = false, u6 = false, u31 = false;
    for (String p : paths) {
      if (p.contains("Server$RpcCall <-(item) LinkedBlockingQueue$Node")) d1 = true;
      if (p.contains("Server$RpcCall") && (p.contains("ROOT_JAVA_FRAME") || p.contains("ThreadLocalMap$Entry"))) d2 = true;
      if (p.matches("^byte\\[\\] <-\\(hb\\) HeapByteBuffer <-\\(data\\) Server\\$Connection.*")) d3 = true;
      if (p.contains("Server$RpcCall <-(item) LinkedList$Node")) u6 = true;
      if (p.contains("SelectionKeyImpl")) u31 = true;
    }
    List<String> l = new ArrayList<>();
    if (d1) l.add("D1"); if (d2) l.add("D2"); if (d3) l.add("D3"); if (u6) l.add("U6"); if (u31) l.add("U31");
    return l.isEmpty() ? "other" : String.join("+", l);
  }
}
