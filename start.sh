#!/bin/bash
cd "$(dirname "$0")"
mkdir -p data
# Kill existing
if [ -f data/server.pid ]; then
    kill $(cat data/server.pid) 2>/dev/null
    rm data/server.pid
fi
nohup python3 server.py > data/server.log 2>&1 &
echo $! > data/server.pid
echo "Mission Control started on :8081 (PID $!)"
