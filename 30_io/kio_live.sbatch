#!/bin/bash
#SBATCH -J krill_live
#SBATCH -c 1 --mem=1G -t 00:15:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_live.log --open-mode=append
# Rewrites the live rooms data every 20 s for https://bryceaspringfield.github.io/krillion-bank/live.html (kio_live.py) until 13.5 minutes
# after this link starts. Links overlap: each queues its successor to begin 12 minutes in, and the successor waits on a lock until this
# link exits, so the handoff takes seconds (2026-11-09: links queued after their predecessor ended left 2 to 8 minute gaps, ten times).
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
cd /home/baspring/projects/independent/krillion/30_io
export DEADLINE=$(( $(date +%s) + 810 ))
[ -z "$ONCE" ] && bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue -t 00:15:00 -c 1 --mem=1G --begin=now+12minutes -J krill_live /home/baspring/projects/independent/krillion/30_io/kio_live.sbatch
mkdir -p /home/baspring/projects/independent/krillion/.temp/live_repo
flock /home/baspring/projects/independent/krillion/.temp/live_repo.lock /home/baspring/.conda/envs/followup/bin/python -u kio_live.py
