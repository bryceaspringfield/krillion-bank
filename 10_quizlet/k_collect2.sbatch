#!/bin/bash
#SBATCH -J krillion_bank2
#SBATCH --constraint=rocky8
#SBATCH -c 4
#SBATCH --mem=1G
#SBATCH -t 06:00:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/k_collect2_%j.log
cd /home/baspring/projects/independent/krillion/10_quizlet
/home/baspring/.conda/envs/followup/bin/python -u k_collect2.py ${KW:-16} ${BANK:-bank4.jsonl} verdicts.jsonl
