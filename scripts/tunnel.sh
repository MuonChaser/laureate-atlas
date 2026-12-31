#!/usr/bin/env bash
set -u
# Give the configured SSH host and optionally the SSH port.
: "${1:?usage: bash scripts/tunnel.sh SSH_HOST [PORT]}"
while true; do
  ssh -N -p "${2:-22}" -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=2 -o BatchMode=yes -o ConnectTimeout=10 -L 127.0.0.1:27070:127.0.0.1:27070 "$1"
  sleep 4
done
