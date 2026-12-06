"""Hidden grading suite for the Compose service graph task."""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


def compose() -> dict[str, Any]:
    document = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    assert isinstance(document, dict), "docker-compose.yml must be a mapping"
    assert isinstance(document.get("services"), dict), "services must be a mapping"
    return document


def services() -> dict[str, Any]:
    return compose()["services"]


def environment(service_name: str) -> dict[str, str]:
    raw = services()[service_name].get("environment") or {}
    if isinstance(raw, list):
        parsed: dict[str, str] = {}
        for entry in raw:
            key, _, value = str(entry).partition("=")
            parsed[key] = value
        return parsed
    return {str(key): str(value) for key, value in raw.items()}


def healthcheck_command(service_name: str) -> str:
    check = services()[service_name].get("healthcheck") or {}
    test = check.get("test")
    if isinstance(test, str):
        return test
    if isinstance(test, list):
        return " ".join(str(item) for item in test)
    return ""


def depends_on(service_name: str) -> dict[str, Any]:
    value = services()[service_name].get("depends_on")
    assert isinstance(value, dict), f"{service_name}.depends_on must use the mapping form"
    return value


def required_environment() -> list[str]:
    tree = ast.parse((ROOT / "api" / "config.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "REQUIRED_ENV":
                return list(ast.literal_eval(node.value))
    raise AssertionError("REQUIRED_ENV is missing from api/config.py")


def test_expected_services_exist() -> None:
    assert {"api", "worker", "db", "cache"} <= set(services())


@pytest.mark.parametrize(
    ("service_name", "pattern"),
    [("db", r"^postgres:16\.\d+"), ("cache", r"^redis:7\.\d+")],
)
def test_images_are_pinned(service_name: str, pattern: str) -> None:
    image = str(services()[service_name].get("image", ""))
    assert re.match(pattern, image), f"{service_name} image {image!r} is not pinned to a minor version"
    assert "latest" not in image


def test_database_password_comes_from_the_environment() -> None:
    password = environment("db").get("POSTGRES_PASSWORD", "")
    assert "${POSTGRES_PASSWORD" in password, "POSTGRES_PASSWORD must be supplied by the environment"
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert "POSTGRES_PASSWORD=" in template


def test_healthchecks_are_defined() -> None:
    assert "pg_isready" in healthcheck_command("db")
    redis_check = healthcheck_command("cache")
    assert "redis-cli" in redis_check and "ping" in redis_check


@pytest.mark.parametrize("service_name", ["api", "worker"])
def test_dependencies_are_health_gated(service_name: str) -> None:
    dependencies = depends_on(service_name)
    for dependency in ("db", "cache"):
        assert dependency in dependencies, f"{service_name} must depend on {dependency}"
        assert (
            dependencies[dependency].get("condition") == "service_healthy"
        ), f"{service_name} must wait for {dependency} to be healthy"


def test_api_uses_compose_dns_names() -> None:
    values = environment("api")
    database_url = values["DATABASE_URL"]
    redis_url = values["REDIS_URL"]

    database_host = re.search(r"postgresql://[^@]*@([^:/]+)", database_url)
    assert database_host and database_host.group(1) == "db", database_url
    assert "${POSTGRES_PASSWORD" in database_url
    assert "localhost" not in database_url

    redis_host = re.search(r"redis://([^:/]+)", redis_url)
    assert redis_host and redis_host.group(1) == "cache", redis_url


@pytest.mark.parametrize("service_name", ["api", "worker"])
def test_workloads_receive_the_required_environment(service_name: str) -> None:
    values = environment(service_name)
    for name in required_environment():
        assert name in values, f"{service_name} is missing {name}"


def test_database_port_is_not_published() -> None:
    published = services()["db"].get("ports") or []
    assert not published, "db must not publish 5432 on the host"


def test_api_port_is_published() -> None:
    ports = [str(port) for port in services()["api"].get("ports") or []]
    assert any(port.endswith(":8000") or port == "8000" for port in ports)


def test_postgres_uses_a_named_volume() -> None:
    volumes = [str(entry) for entry in services()["db"].get("volumes") or []]
    assert any(entry.startswith("pgdata:/var/lib/postgresql/data") for entry in volumes)
    assert "pgdata" in (compose().get("volumes") or {})


@pytest.mark.parametrize("service_name", ["api", "worker"])
def test_restart_policy_is_set(service_name: str) -> None:
    assert services()[service_name].get("restart") == "unless-stopped"
