"""Select compose or Kubernetes ops for scaling/metrics/health."""
from __future__ import annotations

from typing import Any

from app.config import get_settings
from app.services import docker_ops, k8s_ops

settings = get_settings()


def mode() -> str:
    if settings.orchestrator == "k8s" and k8s_ops.available():
        return "k8s"
    return "compose"


def scale_api(replicas: int) -> dict[str, Any]:
    if mode() == "k8s":
        return k8s_ops.scale_api(replicas)
    return docker_ops.scale_api(replicas)


def get_api_replica_count() -> int:
    if mode() == "k8s":
        return max(1, k8s_ops.get_api_replica_count())
    return docker_ops.get_api_replica_count()


def container_stats() -> dict[str, float]:
    if mode() == "k8s":
        return k8s_ops.container_stats()
    return docker_ops.container_stats()


def service_health() -> list[dict[str, Any]]:
    if mode() == "k8s":
        return k8s_ops.service_health()
    return docker_ops.service_health()


def restart_api() -> dict[str, Any]:
    if mode() == "k8s":
        return k8s_ops.restart_api()
    return docker_ops.restart_service(settings.api_service_name)


def hpa_status() -> dict[str, Any] | None:
    if mode() == "k8s":
        return k8s_ops.hpa_status()
    return None
