create 'dictcap', {NAME => 'f', COMPRESSION => 'ZSTD', CONFIGURATION => {'hbase.io.compress.zstd.dictionary' => 'resource://dictcap-48m.dict'}}
(0...10000).each { |i| put 'dictcap', format('row%06d', i), 'f:q', 'v' * 100 }
flush 'dictcap'
count 'dictcap'
