#!/bin/bash
#SBATCH -J krill_validate
#SBATCH -c 2 --mem=8G -t 06:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/validate_%j.log
# Validates the bank's answers (k_validate.py), then rebuilds and publishes the page with the verdicts.
cd /home/baspring/projects/independent/krillion/10_quizlet
python3 k_browse.py | tail -2 && flock .temp/validate.lock /home/baspring/.conda/envs/followup/bin/python -u k_validate.py && bash k_publish.sh
