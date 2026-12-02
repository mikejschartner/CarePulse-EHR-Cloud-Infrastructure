"""Application settings loaded from environment / .env (secrets stay out of source control)."""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "CarePulse EHR"
    environment: str = "local"
    debug: bool = False

    database_url: str = "postgresql+psycopg2://carepulse:carepulse@localhost:5432/carepulse"
    jwt_secret: str = "change-me-local-dev-only-use-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    cors_origins: str = "http://localhost,http://localhost:80,http://127.0.0.1,http://127.0.0.1:80"

    # Infrastructure controllers (backend-only; never exposed to browser as Docker socket)
    docker_enabled: bool = True
    enable_lab: bool = True
    compose_project: str = "carepulse"
    compose_file: str = "/workspace/docker-compose.yml"
    api_service_name: str = "api"
    redis_url: str = ""  # unused; reserved

    # Safety limits for load / scaling lab
    max_rps: int = 100
    max_duration_seconds: int = 120
    max_replicas: int = 4
    min_replicas: int = 1
    max_concurrent_users: int = 50
    login_max_attempts: int = 5
    login_lockout_seconds: int = 30

    prometheus_url: str = "http://prometheus:9090"
    locust_url: str = "http://locust:8089"
    nginx_upstream_reload: bool = True

    # Fault injection flags stored in-process / redis-like file for multi-replica awareness
    fault_state_path: str = "/tmp/carepulse_faults.json"

    # Orchestration: compose (default) or k8s (kind/minikube HPA)
    orchestrator: str = "compose"  # compose | k8s
    k8s_namespace: str = "carepulse"
    k8s_api_deployment: str = "api"
    k8s_hpa_name: str = "api-hpa"
    # When true and orchestrator=k8s, rely on HPA instead of controller scale loops
    k8s_use_hpa: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
