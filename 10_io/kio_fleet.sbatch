#!/bin/bash
#SBATCH -J krill_fleet
#SBATCH -c 1 --mem=3G -t 03:00:00 --constraint=rocky8
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_fleet_%j.log
[ -e /home/baspring/projects/independent/krillion/10_io/STOPPED ] && [ "${KRILL_REFRESH_PARTY:-}" != 1 ] && { echo "$(date +%T) Krillion bots stopped (10_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
{
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac
cd /home/baspring/projects/independent/krillion/10_io
export HOURS=${HOURS:-2.85} SPOOL=/home/baspring/projects/independent/krillion/10_io/guest_spool; W=${TMPDIR:-/tmp}/kio_$SLURM_JOB_ID; mkdir -p -m 700 $SPOOL $W
P=$((41000 + RANDOM % 900)); TSD=$HOME/.claude/skills/efficiency/tailscale
export TS_SETSID=1
case "$EGRESS" in
  direct) PROXY= ;;
  wg:*) printf 'WGConfig = %s\n\n[Socks5]\nBindAddress = 127.0.0.1:%s\n' "${EGRESS#wg:}" $P > $W/wg.conf
        setsid $HOME/opt/warp/wireproxy -c $W/wg.conf > $W/wg.log 2>&1 & for i in 1 2 3 4; do ss -ltn 2>/dev/null | grep -q "127.0.0.1:$P " && break; sleep 1; done; PROXY=socks5h://127.0.0.1:$P ;;
  tsnc:*) source $TSD/ts_up.sh; Q=$((43000 + RANDOM % 900)); a=${EGRESS#tsnc:}; setsid ncat -lk 127.0.0.1 $Q -c "$TS nc ${a%:*} ${a##*:}" & for i in 1 2; do ss -ltn 2>/dev/null | grep -q "127.0.0.1:$Q " && break; sleep 1; done; PROXY=socks5h://127.0.0.1:$Q ;;
  exit:*) source $TSD/ts_up.sh; PROXY=socks5h://$TS_SOCKS
          for i in $(seq 12); do $TS set --exit-node=${EGRESS#exit:} 2>/dev/null; sleep 5; A=$(curl -s --max-time 15 --proxy $PROXY https://checkip.amazonaws.com)
            [ -n "$A" ] && [[ "$A" != 18.13.54.* ]] && { [ -z "${REQUIRE:-}" ] || [[ "$A" == $REQUIRE* ]]; } && break; done ;;
  gw:*) PROXY=$(awk -F'\t' -v n="${EGRESS#gw:}" '$1 == n && $6 == 1 {print $2; exit}' $HOME/.cache/wb_broker/egresses.d/*); [ -z "$PROXY" ] && { echo "gateway egress ${EGRESS#gw:} not listed or down"; exit 0; } ;;
  *) echo "unknown EGRESS $EGRESS"; exit 1 ;;
esac
PX="$(jobs -p) ${TS_PID:-}"; setsid bash -c "while kill -0 $$ 2>/dev/null; do sleep 2; done; kill $PX 2>/dev/null" </dev/null >/dev/null 2>&1 &
ADDR=$(curl -s --max-time 20 ${PROXY:+--proxy $PROXY} https://checkip.amazonaws.com); echo "$(date '+%F %T') egress $EGRESS proxy $(echo ${PROXY:-none} | sed "s|//[^@]*@|//|") address $ADDR"
if [ "$EGRESS" = direct ] && [ -n "${REQUIRE:-}" ] && [[ "$ADDR" != $REQUIRE* ]] && [ $(echo "${EXCL:-}" | tr ':' '\n' | grep -c .) -lt 12 ]; then
  EXCL=${EXCL:+$EXCL:}$(hostname -s)
  [[ "$REQUIRE" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] && PIN=$(python3 $HOME/.claude/skills/efficiency/egress.py ippin $REQUIRE --wall 03:00:00 2>/dev/null)
  if [ -n "$PIN" ]; then X=; else X="--exclude=${EXCL//:/,}"; fi
  export PIN EXCL; echo "$(hostname -s) is $ADDR; resubmitting with ${PIN:-$X}"
  sbatch --parsable $PIN ${PIN:+--comment=$REQUIRE} $X -t 03:00:00 -c 1 --mem=2049M --export=ALL,EGRESS=direct,REQUIRE=$REQUIRE,K=${K:-24},FIRST=${FIRST:-1001} -J $SLURM_JOB_NAME /home/baspring/projects/independent/krillion/10_io/kio_fleet.sbatch; exit 0; fi
if [ -n "${REQUIRE:-}" ] && [[ "$ADDR" != $REQUIRE* ]]; then echo "address $ADDR lacks $REQUIRE; stopping"; kill $(jobs -p) 2>/dev/null; [ -n "${TS_PID:-}" ] && { $TS logout >/dev/null 2>&1; kill $TS_PID; }; exit 0; fi
export PROXY ADDR
STOP=$(awk -v h=$HOURS 'BEGIN {print int(h * 3600) + 180}'); JEND=$(date -d "$(squeue -h -j "$SLURM_JOB_ID" -o %e 2>/dev/null)" +%s 2>/dev/null || echo 0)
LEFT=$((JEND - $(date +%s))); [ $LEFT -gt 3600 ] && M=420 || M=90; [ $((LEFT - M)) -gt 60 ] && [ $((LEFT - M)) -lt $STOP ] && STOP=$((LEFT - M))
timeout -k 100 $STOP /home/baspring/.conda/envs/followup/bin/python -u kio_light.py ${K:-24} ${FIRST:-1001} &
BOTPID=$!; trap 'kill -TERM $BOTPID 2>/dev/null' TERM
case "$EGRESS" in gw:*) ( while sleep 10; do N=$(awk -F'\t' -v n="${EGRESS#gw:}" '$1 == n && $6 == 1 {print $2; exit}' $HOME/.cache/wb_broker/egresses.d/* 2>/dev/null)
  [ -n "$N" ] && [ "$N" != "$PROXY" ] && { echo "$(date +%T) gateway egress ${EGRESS#gw:} moved; restarting"; kill -TERM $BOTPID 2>/dev/null; break; }; done ) & ;; esac
wait $BOTPID; wait $BOTPID 2>/dev/null
kill $(jobs -p) 2>/dev/null; [ -n "${TS_PID:-}" ] && { $TS logout >/dev/null 2>&1; kill $TS_PID; }
[ -n "${POOL:-}" ] && exit 0
if [ "$EGRESS" = direct ] && [[ "${REQUIRE:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  GW=$(awk -F'\t' -v a="$REQUIRE" '$3 == a && $6 == 1 {print $1}' $HOME/.cache/wb_broker/egresses.d/* 2>/dev/null | grep -vxFf <(sed 's/#.*//; s/[[:space:]]//g; /^$/d' scale_block.txt 2>/dev/null) | head -1)
  [ -n "$GW" ] && { EGRESS=gw:$GW; PIN=; export PIN; }
fi
if [ -n "${PIN:-}" ] && [[ "${REQUIRE:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then NEW=$(python3 $HOME/.claude/skills/efficiency/egress.py ippin $REQUIRE --wall 03:00:00 2>/dev/null); [ -n "$NEW" ] && PIN=$NEW; export PIN; fi
if [ -n "${PIN:-}" ]; then SUB="sbatch --parsable $PIN${REQUIRE:+ --comment=$REQUIRE}"; else SUB="bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue"; fi
for try in $(seq 20); do $SUB -t 03:00:00 -c 1 --mem=3G --export=ALL,EGRESS=$EGRESS,REQUIRE=${REQUIRE:-},K=${K:-24},FIRST=${FIRST:-1001} -J krill_fleet_${FIRST:-1001} --dependency=singleton /home/baspring/projects/independent/krillion/10_io/kio_fleet.sbatch && { python3 /home/baspring/.claude/skills/efficiency/backoff.py ok krill_fleet_sub; break; }; python3 /home/baspring/.claude/skills/efficiency/backoff.py wait krill_fleet_sub; done
}
exit
