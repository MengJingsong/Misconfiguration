# Order 75: the B3c writer as filed (single thread, synchronous single-row puts of a 1 KiB value, row%09d,
# retry the same row after a rejection, sleep 0.5 s, client retries 2 / pause 100 / operation timeout 10 s),
# run through `hbase shell -n` (A6) instead of org.jruby.Main, so its arguments come from the environment:
#   TABLE (default blk), DURATION seconds (default 300), MAXPUTS (default unlimited; only the warm-up sets it),
#   PREFIX (row prefix, default "row").
# Added output (A6): a FIRSTBUSY line printed at the moment of the first rejection (the harness times its plateau
# readings from it), a START line, and stdout unbuffered.
$stdout.sync = true
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.util.Bytes
conf = HBaseConfiguration.create
conf.setInt("hbase.client.retries.number", 2)
conf.setLong("hbase.client.pause", 100)
conf.setInt("hbase.client.operation.timeout", 10000)
conn = ConnectionFactory.createConnection(conf)
tname = ENV['TABLE'] || 'blk'
t = conn.getTable(TableName.valueOf(tname))
fam = Bytes.toBytes("f"); q = Bytes.toBytes("q")
val = Java::byte[1024].new
java.util.Random.new(42).nextBytes(val)
duration = (ENV['DURATION'] || "300").to_i
maxputs = (ENV['MAXPUTS'] || "0").to_i
prefix = ENV['PREFIX'] || "row"
start = Time.now; ok = 0; busy = 0; other = 0; first_busy = nil; i = 0
puts "START table=#{tname} epoch=#{start.to_f} duration=#{duration} maxputs=#{maxputs}"
while Time.now - start < duration
  break if maxputs > 0 && ok >= maxputs
  pt = Put.new(Bytes.toBytes(format("%s%09d", prefix, i)))
  pt.addColumn(fam, q, val)
  begin
    t.put(pt); ok += 1; i += 1
  rescue java.io.IOException => e
    s = ""; c = e
    while c; s << c.to_s << " | "; c = c.getCause; end
    if s.include?("Over memstore limit")
      busy += 1
      if first_busy.nil?
        first_busy = [(Time.now - start).round(1), ok, s[/Over memstore limit=[^,]*/]]
        puts "FIRSTBUSY epoch=#{Time.now.to_f} t=#{first_busy[0]} ok=#{ok} #{first_busy[2]}"
      end
    else
      other += 1; puts "OTHER #{s[0, 300]}"
    end
    sleep 0.5
  end
  puts "PROGRESS t=#{(Time.now - start).round} ok=#{ok} busy=#{busy}" if (ok + busy) % 2000 == 0
end
puts "RESULT ok=#{ok} busy=#{busy} other=#{other} first_busy=#{first_busy.inspect} end_epoch=#{Time.now.to_f}"
t.close; conn.close
exit
