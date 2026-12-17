#!/usr/bin/env bash
# overleaf-sync.sh — move files between this repository and the paper repository (TODO O10; 2026-12-11).
#
# The paper's source lives in github.com/MengJingsong/atc27-paper, which Overleaf syncs with (buttons in Overleaf's
# GitHub menu). One home per file, one-way copies only:
#   - prose (main.tex, sections/, refs.bib): home = the paper repository (Overleaf); never kept here, except
#     snapshots at freeze points (--snapshot).
#   - generated files (numbers.tex from gen-numbers.py, tables/ from paper/draft/tables/): home = this repository;
#     this script pushes them to the paper repository. Never edit them in Overleaf.
#
#   paper/draft/overleaf-sync.sh               regenerate numbers.tex, copy tables/, commit and push to the paper repo
#   paper/draft/overleaf-sync.sh --check       the same, but only show what would change (nothing committed or pushed)
#   paper/draft/overleaf-sync.sh --force       push even if the generated files were edited in the paper repo
#   paper/draft/overleaf-sync.sh --snapshot NAME
#                                              copy the paper repo's current source and its PDF (pdf branch) into
#                                              paper/draft/snapshots/NAME/ here; commit that with tools/git-sync.sh
#
# Push mode refuses to run unless this checkout is on main, the inputs (the OOM-exp _INDEX.md files, results.py,
# gen-numbers.py, paper/draft/tables/, upstream-report/candidates.py, paper/fix-patterns/, the default-heap sources:
# paper/a11-columns/, the case files and stage-3-b files) have no uncommitted changes, and HEAD is already on origin/main, so the commit
# named in numbers.tex exists on GitHub. numbers.tex is replaced only when a macro value changed (its header alone is
# not a change). A manifest (.generated.sha256 in the paper repo) records what this script last wrote; if the files
# there no longer match it, someone edited them in Overleaf and the script stops (re-run with --force to overwrite).
# After a push, click "Pull GitHub changes into Overleaf" in Overleaf's GitHub menu.
#
# The clone of the paper repo is $ATC27_PAPER_DIR (default ~/atc27-paper, outside this repository); runs are
# serialized with a lock next to it.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
DRAFT=$ROOT/paper/draft
REMOTE=${ATC27_PAPER_REMOTE:-git@github.com:MengJingsong/atc27-paper.git}
CLONE=${ATC27_PAPER_DIR:-$HOME/atc27-paper}
MANIFEST=.generated.sha256
INPUTS=('experiments/OOM-exp/*/cases/_INDEX.md' paper/results.py paper/draft/gen-numbers.py paper/draft/tables
        paper/upstream-report/candidates.py paper/fix-patterns paper/stage4-coverage.py paper/v4-interventions
        paper/a11-columns experiments/measure-lib/systems.json experiments/OOM-exp/cassandra/default-heap/README.md
        'experiments/OOM-exp/*/cases' 'experiments/OOM-exp/*/stage3b-client-trigger'
        'experiments/capacity-enforcement-exp/*/stage3-ai-deep-read/*_INDEX.md'
        'experiments/capacity-enforcement-exp/*/stage5-oom-clue-find/phase1-oom-candidates.md'
        'experiments/capacity-enforcement-exp/*/stage2-ai-preprocessing/bands.csv')

die() { echo "overleaf-sync: $*" >&2; exit 1; }
say() { echo "overleaf-sync: $*"; }
pgit() { git -C "$CLONE" -c user.name="${GIT_AUTHOR_NAME:-$(id -un)}" "$@"; }

MODE=push; FORCE=0; NAME=
while [ $# -gt 0 ]; do
  case $1 in
    --check) MODE=check ;;
    --force) FORCE=1 ;;
    --snapshot) MODE=snapshot; NAME=${2:-}; shift ;;
    -h|--help) sed -n '2,30p' "$0"; exit 0 ;;
    *) die "unknown argument: $1 (see --help)" ;;
  esac
  shift
done

exec 9>"$CLONE.lock"
flock -w 600 9 || die "another overleaf-sync run holds $CLONE.lock"

# --- the paper clone: present, the right remote, clean, up to date --------------------------------------------------
if [ ! -d "$CLONE/.git" ]; then
  git clone -q "$REMOTE" "$CLONE" || die "cannot clone $REMOTE"
fi
[ "$(git -C "$CLONE" remote get-url origin)" = "$REMOTE" ] || die "$CLONE is not a clone of $REMOTE"
[ -z "$(git -C "$CLONE" status --porcelain)" ] || die "$CLONE has uncommitted changes; commit or discard them first"
pgit pull -q --rebase origin main || die "git pull in $CLONE failed"

# --- snapshot mode --------------------------------------------------------------------------------------------------
if [ "$MODE" = snapshot ]; then
  [[ "$NAME" =~ ^[A-Za-z0-9._-]+$ ]] || die "--snapshot needs a NAME of letters, digits, . _ -"
  DEST=$DRAFT/snapshots/$NAME
  [ ! -e "$DEST" ] || die "$DEST exists already"
  head=$(git -C "$CLONE" rev-parse HEAD)
  git -C "$CLONE" fetch -q origin pdf || die "cannot fetch the pdf branch"
  built=$(git -C "$CLONE" show FETCH_HEAD:BUILD.txt | sed -n 's/^source commit on main: //p')
  [ -n "$built" ] && [ "$(git -C "$CLONE" rev-parse "$built^{commit}" 2>/dev/null)" = "$head" ] \
    || die "the pdf branch holds the PDF of $built, not of the paper's HEAD ${head:0:7}: wait for the build (about 2 minutes after a push) and re-run"
  mkdir -p "$DEST/src"
  git -C "$CLONE" archive HEAD | tar -x -C "$DEST/src"
  git -C "$CLONE" show FETCH_HEAD:main.pdf > "$DEST/main.pdf"
  git -C "$CLONE" show FETCH_HEAD:BUILD.txt > "$DEST/BUILD.txt"
  printf 'snapshot: %s\npaper repository: %s at %s\nresearch repository HEAD when taken: %s\ntaken: %s\n' \
    "$NAME" "$REMOTE" "$head" "$(git -C "$ROOT" rev-parse --short HEAD)" "$(date -u +%Y-%m-%dT%H:%MZ)" > "$DEST/SNAPSHOT.txt"
  say "snapshot written to ${DEST#$ROOT/} (paper ${head:0:7}); commit it with:"
  echo "  tools/git-sync.sh -m \"O10: paper snapshot $NAME (atc27-paper ${head:0:7})\" -- paper/draft/snapshots/$NAME"
  exit 0
fi

# --- push / check mode: inputs committed and on GitHub --------------------------------------------------------------
[ "$(git -C "$ROOT" rev-parse --abbrev-ref HEAD)" = main ] || die "this checkout is not on main"
dirty=$(git -C "$ROOT" status --porcelain -- "${INPUTS[@]}")
[ -z "$dirty" ] || die "uncommitted changes in the inputs; commit them first:"$'\n'"$dirty"
if [ "$MODE" = push ]; then
  git -C "$ROOT" merge-base --is-ancestor HEAD origin/main \
    || die "HEAD $(git -C "$ROOT" rev-parse --short HEAD) is not on origin/main yet; push it first (tools/git-sync.sh)"
fi
src=$(git -C "$ROOT" rev-parse --short HEAD)

# --- guard: the generated files in the paper repo are still what this script last wrote ---------------------------
if [ -f "$CLONE/$MANIFEST" ]; then
  listed=$(awk '{print $2}' "$CLONE/$MANIFEST" | sort)
  present=$(cd "$CLONE" && { echo numbers.tex; ls tables/*.tex 2>/dev/null; } | sort)
  if ! (cd "$CLONE" && sha256sum -c --quiet "$MANIFEST" >/dev/null 2>&1) || [ "$listed" != "$present" ]; then
    changed=$(cd "$CLONE" && git log --format='  %h %an %ad %s' --date=short -5 -- numbers.tex tables)
    if [ $FORCE = 1 ]; then
      say "WARNING: generated files were edited in the paper repo; overwriting them (--force)"
    else
      die "numbers.tex or tables/ in the paper repo differ from what this script last wrote (edited in Overleaf?).
Recent commits touching them:
$changed
Move any wanted change to this repository (gen-numbers.py, paper/draft/tables/), then re-run with --force."
    fi
  fi
else
  say "no $MANIFEST in the paper repo yet: first sync, nothing to compare"
fi

# --- regenerate ------------------------------------------------------------------------------------------------------
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
python3 "$DRAFT/gen-numbers.py" --out "$tmp/numbers.tex" 2>/dev/null || die "gen-numbers.py failed"
macros() { grep '^\\newcommand' "$1" | grep -v -e '{\\NumbersCommit}' -e '{\\NumbersDate}' || true; }
if [ -f "$CLONE/numbers.tex" ] && [ "$(macros "$tmp/numbers.tex")" = "$(macros "$CLONE/numbers.tex")" ]; then
  numbers_changed=
else
  numbers_changed=$(diff <(macros "$CLONE/numbers.tex" 2>/dev/null) <(macros "$tmp/numbers.tex") | sed -n 's/^> \\newcommand{\\\(.*\)}{\(.*\)}$/  \1 = \2/p' || true)
  cp "$tmp/numbers.tex" "$CLONE/numbers.tex"
fi
mkdir -p "$CLONE/tables"
for f in "$CLONE"/tables/*.tex; do
  if [ -e "$f" ] && [ ! -e "$DRAFT/tables/$(basename "$f")" ]; then rm "$f"; fi
done
cp "$DRAFT"/tables/*.tex "$CLONE/tables/"
(cd "$CLONE" && sha256sum numbers.tex $(ls tables/*.tex | sort) > "$MANIFEST")

pgit add -A numbers.tex tables "$MANIFEST"
if pgit diff --cached --quiet; then
  say "no change: the paper repo already has these numbers and tables (research repo $src)"
  exit 0
fi
if [ "$MODE" = check ]; then
  say "would commit (research repo $src):"
  pgit diff --cached --stat
  [ -n "$numbers_changed" ] && { echo "changed macros:"; echo "$numbers_changed"; }
  pgit reset -q --hard HEAD
  say "--check: nothing committed or pushed"
  exit 0
fi
body="Generated in github.com/MengJingsong/Misconfiguration at $src by paper/draft/overleaf-sync.sh; do not edit these files in Overleaf."
[ -n "$numbers_changed" ] && body="$body"$'\n\nChanged macros:\n'"$numbers_changed"
pgit commit -q -m "[overleaf-sync] numbers.tex and tables/ from Misconfiguration $src" -m "$body"
for i in 1 2 3 4; do
  pgit push -q origin main && break
  [ $i = 4 ] && die "push failed 4 times; the commit is in $CLONE, re-run later"
  sleep $((i * 5)); pgit pull -q --rebase origin main
done
say "pushed $(git -C "$CLONE" rev-parse --short HEAD) to the paper repo."
say "next: in Overleaf, GitHub menu -> \"Pull GitHub changes into Overleaf\"; the PDF on the pdf branch updates in ~2 min."
