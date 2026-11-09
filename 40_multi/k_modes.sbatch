#!/bin/bash
#SBATCH -J krillion_modes
#SBATCH -c 4 --mem=12G -t 03:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/modes_%j.log
# The collectors of playdaily.org's Duel and Krillocity: k_modes.py MODE=duel and MODE=race, each started again 30 s after a crash, and
# k_blitz_daily.py every hour (Krillocity's daily prompts). 20 minutes before the 3-hour limit the job submits its successor, which
# queues while this job still collects and starts its collectors only once PREV (this job) has ended, so a queue wait leaves no gap.
cd /home/baspring/projects/independent/krillion/40_multi
[ -n "${PREV:-}" ] && while squeue -h -j "$PREV" -t PD,R,CG 2>/dev/null | grep -q .; do sleep 5; done
end=$(( $(date +%s) + 3*3600 - 300 ))
( sleep $(( end - 900 - $(date +%s) )); bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --export=ALL,PREV=$SLURM_JOB_ID \
    -t 03:00:00 /home/baspring/projects/independent/krillion/40_multi/k_modes.sbatch ) &
bot() { while [ $(( end - $(date +%s) )) -gt 600 ]; do
  MODE=$1 HOURS=$(awk -v s=$(( end - $(date +%s) )) 'BEGIN{printf "%.3f", s/3600}') /home/baspring/.conda/envs/browser/bin/python -u k_modes.py; sleep 30; done; }
bot duel & d=$!; bot race & r=$!
( while true; do /home/baspring/.conda/envs/followup/bin/python k_blitz_daily.py; sleep 3600; done ) & h=$!
wait $d $r; kill $h 2>/dev/null
