#!/usr/bin/env bash
set -u
state="$HOME/.ckne-lab"
mkdir -p "$state"
if python3 "$HOME/lab.py" prepare >"$state/setup.log" 2>&1; then
    touch "$state/ready"
else
    touch "$state/failed"
fi
