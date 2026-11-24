#!/bin/bash
#SBATCH -c 3 --mem=108G -t 2-00:00:00 --requeue
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_pool_%x_%j.log
# A pool of fleet groups (kio_pool.py), named krill_pool_a or krill_pool_b (POOL_SLOT from the name). It queues its successor to begin
# 47 hours in, which takes over its groups when it starts. Sized from 3-hour fleet jobs: 0.4 to 1.2 GB and about 2% of a core each.
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
cd /home/baspring/projects/independent/krillion/30_io
export POOL_SLOT=${SLURM_JOB_NAME##*_}
# memory follows the slot's group count: 1.2 GB a group plus 6 GB for the pool, the page writer, and the egress helpers (2026-11-13:
# seated groups of 30 or 60 bots held 0.91 to 0.95 GB on node1302, and 48 GB for 83 groups OOM-killed groups 1,845 times in 28737939)
G=$(awk -F'\t' -v s="$POOL_SLOT" '$2 == s && $1 != "name" && $1 !~ /^#/ && NF >= 7' pool/groups.tsv | wc -l)
MEM=$(( (G * 12 + 9) / 10 + 6 ))
# sbatch reads every word after the script as the script's own argument, so --begin goes before the script path
SUB=(bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue -t 2-00:00:00 -c 4 --mem=${MEM}G -J $SLURM_JOB_NAME)
# one successor a slot: a pool queues one only when no other pool of its name is pending (2026-11-11: two pairs started by hand left two
# successors a slot, and each generation ran twice)
[ -n "$(squeue -u "$USER" -h -t PD -n "$SLURM_JOB_NAME" -o %i | grep -vx "$SLURM_JOB_ID")" ] || "${SUB[@]}" --begin=now+47hours "$PWD/kio_pool.sbatch"
# a pool given less memory than its groups need queues a replacement to start now, which takes over its groups when it starts
[ "${SLURM_MEM_PER_NODE:-0}" -lt $((MEM * 1024)) ] && { echo "$(date +%T) $G groups need ${MEM}G; replacing this pool of ${SLURM_MEM_PER_NODE}M"; "${SUB[@]}" "$PWD/kio_pool.sbatch"; }
exec /home/baspring/.conda/envs/followup/bin/python -u kio_pool.py
