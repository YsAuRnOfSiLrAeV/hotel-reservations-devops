locals {
  kubeconfig_path = var.kubeconfig_path != "" ? var.kubeconfig_path : pathexpand("~/.kube/config")
}

# Four-node local cluster:
# - control plane: also the entry point, host_port -> NodePort 30080
# - one "data" worker for Postgres and Kafka (stateful, single replica each)
# - two "app" workers so stateless replicas can survive losing one node
resource "kind_cluster" "this" {
  name            = var.cluster_name
  node_image      = var.node_image != "" ? var.node_image : null
  wait_for_ready  = true
  kubeconfig_path = local.kubeconfig_path

  kind_config {
    kind        = "Cluster"
    api_version = "kind.x-k8s.io/v1alpha4"

    node {
      role = "control-plane"

      extra_port_mappings {
        container_port = 30080
        host_port      = var.host_port
        listen_address = "127.0.0.1"
      }
    }

    node {
      role   = "worker"
      labels = { tier = "data" }
    }

    node {
      role   = "worker"
      labels = { tier = "app" }
    }

    node {
      role   = "worker"
      labels = { tier = "app" }
    }
  }
}
