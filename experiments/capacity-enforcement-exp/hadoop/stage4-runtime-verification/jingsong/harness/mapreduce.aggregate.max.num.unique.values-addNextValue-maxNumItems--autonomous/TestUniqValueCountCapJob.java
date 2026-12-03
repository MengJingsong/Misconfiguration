package org.apache.hadoop.mapreduce.lib.aggregate;

import java.util.ArrayList;
import java.util.Map.Entry;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.fs.FSDataOutputStream;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.MapReduceTestUtil;
import org.apache.hadoop.mapreduce.TaskCounter;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.input.TextInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.junit.Assert;
import org.junit.Test;

/** Stage-4 T2 (case B2c + A2/A3): the cap through the job configuration and ValueAggregatorReducer. */
public class TestUniqValueCountCapJob {

  public static class UniqCapDesc extends ValueAggregatorBaseDescriptor {
    @Override
    public ArrayList<Entry<Text, Text>> generateKeyValPairs(Object key, Object val) {
      ArrayList<Entry<Text, Text>> r = new ArrayList<Entry<Text, Text>>();
      for (String w : val.toString().split("\\s+")) {
        if (!w.isEmpty()) {
          r.add(generateEntry(UNIQ_VALUE_COUNT, "uniq", new Text(w)));
        }
      }
      return r;
    }
  }

  private String runJob(String c) throws Exception {
    Configuration conf = new Configuration();
    FileSystem fs = FileSystem.getLocal(conf);
    Path base = new Path(System.getProperty("s4.data", "target/s4-data"));
    Path in = new Path(base, "in");
    Path out = new Path(base, "out-" + c);
    fs.delete(out, true);
    if (!fs.exists(new Path(in, "input.txt"))) {
      fs.mkdirs(in);
      StringBuilder sb = new StringBuilder();
      for (int i = 0; i < 20000; i++) {
        sb.append(String.format("%012d", i)).append('\n');
      }
      try (FSDataOutputStream o = fs.create(new Path(in, "input.txt"))) {
        o.write(sb.toString().getBytes("UTF-8"));
      }
    }
    conf.set("mapreduce.framework.name", "local");
    conf.set("fs.defaultFS", "file:///");
    conf.setInt(ValueAggregatorJobBase.DESCRIPTOR_NUM, 1);
    conf.set(ValueAggregatorJobBase.DESCRIPTOR + ".0", "UserDefined," + UniqCapDesc.class.getName());
    if (!"unset".equals(c)) {
      conf.setLong(UniqValueCount.MAX_NUM_UNIQUE_VALUES, Long.parseLong(c));
    }
    Job job = Job.getInstance(conf);
    FileInputFormat.setInputPaths(job, in);
    job.setInputFormatClass(TextInputFormat.class);
    FileOutputFormat.setOutputPath(job, out);
    job.setOutputFormatClass(TextOutputFormat.class);
    job.setMapOutputKeyClass(Text.class);
    job.setMapOutputValueClass(Text.class);
    job.setOutputKeyClass(Text.class);
    job.setOutputValueClass(Text.class);
    job.setNumReduceTasks(1);
    job.setMapperClass(ValueAggregatorMapper.class);
    job.setReducerClass(ValueAggregatorReducer.class);
    job.setCombinerClass(ValueAggregatorCombiner.class);
    boolean ok = job.waitForCompletion(true);
    String o = MapReduceTestUtil.readOutput(out, conf).trim();
    long rin = job.getCounters().findCounter(TaskCounter.REDUCE_INPUT_RECORDS).getValue();
    long cin = job.getCounters().findCounter(TaskCounter.COMBINE_INPUT_RECORDS).getValue();
    long cout = job.getCounters().findCounter(TaskCounter.COMBINE_OUTPUT_RECORDS).getValue();
    System.out.println("UNIQJOB c=" + c + " ok=" + ok + " out=" + o.replace("\t", "\\t")
        + " reduceInputRecords=" + rin + " combineInputRecords=" + cin
        + " combineOutputRecords=" + cout);
    System.out.flush();
    return o;
  }

  @Test
  public void testCapThroughJob() throws Exception {
    String u = runJob("unset");
    String k = runJob("1000");
    System.out.println("UNIQJOB-DONE");
    Assert.assertEquals("uniq\t20000", u);
    Assert.assertEquals("uniq\t1001", k);
  }
}
