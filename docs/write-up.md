# Final project write-up: hotel-reservations-devops

Repository: https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops

Status at submission time: CI pipeline, Dockerfile and compose are done. Terraform, Kubernetes manifests, failover
demo and the runbook are in progress and will be added to the repository before the live demo.

## 1. Product

See [product-definition.md](product-definition.md).

Origin of the app: my own earlier project [reservation-middleware](https://github.com/YsAuRnOfSiLrAeV/reservation-middleware)
(January 2026). Only the application code was imported, in one commit. All DevOps files are new.

## Chosen track

Local track: a multi-node kind cluster on my laptop, created with Terraform.
Why: it is free, the high availability reasoning is the same (replicas spread across nodes, drain a node, traffic keeps
flowing), and there is nothing left running in the cloud to tear down or pay for.

## 2. Source control

- Branches and pull requests into main, small commits with messages that explain why.
- No secrets in the repository: `.env` is gitignored, only `.env.example` is committed.
- Reviewed PR with a line comment: (link to be added)

## 3. Containers

- One multi-stage `Dockerfile` with two targets, `reservation` and `audit`.
- Base `python:3.11-slim`, dependencies installed in a venv in a builder stage, runtime stage copies only the venv and
  `app/`, runs as non-root user uid 10001. No pip cache, no build tools, tests are not copied into the image.
- `.dockerignore` keeps git data, tests, docs, venvs and `.env` files out of the build context.
- `docker compose up -d --build` starts postgres, kafka (KRaft, no zookeeper), a one-shot migrate job and both services.
- Final image sizes: (to be added, `docker images` output)

## 4. CI pipeline

`.github/workflows/ci.yml` runs on every push and pull request:
1. `lint` - ruff (pip cache via setup-python).
2. `test` (needs lint) - pytest with a JUnit report, uploaded as an artifact with `if: always()` so it is kept even when
   tests fail.
3. `build` (needs test) - matrix over `reservation` and `audit`, Buildx with the GitHub Actions cache, push to GHCR only
   on main with tags `sha-<short sha>` and `latest`.

Evidence:
- Red run (unused import caught by lint): (screenshot + link)
- Green run that fixed it: (screenshot + link)
- Green run on main: (screenshot + link)

## 5. Infrastructure as Code

Planned: Terraform with the `tehcyx/kind` provider creates a kind cluster with 1 control plane, 1 data worker and
2 app workers. Evidence to add: `terraform apply`, second `terraform plan` with "No changes", `terraform destroy`.

## 6. Failover

Planned: reservation Deployment with 3 replicas spread over 2 app nodes, `kubectl drain` of one app node while a script
curls `/health` every 0.2 s. Evidence to add: recording and the longest gap from `failover.log`.

## Single points of failure (known)

- Single PostgreSQL instance.
- Single Kafka broker.
- The data node that runs both of them.
- The kind control plane (also the only entry point for the NodePort).
- My laptop itself: all kind nodes are containers on one Docker host.
- Terraform state only on my machine.
- Dual write: the API commits to the database and then publishes to Kafka. If Kafka is down the row is saved but the
  client gets 502 and the audit event is missing (no outbox pattern).

## 7. Kubernetes

Planned: Deployment, Service (NodePort), ConfigMap, Secret, liveness `/health`, readiness `/ready`, requests and limits,
StatefulSets with persistent volumes for Postgres and Kafka.

## 8. Operations and cost

Runbook and cost estimate: to be added (`RUNBOOK.md`).
