#!/bin/bash
#SBATCH -J krillion_quizlet
#SBATCH -c 2 --mem=6G -t 00:40:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/logs/qz_%j.log
# Runs a Quizlet step (qz_probe.py, w_make.py, w_delete.py) in the cluster's Chromium with the saved sign-in.
cd /home/baspring/projects/independent/krillion
export QZ_STATE=$HOME/.config/quizlet_state.json
PY=/home/baspring/.conda/envs/browser/bin/python
exec xvfb-run -a -s "-screen 0 1920x1080x24" $PY -u "$@"
