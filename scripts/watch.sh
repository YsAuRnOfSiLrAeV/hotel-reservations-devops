#!/usr/bin/env bash
# Polls the service every 0.2 s and prints "timestamp HTTP-code".
# Each line is also appended to failover.log (or the file given as $1).
# Code 000 means no HTTP answer at all (connection refused or timeout).
URL="${URL:-http://localhost:8080/health}"
LOG="${1:-failover.log}"

while true; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 1 "$URL")
  line="$(date +%H:%M:%S.%3N) $code"
  echo "$line"
  echo "$line" >> "$LOG"
  sleep 0.2
done
