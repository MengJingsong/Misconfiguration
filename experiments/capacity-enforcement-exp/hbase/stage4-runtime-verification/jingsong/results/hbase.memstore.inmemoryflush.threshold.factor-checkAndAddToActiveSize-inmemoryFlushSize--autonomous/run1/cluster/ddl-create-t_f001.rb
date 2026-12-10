create 't_f001', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.01'}}
puts "CREATE-DONE"
exit
