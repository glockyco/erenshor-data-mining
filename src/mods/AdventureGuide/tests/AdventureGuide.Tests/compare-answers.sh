#!/bin/bash
# compare-answers.sh [old revision]: does the guide still say the same as at the old revision, HEAD by default?
# AnswerBook.cs says what it asks. The old revision needs that file too. Takes minutes, and about 1 GB.
# SHARE=10 compares only a tenth of the situations, for a first look. The files stay in output/compare-answers,
# which git ignores.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(git -C "$here" rev-parse --show-toplevel)
tests=${here#"$repo"/}
work=$repo/output/compare-answers
old=$(git -C "$repo" rev-parse "${1:-HEAD}")
parts=${PARTS:-4}
share=${SHARE:-1}
mkdir -p "$work/old" "$work/new"
[ -d "$work/tree" ] || git -C "$repo" worktree add -qf --detach "$work/tree" "$old"
git -C "$work/tree" checkout -q --detach "$old"

answer() { # answer <old|new> <part>
    ADVENTURE_GUIDE_ANSWERS=$work/$1 ADVENTURE_GUIDE_ANSWERS_PART=$2 \
        nice -n 15 "$work/$1/bin/AdventureGuide.Tests" --filter-class AdventureGuide.Tests.AnswerBookTests >"$work/$1/log.${2%/*}.txt" ||
        { tail -20 "$work/$1/log.${2%/*}.txt"; exit 1; }
}
rm -f "$work"/{old,new}/*.txt
for side in old new; do
    [ $side = old ] && from=$work/tree/$tests || from=$here
    nice -n 15 dotnet build "$from" -c Release -v q --nologo -o "$work/$side/bin" >"$work/$side/build.log" ||
        { grep error "$work/$side/build.log" | sort -u | head; exit 1; }
done
answer old states
cp "$work/old/states.jsonl" "$work/new/"
pids=()
for side in old new; do
    for ((part = 0; part < parts; part++)); do
        answer $side $part/$((parts * share)) &
        pids+=($!)
    done
done
for pid in "${pids[@]}"; do wait "$pid"; done

cat "$work"/new/counts.*.txt
different=0
for file in "$work"/old/{plans,screens}.*.txt; do
    cmp -s "$file" "$work/new/${file##*/}" && continue
    different=1
    echo "${file##*/}: $(diff "$file" "$work/new/${file##*/}" | grep -c '^>') other lines, such as"
    diff "$file" "$work/new/${file##*/}" | cut -c1-300 | head -6
done
[ $different = 0 ] && echo "No difference."
exit $different
