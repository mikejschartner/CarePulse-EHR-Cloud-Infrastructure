# Terraform (local reproducible bring-up)

This stack provisions **local** Docker Compose infrastructure only. No cloud account or paid API is used.

```bash
cd terraform
terraform init
terraform apply -var="project_root=C:/Users/YOU/path/to/CarePulse_EHR_Frontend_Admin"
```

Destroy (stops containers; named volumes with patient/test history are retained unless you remove them):

```bash
docker compose -f ../docker-compose.yml down
```

To wipe the database volume intentionally: `docker compose down -v` (destructive).
