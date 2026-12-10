#!/usr/bin/env bash
# git-sync.sh — commit only the named paths, then pull --rebase and push main, under one lock shared by every
# session that works in this checkout (owner rule 2026-12-10, root CLAUDE.md "Shared checkout").
#
#   tools/git-sync.sh -m "subject" [-m "body" ...] -- PATH...   commit PATH... (new, changed or deleted), then sync
#   tools/git-sync.sh                                          sync only: pull --rebase and push commits made earlier
#
# What it does, in order:
#   1. Takes the lock .git/git-sync.lock (waits up to 10 min), so two sessions never pull or push at the same time.
#   2. Clears a stale rebase left by an interrupted pull: if .git/rebase-merge or .git/rebase-apply holds only an
#      autostash (no rebase in progress), the autostash is saved to the stash list ("orphaned autostash …") and the
#      directory removed. A real rebase in progress (head-name present) is never touched: the script stops.
#   3. Commits only PATH... (other sessions' uncommitted changes in the shared tree are left alone).
#   4. git pull --rebase --autostash origin main. If the autostash cannot be put back (another agent edited the same
#      files meanwhile), it is kept in the stash list as "orphaned autostash …" and named in a WARNING, never lost.
#      A rebase conflict is aborted (the tree is left as before the pull) and the script exits 1.
#   5. git push origin main, up to 4 tries with backoff (re-pulling after a rejected push). Prints the commit hash.
set -uo pipefail
ROOT=$(git -C "$(dirname "$0")" rev-parse --show-toplevel) || exit 2
cd "$ROOT" || exit 2
GD=$(git rev-parse --absolute-git-dir)
MSG=(); PATHS=()
while [ $# -gt 0 ]; do
  case "$1" in
    -m) [ $# -ge 2 ] || { echo "git-sync: -m needs a value" >&2; exit 2; }; MSG+=(-m "$2"); shift 2 ;;
    --) shift; PATHS=("$@"); break ;;
    -h|--help) sed -n '2,17p' "$0"; exit 0 ;;
    *) echo "git-sync: unknown argument '$1' (paths go after --)" >&2; exit 2 ;;
  esac
done
if [ ${#PATHS[@]} -gt 0 ] && [ ${#MSG[@]} -eq 0 ]; then echo "git-sync: paths given without -m" >&2; exit 2; fi
if [ ${#MSG[@]} -gt 0 ] && [ ${#PATHS[@]} -eq 0 ]; then echo "git-sync: -m given without paths (after --)" >&2; exit 2; fi

exec 9>"$GD/git-sync.lock"
flock -w 600 9 || { echo "git-sync: lock held by another session for 10 min; nothing done" >&2; exit 3; }

save_orphan() {  # $1 = rebase dir; saves its autostash (if any) and removes the dir
  local d=$1 sha
  if [ -f "$d/autostash" ]; then
    sha=$(cat "$d/autostash")
    git stash store -m "orphaned autostash $(date '+%F %T') (git-sync)" "$sha" &&
      echo "git-sync: WARNING: saved an orphaned autostash as stash@{0} ($sha); it holds uncommitted changes that" \
           "could not be put back (git stash show -p stash@{0}); its owner should restore what is still needed" >&2
  fi
  rm -rf "$d"
}
clear_stale() {
  local d
  for d in "$GD/rebase-merge" "$GD/rebase-apply"; do
    [ -d "$d" ] || continue
    if [ -f "$d/head-name" ] || [ -f "$d/onto" ] || [ -f "$d/next" ]; then
      echo "git-sync: a rebase is really in progress ($d); finish or abort it first; nothing done" >&2; exit 4
    fi
    echo "git-sync: clearing stale $d left by an interrupted pull" >&2
    save_orphan "$d"
  done
}
pull() {
  local out rc
  out=$(git pull --rebase --autostash origin main 2>&1); rc=$?
  [ -n "$out" ] && echo "$out" | grep -v '^Created autostash\|^Applied autostash' >&2
  if [ $rc -ne 0 ]; then
    if [ -d "$GD/rebase-merge" ] && { [ -f "$GD/rebase-merge/head-name" ] || [ -f "$GD/rebase-merge/onto" ]; }; then
      echo "git-sync: rebase conflict; aborting the rebase (tree back to before the pull)" >&2
      git rebase --abort >&2; return 1
    fi
    clear_stale            # the rebase finished but its autostash could not be put back: keep it in the stash list
    git merge-base --is-ancestor origin/main HEAD || return 1
  fi
  return 0
}

clear_stale
if [ ${#PATHS[@]} -gt 0 ]; then
  git add -A -- "${PATHS[@]}" || exit 5
  if git diff --cached --quiet -- "${PATHS[@]}"; then
    echo "git-sync: nothing to commit in the given paths" >&2
  else
    git commit -q "${MSG[@]}" -- "${PATHS[@]}" || { echo "git-sync: commit failed" >&2; exit 5; }
  fi
fi
for i in 1 2 3 4; do
  pull || { echo "git-sync: pull failed; local commits kept, nothing pushed" >&2; exit 1; }
  if git push -q origin main 2>/tmp/git-sync.$$; then
    rm -f /tmp/git-sync.$$; git log -1 --format='%h %s'; exit 0
  fi
  cat /tmp/git-sync.$$ >&2; rm -f /tmp/git-sync.$$
  sleep $((2 ** i))
done
echo "git-sync: push failed 4 times; local commits kept" >&2; exit 1
