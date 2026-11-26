#!/bin/bash
#SBATCH -J krill_refresh
#SBATCH -c 1 --mem=32G -t 12:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/refresh_%j.log
#SBATCH --signal=B:USR1@300
trap '[ -n "${PARTY:-}" ] && kill -TERM "$PARTY" 2>/dev/null; [ -n "${PASS:-}" ] && pkill -TERM -P "$PASS"; kill "${PASS:-}" 2>/dev/null; [ -n "${PARTY:-}" ] && wait "$PARTY" 2>/dev/null; sbatch -p mit_preemptable --nice=10000 --parsable --requeue --dependency=singleton /home/baspring/projects/independent/krillion/10_quizlet/k_refresh.sbatch; exit 0' USR1
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac
cd /home/baspring/projects/independent/krillion/10_quizlet
end=$(( $(date +%s) + 12*3600 - 1200 )); i=0
END=$((end - 600)) /home/baspring/.conda/envs/followup/bin/python -u ../30_io/refresh_party.py >> /home/baspring/projects/independent/krillion/99_overall/output/logs/refresh_party.out 2>&1 &
PARTY=$!
while [ "$(date +%s)" -lt "$end" ]; do
  [ $((i % 12)) -eq 0 ] && sbatch -p mit_preemptable --nice=10000 --parsable --job-name=krill_bank_build --cpus-per-task=1 \
    --mem=$(cat /home/baspring/projects/independent/krillion/.temp/k_publish_need_mb 2>/dev/null || echo 16384)M --requeue --dependency=singleton --time=00:30:00 \
    --constraint=rocky8 -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kbank_build_%j.log \
    --wrap "cd /home/baspring/projects/independent/krillion/10_quizlet && python3 k_browse.py | tail -1" 2>/dev/null | tail -1
  [ $((i % 12)) -eq 0 ] && { ( (cd ../30_io && /home/baspring/.conda/envs/followup/bin/python io_pull.py | tail -1 && PROFILE_HOME=1 xvfb-run -a -s "-screen 0 1920x1080x24" /home/baspring/.conda/envs/browser/bin/python io_daily.py 2>&1 | grep -a "already played\|SCORE" -A1 | tail -2); flock -n .temp/validate.lock timeout 40m nice -n 19 /home/baspring/.conda/envs/followup/bin/python k_validate.py | tail -1; bash k_publish.sh; ) & PASS=$!; wait $PASS; }; i=$((i + 1))
  echo "$(date +%H:%M) answers $(cat ../40_multi/answers.jsonl ../40_multi/mint_reveals.jsonl 2>/dev/null | wc -l)"
  [ $(( $(date +%s) + 300 )) -lt "$end" ] || break
  sleep 300 & wait $!
done
sbatch -p mit_preemptable --nice=10000 --parsable --requeue --dependency=singleton /home/baspring/projects/independent/krillion/10_quizlet/k_refresh.sbatch
