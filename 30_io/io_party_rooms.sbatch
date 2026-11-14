#!/bin/bash
#SBATCH -J krill_rooms
#SBATCH -c 18 --mem=40G -t 03:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/io_rooms_%j.log
# K Puffer Party bots in krillion.io's public rooms (io_party.py ROOMS=1; ROOMS=0 SIZE=3S plays Quick Play in that size instead; numbers FIRST to FIRST+K-1, profiles io/profile_room<N>), each
# in a Chrome of its own (the site holds one lobby a browser) and started again 30 s after a crash; one bot takes about 1.2 GB and a core.
# 5 minutes before the 3-hour limit the job submits its successor with the same FIRST and K; timeout ends a hung bot run there, so wait returns.
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac  # a successor an older copy named kio_* or krillion_* takes its krill_* name
cd /home/baspring/projects/independent/krillion/30_io
K=${K:-16}; FIRST=${FIRST:-101}; end=$(( $(date +%s) + 3*3600 - 300 ))
bot() { local fails=0; while [ $(( end - $(date +%s) )) -gt 600 ] && [ $fails -lt 20 ]; do t0=$(date +%s)
  ROOMS=${ROOMS:-1} SIZE=${SIZE:-} PROFILE=profile_room$1 HOURS=$(awk -v s=$(( end - $(date +%s) )) 'BEGIN{printf "%.3f", s/3600}') \
    timeout -k 30 $(( end - $(date +%s) )) xvfb-run -a -s "-screen 0 1400x1000x24" /home/baspring/.conda/envs/browser/bin/python -u io_party.py $1 >> /home/baspring/projects/independent/krillion/99_overall/output/logs/io_room_$1.log 2>&1
  [ $(( $(date +%s) - t0 )) -lt 120 ] && fails=$((fails + 1)); sleep 30; done; }
for i in $(seq $FIRST $((FIRST + K - 1))); do bot $i & sleep 20; done  # joins 20 s apart, so the site sees no burst
# A bot stuck past its timeout (2026-11-07: job 28195721's bot 141 stopped at 07:20 and held wait past the limit) is left to Slurm:
# the script stops waiting 2 minutes after end, submits the successor, and exits before the limit.
while [ -n "$(jobs -pr)" ] && [ $(date +%s) -lt $(( end + 120 )) ]; do sleep 10; done
[ -n "$(jobs -pr)" ] && echo "$(date +%T) bots $(jobs -pr | wc -l) still running past the deadline; Slurm ends them"
bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable -t 03:00:00 -c 18 --mem=40G --export=ALL,K=$K,FIRST=$FIRST,ROOMS=${ROOMS:-1},SIZE=${SIZE:-} -J krill_rooms$FIRST --dependency=singleton /home/baspring/projects/independent/krillion/30_io/io_party_rooms.sbatch
exit 0
