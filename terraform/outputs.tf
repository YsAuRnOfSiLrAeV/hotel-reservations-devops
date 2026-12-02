output "context_name" {
  description = "kubectl context of the cluster"
  value       = "kind-${kind_cluster.this.name}"
}

output "endpoint" {
  description = "Kubernetes API server endpoint"
  value       = kind_cluster.this.endpoint
}

output "kubeconfig_path" {
  description = "File the kubeconfig was written to"
  value       = kind_cluster.this.kubeconfig_path
}
