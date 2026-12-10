create 't_f010', {NAME => 'f', IN_MEMORY_COMPACTION => 'BASIC', CONFIGURATION => {'hbase.memstore.inmemoryflush.threshold.factor' => '0.10'}}
puts "CREATE-DONE"
exit
