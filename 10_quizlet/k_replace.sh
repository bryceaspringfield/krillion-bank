#!/bin/bash
# Retired 2026-11-04: Krillion decks are no longer posted to Quizlet; this script exits at once.
echo "k_replace.sh is retired: no Krillion sets go to Quizlet (2026-11-04)"; exit 1
# Replaces the Krillion Quizlet set with a new one holding the whole deck, checks it, then deletes the old set; the browser steps run
# as cluster jobs (qz_job.sbatch: real Chrome on a virtual display with the sign-in saved in ~/.config/quizlet_state.json).
#   k_replace.sh KIND   KIND: full (every One in a Krillion answer) or mine (one answer a prompt)
set -u
K=/home/baspring/projects/independent/krillion/10_quizlet; T=$K; R=C:/Users/sloanuser/saas/krill; WPS="bash $T/work_ps.sh"
KIND=$1; IDF=$K/set_id_$KIND.txt; OLD=$(cat $IDF)
if [ $KIND = full ]; then DECK=$K/krillion_deck.txt; META='{"title": "Krillion One in a Krillion answers", "description": "Krillion Unlimited (playdaily.org) prompts with their rarest answers: a chosen answer first where one was picked, then every One in a Krillion answer the game lists."}'
else DECK=$K/krillion_mine.txt; META='{"title": "Krillion my answers", "description": "Krillion Unlimited (playdaily.org) prompts, each with the one answer I chose to memorize."}'; fi
cd $K && python3 k_deck.py > /dev/null
echo "$META" > $K/w_meta_$KIND.json; cp $DECK $K/w_deck_$KIND.txt
J=$(bash ~/.claude/skills/efficiency/autosub.sh --wait $K/qz_job.sbatch w_make.py $K/w_deck_$KIND.txt $K/w_meta_$KIND.json 2>&1 | grep -oP 'Submitted batch job \K[0-9]+')
OUT=$(cat $K/../99_overall/output/logs/qz_$J.log)
echo "$OUT" | grep -E 'preview|URL|Error' | tail -3
NEW=$(echo "$OUT" | grep -oP 'quizlet\.com/\K[0-9]+' | tail -1)
[ -n "$NEW" ] || { echo "no new set; old $OLD kept"; exit 1; }
python3 /home/baspring/projects/independent/gre/Verbal/.temp/code/pull_quizlet_sets.py $NEW x $K/set_check_$KIND.csv | tail -1
BAD=$(python3 -c "
import pandas as pd, re
d=pd.read_csv('$K/set_check_$KIND.csv',dtype=str,keep_default_na=False)
deck=[tuple(l.rstrip('\n').split('\t')) for l in open('$DECK')]
cur=dict(zip(d.word,d.definition))
tr=str.maketrans({'\u2019':\"'\",'\u2018':\"'\",'\u201c':'\"','\u201d':'\"','\u2013':'-','\u2014':'-'})
same=lambda h,w: h.translate(tr)==w.translate(tr) or re.fullmatch(re.escape(h).replace(r'\*\*\*\*','.{3,}'),w) is not None
print(sum(1 for t,x in deck if t not in cur or not same(cur[t],x)) + abs(len(d)-len(deck)))")
echo "new set $NEW: $(($(wc -l < $DECK))) cards in the deck, mismatched $BAD"
if [ "$BAD" = 0 ]; then
  echo $NEW > $IDF
  J=$(bash ~/.claude/skills/efficiency/autosub.sh --wait $K/qz_job.sbatch w_delete.py $OLD 2>&1 | grep -oP 'Submitted batch job \K[0-9]+'); tail -2 $K/../99_overall/output/logs/qz_$J.log
else echo "old set $OLD kept, since the new set $NEW does not match the deck"; fi
