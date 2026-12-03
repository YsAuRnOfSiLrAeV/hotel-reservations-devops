# Final project write-up: hotel-reservations-devops

- Repository: https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops
- Green CI run on main: https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/actions/runs/46998926473
- Track: **local** (kind cluster on my laptop, created with Terraform)

All terminal output quoted below is stored unchanged in [`evidence/`](../evidence). PNG copies of the same output
are in [`evidence/img/`](../evidence/img).

## 1. Product

See [product-definition.md](product-definition.md): hotel reservation intake for a hotel group. Booking channels create
reservations, reception looks them up, and every reservation event is audited asynchronously. One hour of downtime
means lost or double-booked rooms, channels retrying and failing, reception working by hand and no audit trail for
disputes. That is the reason for the replicas, probes and the failover test below.

**Origin of the application.** The code is my own earlier project
[reservation-middleware](https://github.com/YsAuRnOfSiLrAeV/reservation-middleware) (January 2026), built outside this
course. It was imported in one commit. Everything DevOps (Dockerfile, compose, CI, Terraform, manifests, scripts,
docs) was written new for this project.

Application changes made during the project (all small, each in its own commit):

| Change | Why |
|---|---|
| `GET /reservations/{id}` | Second operation from the product definition, and a read path for smoke tests |
| `GET /ready` (DB `SELECT 1`, 503 on failure) | Readiness probe. `/health` stays a pure liveness check |
| `KAFKA_MAX_BLOCK_MS` (default 3 s) | With Kafka down a POST hung for 60 s, now it fails after 3 s |
| Fix in `python -m app.common.db` | Bug found in the compose smoke test: it exited 0 but created no tables, because under `-m` the models registered on a different `Base` object |

## Chosen track and why

Local track: a 4-node kind cluster on my laptop, defined in Terraform.

- It is free, and there is nothing left running in the cloud that I could forget to tear down.
- The availability reasoning is the same as in the cloud: several replicas spread over nodes, a node is taken away, the
  Service keeps answering.
- The cost section below shows what the same design would cost on AWS.

## 2. Source control

- Branches per topic (`ci/pipeline`, `feat/ops-endpoints`, `infra/terraform`, `fix/compose-kafka-topic`,
  `k8s/manifests`, `docs/operations`), merged into main with merge commits.
- Commit messages say why, for example "Fix schema creation when run as python -m app.common.db" or "Drain connections
  before a reservation pod stops".
- **Reviewed PR:** [PR #3](https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/pull/3). A review comment on
  line 43 of `docker-compose.yml` pointed out that the partition count was a magic number tied to the number of audit
  replicas. The follow-up commit `c2d06ea` moved it to `KAFKA_TOPIC_PARTITIONS` in `.env`, the thread was answered,
  then the PR was merged. The same change was later carried over to the Kubernetes ConfigMap.
- **No secrets in the repository.** `.env`, `.env.k8s`, `*.tfstate` and `*.tfvars` are gitignored, only `.env.example`
  and `k8s/secret.example.yaml` with placeholder values are committed. I checked the whole history: no env file or
  state file was ever committed, and the real passwords do not appear in any commit. Nothing had to be rotated.

## 3. Containers

One [`Dockerfile`](../Dockerfile) with two final targets, `reservation` and `audit`:

- **Base `python:3.11-slim`.** Debian slim, not Alpine: `psycopg[binary]` ships manylinux wheels that do not work on
  musl, so Alpine would need a compiler and build headers, which makes the image bigger and the build slower.
- **Multi-stage.** A builder stage installs `requirements.txt` into a venv at `/opt/venv` with `--no-cache-dir`. The
  runtime stage copies only the venv and `app/`. No pip cache and no build leftovers.
- **Non-root.** User uid 10001. In Kubernetes also `runAsNonRoot`, `readOnlyRootFilesystem`, all capabilities dropped.
- **`.dockerignore`** keeps `.git`, tests (`app/tests`), docs, Terraform, manifests, venvs, caches and every `.env*`
  file out of the build context.
- **Config from environment variables only** (`app/common/config.py`), nothing baked into the image.

Image size ([evidence/docker-images.txt](../evidence/docker-images.txt)):

```
REPOSITORY                   TAG         SIZE
naive-single-stage           latest      1.78GB
final-reservation            latest      337MB
final-audit                  latest      337MB
```

**337 MB** per image, compared with **1.78 GB** for a naive single-stage build on the full `python:3.11` image
(`COPY . .` and `pip install` with cache), about 5.3 times smaller. Both targets share the same layers, so the second
image costs almost nothing extra. The naive image was built only for this comparison and then deleted.

[`docker-compose.yml`](../docker-compose.yml) starts the whole stack with `docker compose up -d --build`: postgres
(healthcheck `pg_isready`), kafka (KRaft, no ZooKeeper, healthcheck with `kafka-broker-api-versions.sh`), `kafka-init`
(creates the topic), `migrate` (creates the tables), `reservation` on port 8000 and 2 `audit` consumers. Services start
only when what they depend on is healthy or has completed.

Smoke test in compose: POST returned 201, GET returned 200, and a row with the same correlation id appeared in
`reservation_audit` within seconds.

Second bug found in the compose test: on a fresh stack the audit consumer subscribed before the first POST created the
topic and did not see any event for up to 5 minutes (consumer metadata refresh). Fixed by creating the topic up front
(`kafka-init` in compose, `kafka-topic` Job in Kubernetes).

## 4. CI pipeline

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs on every push and every pull request:

1. `lint`: ruff. `setup-python` with pip cache.
2. `test` (needs lint): pytest with `--junitxml=reports/junit.xml`, uploaded with `actions/upload-artifact` and
   `if: always()`, so the report is kept when tests fail.
3. `build` (needs test): matrix over `reservation` and `audit`, Buildx with the GitHub Actions cache
   (`type=gha`, one scope per target). On pushes to main it logs in to GHCR with `GITHUB_TOKEN` and pushes
   `sha-<short sha>` and `latest`. On branches and PRs it only builds.

`permissions` is limited to `contents: read` and `packages: write`.

**Red runs and the fix** ([evidence/ci-runs-and-prs.txt](../evidence/ci-runs-and-prs.txt)):

| Run | Result | What happened |
|---|---|---|
| [46974581751](https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/actions/runs/46974581751) | failure | Unused import added on purpose, `lint` failed, `test` and `build` never ran |
| [46974991860](https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/actions/runs/46974991860) | failure | Lint fixed, but `test` failed with `ModuleNotFoundError: app`: the bare `pytest` entry point does not put the repo root on `sys.path`. A real bug in my workflow, not staged |
| [46976291812](https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/actions/runs/46976291812) | success | Fixed by running `python -m pytest` |
| [46998926473](https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/actions/runs/46998926473) | success | Green run on **main**, images pushed to GHCR |

Screenshots of the red and green runs: _(browser screenshots to insert here)_

The deployed images are exactly the ones CI pushed: `k8s/kustomization.yaml` pins
`ghcr.io/ysaurnofsilraev/hotel-reservations-*:sha-dc5912b`, built by the run on main above.

## 5. Infrastructure as Code

[`terraform/`](../terraform) uses the `tehcyx/kind` provider `~> 0.13` (0.13.0 is the latest on the registry):

- `kind_cluster` with `wait_for_ready = true` and 4 nodes: a control plane with `extra_port_mappings`
  (container 30080 to `127.0.0.1:${var.host_port}`, default 8080), one worker labelled `tier=data`, two workers labelled
  `tier=app`.
- Variables: `cluster_name`, `node_image`, `host_port`, `kubeconfig_path`. Outputs: `context_name`, `endpoint`,
  `kubeconfig_path`.
- No credentials in the code (the provider talks to the local Docker engine). `.terraform/`, state and tfvars are
  gitignored, `.terraform.lock.hcl` is committed.

What Terraform does not manage: the Kubernetes objects. They are applied with `kubectl apply -k` from the committed
manifests, reviewed through PRs like the rest of the code.

Evidence:

- `terraform apply`: [evidence/terraform-apply.txt](../evidence/terraform-apply.txt)

  ```
  kind_cluster.this: Creation complete after 59s [id=hotel-]
  Apply complete! Resources: 1 added, 0 changed, 0 destroyed.
  Outputs:
  context_name = "kind-hotel"
  ```

- Second `terraform plan`, idempotency proof: [evidence/terraform-plan-no-changes.txt](../evidence/terraform-plan-no-changes.txt)

  ```
  No changes. Your infrastructure matches the configuration.
  ```

- `terraform destroy`: [evidence/terraform-destroy.txt](../evidence/terraform-destroy.txt)

  ```
  kind_cluster.this: Destruction complete after 6s
  Destroy complete! Resources: 1 destroyed.
  ```

  After the destroy the cluster was created again with `terraform apply` and the app was redeployed for the demo.

## 6. Surviving the loss of a backend

Setup: 3 reservation replicas on the 2 app nodes (topology spread on `kubernetes.io/hostname`), PodDisruptionBudget
`minAvailable: 2`, readiness on `/ready`, `preStop` sleep of 5 s.

Test, one command: [`scripts/failover-demo.sh`](../scripts/failover-demo.sh). `scripts/watch.sh` polls
`localhost:8080/health` in the background. The script drains the app node with the most reservation pods
(`kubectl drain --ignore-daemonsets --delete-emptydir-data`), uncordons it, then deletes one reservation pod.
[`scripts/failover-gap.py`](../scripts/failover-gap.py) computes the result from the log.

Result ([evidence/failover-demo-output.txt](../evidence/failover-demo-output.txt),
[evidence/failover.log](../evidence/failover.log)):

```
=== 01:03:20 draining hotel-worker3 (the app node with the most reservation pods)
pod/reservation-d665874cf-vr8tx evicted
pod/reservation-d665874cf-bx6fv evicted
node/hotel-worker3 drained
=== 01:04:03 deleting pod reservation-d665874cf-8ttd7
requests: 90, HTTP 200: 90, failed: 0
check interval: avg 0.75 s, max 0.99 s, covering 67 s
availability: 100.00 %
```

- **No failed request** during the drain and the pod deletion, so the longest gap without a 200 is the normal interval
  between two checks, at most 0.99 s.
- Honest limit of the measurement: the watcher is meant to poll every 0.2 s, but on Windows each `curl` start takes
  about 0.5 s, so the real interval was about 0.75 s. An outage shorter than about 1 s could fall between two checks.
- The drain took 34 s because the PDB allowed only one eviction at a time: the output shows 3
  "Cannot evict pod as it would violate the pod's disruption budget" retries until the replacement pod was Ready.
- After the failover a new reservation was created and audited normally, and the reservation created before the
  failover was still in the database ([evidence/audit-after-failover.txt](../evidence/audit-after-failover.txt)).

Screen recording: _(link or file to insert)_. The same script is run live in the demo.

**A problem the test found.** A rolling update without `preStop` dropped 4 of 170 checks, longest gap 1.27 s
([evidence/rolling-update-and-rollback.txt](../evidence/rolling-update-and-rollback.txt)). Each failure lined up with
an old pod stopping: uvicorn exits on SIGTERM while kube-proxy still sends it traffic for a moment. With a 5 s
`preStop` sleep the same update plus rollback had 125 of 125 checks succeed
([evidence/rolling-update-with-prestop.txt](../evidence/rolling-update-with-prestop.txt)).

### Single points of failure that are still there

| SPOF | Effect if it fails |
|---|---|
| One PostgreSQL pod | `/ready` fails on every pod, the Service has no endpoints, all requests fail until it is back. Data survives on the PVC |
| One Kafka broker (KRaft, replication factor 1) | POST returns 502 after 3 s, the reservation is still saved (see dual write). Audit stops until Kafka is back |
| The data node | Holds both of the above. That is why the demo drains an app node, never the data node |
| The kind control plane | It is also the only entry point (port 8080 maps to it). If it stops, no traffic gets in and nothing can be scheduled |
| My laptop and its Docker Desktop | All four "nodes" are containers on one machine. This happened for real while building: Docker ran out of disk, crashed, and the images inside the nodes were corrupted |
| Terraform state only on my machine | Losing it means Terraform no longer knows the cluster. A shared remote backend would fix that |
| Dual write without outbox | The API commits to PostgreSQL, then publishes to Kafka. If the publish fails the client gets 502 although the row is saved, and no audit event is written for it. An outbox table or CDC would fix it |
| No automatic rebalancing | After a drain and uncordon the pods stay on the remaining node until the next rollout (`kubectl rollout restart` spreads them again) |

## 7. Kubernetes

Manifests in [`k8s/`](../k8s), applied with `kubectl apply -k k8s/`, namespace `hotel`.

| Requirement | How |
|---|---|
| Deployment with at least two replicas | `reservation`: 3 replicas. `audit`: 2 replicas |
| Service | `reservation`, NodePort 30080, reached on `localhost:8080`. Internal `postgres` and `kafka` Services |
| ConfigMap | `app-config`: DB host, port and name, Kafka servers, topic, partitions, group id, `KAFKA_MAX_BLOCK_MS` |
| Secret | `app-secrets`, created from a gitignored `.env.k8s` with `kubectl create secret generic --from-env-file`. Only `secret.example.yaml` is committed. Kubernetes Secrets are base64 encoded, not encrypted, so anyone with read access to Secrets in the namespace can read them |
| Probes | reservation: liveness `/health`, readiness `/ready`. Postgres: `pg_isready`. Kafka: TCP 9092. audit: none, see below |
| Requests and limits | On every container, see below |
| Persistent storage | Postgres and Kafka StatefulSets with a 1 Gi PVC each (kind `standard` storage class). The app pods are stateless |
| Rolling update and rollback (optional) | Done, see section 6 and [evidence/rolling-update-with-prestop.txt](../evidence/rolling-update-with-prestop.txt) |

Cluster state ([evidence/k8s-get-all.txt](../evidence/k8s-get-all.txt)), all pods Running and Ready, Postgres and
Kafka on the data node `hotel-worker`, app pods on `hotel-worker2` and `hotel-worker3`. End-to-end test through
`localhost:8080` with logs from both services:
[evidence/k8s-deploy-and-smoke-test.txt](../evidence/k8s-deploy-and-smoke-test.txt).

### Why these choices

- **3 reservation replicas on 2 app nodes.** With 2 replicas a drain would leave a single pod, and the PDB could not
  allow any eviction while keeping 2. With 3, one pod can always be moved and 2 keep serving.
- **PDB `minAvailable: 2`** makes a drain move pods one by one instead of all at once.
- **Topology spread with `ScheduleAnyway`.** My first plan was `DoNotSchedule`. A cordoned node still counts as a
  topology domain with 0 pods, so the replacement pods would stay Pending and the drain would block on the PDB forever.
- **Rolling update `maxUnavailable: 0`, `maxSurge: 1`.** Never fewer than 3 serving pods during a deploy.
- **Readiness checks only the database, not Kafka.** If readiness checked Kafka, a broker outage would take all three
  pods out of the Service at once and turn a partial outage (no audit) into a full one. Liveness `/health` has no
  dependencies at all, so a database outage does not cause restart loops.
- **No probe on audit.** The consumer has no HTTP server. If the consume loop fails (for example Kafka unreachable at
  start) the process exits and the kubelet restarts it. A liveness probe could only check that the process exists,
  which the kubelet already does.
- **2 audit replicas and 2 partitions.** Both consumers are in one group, each owns one partition. If one dies, Kafka
  rebalances and the other takes both. A third replica would sit idle, which is why the partition count is a named
  setting next to the replica count (the review comment on PR #3).
- **Resource numbers** come from `docker stats` of the compose stack
  ([evidence/docker-stats.txt](../evidence/docker-stats.txt)): reservation about 64 MiB, each audit consumer about
  46 MiB, Postgres about 38 MiB, Kafka about 293 MiB, CPU close to zero when idle.
  - reservation: request 100m / 128 Mi (2x the idle memory), limit 500m / 256 Mi (headroom for bursts, still small
    enough that 3 replicas fit on one node during a drain).
  - audit: request 50m / 128 Mi, limit 250m / 256 Mi.
  - Postgres: request 100m / 128 Mi, limit 500m / 512 Mi (room for caches as data grows).
  - Kafka: heap fixed at 512 Mi with `KAFKA_HEAP_OPTS`, so request 768 Mi and limit 1 Gi leave room for off-heap
    memory. Without a fixed heap the JVM sizes itself from the node memory and can hit the limit.
- **Kafka details.** `enableServiceLinks: false`, otherwise Kubernetes injects `KAFKA_PORT=tcp://...` and the image
  treats every `KAFKA_*` variable as broker config. `fsGroup: 1000` so the image user can write to the volume.
- **Setup Jobs** (`migrate`, `kafka-topic`) retry with `backoffLimit: 10` until their dependency is up, and are removed
  1 hour after they finish so the next `kubectl apply -k` can create them again.

## 8. Operations

- Health: `GET /health` (liveness) and `GET /ready` (readiness).
- Logs: JSON on stdout, `kubectl -n hotel logs -l app=reservation`, every line with a `correlation_id` that also
  appears in the audit service logs for the same booking.
- Runbook with deploy, rollback and the first three checks: [RUNBOOK.md](../RUNBOOK.md).
- README for a clean machine and the architecture diagram: [README.md](../README.md).

### Cost estimate (if the same setup ran 24/7 on AWS)

Region eu-central-1 (Frankfurt), on-demand prices, 730 hours per month. Prices come from the official AWS Price List
files (publication dates November 2026), see the sources below.

| Item | Price | Per month |
|---|---|---|
| EKS control plane, 1 cluster | $0.10 per hour | $73.00 |
| 3 worker nodes t3.medium (2 vCPU, 4 GiB): 1 data, 2 app, in 2 AZs | $0.048 per hour each | $105.12 |
| Application Load Balancer instead of NodePort | $0.027 per hour + about 1 LCU at $0.008 per LCU-hour | $25.55 |
| 1 NAT gateway for the private subnets | $0.052 per hour + $0.052 per GB (about 20 GB) | $39.00 |
| EBS gp3: 3 x 20 GB node disks + 2 x 1 GB volumes | $0.0952 per GB-month | $5.90 |
| Public IPv4 addresses (2 for the ALB, 1 for the NAT) | $0.005 per hour each | $10.95 |
| **Total** | | **about $260** |

Not included: data transfer to the internet, CloudWatch logs, backups. Using managed Kafka instead of the self-hosted
broker would add cost, not save it: Amazon MSK needs at least 2 brokers, and kafka.t3.small costs $0.0526 per broker
hour, about $77 per month before storage ($0.119 per GB-month).

**First thing to cut:** replace Kafka with Amazon SQS. At this volume SQS costs close to nothing, and without the
Kafka JVM (768 Mi request) the three nodes can be t3.small ($0.024 per hour) instead of t3.medium. That saves about
$53 per month (20 %). The next step would be the NAT gateway (about $39): nodes that only pull images from GHCR and
talk to AWS APIs can use public subnets with tight security groups, or VPC endpoints.

Sources (official AWS Price List, eu-central-1):

- EKS: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEKS/current/eu-central-1/index.json and https://aws.amazon.com/eks/pricing/
- EC2 on-demand (t3): https://aws.amazon.com/ec2/pricing/on-demand/ (data file used by that page: `b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/EU (Frankfurt)/Linux/index.json`)
- NAT gateway and EBS gp3: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/eu-central-1/index.csv, https://aws.amazon.com/vpc/pricing/, https://aws.amazon.com/ebs/pricing/
- Load balancer: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSELB/current/eu-central-1/index.json and https://aws.amazon.com/elasticloadbalancing/pricing/
- Public IPv4: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonVPC/current/eu-central-1/index.json
- MSK: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonMSK/current/eu-central-1/index.json and https://aws.amazon.com/msk/pricing/

## Evidence index

| # | Evidence | Where |
|---|---|---|
| 1 | Red CI runs and the green run that fixed them | Section 4, run links, browser screenshots |
| 2 | Green run on main | https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/actions/runs/46998926473 |
| 3 | Image sizes | [evidence/docker-images.txt](../evidence/docker-images.txt) |
| 4 | `terraform apply` and the second plan with "No changes" | [apply](../evidence/terraform-apply.txt), [plan](../evidence/terraform-plan-no-changes.txt) |
| 5 | `kubectl get nodes,pods,svc -n hotel -o wide` | [evidence/k8s-get-all.txt](../evidence/k8s-get-all.txt) |
| 6 | Failover and its timing | [output](../evidence/failover-demo-output.txt), [log](../evidence/failover.log), recording |
| 7 | `terraform destroy` | [evidence/terraform-destroy.txt](../evidence/terraform-destroy.txt) |
| 8 | Reviewed PR with a line comment | https://github.com/YsAuRnOfSiLrAeV/hotel-reservations-devops/pull/3 |
| extra | Rolling update and rollback, before and after the preStop fix | [before](../evidence/rolling-update-and-rollback.txt), [after](../evidence/rolling-update-with-prestop.txt) |
