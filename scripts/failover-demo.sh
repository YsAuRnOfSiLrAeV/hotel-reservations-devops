#!/usr/bin/env bash
# Full failover demo in one command (run from the repo root in Git Bash):
#   bash scripts/failover-demo.sh
# 1. starts watch.sh in the background
# 2. drains the app node that runs the most reservation pods, then uncordons it
# 3. deletes one reservation pod
# 4. stops the watcher and prints the longest gap without a 200
set -u
NS=hotel
LOG="${1:-failover.log}"
: > "$LOG"

stamp() { echo; echo "=== $(date +%H:%M:%S) $*"; }

bash "$(dirname "$0")/watch.sh" "$LOG" > /dev/null &
WATCH_PID=$!
trap 'kill $WATCH_PID 2>/dev/null' EXIT

stamp "before: pods and nodes"
kubectl -n $NS get pods -l app=reservation -o wide
sleep 5

NODE=$(kubectl -n $NS get pods -l app=reservation -o jsonpath='{range .items[*]}{.spec.nodeName}{"\n"}{end}' \
  | sort | uniq -c | sort -rn | head -1 | awk '{print $2}')
stamp "draining $NODE (the app node with the most reservation pods)"
kubectl drain "$NODE" --ignore-daemonsets --delete-emptydir-data --timeout=180s

stamp "after drain: all reservation pods now on the other app node"
kubectl -n $NS get pods -l app=reservation -o wide
sleep 5

stamp "uncordon $NODE"
kubectl uncordon "$NODE"
sleep 3

POD=$(kubectl -n $NS get pods -l app=reservation -o jsonpath='{.items[0].metadata.name}')
stamp "deleting pod $POD"
kubectl -n $NS delete pod "$POD" --wait=false
kubectl -n $NS rollout status deploy/reservation --timeout=120s
sleep 5

stamp "after: pods"
kubectl -n $NS get pods -l app=reservation -o wide

kill $WATCH_PID 2>/dev/null
stamp "result from $LOG"
python "$(dirname "$0")/failover-gap.py" "$LOG"
