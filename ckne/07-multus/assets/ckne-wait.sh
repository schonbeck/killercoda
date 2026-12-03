#!/usr/bin/env bash
state="$HOME/.ckne-lab"
start=$SECONDS
frames='|/-\'
frame=0
previous=''

while (( SECONDS - start < 960 )); do
    if [[ -f "$state/ready" ]]; then
        if [[ -t 1 ]]; then printf '\r\033[K'; fi
        printf 'CKNE lab ready.\n'
        exit 0
    fi
    if [[ -f "$state/failed" ]]; then
        if [[ -t 1 ]]; then printf '\r\033[K'; fi
        printf 'Setup failed. See %s/setup.log\n' "$state"
        tail -n 20 "$state/setup.log"
        exit 1
    fi
    stage='Waiting for setup to start'
    if [[ -s "$state/progress" ]]; then
        IFS= read -r stage < "$state/progress"
    fi
    elapsed=$((SECONDS - start))
    if [[ -t 1 ]]; then
        printf '\r\033[K%s Preparing the CKNE lab [%02d:%02d] %s' "${frames:frame:1}" \
            "$((elapsed / 60))" "$((elapsed % 60))" "$stage"
        frame=$(((frame + 1) % ${#frames}))
    elif [[ "$stage" != "$previous" ]]; then
        printf 'Preparing the CKNE lab [%02d:%02d] %s\n' "$((elapsed / 60))" "$((elapsed % 60))" "$stage"
        previous=$stage
    fi
    sleep 0.25
done
if [[ -t 1 ]]; then printf '\r\033[K'; fi
printf 'Setup is still running after 16 minutes. See %s/setup.log\n' "$state"
exit 1
