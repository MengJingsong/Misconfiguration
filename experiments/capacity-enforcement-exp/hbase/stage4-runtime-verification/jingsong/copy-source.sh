#!/usr/bin/env bash
# Copy the pinned HBase source (this repository's systems/hbase/source/, or $HBASE_SRC) to a new working tree on
# local disk and give it a one-commit git baseline tagged rel/2.6.7, so `git diff` and `git checkout -- <file>` work
# there. Never build in the repository's copy (environment.md §2).
#
# Usage: copy-source.sh <dest-dir>          on the node (dest must not exist yet; put it on local disk, e.g. /mydata)
#        copy-source.sh <host>:<dest-dir>   from the session node: rsync over ssh, then the baseline on <host>
set -euo pipefail
ARG=${1:?usage: copy-source.sh [<host>:]<dest-dir>}
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=${HBASE_SRC:-$HERE/../../../../../systems/hbase/source}
[ -f "$SRC/pom.xml" ] || { echo "no HBase source at $SRC" >&2; exit 1; }
grep -q '<revision>2.6.7</revision>' "$SRC/pom.xml" || { echo "$SRC is not 2.6.7" >&2; exit 1; }
BASELINE='set -euo pipefail
git -C "$1" init -q
git -C "$1" add -Af .
git -C "$1" -c user.name=stage4 -c user.email=stage4@localhost commit -qm "apache/hbase rel/2.6.7 (copied from the Misconfiguration repository)"
git -C "$1" tag rel/2.6.7
echo "copied -> $(hostname -s):$1 ($(git -C "$1" describe --tags))"'
case $ARG in
  *:*)
    HOST=${ARG%%:*} DEST=${ARG#*:}
    # parent may be under root-owned /mydata on a fresh node
    ssh "$HOST" "set -e; P=\$(dirname '$DEST'); [ -w \"\$P\" ] || { sudo mkdir -p \"\$P\" && sudo chown \$(id -un):\$(id -gn) \"\$P\"; }
                 [ ! -e '$DEST' ] || { echo '$DEST already exists on $HOST' >&2; exit 1; }; mkdir '$DEST'"
    rsync -a "$SRC/" "$HOST:$DEST/"
    ssh "$HOST" bash -s -- "$DEST" <<<"$BASELINE" ;;
  *)
    DEST=$ARG
    [ ! -e "$DEST" ] || { echo "$DEST already exists" >&2; exit 1; }
    mkdir -p "$DEST"
    rsync -a "$SRC/" "$DEST/"
    bash -c "$BASELINE" _ "$DEST" ;;
esac
