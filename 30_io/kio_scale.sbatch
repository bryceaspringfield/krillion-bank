#!/bin/bash
#SBATCH -J krill_scale
#SBATCH -c 1 --mem=1G -t 00:05:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_scale.log --open-mode=append
# Every 5 minutes: fleet jobs on gateway egresses no fleet job uses, and a minter while the guest spool is empty (kio_scale.py).
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
cd /home/baspring/projects/independent/krillion/30_io
/home/baspring/.conda/envs/followup/bin/python -u kio_scale.py
# retried for 20 minutes while the per-user submit cap refuses it (the chain ended on QOSMaxSubmitJobPerUserLimit at 15:55 ET, Nov 9)
for try in $(seq 20); do bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue --begin=now+5minutes -J krill_scale --dependency=singleton /home/baspring/projects/independent/krillion/30_io/kio_scale.sbatch && break; sleep 60; done
