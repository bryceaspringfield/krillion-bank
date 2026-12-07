#!/bin/bash
#SBATCH -c 3 --mem=108G -t 2-00:00:00 --requeue
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_pool_%x_%j.log
[ -e /home/baspring/projects/independent/krillion/10_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (10_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
cd /home/baspring/projects/independent/krillion/10_io
export POOL_SLOT=${SLURM_JOB_NAME##*_}
G=$(awk -F'\t' -v s="$POOL_SLOT" '$2 == s && $1 != "name" && $1 !~ /^#/ && NF >= 7' pool/groups.tsv | wc -l)
MEM=$(( (G * 12 + 9) / 10 + 6 ))
SUB=(bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue -t 2-00:00:00 -c 4 --mem=${MEM}G -J $SLURM_JOB_NAME)
[ -n "$(squeue -u "$USER" -h -t PD -n "$SLURM_JOB_NAME" -o %i | grep -vx "$SLURM_JOB_ID")" ] || "${SUB[@]}" --begin=now+47hours "$PWD/kio_pool.sbatch"
[ "${SLURM_MEM_PER_NODE:-0}" -lt $((MEM * 1024)) ] && { echo "$(date +%T) $G groups need ${MEM}G; replacing this pool of ${SLURM_MEM_PER_NODE}M"; "${SUB[@]}" "$PWD/kio_pool.sbatch"; }
exec /home/baspring/.conda/envs/followup/bin/python -u kio_pool.py
