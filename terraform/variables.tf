variable "cluster_name" {
  description = "Name of the kind cluster. The kubectl context becomes kind-<name>."
  type        = string
  default     = "hotel"
}

variable "node_image" {
  description = "kindest/node image for all nodes. Empty uses the default of the provider's kind version."
  type        = string
  default     = ""
}

variable "host_port" {
  description = "Port on the host that forwards to NodePort 30080 of the reservation Service."
  type        = number
  default     = 8080
}

variable "kubeconfig_path" {
  description = "Where the cluster credentials are written. Empty means ~/.kube/config."
  type        = string
  default     = ""
}
