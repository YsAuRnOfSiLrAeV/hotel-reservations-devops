terraform {
  required_version = ">= 1.6"

  required_providers {
    kind = {
      source  = "tehcyx/kind"
      version = "~> 0.13"
    }
  }
}

# The provider talks to the local Docker engine, no credentials are needed.
provider "kind" {}
