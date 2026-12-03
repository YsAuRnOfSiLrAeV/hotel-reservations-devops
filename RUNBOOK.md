# Runbook

Namespace: `hotel`. All commands run from the repository root in Git Bash.

## Deploy a new version

Every push to main builds `ghcr.io/ysaurnofsilraev/hotel-reservations-reservation:sha-<short sha>` and the same for
`audit`. A deploy means pointing the manifests at that tag.

1. Wait for the green CI run on main and note the short sha (7 characters), for example `dc5912b`.
2. Set both `newTag` values in `k8s/kustomization.yaml` to `sha-<short sha>`, commit it through a PR.
3. Apply:

   ```bash
   # Jobs are immutable. Finished ones are removed after 1 hour by ttlSecondsAfterFinished,
   # delete them by hand if they still exist, otherwise apply fails with "field is immutable".
   kubectl -n hotel delete job migrate kafka-topic --ignore-not-found
   kubectl apply -k k8s/
   kubectl -n hotel rollout status deploy/reservation
   kubectl -n hotel rollout status deploy/audit
   kubectl -n hotel wait --for=condition=complete job/migrate --timeout=300s
   ```

4. Check: `curl localhost:8080/ready` returns `{"status":"ready"}`.

The rollout replaces one pod at a time (`maxSurge: 1`, `maxUnavailable: 0`) and a new pod only gets traffic once
`/ready` passes. Old pods wait 5 s in `preStop` before they stop, so no requests are dropped.

## Roll back

```bash
kubectl -n hotel rollout undo deployment/reservation
kubectl -n hotel rollout undo deployment/audit      # only if audit was changed too
kubectl -n hotel rollout status deployment/reservation
kubectl -n hotel rollout history deployment/reservation
```

Then revert the `newTag` change in git, otherwise the next `kubectl apply -k` deploys the bad version again.

## When it stops working: first three checks

### 1. Pod status and events

```bash
kubectl -n hotel get pods -o wide
kubectl -n hotel get events --sort-by=.lastTimestamp | tail -20
kubectl -n hotel describe pod <pod>
```

- `Pending`: not enough CPU or memory on the app nodes, or a node is cordoned. Look at the events.
- `CrashLoopBackOff`: read `kubectl -n hotel logs <pod> --previous`.
- `ImagePullBackOff`: the tag does not exist in GHCR or the package is not public.
- `CreateContainerConfigError`: the Secret `app-secrets` is missing.

### 2. Readiness and PostgreSQL

```bash
curl -s localhost:8080/ready
kubectl -n hotel get pod postgres-0
kubectl -n hotel logs postgres-0 --tail=50
kubectl -n hotel exec postgres-0 -- sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

If `/ready` returns 503 on every pod, the Service has no endpoints and all requests fail: the database is the problem,
not the API. `/health` stays 200, so the pods are not restarted.

### 3. Kafka and the audit consumers

```bash
kubectl -n hotel get pod kafka-0
kubectl -n hotel logs kafka-0 --tail=50
kubectl -n hotel logs -l app=audit --tail=50
```

If Kafka is down, `POST /reservations` returns 502 within about 3 s (`KAFKA_MAX_BLOCK_MS`), but the reservation is
already saved in the database (known limitation, no outbox). Audit pods crash and restart until Kafka is back, then
continue from their committed offsets.

## Where the logs are

```bash
kubectl -n hotel logs deploy/reservation --tail=100      # one pod of the Deployment
kubectl -n hotel logs -l app=reservation --tail=100      # all reservation pods
kubectl -n hotel logs -l app=audit --tail=100
kubectl -n hotel logs -l app=reservation | grep '<correlation id>'
```

Logs are JSON lines on stdout. Every line of one request carries the same `correlation_id` (from the
`X-Correlation-Id` header or generated), and the audit service logs the same id, so one booking can be followed from
the API to the audit row.

## Other incidents seen while building this

- Docker Desktop ran out of disk while images were being pulled. Pods then failed with `exec ...: input/output error`
  because the image layers inside the kind nodes were corrupted. Fix: free disk space, `terraform destroy`,
  `terraform apply`, deploy again.
- After a drain and uncordon, Kubernetes does not move pods back. To spread them again:
  `kubectl -n hotel rollout restart deploy/reservation deploy/audit`.
