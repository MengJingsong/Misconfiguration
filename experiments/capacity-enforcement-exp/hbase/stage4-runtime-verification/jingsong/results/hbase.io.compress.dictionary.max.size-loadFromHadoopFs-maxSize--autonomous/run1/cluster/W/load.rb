create 'dictcap', {NAME=>'f', COMPRESSION=>'ZSTD', CONFIGURATION=>{'hbase.io.compress.zstd.dictionary'=>'file:///mydata/jingsong-s4-hbase/hbase.io.compress.dictionary.max.size-loadFromHadoopFs-maxSize-run1/dict/dict64M'}}
(0...5000).each { |i| put 'dictcap', format('r%06d', i), 'f:q', 'x' * 200 }
puts "PUTS_DONE"
flush 'dictcap'
puts "FLUSH_DONE"
count 'dictcap'
exit
