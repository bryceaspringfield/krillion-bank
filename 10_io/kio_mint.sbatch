#!/bin/bash
#SBATCH -J krill_mint
#SBATCH -c 1 --mem=4G -t 03:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_mint_%j.log
[ -e /home/baspring/projects/independent/krillion/10_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (10_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac
cd /home/baspring/projects/independent/krillion/10_io
CORES=1
SPOOL=$PWD/guest_spool BUF=${BUF:-40} PACE=${PACE:-6} HOURS=2.85 xvfb-run -a timeout -k 30 173m /home/baspring/.conda/envs/browser/bin/python -u kio_mint.py
SPOOL_MAX=${SPOOL_MAX:-2000}
if [ "$(ls $PWD/guest_spool | wc -l)" -ge "$SPOOL_MAX" ]; then echo "$(date +%T) spool holds $SPOOL_MAX or more guests; no successor"; exit 0; fi
for try in 1 2 3 4 5 6 7 8 9 10; do
    bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable -t 03:00:00 -c $CORES --mem=4G --export=ALL -J ${SLURM_JOB_NAME:-krill_mint} --dependency=singleton /home/baspring/projects/independent/krillion/10_io/kio_mint.sbatch && { python3 /home/baspring/.claude/skills/efficiency/backoff.py ok krill_mint_successor; break; }
    echo "$(date +%T) successor submission failed (try $try)" >&2; python3 /home/baspring/.claude/skills/efficiency/backoff.py wait krill_mint_successor
done
