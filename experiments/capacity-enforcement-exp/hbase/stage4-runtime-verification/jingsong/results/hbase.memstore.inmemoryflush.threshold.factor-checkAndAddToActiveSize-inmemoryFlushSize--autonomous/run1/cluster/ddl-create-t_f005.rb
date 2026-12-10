create 't_f005', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.05'}}
puts "CREATE-DONE"
exit
