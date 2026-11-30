/*
 * Stage-4 harness, capacity-enforcement-exp, Jingsong order 41 (B3c, A6). Not upstream code.
 * Modes (job conf):  mrc.job = A (one key IntWritable(0), 1000-byte BytesWritable values; runs A, B, N)
 *                            | C (secondary sort, IntPair keys, values alternating 10 B / 1,048,540 B)
 *                    mrc.mode = mark | nomark ; mrc.pauseSec (default 60)
 * Usage: yarn jar MarkResetCap.jar MarkResetCap -D... <in> <out>
 */
import java.io.DataInput;
import java.io.DataOutput;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.Iterator;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.BytesWritable;
import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.io.WritableComparable;
import org.apache.hadoop.io.WritableComparator;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.MarkableIterator;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Partitioner;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

public class MarkResetCap extends Configured implements Tool {

  public static class AMapper extends Mapper<LongWritable, Text, IntWritable, BytesWritable> {
    private final IntWritable k = new IntWritable(0);
    private final BytesWritable v = new BytesWritable();
    private final byte[] buf = new byte[1000];
    @Override
    protected void map(LongWritable off, Text line, Context ctx) throws IOException, InterruptedException {
      long i = Long.parseLong(line.toString().trim());
      for (int j = 0; j < buf.length; j++) buf[j] = (byte) (i + j);
      v.set(buf, 0, buf.length);
      ctx.write(k, v);
    }
  }

  public static class IntPair implements WritableComparable<IntPair> {
    int first, second;
    public IntPair() { }
    public void set(int f, int s) { first = f; second = s; }
    @Override public void write(DataOutput out) throws IOException { out.writeInt(first); out.writeInt(second); }
    @Override public void readFields(DataInput in) throws IOException { first = in.readInt(); second = in.readInt(); }
    @Override public int compareTo(IntPair o) {
      int c = Integer.compare(first, o.first);
      return c != 0 ? c : Integer.compare(second, o.second);
    }
    @Override public int hashCode() { return first * 157 + second; }
    @Override public boolean equals(Object o) {
      return o instanceof IntPair && ((IntPair) o).first == first && ((IntPair) o).second == second;
    }
  }

  public static class CMapper extends Mapper<LongWritable, Text, IntPair, BytesWritable> {
    private final IntPair k = new IntPair();
    private final BytesWritable v = new BytesWritable();
    private final byte[] small = new byte[10];
    private final byte[] large = new byte[1048540];
    @Override
    protected void map(LongWritable off, Text line, Context ctx) throws IOException, InterruptedException {
      int i = Integer.parseInt(line.toString().trim());
      byte[] b = (i % 2 == 1) ? small : large;
      for (int j = 0; j < b.length; j++) b[j] = (byte) (i + j);
      k.set(0, i);
      v.set(b, 0, b.length);
      ctx.write(k, v);
    }
  }

  public static class FirstPartitioner extends Partitioner<IntPair, BytesWritable> {
    @Override public int getPartition(IntPair key, BytesWritable v, int n) {
      return (key.first & Integer.MAX_VALUE) % n;
    }
  }

  public static class FirstGrouping extends WritableComparator {
    public FirstGrouping() { super(IntPair.class, true); }
    @SuppressWarnings("rawtypes")
    @Override public int compare(WritableComparable a, WritableComparable b) {
      return Integer.compare(((IntPair) a).first, ((IntPair) b).first);
    }
  }

  @SuppressWarnings("rawtypes")
  public static class CapReducer extends Reducer<WritableComparable, BytesWritable, Text, Text> {
    private static long sample(String tag) {
      System.gc();
      System.gc();
      MemoryUsage u = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
      System.err.println("MRC " + tag + " used=" + u.getUsed() + " committed=" + u.getCommitted()
          + " max=" + u.getMax() + " maxMemory=" + Runtime.getRuntime().maxMemory()
          + " t=" + System.currentTimeMillis());
      System.err.flush();
      return u.getUsed();
    }

    private static void pause(Context ctx, int sec) throws InterruptedException {
      System.err.println("MRC PAUSE-START sec=" + sec + " t=" + System.currentTimeMillis());
      System.err.flush();
      for (int t = 0; t < sec; t += 5) {
        Thread.sleep(5000);
        ctx.progress();
      }
      System.err.println("MRC PAUSE-END t=" + System.currentTimeMillis());
      System.err.flush();
    }

    @Override
    protected void reduce(WritableComparable key, Iterable<BytesWritable> values, Context ctx)
        throws IOException, InterruptedException {
      Configuration conf = ctx.getConfiguration();
      String mode = conf.get("mrc.mode", "mark");
      int pauseSec = conf.getInt("mrc.pauseSec", 60);
      System.err.println("MRC START mode=" + mode + " percent="
          + conf.get("mapreduce.reduce.markreset.buffer.percent") + " size="
          + conf.get("mapreduce.reduce.markreset.buffer.size") + " t=" + System.currentTimeMillis());
      long n = 0, m = 0, bytes = 0, p0, p1, p2;
      if ("mark".equals(mode)) {
        MarkableIterator<BytesWritable> it = new MarkableIterator<BytesWritable>(values.iterator());
        it.mark();
        p0 = sample("P0");
        while (it.hasNext()) { bytes += it.next().getLength(); n++; }
        p1 = sample("P1");
        pause(ctx, pauseSec);
        it.reset();
        while (it.hasNext()) { it.next(); m++; }
        p2 = sample("P2");
      } else {
        Iterator<BytesWritable> it = values.iterator();
        p0 = sample("P0");
        while (it.hasNext()) { bytes += it.next().getLength(); n++; }
        p1 = sample("P1");
        pause(ctx, pauseSec);
        m = n;
        p2 = sample("P2");
      }
      String res = "mode=" + mode + " n=" + n + " m=" + m + " valueBytes=" + bytes + " P0=" + p0 + " P1=" + p1
          + " P2=" + p2 + " dH=" + (p1 - p0);
      System.err.println("MRC RESULT " + res);
      System.err.flush();
      ctx.write(new Text("result"), new Text(res));
      if (m != n) throw new IOException("MRC m != n: " + res);
    }
  }

  @Override
  public int run(String[] args) throws Exception {
    Configuration conf = getConf();
    String jobType = conf.get("mrc.job", "A");
    Job job = Job.getInstance(conf, "MarkResetCap-" + jobType + "-" + conf.get("mrc.label", ""));
    job.setJarByClass(MarkResetCap.class);
    if ("C".equals(jobType)) {
      job.setMapperClass(CMapper.class);
      job.setMapOutputKeyClass(IntPair.class);
      job.setPartitionerClass(FirstPartitioner.class);
      job.setGroupingComparatorClass(FirstGrouping.class);
    } else {
      job.setMapperClass(AMapper.class);
      job.setMapOutputKeyClass(IntWritable.class);
    }
    job.setMapOutputValueClass(BytesWritable.class);
    job.setReducerClass(CapReducer.class);
    job.setOutputKeyClass(Text.class);
    job.setOutputValueClass(Text.class);
    job.setNumReduceTasks(1);
    FileInputFormat.addInputPath(job, new Path(args[0]));
    FileOutputFormat.setOutputPath(job, new Path(args[1]));
    return job.waitForCompletion(true) ? 0 : 1;
  }

  public static void main(String[] args) throws Exception {
    System.exit(ToolRunner.run(new Configuration(), new MarkResetCap(), args));
  }
}
