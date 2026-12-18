#!/bin/bash
# V4 staging of all synthetic sets (N from R0: b = 7,747 B, B = 21.2 MB, j0 = 0; case.md §3)
H=$(dirname $0)
$H/gen.sh 1790000000200 1 6 52024
$H/gen.sh 1790000000210 1 12 5203
$H/gen.sh 1790000000500 1 1 5000
$H/gen.sh 1790000000400 1 6 104830 16g
$H/gen.sh 1790000000800 1 6 210424 24g
$H/gen.sh 1790000000900 1 6 791178 48g
echo GEN-ALL-DONE
