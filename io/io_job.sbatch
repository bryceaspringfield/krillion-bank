#!/bin/bash
#SBATCH -J krillion_io
#SBATCH -c 2 --mem=8G -t 00:30:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/logs/io_%j.log
# Runs a krillion.io script in real Chrome on Xvfb.
cd /home/baspring/projects/independent/krillion/io
exec xvfb-run -a -s "-screen 0 1920x1080x24" /home/baspring/.conda/envs/browser/bin/python -u "$@"
