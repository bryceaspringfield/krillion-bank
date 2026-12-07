#!/bin/bash
#SBATCH -J krill_rooms
#SBATCH -c 18 --mem=40G -t 03:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/io_rooms_%j.log
[ -e /home/baspring/projects/independent/krillion/10_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (10_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac
cd /home/baspring/projects/independent/krillion/10_io
K=${K:-16}; FIRST=${FIRST:-101}; end=$(( $(date +%s) + 3*3600 - 300 ))
bot() { local fails=0; while [ $(( end - $(date +%s) )) -gt 600 ] && [ $fails -lt 20 ]; do t0=$(date +%s)
  ROOMS=${ROOMS:-1} SIZE=${SIZE:-} PROFILE=profile_room$1 HOURS=$(awk -v s=$(( end - $(date +%s) )) 'BEGIN{printf "%.3f", s/3600}') \
    timeout -k 30 $(( end - $(date +%s) )) xvfb-run -a -s "-screen 0 1400x1000x24" /home/baspring/.conda/envs/browser/bin/python -u io_party.py $1 >> /home/baspring/projects/independent/krillion/99_overall/output/logs/io_room_$1.log 2>&1
  if [ $(( $(date +%s) - t0 )) -lt 120 ]; then fails=$((fails + 1)); python3 /home/baspring/.claude/skills/efficiency/backoff.py wait krill_room_$1; else python3 /home/baspring/.claude/skills/efficiency/backoff.py ok krill_room_$1; fi; done; }
for i in $(seq $FIRST $((FIRST + K - 1))); do bot $i & done
while [ -n "$(jobs -pr)" ] && [ $(date +%s) -lt $(( end + 120 )) ]; do wait -n; done
[ -n "$(jobs -pr)" ] && echo "$(date +%T) bots $(jobs -pr | wc -l) still running past the deadline; Slurm ends them"
bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable -t 03:00:00 -c 18 --mem=40G --export=ALL,K=$K,FIRST=$FIRST,ROOMS=${ROOMS:-1},SIZE=${SIZE:-} -J krill_rooms$FIRST --dependency=singleton /home/baspring/projects/independent/krillion/10_io/io_party_rooms.sbatch
exit 0
