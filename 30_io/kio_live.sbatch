#!/bin/bash
#SBATCH -J krill_live
#SBATCH -c 1 --mem=1G -t 00:14:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_live.log --open-mode=append
# Rewrites the live rooms file every minute for https://bryceaspringfield.github.io/krillion-bank/live.html (kio_live.py) for 13 minutes; it queues its successor first (singleton), which starts when it ends, and the 14-minute limit admits mit_quicktest, where a 3-hour job sat pending (2026-11-09).
cd /home/baspring/projects/independent/krillion/30_io
[ -z "$ONCE" ] && bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue -t 00:14:00 -c 1 --mem=1G -J krill_live --dependency=singleton /home/baspring/projects/independent/krillion/30_io/kio_live.sbatch
HOURS=${HOURS:-0.215} /home/baspring/.conda/envs/followup/bin/python -u kio_live.py
