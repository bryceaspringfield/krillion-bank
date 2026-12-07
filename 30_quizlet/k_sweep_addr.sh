#!/bin/bash
cd /home/baspring/projects/independent/krillion/30_quizlet
P=${P:-16}; C=${C:-64}; N=$((NSHARD * P)); PY=/home/baspring/.conda/envs/followup/bin/python
echo "address copy $SHARD of $NSHARD on $(hostname), $P processes, $C in flight each, egress $(curl -s https://api.ipify.org)"
$PY -u k_sweep.py 0 1 64 -1 > /dev/null 2>&1
for p in $(seq 0 $((P - 1))); do
  ( while :; do $PY -u k_sweep.py $((SHARD * P + p)) $N $C >> ../99_overall/output/logs/sweepA_${SLURM_JOB_ID}_shard$((SHARD * P + p)).log 2>&1 && break; python3 ~/.claude/skills/efficiency/backoff.py wait playdaily_sweep; done ) &
done
wait
