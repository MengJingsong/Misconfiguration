import java.io.IOException;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.*;
import org.apache.hadoop.mapreduce.*;
import org.apache.hadoop.mapreduce.lib.input.*;
import org.apache.hadoop.mapreduce.lib.output.*;
import org.apache.hadoop.util.*;

public class GroupsProbe extends Configured implements Tool {
  public static class M extends Mapper<LongWritable, Text, Text, NullWritable> {
    @Override protected void setup(Context ctx) throws InterruptedException {
      int g = ctx.getConfiguration().getInt("probe.groups", 2000);
      long sleepMs = ctx.getConfiguration().getLong("probe.sleep.ms", 5);
      int made = 0; String err = "none";
      for (int i = 0; i < g; i++) {
        try { ctx.getCounter("probe.g" + i, "c").increment(1); made = i + 1; }
        catch (RuntimeException e) { err = e.toString(); break; }
        ctx.progress(); if (sleepMs > 0) Thread.sleep(sleepMs);
      }
      System.err.println("PROBE made=" + made + " err=" + err);
      long hold = ctx.getConfiguration().getLong("probe.hold.ms", 40000);
      for (long t = 0; t < hold; t += 1000) { ctx.progress(); Thread.sleep(1000); }
    }
    @Override protected void map(LongWritable k, Text v, Context ctx) throws IOException, InterruptedException {
      ctx.write(new Text("k"), NullWritable.get());
    }
  }
  public static class R extends Reducer<Text, NullWritable, Text, NullWritable> {
    @Override protected void setup(Context ctx) throws InterruptedException {
      Thread.sleep(ctx.getConfiguration().getLong("probe.reduce.hold.ms", 30000));
    }
  }
  public int run(String[] a) throws Exception {
    Job job = Job.getInstance(getConf(), "groups-probe");
    job.setJarByClass(GroupsProbe.class);
    job.setMapperClass(M.class); job.setReducerClass(R.class); job.setNumReduceTasks(1);
    job.setInputFormatClass(NLineInputFormat.class); NLineInputFormat.setNumLinesPerSplit(job, 1);
    job.setOutputKeyClass(Text.class); job.setOutputValueClass(NullWritable.class);
    FileInputFormat.addInputPath(job, new Path(a[0])); FileOutputFormat.setOutputPath(job, new Path(a[1]));
    return job.waitForCompletion(true) ? 0 : 1;
  }
  public static void main(String[] a) throws Exception { System.exit(ToolRunner.run(new GroupsProbe(), a)); }
}
