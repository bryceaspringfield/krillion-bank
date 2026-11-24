#!/bin/bash
#SBATCH -J krill_party
#SBATCH -c 1 --mem=8G -t 03:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/io_party_%j.log
# Plays Puffer Party on krillion.io (io_party.py, bot number N, room size SIZE, Rated and Quick Play in turn; up to 3 test answers a turn), then submits its successor.
# A bot which crashes (Chrome closed, a full disk) starts again 30 s later, until 5 minutes before the job's 3 hours end.
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac  # a successor an older copy named kio_* or krillion_* takes its krill_* name
cd /home/baspring/projects/independent/krillion/30_io
end=$(( $(date +%s) + 3*3600 - 300 )); fails=0
while [ $(( end - $(date +%s) )) -gt 600 ] && [ $fails -lt 20 ]; do
  t0=$(date +%s)
  HOURS=$(awk -v s=$(( end - $(date +%s) )) 'BEGIN{printf "%.3f", s/3600}') xvfb-run -a -s "-screen 0 1920x1080x24" /home/baspring/.conda/envs/browser/bin/python -u io_party.py ${N:-1}
  # a run ending within 2 minutes counts as a failed start; 20 of them end the job with no successor
  [ $(( $(date +%s) - t0 )) -lt 120 ] && fails=$((fails + 1))
  sleep 30
done
[ $fails -ge 20 ] && exit 1
bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable -t 03:00:00 --export=ALL,N=${N:-1},SIZE=${SIZE:-},PROFILE=${PROFILE:-profile_party${N:-1}} -J krill_party${N:-1} --dependency=singleton /home/baspring/projects/independent/krillion/30_io/io_party.sbatch
