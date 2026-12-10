# Cluster-tier client (B3a), order 101. Run: hbase shell -n rowsize.rb with env MODE, TABLE, ROW, N, C, D, RSPID.
# Amended (A6, before the freeze): cell count and size from env CELLS / VSIZE (defaults 12 and 4 MiB, the case's
# values; the pre-freeze instcheck uses smaller ones); the 'get' mode also prints, per distinct outcome, the
# StoreScanner method named first in the server stack trace that the exception message carries (SITE=...), and
# one GETRESULT line that the analyzer parses.
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Get
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.util.Bytes
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
tn = TableName.valueOf(ENV['TABLE'] || 'rt'); t = conn.getTable(tn); f = Bytes.toBytes('f')
rchar = lambda { File.read("/proc/#{ENV['RSPID']}/io")[/rchar: (\d+)/, 1].to_i }
cells = (ENV['CELLS'] || '12').to_i
vsize = (ENV['VSIZE'] || (4 * 1024 * 1024).to_s).to_i
case ENV['MODE']
when 'load'   # CELLS cells of VSIZE bytes in row r1, one flush each -> CELLS HFiles
  v = Java::byte[vsize].new
  cells.times { |i| p = Put.new(Bytes.toBytes('r1')); p.addColumn(f, Bytes.toBytes('q%02d' % i), v); t.put(p); conn.getAdmin.flush(tn) }
  puts "LOADED cells=#{cells} vsize=#{vsize}"
when 'loadsmall'
  p = Put.new(Bytes.toBytes('s1')); p.addColumn(f, Bytes.toBytes('q'), Java::byte[100].new); t.put(p); conn.getAdmin.flush(tn)
  puts "LOADED small"
when 'get'    # N sequential whole-row Gets, rchar delta of the RS process per Get
  n = (ENV['N'] || '20').to_i; r0 = rchar.call; res = Hash.new(0); sites = Hash.new(0); first = {}
  t0 = java.lang.System.currentTimeMillis
  n.times do
    begin
      r = t.get(Get.new(Bytes.toBytes(ENV['ROW'] || 'r1'))); res["OK cells=#{r.size}"] += 1; sites['none'] += 1
    rescue Java::JavaLang::Exception => e
      m = e.getMessage.to_s
      res["#{e.getClass.getName}: #{m[0, 90]}"] += 1
      s = (m[/StoreScanner\.(\w+)\(/, 1] || 'nostack'); sites[s] += 1
      first[e.getClass.getName] ||= m.lines.first(12).join
    end
  end
  r1 = rchar.call; t1 = java.lang.System.currentTimeMillis
  first.each { |k, m| puts "FIRSTMSG #{k} >>>\n#{m}<<<" }
  puts "rchar_per_get=#{(r1 - r0) / n} #{res.inspect}"
  puts "GETRESULT n=#{n} rchar_total=#{r1 - r0} rchar_per_get=#{(r1 - r0) / n} ms=#{t1 - t0} " +
       "ok=#{res.select { |k, _| k.start_with?('OK') }.values.sum} " +
       "okcells=#{res.keys.select { |k| k.start_with?('OK') }.map { |k| k[/cells=(\d+)/, 1] }.uniq.join(',')} " +
       "rtbe=#{res.select { |k, _| k.include?('RowTooBigException') }.values.sum} " +
       "other=#{res.reject { |k, _| k.start_with?('OK') || k.include?('RowTooBigException') }.values.sum} " +
       "site_seekScanners=#{sites['seekScanners']} site_next=#{sites['next']} site_other=#{n - sites['seekScanners'] - sites['next'] - sites['none']}"
when 'conc'   # C threads looping Gets for D seconds
  c = (ENV['C'] || '8').to_i; d = (ENV['D'] || '60').to_i; stop = Time.now + d; cnt = java.util.concurrent.atomic.AtomicLong.new
  (1..c).map { Thread.new { while Time.now < stop; begin; t.get(Get.new(Bytes.toBytes('r1'))); rescue Java::JavaLang::Exception; end; cnt.incrementAndGet; end } }.each(&:join)
  puts "gets=#{cnt.get}"
end
conn.close
exit
