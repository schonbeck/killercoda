#!/usr/bin/env bash
state="$HOME/.ckne-lab"
printf 'Preparing the CKNE lab.\n'
for ((attempt=0; attempt<480; attempt++)); do
    if [[ -f "$state/ready" ]]; then
        printf 'CKNE lab ready.\n'
        exit 0
    fi
    if [[ -f "$state/failed" ]]; then
        printf 'Setup failed. See %s/setup.log\n' "$state"
        tail -n 20 "$state/setup.log"
        exit 1
    fi
    sleep 2
done
printf 'Setup is still running. See %s/setup.log\n' "$state"
exit 1
