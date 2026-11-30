/*
 * Stage-4 harness, capacity-enforcement-exp, Jingsong order 42 (B3a/B3c, amendment A7). Not upstream code.
 * Job conf:  markreset.mode    = uniform | adversarial   (map output data)
 *            markreset.records = number of map output records
 *            markreset.reducer = markreset | retain      (reducer behaviour)
 *            markreset.retain.records (retain only), markreset.hold.ms (default 90000)
 * Usage: yarn jar markreset.jar MarkResetJob -D... <in> <out>
 */
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.BytesWritable;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.io.WritableComparable;
import org.apache.hadoop.io.WritableComparator;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.MarkableIterator;
import org.apache.hadoop.mapreduce.Mapper;
import org.apache.hadoop.mapreduce.Reducer;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class MarkResetJob extends Configured implements Tool {

  private static final Logger LOG = LoggerFactory.getLogger(MarkResetJob.class);

  public static class GenMapper extends Mapper<LongWritable, Text, LongWritable, BytesWritable> {
    @Override
    protected void map(LongWritable off, Text line, Context ctx) throws IOException, InterruptedException {
      Configuration c = ctx.getConfiguration();
      String mode = c.get("markreset.mode", "uniform");
      long n = c.getLong("markreset.records", 0);
      LongWritable k = new LongWritable();
      BytesWritable v = new BytesWritable();
      Random rnd = new Random(42);
      byte[] u = new byte[86];
      byte[] big = new byte[1048539];
      rnd.nextBytes(big);
      for (long seq = 0; seq < n; seq++) {
        k.set(seq);
        if ("adversarial".equals(mode)) {
          if (seq % 2 == 0) {
            v.set(big, 0, 0);
          } else {
            big[(int) (seq % big.length)] ^= 1;
            v.set(big, 0, big.length);
          }
        } else {
          rnd.nextBytes(u);
          v.set(u, 0, u.length);
        }
        ctx.write(k, v);
        if ((seq & 0xFFFF) == 0) ctx.progress();
      }
      System.err.println("MRJ MAP done mode=" + mode + " records=" + n);
    }
  }

  /** One key group: every key compares equal for grouping (sort order stays LongWritable's). */
  public static class AllEqual extends WritableComparator {
    public AllEqual() { super(LongWritable.class); }
    @Override public int compare(byte[] b1, int s1, int l1, byte[] b2, int s2, int l2) { return 0; }
    @SuppressWarnings("rawtypes")
    @Override public int compare(WritableComparable a, WritableComparable b) { return 0; }
  }

  public static class MRReducer extends Reducer<LongWritable, BytesWritable, Text, Text> {
    private static void say(String s) {
      String line = s + " t=" + System.currentTimeMillis();
      System.err.println(line);
      System.err.flush();
      LOG.info(line);
    }

    private static void hold(String label, Context ctx) throws InterruptedException {
      long ms = ctx.getConfiguration().getLong("markreset.hold.ms", 90000);
      System.gc();
      MemoryUsage u = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();
      say("HOLD " + label + " start heapUsedAfterGC=" + u.getUsed() + " maxMemory="
          + Runtime.getRuntime().maxMemory());
      long end = System.currentTimeMillis() + ms;
      while (System.currentTimeMillis() < end) {
        Thread.sleep(Math.min(5000, Math.max(1, end - System.currentTimeMillis())));
        ctx.progress();
      }
      say("HOLD " + label + " end");
    }

    @Override
    protected void reduce(LongWritable key, Iterable<BytesWritable> values, Context ctx)
        throws IOException, InterruptedException {
      Configuration c = ctx.getConfiguration();
      String mode = c.get("markreset.reducer", "markreset");
      say("MRJ REDUCE start reducer=" + mode + " percent=" + c.get("mapreduce.reduce.markreset.buffer.percent")
          + " size=" + c.get("mapreduce.reduce.markreset.buffer.size"));
      if ("retain".equals(mode)) {
        long want = c.getLong("markreset.retain.records", 0);
        List<byte[]> keep = new ArrayList<byte[]>();
        long n = 0;
        for (BytesWritable v : values) {
          if (n < want) keep.add(v.copyBytes());
          n++;
        }
        hold("H1", ctx);
        say("MRJ RESULT reducer=retain n=" + n + " kept=" + keep.size());
        ctx.write(new Text("retain"), new Text(n + "," + keep.size()));
        return;
      }
      MarkableIterator<BytesWritable> it = new MarkableIterator<BytesWritable>(values.iterator());
      it.mark();
      long n1 = 0, b1 = 0;
      while (it.hasNext()) { b1 += it.next().getLength(); n1++; }
      hold("H1", ctx);
      it.reset();
      long n2 = 0, b2 = 0;
      while (it.hasNext()) { b2 += it.next().getLength(); n2++; }
      hold("H2", ctx);
      say("MRJ RESULT reducer=markreset n1=" + n1 + " n2=" + n2 + " bytes1=" + b1 + " bytes2=" + b2);
      ctx.write(new Text("markreset"), new Text(n1 + "," + n2 + "," + b1 + "," + b2));
    }
  }

  @Override
  public int run(String[] args) throws Exception {
    Job job = Job.getInstance(getConf(), "MarkResetJob-" + getConf().get("markreset.label", ""));
    job.setJarByClass(MarkResetJob.class);
    job.setMapperClass(GenMapper.class);
    job.setMapOutputKeyClass(LongWritable.class);
    job.setMapOutputValueClass(BytesWritable.class);
    job.setGroupingComparatorClass(AllEqual.class);
    job.setReducerClass(MRReducer.class);
    job.setOutputKeyClass(Text.class);
    job.setOutputValueClass(Text.class);
    job.setNumReduceTasks(1);
    FileInputFormat.addInputPath(job, new Path(args[0]));
    FileOutputFormat.setOutputPath(job, new Path(args[1]));
    return job.waitForCompletion(true) ? 0 : 1;
  }

  public static void main(String[] args) throws Exception {
    System.exit(ToolRunner.run(new Configuration(), new MarkResetJob(), args));
  }
}
