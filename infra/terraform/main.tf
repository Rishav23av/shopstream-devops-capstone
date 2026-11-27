# ShopStream - infrastructure as code (local/docker provider demo).
# Declares the capstone network + a data volume for the service so the
# whole footprint is version-controlled and reproducible.

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}

provider "docker" {}

resource "docker_network" "capstone" {
  name = "capstone-net"
}

resource "docker_volume" "app_data" {
  name = "shopstream-data"
}

variable "app_version" {
  description = "Image tag to run"
  type        = string
  default     = "1.0.0"
}

output "network_name" {
  value = docker_network.capstone.name
}

output "data_volume" {
  value = docker_volume.app_data.name
}
