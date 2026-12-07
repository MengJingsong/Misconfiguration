package s4;

import java.util.ArrayList;
import java.util.Map;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.lib.aggregate.ValueAggregatorBaseDescriptor;

/** Case B3a descriptor: one UniqValueCount entry "uniq" per whitespace token. */
public class UniqDesc extends ValueAggregatorBaseDescriptor {
  @Override
  public ArrayList<Map.Entry<Text, Text>> generateKeyValPairs(Object k, Object v) {
    ArrayList<Map.Entry<Text, Text>> r = new ArrayList<>();
    for (String w : v.toString().split("\\s+")) {
      if (!w.isEmpty()) {
        r.add(generateEntry(UNIQ_VALUE_COUNT, "uniq", new Text(w)));
      }
    }
    return r;
  }
}
