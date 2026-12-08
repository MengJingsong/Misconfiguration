#!/bin/bash
# U12 arm ST: 200,000 empty files /mydata/jingsong-oom/U12/cache/d00..d19/f000000.. (10,000 per directory), made once
C=/mydata/jingsong-oom/U12/cache
for d in $(seq 0 19); do D=$(printf "%s/d%02d" $C $d); mkdir -p $D
  ( cd $D && seq $((d*10000)) $((d*10000+9999)) | xargs printf "f%06d\n" | xargs touch ); done
find $C -type f | wc -l
