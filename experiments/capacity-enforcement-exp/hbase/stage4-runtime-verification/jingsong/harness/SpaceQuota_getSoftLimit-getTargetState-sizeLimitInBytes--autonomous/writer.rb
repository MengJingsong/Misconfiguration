# B3c writer, as filed, run with `hbase shell -n writer.rb`.
# env: NS, ROUNDS, CHUNK_MB, SLEEP_S, OUT; RATE_S (A6: optional; the filed "rate-held" variant: each round is
# padded to RATE_S seconds by `sleep([RATE_S - (Time.now.to_f - t0), 0].max)` before the snapshot line).
# Changes from the filed text (A6): the RATE_S option above; the first field is epoch seconds with 3 decimals
# (Time.now.to_f) instead of Time.now.to_i. Nothing else.
java_import org.apache.hadoop.hbase.HBaseConfiguration
java_import org.apache.hadoop.hbase.client.ConnectionFactory
java_import org.apache.hadoop.hbase.client.Put
java_import org.apache.hadoop.hbase.TableName
java_import org.apache.hadoop.hbase.util.Bytes
ns = ENV['NS']; rounds = ENV['ROUNDS'].to_i; sleep_s = ENV['SLEEP_S'].to_f
rate_s = (ENV['RATE_S'] || '0').to_f
per_round = ENV['CHUNK_MB'].to_i * 64          # 64 x 16 KiB = 1 MiB
conn = ConnectionFactory.createConnection(HBaseConfiguration.create)
admin = conn.getAdmin
tables = %w[t1 t2].map { |t| TableName.valueOf("#{ns}:#{t}") }
rnd = java.util.Random.new(42); row = 0
out = File.open(ENV['OUT'], 'a')
(1..rounds).each do |r|
  t0 = Time.now.to_f; acc = 0; rej = 0; why = ''
  (per_round / 64).times do |b|
    list = java.util.ArrayList.new
    64.times do
      v = Java::byte[16384].new; rnd.nextBytes(v)
      p = Put.new(Bytes.toBytes(format('%08d', row).reverse)); row += 1
      p.addColumn(Bytes.toBytes('f'), Bytes.toBytes('q'), v); list.add(p)
    end
    t = conn.getTable(tables[b % 2])
    begin
      t.put(list); acc += 64
    rescue Java::JavaIo::IOException => e
      rej += 64; why = e.getMessage.to_s.gsub(/[,\n]/, ' ')[0, 160]
    ensure
      t.close
    end
  end
  tables.each { |tn| admin.flush(tn) }
  sleep([rate_s - (Time.now.to_f - t0), 0].max) if rate_s > 0
  s = admin.getCurrentSpaceQuotaSnapshot(ns)
  out.puts [Time.now.to_f.round(3), r, acc, rej, (Time.now.to_f - t0).round(2),
            s ? s.getUsage : -1, s ? s.getLimit : -1,
            s ? s.getQuotaStatus.isInViolation : '', why].join(',')
  out.flush
  sleep(sleep_s) if sleep_s > 0
end
out.close; admin.close; conn.close
exit
