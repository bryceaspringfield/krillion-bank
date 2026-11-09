#!/bin/bash
#SBATCH -J krill_live
#SBATCH -c 1 --mem=2G -t 03:00:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_live.log --open-mode=append
# Rewrites the live rooms file every minute for https://bryceaspringfield.github.io/krillion-bank/live.html (kio_live.py) and queues its successor.
cd /home/baspring/projects/independent/krillion/30_io
[ -z "$ONCE" ] && bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable -t 03:00:00 -c 1 --mem=2G --begin=now+170minutes -J krill_live --dependency=singleton /home/baspring/projects/independent/krillion/30_io/kio_live.sbatch
/home/baspring/.conda/envs/followup/bin/python -u kio_live.py
