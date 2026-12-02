terraform {
  required_version = ">= 1.5.0"
  required_providers {
    null = {
      source  = "hashicorp/null"
      version = "~> 3.2"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

variable "project_root" {
  type        = string
  description = "Absolute path to the CarePulse repo root"
}

variable "jwt_secret" {
  type      = string
  sensitive = true
  default   = "local-dev-change-me-carepulse-2026-portfolio"
}

resource "local_file" "dotenv" {
  filename = "${var.project_root}/.env"
  content  = <<-EOT
    JWT_SECRET=${var.jwt_secret}
  EOT
  file_permission = "0600"
}

resource "null_resource" "compose_up" {
  triggers = {
    compose = filesha256("${var.project_root}/docker-compose.yml")
    env     = local_file.dotenv.content_md5
  }

  provisioner "local-exec" {
    working_dir = var.project_root
    command     = "docker compose up -d --build db api controller nginx prometheus"
  }
}

output "app_url" {
  value = "http://localhost:8080"
}

output "prometheus_url" {
  value = "http://localhost:9090"
}
