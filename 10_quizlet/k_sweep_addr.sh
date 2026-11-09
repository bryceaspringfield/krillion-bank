#!/bin/bash
# One address's share of the answer sweep, run by 0000_20_every_address.sh (SHARD, NSHARD in the environment): P processes, each one shard
# of NSHARD*P, C requests in flight each. Finished answers from every earlier layout are skipped (k_sweep.py reads every done file).
cd /home/baspring/projects/independent/krillion/10_quizlet
P=${P:-16}; C=${C:-64}; N=$((NSHARD * P)); PY=/home/baspring/.conda/envs/followup/bin/python
echo "address copy $SHARD of $NSHARD on $(hostname), $P processes, $C in flight each, egress $(curl -s https://api.ipify.org)"
$PY -u k_sweep.py 0 1 64 -1 > /dev/null 2>&1   # renews the shared ticket file when older than 6 hours
for p in $(seq 0 $((P - 1))); do
  # a process the watchdog stopped (exit 3) starts again and resumes from the done files
  ( until $PY -u k_sweep.py $((SHARD * P + p)) $N $C >> ../99_overall/output/logs/sweepA_${SLURM_JOB_ID}_shard$((SHARD * P + p)).log 2>&1; do sleep 5; done ) &
done
wait
