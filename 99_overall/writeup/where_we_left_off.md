# Where we left off (2026-11-18)

Bryce's standing instruction (2026-11-13, restated 2026-11-18): the one continuing Krillion job is the daily single-player dive,
because the end of each daily dive shows a full answer key for its 7 prompts, high in value for little effort. Every other bot
stays stopped until Bryce says otherwise.

## What runs

- `10_quizlet/k_refresh.sbatch` (job name `krill_refresh`; it and the bank build and publish jobs it queues run on mit_preemptable alone at nice 10000, since Krillion is the lowest priority of all projects, 2026-11-18), hourly for 12 hours, then it queues its own successor
  (`--dependency=singleton --requeue`, absolute path). Each hour it runs `30_io/io_pull.py` (the day's answer sheet into
  `30_io/raw/daily/<date>.json`), `30_io/io_daily.py` (plays the day's dive once; `30_io/daily_played.tsv` records each day),
  `k_validate.py`, `k_browse.py`, and `k_publish.sh` (the public bank, https://bryceaspringfield.github.io/krillion-bank/).
- Played on every day from 2026-11-13 to 2026-11-18. The chain died on 2026-11-10 at a TIMEOUT, so Nov 11 and 12 have no answer
  sheet; the fix (absolute successor path, `--requeue`) went in on 2026-11-13 (commit 67ff0a1).

## Why mit_preemptable at nice 10000 (2026-11-18)

- Slurm starts the waiting job with the highest priority score first: higher is better. The score is the weighted sum of
  partition, QOS, fairshare, age, and job size, minus the job's nice value (0 by default; a user may set only positive values).
- Bryce's saas_pro jobs score 240,656 or 360,656 (all at nice 0); Krillion's nice 10000 subtracts 10,000, which puts its job
  behind every other job of his on the same cores. Nice changes only the queue order; a started job runs at full speed.
- The CentOS 7 partitions (sched_mit_sloan_batch, sched_mit_sloan_interactive) are emptier, but the dive plays in headless
  Chromium (Playwright), which does not start there, and their NFS client hangs.
- Check with `sprio -u $USER` (the NICE column) or `squeue -u $USER -o "%i %y"`.

## What is stopped

- `30_io/STOPPED` exists: every `30_io/*.sbatch` script (pools, scaler, fleet, minters, live writer, party bots, warp register)
  exits at start while it does. Delete the file to restart them, and only on Bryce's word.
- Puffer Party bots, the multiplayer fleet, the minters, and live.html's writer have not run since 2026-11-13.

## Standing rules

- Never buy a paid proxy. Never post Krillion to Quizlet. Never bypass krillion.io's paywall.
- The Mint runs Krillion work only on Bryce's say-so; phones only on MIT SECURE Wi-Fi.
- Everything stays private except the krillion-bank site.

## If we return

- Check `squeue -u $USER | grep krill_refresh` and the last line of `30_io/daily_played.tsv`; a gap means the chain stopped.
- The earlier goals (bots in 50% to 80% of rooms, the wrong-answer rates, live.html's header) are in the git log of 2026-11-12
  and 2026-11-13; restarting them means removing `30_io/STOPPED`.
