#!/bin/bash
#SBATCH -J krillion_sweep
#SBATCH -c 8 --mem=8G -t 24:00:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/sweep_%A_%a.log
# The answer sweep across an array: each task runs P processes (one a core), every process one shard of J*P, TOTAL requests in flight
# shared evenly. Env: P (processes a task, default the task's cores), TOTAL (default 512), MAXA (answers a shard, 0 for all).
cd /home/baspring/projects/independent/krillion/10_quizlet
J=${SLURM_ARRAY_TASK_COUNT:-1}; T=${SLURM_ARRAY_TASK_ID:-0}; P=${P:-$SLURM_CPUS_PER_TASK}; N=$((J * P))
C=$(( ${TOTAL:-512} / N )); [ $C -lt 4 ] && C=4
echo "task $T of $J on $(hostname), $P processes, $C in flight each, egress $(curl -s https://api.ipify.org)"
/home/baspring/.conda/envs/followup/bin/python -u k_sweep.py 0 1 64 -1 > /dev/null 2>&1   # writes the shared ticket file only
for p in $(seq 0 $((P - 1))); do
  /home/baspring/.conda/envs/followup/bin/python -u k_sweep.py $((${BASE:-0} + T * P + p)) $N $C ${MAXA:-0} > ../99_overall/output/logs/sweep_${SLURM_ARRAY_JOB_ID:-$SLURM_JOB_ID}_shard$((${BASE:-0} + T * P + p)).log 2>&1 &
done
wait
