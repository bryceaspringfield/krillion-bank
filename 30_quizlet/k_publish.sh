#!/bin/bash
cd /home/baspring/projects/independent/krillion/30_quizlet
G=/home/baspring/.local/bin/git
exec 9>/home/baspring/projects/independent/krillion/.temp/k_publish.lock; flock 9
NEED=/home/baspring/projects/independent/krillion/.temp/k_publish_need_mb; need=$(cat $NEED 2>/dev/null || echo 16384)
if [ -n "$SLURM_JOB_ID" ] && [ "${SLURM_MEM_PER_NODE:-0}" -gt 0 ] && [ "$SLURM_MEM_PER_NODE" -lt "$need" ]; then
  flock -u 9; sbatch --nice=10000 --parsable --job-name=kbank_publish --cpus-per-task=1 --mem=${need}M --requeue \
    --time=00:30:00 --constraint=rocky8 -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kbank_publish_%j.log "$0" | tail -1
  echo "handed to a job of ${need} MB (this job had $SLURM_MEM_PER_NODE MB)"; exit 0
fi
/usr/bin/time -f %M -o /home/baspring/projects/independent/krillion/.temp/k_publish_peak_kb env PUBLIC=1 python3 k_browse.py site/index.html.t | tail -1
rc=${PIPESTATUS[0]}; peak=$(tail -1 /home/baspring/projects/independent/krillion/.temp/k_publish_peak_kb 2>/dev/null | grep -oE '^[0-9]+$')
if [ "$rc" -eq 0 ] && [ -n "$peak" ]; then echo $(( peak * 14 / 10240 > 7168 ? peak * 14 / 10240 : 7168 )) > $NEED
elif [ "$rc" -eq 137 ] || [ "$rc" -eq 9 ]; then echo $(( need * 2 > 65536 ? 65536 : need * 2 )) > $NEED; fi
[ "$rc" -eq 0 ] && [ -s site/index.html.t ] && mv site/index.html.t site/index.html || exit 1
cd site
sed -i "s|</urlset>|</urlset>|; s|<lastmod>[^<]*</lastmod>||; s|</loc>|</loc><lastmod>$(date +%F)</lastmod>|" sitemap.xml
$G add -A
$G diff --cached --quiet || $G commit -q -m "Bank as of $(date '+%b %-d, %Y, %-I:%M %p ET')" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01HeJ1UA3yUubaqKDqnuopZ5"
ahead=$($G rev-list --count origin/gh-pages..main 2>/dev/null || echo 1); [ "$ahead" != 0 ] || { echo "no change"; exit 0; }
$G push -q origin main:gh-pages && echo "pushed $($G rev-parse --short HEAD)"
