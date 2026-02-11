#!/bin/bash
cd "$(dirname "$0")"
if [ -f data/server.pid ]; then
    kill $(cat data/server.pid) 2>/dev/null
    rm data/server.pid
    echo "Mission Control stopped"
else
    echo "Not running"
fi
