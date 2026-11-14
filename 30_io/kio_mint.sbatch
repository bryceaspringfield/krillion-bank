#!/bin/bash
#SBATCH -J krill_mint
#SBATCH -c 1 --mem=4G -t 03:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_mint_%j.log
# The light fleet's guest minter: kio_mint.py on this node's own address (Turnstile passes there, not behind VPN addresses), keeping
# BUF verified guests in io/guest_spool for every kio_fleet.sbatch job; then it submits its successor.
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac  # a successor an older copy named kio_* or krillion_* takes its krill_* name
cd /home/baspring/projects/independent/krillion/30_io
# 1 core (2026-11-13): 1,012 runs over 2 days on 2 cores were busy a median 0.18 cores, p90 0.78, max 1.36
CORES=1
# timeout ends a hung browser call before the 3-hour limit (2026-11-12: krill_mint_39 hung 27 minutes after 07:19 and Slurm killed it
# before its successor submitted, ending its chain); HOURS stops the loop at 171 minutes, and timeout kills it at 173
SPOOL=$PWD/guest_spool BUF=${BUF:-40} PACE=${PACE:-6} HOURS=2.85 xvfb-run -a timeout -k 30 173m /home/baspring/.conda/envs/browser/bin/python -u kio_mint.py
# the successor's submission retries: on 2026-11-10 at 02:25 ET 13 minters on node1327 ended together with exit 1, empty logs, and no
# successor, as the node's /home briefly failed at their last line; a minter whose successor never submits ends its chain for good
# a minter ends its chain while the spool holds SPOOL_MAX guests or more (2026-11-13: 7,236 guests, about 61 minters busy a median 0.18 of
# their cores); kio_scale.py starts minters again once the spool falls under 100
SPOOL_MAX=${SPOOL_MAX:-2000}
if [ "$(ls $PWD/guest_spool | wc -l)" -ge "$SPOOL_MAX" ]; then echo "$(date +%T) spool holds $SPOOL_MAX or more guests; no successor"; exit 0; fi
for try in 1 2 3 4 5 6 7 8 9 10; do
    bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable -t 03:00:00 -c $CORES --mem=4G --export=ALL -J ${SLURM_JOB_NAME:-krill_mint} --dependency=singleton /home/baspring/projects/independent/krillion/30_io/kio_mint.sbatch && break
    echo "$(date +%T) successor submission failed (try $try)" >&2; sleep 30
done
