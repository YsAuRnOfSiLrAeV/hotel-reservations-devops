# hotel-reservations-devops

Hotel reservation intake service put on a full DevOps pipeline: container images, CI on GitHub Actions, a kind
cluster created with Terraform, Kubernetes manifests, a failover demo and operations docs.

The application code comes from my earlier project
[reservation-middleware](https://github.com/YsAuRnOfSiLrAeV/reservation-middleware) (January 2026). All DevOps work in
this repository (Dockerfile, compose, CI workflow, Terraform, Kubernetes manifests, scripts, docs) is new.

- CI: https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/actions
- Product definition: [docs/product-definition.md](docs/product-definition.md)
- Write-up with all evidence: [docs/write-up.md](docs/write-up.md)
- Runbook: [RUNBOOK.md](RUNBOOK.md)

## What it does

- `POST /reservations` - a booking channel sends a reservation. It is saved in PostgreSQL and an event is published to
  Kafka.
- `GET /reservations/{id}` - reception looks up a booking.
- The audit service consumes every event from Kafka and writes an audit row to PostgreSQL.
- `GET /health` (liveness, no dependencies) and `GET /ready` (readiness, checks the database).
- Logs are JSON on stdout, every line carries a `correlation_id` (header `X-Correlation-Id`).

## Architecture

```mermaid
flowchart LR
    client["Booking channels<br/>and reception"] -->|"HTTP localhost:8080"| cp

    subgraph laptop["My laptop: Docker Desktop"]
        subgraph kind["kind cluster 'hotel' (created by Terraform)"]
            cp["control-plane node<br/>host 8080 -> NodePort 30080"]
            svc{{"Service reservation<br/>NodePort 30080"}}
            cp --> svc

            subgraph app["app nodes (tier=app): worker2, worker3"]
                r1["reservation pod"]
                r2["reservation pod"]
                r3["reservation pod"]
                a1["audit pod"]
                a2["audit pod"]
            end

            subgraph data["data node (tier=data): worker"]
                pg[("PostgreSQL<br/>StatefulSet + 1Gi PVC")]
                kf[("Kafka KRaft<br/>StatefulSet + 1Gi PVC")]
            end

            svc --> r1 & r2 & r3
            r1 & r2 & r3 -->|"save reservation"| pg
            r1 & r2 & r3 -->|"publish event"| kf
            kf -->|"consumer group,<br/>2 partitions"| a1 & a2
            a1 & a2 -->|"write audit row"| pg
        end
    end

    subgraph gh["GitHub"]
        ci["Actions: lint -> test -> build"] -->|"push on main"| ghcr["GHCR images<br/>tag sha-commit"]
    end
    ghcr -->|"image pull"| app
```

Same picture in words: 3 reservation replicas and 2 audit consumers run on two app nodes. PostgreSQL and Kafka run as
single replicas on a separate data node. The control-plane node maps `localhost:8080` to the NodePort of the
reservation Service.

## Repository layout

| Path | What |
|---|---|
| `app/` | Application code and tests (imported from the earlier project, small changes listed in the write-up) |
| `Dockerfile`, `.dockerignore` | Multi-stage image with targets `reservation` and `audit` |
| `docker-compose.yml`, `.env.example` | Local stack with one command |
| `.github/workflows/ci.yml` | lint -> test (JUnit artifact) -> build and push images to GHCR on main |
| `terraform/` | kind cluster: 1 control plane, 1 data worker, 2 app workers |
| `k8s/` | Kustomize manifests for namespace `hotel` |
| `scripts/` | Failover watcher, gap calculator, one-command failover demo |
| `evidence/` | Terminal output captured for the write-up |
| `docs/` | Product definition and write-up |

## Prerequisites

Tested on Windows 10 with Git Bash. Linux and macOS work the same way.

- Docker Desktop (about 8 GB of memory for the kind cluster)
- kind, kubectl, terraform. On Windows with scoop: `scoop install kind kubectl terraform`
- Python 3.11 only if you want to run the tests locally

## Run locally with Docker Compose

```bash
cp .env.example .env          # then change both passwords in .env
docker compose up -d --build  # postgres, kafka, kafka-init, migrate, reservation, 2x audit

curl localhost:8000/health
curl -X POST localhost:8000/reservations -H 'Content-Type: application/json' -d '{
  "reservation_id": "demo-1", "room": "204",
  "start_time": "2026-12-20T14:00:00Z", "end_time": "2026-12-22T11:00:00Z",
  "guest": {"first_name": "Test", "last_name": "Guest", "email": "guest@example.com"},
  "source": "web", "created_at": "2026-12-03T10:00:00Z"}'
curl localhost:8000/reservations/demo-1

docker compose down -v        # stop and delete the data volume
```

## Run on the kind cluster

```bash
# 1. Cluster (about 1 minute)
cd terraform && terraform init && terraform apply && cd ..

# 2. Secret from a gitignored file (see k8s/secret.example.yaml for the keys)
cat > .env.k8s <<'EOF'
DB_USER=reservations
DB_PASSWORD=pick-a-password
POSTGRES_USER=reservations
POSTGRES_PASSWORD=pick-a-password
EOF
kubectl apply -f k8s/namespace.yaml
kubectl -n hotel create secret generic app-secrets --from-env-file=.env.k8s

# 3. Everything else
kubectl apply -k k8s/
kubectl -n hotel wait --for=condition=complete job/migrate job/kafka-topic --timeout=300s
kubectl -n hotel rollout status deploy/reservation
kubectl get nodes,pods,svc -n hotel -o wide

# 4. Use it through localhost:8080
curl localhost:8080/health
curl localhost:8080/ready
```

Images come from GHCR (`ghcr.io/ysaurnofsilraev/hotel-reservations-*`, public). The tag that is deployed is set in
`k8s/kustomization.yaml`.

## Failover demo

```bash
bash scripts/failover-demo.sh
```

It polls `/health` in the background, drains the app node with the most reservation pods, uncordons it, deletes one
pod and prints the number of failed requests and the longest gap. Results are in [docs/write-up.md](docs/write-up.md).

## Teardown

```bash
cd terraform && terraform destroy
```

This deletes the whole cluster including the volumes. Nothing runs in the cloud.

## Known limitations

See the "Single points of failure" section of the [write-up](docs/write-up.md). The short version: PostgreSQL and
Kafka are single replicas on one node, the API writes to the database and to Kafka without an outbox, and everything
runs on one laptop.
