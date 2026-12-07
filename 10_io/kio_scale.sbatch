#!/bin/bash
#SBATCH -J krill_scale
#SBATCH -c 1 --mem=1G -t 00:05:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_scale.log --open-mode=append
[ -e /home/baspring/projects/independent/krillion/10_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (10_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
cd /home/baspring/projects/independent/krillion/10_io
/home/baspring/.conda/envs/followup/bin/python -u kio_scale.py
for try in $(seq 20); do bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue --begin=now+5minutes -J krill_scale --dependency=singleton /home/baspring/projects/independent/krillion/10_io/kio_scale.sbatch && { python3 /home/baspring/.claude/skills/efficiency/backoff.py ok kio_scale_successor; break; }; python3 /home/baspring/.claude/skills/efficiency/backoff.py wait kio_scale_successor; done
