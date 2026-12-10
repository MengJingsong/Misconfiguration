# order 66 (A6): discarded warm-up, one row into each of the first 12 regions (region i starts at i * 35791394)
(0...12).each { |i| put 't', format('%08x', i * 35791394 + 1000), 'f:q', 'v' * 100 }
puts "PUT-DONE 12"
exit
