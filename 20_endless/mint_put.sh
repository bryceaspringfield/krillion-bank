#!/bin/bash
# Copies files to the Mint's ~/krillion through the relay (port 2223). Usage: mint_put.sh FILE [FILE ...]
K=$HOME/.ssh/cluster_to_laptop_ed25519
O="-o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=$HOME/.ssh/known_hosts_laptop -o ConnectTimeout=20"
LP=$((23300 + RANDOM % 500))
ssh -N -o BatchMode=yes -o ExitOnForwardFailure=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts_relay -i $K -L $LP:localhost:2223 relay@35.211.178.178 &
TP=$!; trap 'kill $TP 2>/dev/null' EXIT
for i in $(seq 40); do (exec 3<>/dev/tcp/127.0.0.1/$LP) 2>/dev/null && break; sleep 0.5; done
ssh -p $LP -i $K $O user@localhost 'mkdir -p ~/krillion' < /dev/null
scp -q -P $LP -i $K $O "$@" user@localhost:krillion/ < /dev/null && echo copied "$@"
