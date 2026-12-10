# order 66 (B3c as filed): 1200 puts of 100-byte values, 10 rows per region of the 120 HexStringSplit regions
(0...1200).each { |i| put 't', format('%08x', i * 3579139), 'f:q', 'v' * 100 }
puts "PUT-DONE 1200"
exit
