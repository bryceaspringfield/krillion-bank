#!/bin/bash
#SBATCH -J krill_fleet
#SBATCH -c 1 --mem=3G -t 03:00:00 --constraint=rocky8
# 3G: 30 bots peaked at 1.7 to 2.1 GB on 2G (six of twelve runs at the cap, 2026-11-11 and 12), and krill_fleet_24201 died of memory 36 s in
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_fleet_%j.log
# One egress's share of the light Puffer Party fleet: K light bots (kio_light.py, numbers FIRST on) through EGRESS, taking guests
# from the shared spool that kio_mint.sbatch fills on a cluster address (Turnstile fails behind VPN addresses; guests work anywhere), the bots ramping up on the AR(1) path of kio_light.py (about 38 minutes to 95% of K).
#   EGRESS=direct                    this node's own address (pick the node, and so the address, with -p and -w)
#   EGRESS=wg:<WireGuard config>     a Proton or WARP config through wireproxy, e.g. wg:$HOME/.config/proton_wg/saas5.conf
#   EGRESS=tsnc:<address>:<port>     a SOCKS proxy on a Tailscale device (oci-1's chains, the iPhone), bridged by tailscale nc
#   EGRESS=exit:<address>            a Tailscale exit node (the Pixel, the Oracle VMs)
#   EGRESS=gw:<name>                 an HTTP proxy of the egress gateway, by its name (e.g. laptop_proton1, nat_orcd-dtn001)
#   REQUIRE=<address prefix>         stop unless the egress address starts with it (18.29. for the phones)
# the daily-dive job's controller (refresh_party.py, Bryce 2026-11-23) alone runs groups while STOPPED exists
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && [ "${KRILL_REFRESH_PARTY:-}" != 1 ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
{ # 5 minutes before the 3-hour limit the job submits its successor with the same EGRESS, K, and FIRST. 
[ -n "${SLURM_JOB_ID:-}" ] && case "${SLURM_JOB_NAME:-}" in kio_*|krillion_*) n=${SLURM_JOB_NAME#kio_}; n=${n#krillion_io_}; n=${n#krillion_}; SLURM_JOB_NAME=krill_$n; scontrol update JobId=$SLURM_JOB_ID JobName=$SLURM_JOB_NAME;; esac  # a successor an older copy named kio_* or krillion_* takes its krill_* name
cd /home/baspring/projects/independent/krillion/30_io
export HOURS=${HOURS:-2.85} SPOOL=/home/baspring/projects/independent/krillion/30_io/guest_spool; W=${TMPDIR:-/tmp}/kio_$SLURM_JOB_ID; mkdir -p -m 700 $SPOOL $W
P=$((41000 + RANDOM % 900)); TSD=$HOME/.claude/skills/efficiency/tailscale
# the proxies run in sessions of their own: the pool stops a group by signalling its process group, which killed wireproxy, ncat, or
# tailscaled at once, and the bots draining their games lost every socket and could not leave their seats (2026-11-09 22:09 ET: design
# in UUGF, 'Failed to connect ... over proxy 127.0.0.1', kicked for idling); the watchdog below stops them once this shell ends
export TS_SETSID=1
case "$EGRESS" in
  direct) PROXY= ;;
  wg:*) printf 'WGConfig = %s\n\n[Socks5]\nBindAddress = 127.0.0.1:%s\n' "${EGRESS#wg:}" $P > $W/wg.conf
        setsid $HOME/opt/warp/wireproxy -c $W/wg.conf > $W/wg.log 2>&1 & sleep 4; PROXY=socks5h://127.0.0.1:$P ;;
  # ts_up.sh sets its own P (tailscaled's SOCKS port), so the bridge's port is chosen after it
  tsnc:*) source $TSD/ts_up.sh; Q=$((43000 + RANDOM % 900)); a=${EGRESS#tsnc:}; setsid ncat -lk 127.0.0.1 $Q -c "$TS nc ${a%:*} ${a##*:}" & sleep 2; PROXY=socks5h://127.0.0.1:$Q ;;
  # the exit route can take over a minute when a pool starts many tailscaled at once (2026-11-09: two Pixel groups got the node's own
  # address 5 s after set --exit-node), so the address is asked up to 12 times, 5 s apart, until it is the exit node's
  exit:*) source $TSD/ts_up.sh; PROXY=socks5h://$TS_SOCKS
          for i in $(seq 12); do $TS set --exit-node=${EGRESS#exit:} 2>/dev/null; sleep 5; A=$(curl -s --max-time 15 --proxy $PROXY https://checkip.amazonaws.com)
            [ -n "$A" ] && [[ "$A" != 18.13.54.* ]] && { [ -z "${REQUIRE:-}" ] || [[ "$A" == $REQUIRE* ]]; } && break; done ;;
  # an HTTP proxy the egress gateway lists by name (~/.cache/wb_broker/egresses.d/*: name, URL, address, kind, time, ok), read here so its password stays out of the job's command line
  gw:*) PROXY=$(awk -F'\t' -v n="${EGRESS#gw:}" '$1 == n && $6 == 1 {print $2; exit}' $HOME/.cache/wb_broker/egresses.d/*); [ -z "$PROXY" ] && { echo "gateway egress ${EGRESS#gw:} not listed or down"; exit 0; } ;;
  *) echo "unknown EGRESS $EGRESS"; exit 1 ;;
esac
PX="$(jobs -p) ${TS_PID:-}"; setsid bash -c "while kill -0 $$ 2>/dev/null; do sleep 2; done; kill $PX 2>/dev/null" </dev/null >/dev/null 2>&1 &
ADDR=$(curl -s --max-time 20 ${PROXY:+--proxy $PROXY} https://checkip.amazonaws.com); echo "$(date '+%F %T') egress $EGRESS proxy $(echo ${PROXY:-none} | sed "s|//[^@]*@|//|") address $ADDR"
# a phone egress (REQUIRE=18.29.) runs only while the phone is on MIT SECURE, never over its cellular data; a job finding another address stops and submits no successor
# a direct job on a node with another address resubmits itself pinned to every healthy node of the REQUIRE address in egress_map.csv (PIN, kept
# by successors); with no mapped node it excludes the nodes tried (EXCL, colon-joined since --export splits on commas; 12 tries)
if [ "$EGRESS" = direct ] && [ -n "${REQUIRE:-}" ] && [[ "$ADDR" != $REQUIRE* ]] && [ $(echo "${EXCL:-}" | tr ':' '\n' | grep -c .) -lt 12 ]; then
  EXCL=${EXCL:+$EXCL:}$(hostname -s)
  [[ "$REQUIRE" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] && PIN=$(python3 $HOME/.claude/skills/efficiency/egress.py ippin $REQUIRE --wall 03:00:00 2>/dev/null)
  if [ -n "$PIN" ]; then X=; else X="--exclude=${EXCL//:/,}"; fi
  export PIN EXCL; echo "$(hostname -s) is $ADDR; resubmitting with ${PIN:-$X}"
  sbatch --parsable $PIN ${PIN:+--comment=$REQUIRE} $X -t 03:00:00 -c 1 --mem=2049M --export=ALL,EGRESS=direct,REQUIRE=$REQUIRE,K=${K:-24},FIRST=${FIRST:-1001} -J $SLURM_JOB_NAME /home/baspring/projects/independent/krillion/30_io/kio_fleet.sbatch; exit 0; fi
if [ -n "${REQUIRE:-}" ] && [[ "$ADDR" != $REQUIRE* ]]; then echo "address $ADDR lacks $REQUIRE; stopping"; kill $(jobs -p) 2>/dev/null; [ -n "${TS_PID:-}" ] && { $TS logout >/dev/null 2>&1; kill $TS_PID; }; exit 0; fi
export PROXY ADDR
# a hard stop 7 minutes before the limit, since a bot hung past HOURS let Slurm kill the job before it named its successor (saas5 and saas9, Nov 8)
# Slurm signals a cancelled or timed-out job's shell, which passes nothing to a foreground child, so the bots run in the background and
# the shell forwards SIGTERM: the bots then leave their seats (kio_light.py), where a cancel had left them in their rooms (2026-11-09)
# the stop also falls before the job's own limit (7 minutes before, 90 s for a job under an hour), since a 12-minute test with
# HOURS=0.15 got HOURS plus 180 s, exactly its limit, and Slurm killed it (krill_fleet_19901, 2026-11-09)
STOP=$(awk -v h=$HOURS 'BEGIN {print int(h * 3600) + 180}'); JEND=$(date -d "$(squeue -h -j "$SLURM_JOB_ID" -o %e 2>/dev/null)" +%s 2>/dev/null || echo 0)
LEFT=$((JEND - $(date +%s))); [ $LEFT -gt 3600 ] && M=420 || M=90; [ $((LEFT - M)) -gt 60 ] && [ $((LEFT - M)) -lt $STOP ] && STOP=$((LEFT - M))
# timeout's kill comes 100 s after any SIGTERM it passes on, forwarded ones included: at 30 s it killed a group still draining for new
# code before its bots left their seats (2026-11-09 21:49 ET: Owen in VGRS, kicked for idling); the pool's own kill comes at 90 s
timeout -k 100 $STOP /home/baspring/.conda/envs/followup/bin/python -u kio_light.py ${K:-24} ${FIRST:-1001} &
BOTPID=$!; trap 'kill -TERM $BOTPID 2>/dev/null' TERM
# a gateway group restarts when the gateway lists its egress at another URL: the gateway job restarted on another node and 7 groups kept
# the old proxy, every connection refused (2026-11-09 17:30-17:47 ET)
case "$EGRESS" in gw:*) ( while sleep 60; do N=$(awk -F'\t' -v n="${EGRESS#gw:}" '$1 == n && $6 == 1 {print $2; exit}' $HOME/.cache/wb_broker/egresses.d/* 2>/dev/null)
  [ -n "$N" ] && [ "$N" != "$PROXY" ] && { echo "$(date +%T) gateway egress ${EGRESS#gw:} moved; restarting"; kill -TERM $BOTPID 2>/dev/null; break; }; done ) & ;; esac
wait $BOTPID; wait $BOTPID 2>/dev/null
kill $(jobs -p) 2>/dev/null; [ -n "${TS_PID:-}" ] && { $TS logout >/dev/null 2>&1; kill $TS_PID; }
# in a pool job (kio_pool.py, POOL=1) the pool restarts the group, so no successor is submitted
[ -n "${POOL:-}" ] && exit 0
# a direct job's successor takes its address through the egress gateway's relay on that address, which holds a node of it already, and
# goes to every partition autosub admits: 18.13.54.83's nodes are all in mit_normal, where the pinned successor krill_fleet_24201 waited
# over an hour (2026-11-12)
if [ "$EGRESS" = direct ] && [[ "${REQUIRE:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  GW=$(awk -F'\t' -v a="$REQUIRE" '$3 == a && $6 == 1 {print $1}' $HOME/.cache/wb_broker/egresses.d/* 2>/dev/null | grep -vxFf <(sed 's/#.*//; s/[[:space:]]//g; /^$/d' scale_block.txt 2>/dev/null) | head -1)
  [ -n "$GW" ] && { EGRESS=gw:$GW; PIN=; export PIN; }
fi
# PIN (e.g. "-p mit_data_transfer -w dtn001"; passed in the environment, since a pin holds commas) keeps a direct job's successor on the same node, and so the same cluster address
# the pin is recomputed for the address at each resubmit, since an inherited one-node pin (-w node3312) waited 90 min for its node (Nov 9)
if [ -n "${PIN:-}" ] && [[ "${REQUIRE:-}" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then NEW=$(python3 $HOME/.claude/skills/efficiency/egress.py ippin $REQUIRE --wall 03:00:00 2>/dev/null); [ -n "$NEW" ] && PIN=$NEW; export PIN; fi
# the address in --comment marks the job pinned, since saas_pro 0000_62 otherwise widens a pending job past 2 minutes onto partitions of other addresses (Nov 9)
if [ -n "${PIN:-}" ]; then SUB="sbatch --parsable $PIN${REQUIRE:+ --comment=$REQUIRE}"; else SUB="bash /home/baspring/.claude/skills/efficiency/autosub.sh --parsable --requeue"; fi
# retried for 20 minutes while the per-user submit cap refuses it (dtn001 and dtn002 chains ended on QOSMaxSubmitJobPerUserLimit, Nov 8)
for try in $(seq 20); do $SUB -t 03:00:00 -c 1 --mem=3G --export=ALL,EGRESS=$EGRESS,REQUIRE=${REQUIRE:-},K=${K:-24},FIRST=${FIRST:-1001} -J krill_fleet_${FIRST:-1001} --dependency=singleton /home/baspring/projects/independent/krillion/30_io/kio_fleet.sbatch && break; sleep 60; done
# the body is one { } group, which bash reads whole before running it: a running copy reads a plain script from its byte offset, so an
# edit above the wait made 74 pool groups rerun the bots after SIGTERM with their wireproxy or tailscaled dead (2026-11-09 16:42-17:15 ET)
}
exit
