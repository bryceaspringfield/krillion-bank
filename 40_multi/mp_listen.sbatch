#!/bin/bash
#SBATCH -J krillion_mp_listen
#SBATCH -c 4 --mem=32G -t 12:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/mp_listen_%j.log
# Listens in Krillion's six public multiplayer rooms and records each reveal's answers and tiers (mp_listen.py).
cd /home/baspring/projects/independent/krillion/40_multi
# the listener stops after HOURS (11.5); the job then submits its successor, keeping one copy running
/home/baspring/.conda/envs/browser/bin/python -u mp_listen.py
bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --dependency=singleton -t 12:00:00 /home/baspring/projects/independent/krillion/40_multi/mp_listen.sbatch
