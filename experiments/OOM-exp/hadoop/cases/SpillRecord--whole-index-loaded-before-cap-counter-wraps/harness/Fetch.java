// B10 fetcher (case file §2.5). Needs only the job's shuffle secret (state file written by PlantJob submit).
//   Fetch <mode> --state <f> --host <h> [--port 13562] [--nmpid <pid>] [--rundir <dir>] ...
// modes:
//   seq    --tags t1,t2,..           one at a time, waiting for each response
//   burst  --tags t1,..              open all connections back-to-back, then send all requests at once
//   policyW                          the frozen policy W (legit x m, E phase, eviction step, fill phase)
//   replay --from <fetch log> [--skip-legit]   the tags of a logged run, same order, one at a time
// Tags: L<i> = i-th legit map (1-based), P<num> = planted attempt _m_<num>_0, sel:<SIZE>:<n> = the first n planted
// entries of that size, Lall = every legit map.
// Every response is logged: F <tag> <name> payload status send_ms first_ms end_ms K_model retained cached evicted | body.
// K_model: int32 copy of IndexCache.totalMemoryUsed with the FIFO eviction of IndexCache.java:130-134, 178-186.
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;
import javax.crypto.SecretKey;
import org.apache.hadoop.mapreduce.security.SecureShuffleUtils;
import org.apache.hadoop.mapreduce.security.token.JobTokenSecretManager;

public class Fetch {
  static final int C = 10 * 1024 * 1024;
  static final String[] FILL = { "S512", "S64", "S8", "S1", "S128K" };
  static Properties st = new Properties();
  static String host, job, prefix, appdir; static int port; static SecretKey sk;
  static String[] legit; static String nmpid, rundir;
  static Map<String, String[]> plan = new LinkedHashMap<>();       // tag -> {name, size, payload, crc}
  // model
  static int K = 0; static ArrayDeque<Object[]> q = new ArrayDeque<>(); static Set<String> cached = new HashSet<>();
  static long retained = 0;

  static long now() { return System.currentTimeMillis(); }
  static synchronized void say(String s) { System.out.println(now() + " " + s); System.out.flush(); }

  static Map<String, String> args(String[] a) {
    Map<String, String> m = new HashMap<>();
    for (int i = 1; i < a.length; i++)
      if (a[i].startsWith("--")) m.put(a[i].substring(2), i + 1 < a.length && !a[i + 1].startsWith("--") ? a[++i] : "true");
    return m;
  }

  static String name(String tag) {
    if (tag.startsWith("L")) return legit[Integer.parseInt(tag.substring(1)) - 1];
    return plan.get(tag)[0];
  }
  static long payloadOf(String name) {
    long len = new File(appdir + "/output/" + name + "/file.out.index").length();
    return ((int) len / 24) * 24L;                    // SpillRecord.java:75-76
  }
  static boolean nmAlive() { return nmpid == null || new File("/proc/" + nmpid).exists(); }

  static class R { String tag, name; long payload, t0, t1, t2; int status = -1; String body = ""; }

  static R fetchOnce(String tag, Socket pre, CountDownLatch go) {
    R r = new R(); r.tag = tag; r.name = name(tag); r.payload = payloadOf(r.name);
    String uri = "/mapOutput?job=" + job + "&reduce=0&map=" + r.name;
    Socket so = pre;
    try {
      if (so == null) { so = new Socket(); so.connect(new InetSocketAddress(host, port), 10000); }
      so.setSoTimeout(900000);
      String hash = SecureShuffleUtils.hashFromString(SecureShuffleUtils.buildMsgFrom(new URL("http", "", port, uri)), sk);
      String req = "GET " + uri + " HTTP/1.1\r\nHost: " + host + ":" + port + "\r\nname: mapreduce\r\nversion: 1.0.0\r\nUrlHash: " + hash + "\r\n\r\n";
      if (go != null) go.await();
      InputStream in = new BufferedInputStream(so.getInputStream());
      r.t0 = now();
      so.getOutputStream().write(req.getBytes(StandardCharsets.US_ASCII)); so.getOutputStream().flush();
      String status = readLine(in);
      r.t1 = now();
      if (status == null) throw new EOFException("closed before status");
      r.status = Integer.parseInt(status.split(" ")[1]);
      String h; while ((h = readLine(in)) != null && !h.isEmpty()) { }
      ByteArrayOutputStream b = new ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
      while ((n = in.read(buf)) > 0) if (b.size() < 512) b.write(buf, 0, Math.min(n, 512 - b.size()));
      r.body = new String(b.toByteArray(), StandardCharsets.ISO_8859_1).replaceAll("[\\r\\n\\x00-\\x1f]+", " ");
    } catch (Exception e) {
      r.body = "CONNERR " + e;
    } finally {
      r.t2 = now();
      try { if (so != null) so.close(); } catch (IOException e) { }
    }
    return r;
  }

  static int wrap(long x) { return (int) x; }
  // apply a response to the model; returns the evicted tags
  static synchronized String record(R r) {
    StringBuilder ev = new StringBuilder();
    if (r.status == 200 && !cached.contains(r.name)) {
      q.add(new Object[] { r.tag, r.name, r.payload }); cached.add(r.name); retained += r.payload;
      K = wrap((long) K + r.payload);
      while (K > C) {
        Object[] o = q.poll();
        if (o == null) { ev.append("EMPTY-QUEUE(NoSuchElementException)"); break; }
        cached.remove((String) o[1]); retained -= (Long) o[2];
        K = wrap((long) K - (Long) o[2]);
        ev.append(ev.length() > 0 ? "," : "").append(o[0]);
      }
    }
    String line = "F " + r.tag + " " + r.name + " " + r.payload + " " + r.status + " " + r.t0 + " " + r.t1 + " " + r.t2 + " K=" + K
        + " retained=" + retained + " cached=" + q.size() + " evicted=[" + ev + "] | " + r.body.substring(0, Math.min(400, r.body.length()));
    System.out.println(line); System.out.flush();
    return ev.toString();
  }
  static boolean heapOom(R r) { return r.status == 500 && (r.body.contains("Java heap space") || r.body.contains("GC overhead")); }

  static void histo(String tag) {
    if (nmpid == null || rundir == null || !nmAlive()) return;
    try {
      ProcessBuilder pb = new ProcessBuilder("jcmd", nmpid, "GC.class_histogram");
      pb.redirectOutput(new File(rundir, "histo-" + tag + ".txt")); pb.redirectErrorStream(true);
      long t = now(); int rc = pb.start().waitFor();
      say("HISTO " + tag + " rc=" + rc + " in " + (now() - t) + " ms");
    } catch (Exception e) { say("HISTO " + tag + " failed " + e); }
  }

  static List<String> expand(String spec) {
    List<String> out = new ArrayList<>();
    for (String t : spec.split(",")) {
      if (t.isEmpty()) continue;
      if (t.equals("Lall")) { for (int i = 1; i <= legit.length; i++) out.add("L" + i); }
      else if (t.startsWith("sel:")) {
        String[] f = t.split(":"); int n = Integer.parseInt(f[2]);
        for (Map.Entry<String, String[]> e : plan.entrySet()) if (n > 0 && e.getValue()[1].equals(f[1])) { out.add(e.getKey()); n--; }
      } else out.add(t);
    }
    return out;
  }

  public static void main(String[] a) throws Exception {
    Map<String, String> o = args(a);
    try (FileReader r = new FileReader(o.get("state"))) { st.load(r); }
    job = st.getProperty("job"); prefix = st.getProperty("prefix"); appdir = st.getProperty("appdir");
    legit = st.getProperty("legit").split(",");
    sk = JobTokenSecretManager.createSecretKey(Base64.getDecoder().decode(st.getProperty("secret")));
    try (BufferedReader br = new BufferedReader(new FileReader(o.get("state") + ".plan"))) {
      String l; while ((l = br.readLine()) != null) { String[] f = l.trim().split(" "); if (f.length >= 5) plan.put(f[0], new String[] { f[1], f[2], f[3], f[4] }); }
    }
    host = o.get("host"); port = Integer.parseInt(o.getOrDefault("port", "13562"));
    nmpid = o.get("nmpid"); rundir = o.get("rundir");
    if (o.containsKey("k0")) K = Integer.parseInt(o.get("k0"));
    File mf = rundir == null ? null : new File(rundir, "model.txt");   // the model carries over between invocations of one run
    if (mf != null && mf.exists()) try (BufferedReader br = new BufferedReader(new FileReader(mf))) {
      K = Integer.parseInt(br.readLine().trim()); String l;
      while ((l = br.readLine()) != null) { String[] f = l.split(" "); q.add(new Object[] { f[0], f[1], Long.parseLong(f[2]) }); cached.add(f[1]); retained += Long.parseLong(f[2]); }
    }
    String mode = a[0];
    say("MODE " + mode + " job=" + job + " legit=" + legit.length + " planned=" + plan.size() + " K0=" + K);
    if (mode.equals("seq")) {
      for (String t : expand(o.get("tags"))) { if (!nmAlive()) { say("NM gone"); break; } record(fetchOnce(t, null, null)); }
    } else if (mode.equals("burst")) {
      List<String> tags = expand(o.get("tags"));
      List<Socket> socks = new ArrayList<>();
      for (int i = 0; i < tags.size(); i++) { Socket s = new Socket(); s.connect(new InetSocketAddress(host, port), 10000); socks.add(s); }
      say("BURST " + tags.size() + " connections open");
      CountDownLatch go = new CountDownLatch(1);
      ExecutorService ex = Executors.newFixedThreadPool(tags.size());
      List<Future<R>> fs = new ArrayList<>();
      for (int i = 0; i < tags.size(); i++) { final String t = tags.get(i); final Socket s = socks.get(i); fs.add(ex.submit(() -> fetchOnce(t, s, go))); }
      Thread.sleep(200); go.countDown();
      List<R> rs = new ArrayList<>();
      for (Future<R> f : fs) rs.add(f.get());
      ex.shutdown();
      rs.sort(Comparator.comparingLong(x -> x.t2));
      int ok = 0, oom = 0, cks = 0, other = 0;
      for (R r : rs) { record(r); if (r.status == 200) ok++; else if (heapOom(r)) oom++; else if (r.body.contains("Checksum")) cks++; else other++; }
      say("BURST RESULT n=" + rs.size() + " ok=" + ok + " heapOOM=" + oom + " checksum=" + cks + " other=" + other
          + " span_ms=" + (rs.get(rs.size() - 1).t2 - rs.get(0).t0));
    } else if (mode.equals("replay")) {
      List<String> tags = new ArrayList<>();
      try (BufferedReader br = new BufferedReader(new FileReader(o.get("from")))) {
        String l; while ((l = br.readLine()) != null) if (l.startsWith("F ")) tags.add(l.split(" ")[1]);
      }
      if (o.containsKey("skip-legit")) tags.removeIf(t -> t.startsWith("L"));
      say("REPLAY " + tags.size() + " fetches");
      int ok = 0, oom = 0;
      for (String t : tags) { if (!nmAlive()) { say("NM gone"); break; } R r = fetchOnce(t, null, null); record(r); if (r.status == 200) ok++; if (heapOom(r)) oom++; }
      say("REPLAY RESULT ok=" + ok + " heapOOM=" + oom + " K=" + K + " retained=" + retained);
      histo("end-replay");
    } else if (mode.equals("policyW")) policyW();
    else throw new IllegalArgumentException(mode);
    say("END K=" + K + " retained=" + retained + " cached=" + q.size());
    if (mf != null) try (PrintWriter w = new PrintWriter(mf)) { w.println(K); for (Object[] e : q) w.println(e[0] + " " + e[1] + " " + e[2]); }
  }

  static void policyW() {
    // legit maps: u0 = m x 768
    for (int i = 1; i <= legit.length; i++) record(fetchOnce("L" + i, null, null));
    say("WPHASE legit done K=" + K);
    // E phase
    List<String> es = expand("sel:E:20");
    long E = Long.parseLong(plan.get(es.get(0))[2]);
    int nB = 0, nE = 0;
    for (String t : es) {
      if (wrap((long) K + E) > C) { say("WPHASE E stop: wrap(K+E) > C"); break; }
      if (!nmAlive()) { say("NM gone"); return; }
      R r = fetchOnce(t, null, null); record(r); nE++;
      if (r.status == 200) nB++;
      else if (heapOom(r)) break;
      else { say("WPHASE E unexpected response, stop E phase"); break; }
    }
    say("WPHASE E done nB=" + nB + " fetches=" + nE + " K=" + K + " retained=" + retained);
    histo("end-E");
    if (nB % 2 == 0 && nB >= 2) {
      String t = expand("sel:S512:1").get(0);
      R r = fetchOnce(t, null, null); String ev = record(r);
      say("WPHASE eviction step " + t + " status=" + r.status + " evicted=[" + ev + "] K=" + K);
    }
    // fill phase
    Map<String, ArrayDeque<String>> pool = new LinkedHashMap<>();
    Map<String, Long> size = new HashMap<>();
    Map<String, Integer> streak = new HashMap<>();
    for (String s : FILL) {
      ArrayDeque<String> d = new ArrayDeque<>();
      for (Map.Entry<String, String[]> e : plan.entrySet())
        if (e.getValue()[1].equals(s) && !cached.contains(e.getValue()[0])) d.add(e.getKey());
      pool.put(s, d); streak.put(s, 0);
      if (!d.isEmpty()) size.put(s, Long.parseLong(plan.get(d.peek())[2]));
    }
    long small = size.getOrDefault("S128K", 131064L);
    int fetches = 0; long lastFail = Long.MAX_VALUE; String stop = "";
    while (true) {
      if (fetches >= 400) { stop = "400 fetches"; break; }
      if (!nmAlive()) { stop = "NM gone"; break; }
      long room = (long) C - K;
      if (room < small) { stop = "room " + room + " < S128K"; break; }
      if (streak.get("S128K") >= 3) { stop = "S128K failed 3 times in a row"; break; }
      String pick = null;
      for (String s : FILL) {
        if (pool.get(s).isEmpty() || !size.containsKey(s)) continue;
        long z = size.get(s);
        if (z > room || z >= lastFail) continue;
        if (!s.equals("S128K") && streak.get(s) >= 2) continue;
        pick = s; break;
      }
      if (pick == null) { stop = "no eligible size (room " + room + ")"; break; }
      String t = pool.get(pick).poll();
      R r = fetchOnce(t, null, null); record(r); fetches++;
      if (r.status == 200) { streak.put(pick, 0); lastFail = Long.MAX_VALUE; }
      else {
        streak.put(pick, streak.get(pick) + 1); pool.get(pick).addFirst(t); lastFail = size.get(pick);
        if (r.body.startsWith("CONNERR") && !nmAlive()) { stop = "NM gone"; break; }
      }
    }
    say("WPHASE fill done: " + stop + "; fetches=" + fetches + " K=" + K + " retained=" + retained + " cached=" + q.size());
    histo("end-fill");
  }

  static String readLine(InputStream in) throws IOException {
    StringBuilder sb = new StringBuilder(); int c;
    while ((c = in.read()) >= 0) {
      if (c == '\n') { int n = sb.length(); if (n > 0 && sb.charAt(n - 1) == '\r') sb.setLength(n - 1); return sb.toString(); }
      sb.append((char) c);
    }
    return sb.length() == 0 ? null : sb.toString();
  }
}
