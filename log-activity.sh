#!/bin/bash
# Usage: log-activity.sh "type" "description" ["status"] ['{"key":"val"}'] ["priority"]
# priority: milestone, important, routine (default)
TYPE="${1:-unknown}"
DESC="${2:-}"
STATUS="${3:-success}"
META="${4:-{}}"
PRIORITY="${5:-routine}"
curl -s -u jeka:sparkLife2026 -X POST http://localhost:8081/api/activity \
  -H "Content-Type: application/json" \
  -d "{\"type\":\"$TYPE\",\"description\":\"$DESC\",\"status\":\"$STATUS\",\"metadata\":$META,\"priority\":\"$PRIORITY\"}"
