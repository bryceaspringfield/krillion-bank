#!/bin/bash
# Builds the public bank page (k_browse.py with PUBLIC=1) into site/index.html and pushes it to the public repository
# bryceaspringfield/krillion-bank, served by GitHub Pages at https://bryceaspringfield.github.io/krillion-bank/. Commits only on a change.
cd /home/baspring/projects/independent/krillion/10_quizlet
G=/home/baspring/.local/bin/git
# one publish at a time: two runs wrote the same temporary file, and a run begun before a fix finished after a clean run and
# published the old build (2026-11-09 19:44 ET: Brazil and Sweden back under starts with M); a second run waits for the first
exec 9>/home/baspring/projects/independent/krillion/.temp/k_publish.lock; flock 9
# memory: the build's peak grows with the bank, so each run records its peak (kB) and the next job asks for 1.4 times it; a job given
# less than that hands the build to a job of the needed size under the same name and ends, and a run killed for memory doubles the ask
NEED=/home/baspring/projects/independent/krillion/.temp/k_publish_need_mb; need=$(cat $NEED 2>/dev/null || echo 16384)
if [ -n "$SLURM_JOB_ID" ] && [ "${SLURM_MEM_PER_NODE:-0}" -gt 0 ] && [ "$SLURM_MEM_PER_NODE" -lt "$need" ]; then
  flock -u 9; bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --job-name=kbank_publish --cpus-per-task=1 --mem=${need}M --requeue \
    --time=00:30:00 --constraint=rocky8 -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kbank_publish_%j.log "$0" | tail -1
  echo "handed to a job of ${need} MB (this job had $SLURM_MEM_PER_NODE MB)"; exit 0
fi
/usr/bin/time -f %M -o /home/baspring/projects/independent/krillion/.temp/k_publish_peak_kb env PUBLIC=1 python3 k_browse.py site/index.html.t | tail -1
rc=${PIPESTATUS[0]}; peak=$(tail -1 /home/baspring/projects/independent/krillion/.temp/k_publish_peak_kb 2>/dev/null | grep -oE '^[0-9]+$')
if [ "$rc" -eq 0 ] && [ -n "$peak" ]; then echo $(( peak * 14 / 10240 > 7168 ? peak * 14 / 10240 : 7168 )) > $NEED
elif [ "$rc" -eq 137 ] || [ "$rc" -eq 9 ]; then echo $(( need * 2 > 65536 ? 65536 : need * 2 )) > $NEED; fi
[ "$rc" -eq 0 ] && [ -s site/index.html.t ] && mv site/index.html.t site/index.html || exit 1
cd site
$G add -A
$G diff --cached --quiet || $G commit -q -m "Bank as of $(date '+%b %-d, %Y, %-I:%M %p ET')" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HeJ1UA3yUubaqKDqnuopZ5"
# a run preempted between its commit and its push (--requeue, mit_preemptable) left a commit: push whenever main is ahead of origin
ahead=$($G rev-list --count origin/main..main 2>/dev/null || echo 1); [ "$ahead" != 0 ] || { echo "no change"; exit 0; }
$G push -q origin main && echo "pushed $($G rev-parse --short HEAD)"
