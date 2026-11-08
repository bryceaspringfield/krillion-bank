#!/bin/bash
# Copies files to the work laptop through the relay (port 2222).  Usage: work_put.sh REMOTE_DIR FILE...
K=$HOME/.ssh/cluster_to_laptop_ed25519; R=$1; shift
LP=$((23800 + RANDOM % 500))
ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts_relay -i $K -L $LP:localhost:2222 relay@35.211.178.178 &
TP=$!; trap 'kill $TP 2>/dev/null' EXIT
for i in $(seq 40); do (exec 3<>/dev/tcp/127.0.0.1/$LP) 2>/dev/null && break; sleep 0.5; done
scp -q -P $LP -i $K -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=$HOME/.ssh/known_hosts_laptop "$@" "sloanuser@localhost:$R/" < /dev/null
