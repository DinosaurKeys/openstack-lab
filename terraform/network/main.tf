terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    openstack = {
      source  = "terraform-provider-openstack/openstack"
      version = "= 3.5.1"
    }
  }
}

# Authentication is supplied securely through the OpenStack environment or
# clouds.yaml outside this repository. Validation does not require credentials.
provider "openstack" {}

variable "network_name" {
  description = "Name for a new, isolated learning network."
  type        = string
  default     = "learning-network"
}

resource "openstack_networking_network_v2" "learning" {
  name           = var.network_name
  admin_state_up = true
}

output "network_id" {
  description = "ID of the network after a successful apply."
  value       = openstack_networking_network_v2.learning.id
}
