#!/bin/bash
#SBATCH -c 4 --mem=48G -t 2-00:00:00 --requeue
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_pool_%x_%j.log
# A pool of fleet groups (kio_pool.py), named krill_pool_a or krill_pool_b (POOL_SLOT from the name). It queues its successor to begin
# 47 hours in, which takes over its groups when it starts. Sized from 3-hour fleet jobs: 0.4 to 1.2 GB and about 2% of a core each.
cd /home/baspring/projects/independent/krillion/30_io
export POOL_SLOT=${SLURM_JOB_NAME##*_}
bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue -t 2-00:00:00 -c 4 --mem=48G --begin=now+47hours -J $SLURM_JOB_NAME /home/baspring/projects/independent/krillion/30_io/kio_pool.sbatch
exec /home/baspring/.conda/envs/followup/bin/python -u kio_pool.py
