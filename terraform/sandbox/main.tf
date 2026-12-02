# Isolated Terraform sandbox — does NOT touch the live Compose stack or repo .env
terraform {
  required_version = ">= 1.5.0"
  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
    null = {
      source  = "hashicorp/null"
      version = "~> 3.2"
    }
  }
}

variable "sandbox_dir" {
  type        = string
  description = "Absolute path for sandbox outputs (outside live app data)"
}

resource "local_file" "sandbox_marker" {
  filename        = "${var.sandbox_dir}/carepulse-terraform-sandbox.txt"
  content         = <<-EOT
    CarePulse Terraform sandbox apply
    generated = timestamp placeholder
    purpose   = prove local-exec + local_file without touching live .env or Postgres volume
  EOT
  file_permission = "0644"
}

resource "local_file" "sandbox_env_example" {
  filename        = "${var.sandbox_dir}/.env.sandbox"
  content         = "JWT_SECRET=sandbox-only-not-for-live-stack\n"
  file_permission = "0600"
}

resource "null_resource" "sandbox_echo" {
  triggers = {
    marker = local_file.sandbox_marker.content_md5
  }
  provisioner "local-exec" {
    interpreter = ["PowerShell", "-NoProfile", "-Command"]
    command     = "Set-Content -Path '${var.sandbox_dir}/provisioned.log' -Value 'CarePulse sandbox provisioned'"
  }
}

output "sandbox_dir" {
  value = var.sandbox_dir
}

output "marker_file" {
  value = local_file.sandbox_marker.filename
}
