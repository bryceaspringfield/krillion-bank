#!/bin/bash
#SBATCH -J krill_refresh
# Krillion is Bryce's lowest priority (2026-11-18): every job here runs on mit_preemptable alone, at nice 10000, so it never takes a slot his other projects want; a preempted job requeues.
#SBATCH -c 1 --mem=32G -t 12:00:00 --constraint=rocky8
# 32G since 2026-11-23 (24G ran at its limit: bots 11.1 GB, k_validate.py 8.4 GB, the minter's Chrome 2 GB): the job also runs Puffer Party players (30_io/refresh_party.py) on its one core, which the hourly pass left about 90% idle;
# each 30-bot group holds up to 1.2 GB, beside k_validate.py's 8 GB peak
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/refresh_%j.log
#SBATCH --signal=B:USR1@300
# 5 minutes before the limit: stop the pass, queue the successor, and end COMPLETED (a pass run past the limit timed out on 2026-11-10)
trap '[ -n "${PARTY:-}" ] && kill -TERM "$PARTY" 2>/dev/null; [ -n "${PASS:-}" ] && pkill -TERM -P "$PASS"; kill "${PASS:-}" 2>/dev/null; [ -n "${PARTY:-}" ] && wait "$PARTY" 2>/dev/null; sbatch -p mit_preemptable --nice=10000 --parsable --requeue --dependency=singleton /home/baspring/projects/independent/krillion/10_quizlet/k_refresh.sbatch; exit 0' USR1
# Every hour: queues krillion_bank.html's build in a job of its own (krill_bank_build), and io/io_pull.py adds krillion.io's free answer sheets (today's daily), io/io_daily.py plays the day's daily dive once, and k_publish.sh pushes
# the public page to https://bryceaspringfield.github.io/krillion-bank/. Nothing runs on the Mint. 1 core: the loop used 0.5 of 2 (resource audit, 2026-11-15),
# and no k_browse.py runs in this job, since the build peaks near 19 GB (job 29195744 ended OUT_OF_MEMORY);
# 12 GB, since k_validate.py peaked at 8.07 GB alone (probe 29257849, 2026-11-15).
# Twenty minutes before the 12-hour limit the job submits its successor and exits 0, since a loop killed at the limit ended as a
# TIMEOUT failure and left the page unrefreshed (job 27897707); singleton keeps one copy running.
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac  # a successor an older copy named kio_* or krillion_* takes its krill_* name
cd /home/baspring/projects/independent/krillion/10_quizlet
end=$(( $(date +%s) + 12*3600 - 1200 )); i=0  # an hourly pass takes up to 6 min, so the loop stops 20 min before the limit
# k_validate.py runs at nice 19 (2026-11-23): at full priority it held the whole core for over 12 minutes and the guest minter's Chrome
# failed the site's check 14 times running; niced, it takes only the CPU the players leave
# Puffer Party players fill the job's core between the hourly passes (Bryce, 2026-11-23): the controller adds bot groups while the
# job's cgroup has CPU and memory to spare; it ends 10 minutes before the loop does, each bot leaving its seat
END=$((end - 600)) /home/baspring/.conda/envs/followup/bin/python -u ../30_io/refresh_party.py >> /home/baspring/projects/independent/krillion/99_overall/output/logs/refresh_party.out 2>&1 &
PARTY=$!
while [ "$(date +%s)" -lt "$end" ]; do
  # the private bank page builds hourly in a job of its own, sized as k_publish.sh sizes the public build: the build peaked at 19 GB on
  # 2026-11-15, and each 5-minute build inside this 8 GB job was killed for memory (67 of 67 passes of job 29139086)
  [ $((i % 12)) -eq 0 ] && sbatch -p mit_preemptable --nice=10000 --parsable --job-name=krill_bank_build --cpus-per-task=1 \
    --mem=$(cat /home/baspring/projects/independent/krillion/.temp/k_publish_need_mb 2>/dev/null || echo 16384)M --requeue --dependency=singleton --time=00:30:00 \
    --constraint=rocky8 -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kbank_build_%j.log \
    --wrap "cd /home/baspring/projects/independent/krillion/10_quizlet && python3 k_browse.py | tail -1" 2>/dev/null | tail -1  # endless/answers.json stays as built: playdaily.org data, collected no more since 2026-11-07
  [ $((i % 12)) -eq 0 ] && { ( (cd ../30_io && /home/baspring/.conda/envs/followup/bin/python io_pull.py | tail -1 && PROFILE_HOME=1 xvfb-run -a -s "-screen 0 1920x1080x24" /home/baspring/.conda/envs/browser/bin/python io_daily.py 2>&1 | grep -a "already played\|SCORE" -A1 | tail -2); flock -n .temp/validate.lock timeout 40m nice -n 19 /home/baspring/.conda/envs/followup/bin/python k_validate.py | tail -1; bash k_publish.sh; ) & PASS=$!; wait $PASS; }; i=$((i + 1))
  echo "$(date +%H:%M) answers $(cat ../40_multi/answers.jsonl ../40_multi/mint_reveals.jsonl 2>/dev/null | wc -l)"
  [ $(( $(date +%s) + 300 )) -lt "$end" ] || break  # job 28238312 slept past the limit after a pass begun 1 s before end
  sleep 300 & wait $!
done
sbatch -p mit_preemptable --nice=10000 --parsable --requeue --dependency=singleton /home/baspring/projects/independent/krillion/10_quizlet/k_refresh.sbatch
