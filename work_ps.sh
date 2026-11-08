#!/bin/bash
# Runs one PowerShell command on the work laptop through the relay (port 2222); prints its output.  TIMEOUT=seconds (300 default)
K=$HOME/.ssh/cluster_to_laptop_ed25519
LP=$((23300 + RANDOM % 500))
ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts_relay -i $K -L $LP:localhost:2222 relay@35.211.178.178 &
TP=$!; trap 'kill $TP 2>/dev/null' EXIT
for i in $(seq 40); do (exec 3<>/dev/tcp/127.0.0.1/$LP) 2>/dev/null && break; sleep 0.5; done
LAPTOP_SSH_PORT=$LP bash $HOME/.claude/skills/efficiency/laptop_ps.sh "$@"
