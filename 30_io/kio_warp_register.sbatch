#!/bin/bash
#SBATCH -J krill_warp_reg
#SBATCH -c 1 --mem=1G -t 00:30:00
#SBATCH -o /home/baspring/projects/independent/krillion/99_overall/output/logs/kio_warp_register.log --open-mode=append
# Registers free Cloudflare WARP accounts for the fleet (one fleet job a profile, EGRESS=wg:<profile>): ~/.config/warp/krill/kNN/
# wgcf-profile.conf, mode 700, keys never printed; 15 s apart, and stops at the first refusal.
[ -e /home/baspring/projects/independent/krillion/30_io/STOPPED ] && { echo "$(date +%T) Krillion bots stopped (30_io/STOPPED, Bryce 2026-11-13)"; exit 0; }
D=$HOME/.config/warp/krill; W=$HOME/opt/warp/wgcf; N=${N:-40}
for i in $(seq -w 1 $N); do
  d=$D/k$i; [ -s $d/wgcf-profile.conf ] && continue
  mkdir -p -m 700 $d && cd $d || exit 1
  if $W register --accept-tos > reg.log 2>&1 && $W generate > gen.log 2>&1 && [ -s wgcf-profile.conf ]; then
    chmod 600 wgcf-account.toml wgcf-profile.conf; echo "$(date +%T) k$i ok"
  else echo "$(date +%T) k$i failed: $(grep -iv 'key\|token' reg.log | tail -1 | cut -c1-160)"; rm -rf $d; break; fi
  sleep 15
done
ls -d $D/k* 2>/dev/null | wc -l
