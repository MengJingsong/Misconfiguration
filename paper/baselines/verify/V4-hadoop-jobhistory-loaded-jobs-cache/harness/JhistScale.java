package org.apache.hadoop.mapreduce.jobhistory;

// V4 generator (case.md §2.5): scaled copies of a real job's history. Reads the seed .jhist with the Avro reader the
// JHS uses, writes binary Avro in EventWriter's format: every job-level event once with the new job id (JOB_INITED
// totalMaps = N, JOB_FINISHED finishedMaps = N, same aggregate counters), then N copies of the seed's first map task
// group (every event whose taskid is the seed's task m_000000) with task m_<i> / attempt m_<i>_0, times shifted by
// i ms, counters, host and status unchanged. No Hadoop class is modified.
// Usage:
//   dump <seed.jhist>
//   gen <seed.jhist> <seed_conf.xml> <seed.summary> <N> <newJobId> <user> <hdfsDir>    (writes as the current UGI)
//   validate <hdfs or local .jhist>                                                    (JobHistoryParser.parse)

import java.io.*;
import java.util.*;
import org.apache.avro.Schema;
import org.apache.avro.io.*;
import org.apache.avro.specific.*;
import org.apache.avro.util.Utf8;
import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.*;
import org.apache.hadoop.fs.permission.FsPermission;
import org.apache.hadoop.mapreduce.JobID;
import org.apache.hadoop.mapreduce.TypeConverter;
import org.apache.hadoop.mapreduce.v2.api.records.JobId;
import org.apache.hadoop.mapreduce.v2.jobhistory.FileNameIndexUtils;
import org.apache.hadoop.mapreduce.v2.jobhistory.JobHistoryUtils;
import org.apache.hadoop.mapreduce.v2.jobhistory.JobIndexInfo;

public class JhistScale {
  static List<Event> readAll(InputStream raw) throws IOException {
    DataInputStream in = new DataInputStream(new BufferedInputStream(raw, 1 << 20));
    @SuppressWarnings("deprecation") String version = in.readLine();
    @SuppressWarnings("deprecation") String schemaStr = in.readLine();
    if (!EventWriter.VERSION_BINARY.equals(version)) throw new IOException("not binary: " + version);
    Schema schema = new Schema.Parser().parse(schemaStr);
    Schema mine = new SpecificData(Event.class.getClassLoader()).getSchema(Event.class);
    SpecificDatumReader<Event> r = new SpecificDatumReader<>(schema, mine);
    Decoder d = DecoderFactory.get().binaryDecoder(in, null);
    List<Event> out = new ArrayList<>();
    while (true) {
      try { out.add(r.read(null, d)); } catch (EOFException e) { break; }
    }
    return out;
  }

  static Object field(SpecificRecordBase rec, String name) {
    Schema.Field f = rec.getSchema().getField(name);
    return f == null ? null : rec.get(f.pos());
  }

  static String taskOf(Event e) {
    Object t = field((SpecificRecordBase) e.getEvent(), "taskid");
    return t == null ? null : t.toString();
  }

  // deep copy, then rewrite strings and times
  static SpecificRecordBase rewrite(SpecificRecordBase src, String oldCore, String newCore, String oldTask, String newTask,
                                    long dt, Map<String, Object> overrides) {
    @SuppressWarnings("unchecked")
    SpecificRecordBase rec = (SpecificRecordBase) SpecificData.get().deepCopy(src.getSchema(), src);
    for (Schema.Field f : rec.getSchema().getFields()) {
      Object v = rec.get(f.pos());
      if (overrides.containsKey(f.name())) { rec.put(f.pos(), overrides.get(f.name())); continue; }
      if (v instanceof CharSequence) {
        String s = v.toString();
        String n = s;
        if (oldTask != null) n = n.replace(oldTask, newTask);
        n = n.replace(oldCore, newCore);
        if (!n.equals(s)) rec.put(f.pos(), new Utf8(n));
      } else if (v instanceof Long && f.name().endsWith("Time") && (Long) v > 0) {
        rec.put(f.pos(), (Long) v + dt);
      }
    }
    return rec;
  }

  public static void main(String[] a) throws Exception {
    Configuration conf = new Configuration();
    if (a[0].equals("dump")) {
      for (Event e : readAll(new FileInputStream(a[1]))) System.out.println(e.getType() + " " + taskOf(e) + " " +
          (e.getEvent().toString().length() > 300 ? e.getEvent().toString().substring(0, 300) : e.getEvent()));
      return;
    }
    if (a[0].equals("validate")) {
      Path p = new Path(a[1]);
      FileSystem fs = p.getFileSystem(conf);
      long t0 = System.currentTimeMillis();
      JobHistoryParser parser = new JobHistoryParser(fs, p);
      JobHistoryParser.JobInfo ji = parser.parse();
      long att = 0;
      for (JobHistoryParser.TaskInfo ti : ji.getAllTasks().values()) att += ti.getAllTaskAttempts().size();
      System.out.println("VALIDATE " + p.getName() + " job=" + ji.getJobId() + " status=" + ji.getJobStatus() +
          " totalMaps=" + ji.getTotalMaps() + " finishedMaps=" + ji.getSucceededMaps() + " tasks=" + ji.getAllTasks().size() +
          " attempts=" + att + " parseException=" + parser.getParseException() + " ms=" + (System.currentTimeMillis() - t0));
      return;
    }
    if (!a[0].equals("gen")) throw new IllegalArgumentException(a[0]);
    String seedJhist = a[1], seedConf = a[2], seedSummary = a[3];
    int n = Integer.parseInt(a[4]);
    String newJob = a[5], user = a[6];
    Path dir = new Path(a[7]);
    List<Event> ev = readAll(new FileInputStream(seedJhist));
    JobIndexInfo seedIdx = FileNameIndexUtils.getIndexInfo(new File(seedJhist).getName());
    String oldJob = seedIdx.getJobId().toString();
    String oldCore = oldJob.substring(4), newCore = newJob.substring(4);
    String seedTask = "task_" + oldCore + "_m_000000";
    List<Event> pre = new ArrayList<>(), group = new ArrayList<>(), post = new ArrayList<>();
    boolean seenTask = false;
    for (Event e : ev) {
      String t = taskOf(e);
      if (t == null) { (seenTask ? post : pre).add(e); }
      else { seenTask = true; if (t.equals(seedTask)) group.add(e); }
    }
    long now = System.currentTimeMillis();
    long dt = now - seedIdx.getFinishTime() - n - 1000;   // job ends just before generation time
    FileSystem fs = dir.getFileSystem(conf);
    JobId jid = TypeConverter.toYarn(JobID.forName(newJob));
    JobIndexInfo idx = new JobIndexInfo(seedIdx.getSubmitTime() + dt, seedIdx.getFinishTime() + dt + n, user,
        seedIdx.getJobName(), jid, n, 0, seedIdx.getJobStatus());
    idx.setQueueName(seedIdx.getQueueName());
    idx.setJobStartTime(seedIdx.getJobStartTime() + dt);
    FsPermission perm = new FsPermission((short) 0770);
    // conf
    Path confTmp = new Path(dir, JobHistoryUtils.getIntermediateConfFileName(jid) + "_tmp");
    try (FSDataOutputStream o = fs.create(confTmp, true); InputStream i = new FileInputStream(seedConf)) {
      byte[] b = new byte[1 << 16]; int k; while ((k = i.read(b)) > 0) o.write(b, 0, k);
    }
    // summary
    String sum;
    try (DataInputStream i = new DataInputStream(new FileInputStream(seedSummary))) { sum = i.readUTF(); }
    sum = sum.replace(oldJob, newJob).replaceAll("numMaps=\\d+", "numMaps=" + n).replaceAll("user=[^,]*", "user=" + user);
    Path sumTmp = new Path(dir, JobHistoryUtils.getIntermediateSummaryFileName(jid) + "_tmp");
    try (FSDataOutputStream o = fs.create(sumTmp, true)) { o.writeUTF(sum); }
    // jhist
    Path jhTmp = new Path(dir, newJob + ".jhist_tmp");
    long bytes;
    try (FSDataOutputStream out = fs.create(jhTmp, true)) {
      out.writeBytes(EventWriter.VERSION_BINARY); out.writeBytes("\n");
      out.writeBytes(Event.SCHEMA$.toString()); out.writeBytes("\n");
      BufferedOutputStream bo = new BufferedOutputStream(out, 1 << 20);
      BinaryEncoder enc = EncoderFactory.get().binaryEncoder(bo, null);
      SpecificDatumWriter<Event> w = new SpecificDatumWriter<>(Event.class);
      Map<String, Object> none = Collections.emptyMap();
      for (Event e : pre) {
        Map<String, Object> ov = new HashMap<>();
        if (e.getType() == EventType.JOB_INITED) ov.put("totalMaps", n);
        if (e.getType() == EventType.JOB_SUBMITTED) ov.put("userName", new Utf8(user));
        Event x = new Event(); x.setType(e.getType());
        x.setEvent(rewrite((SpecificRecordBase) e.getEvent(), oldCore, newCore, null, null, dt, ov)); w.write(x, enc);
      }
      for (int i = 0; i < n; i++) {
        String nt = String.format("_m_%06d", i);
        for (Event e : group) {
          Event x = new Event(); x.setType(e.getType());
          x.setEvent(rewrite((SpecificRecordBase) e.getEvent(), oldCore, newCore, "_m_000000", nt, dt + i, none));
          w.write(x, enc);
        }
      }
      for (Event e : post) {
        Map<String, Object> ov = new HashMap<>();
        if (e.getType() == EventType.JOB_FINISHED) { ov.put("finishedMaps", n); }
        Event x = new Event(); x.setType(e.getType());
        x.setEvent(rewrite((SpecificRecordBase) e.getEvent(), oldCore, newCore, null, null, dt + n, ov)); w.write(x, enc);
      }
      enc.flush(); bo.flush();
      bytes = out.getPos();
    }
    Path conf2 = new Path(dir, JobHistoryUtils.getIntermediateConfFileName(jid));
    Path sum2 = new Path(dir, JobHistoryUtils.getIntermediateSummaryFileName(jid));
    Path jh2 = new Path(dir, FileNameIndexUtils.getDoneFileName(idx));
    for (Path p : new Path[] {confTmp, sumTmp, jhTmp}) fs.setPermission(p, perm);
    fs.rename(confTmp, conf2); fs.rename(sumTmp, sum2); fs.rename(jhTmp, jh2);
    System.out.println("GEN " + newJob + " N=" + n + " groupEvents=" + group.size() + " pre=" + pre.size() + " post=" +
        post.size() + " bytes=" + bytes + " file=" + jh2 + " ms=" + (System.currentTimeMillis() - now));
  }
}
