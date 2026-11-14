#!/bin/bash
#SBATCH -J krill_pull
#SBATCH -c 1 --mem=4G -t 00:30:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/io_pull_%j.log
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac  # a successor an older copy named kio_* or krillion_* takes its krill_* name
cd /home/baspring/projects/independent/krillion/30_io && /home/baspring/.conda/envs/followup/bin/python -u io_pull.py
