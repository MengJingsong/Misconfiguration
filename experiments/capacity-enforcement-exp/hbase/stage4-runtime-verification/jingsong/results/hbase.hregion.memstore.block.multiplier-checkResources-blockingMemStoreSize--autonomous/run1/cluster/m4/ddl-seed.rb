for r in 1..2
  for i in 0..99; put 'blk', "seed#{i}", 'f:q', 'x'; end
  flush 'blk'
  sleep 3
end
puts "SEED-DONE"
exit
