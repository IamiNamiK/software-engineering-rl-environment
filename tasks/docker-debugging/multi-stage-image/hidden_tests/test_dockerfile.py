"""Hidden grading suite for the container image task."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from dockerfile_utils import (
    dockerignore_patterns,
    instruction_indexes,
    is_exec_form,
    parse_env,
    parse_instructions,
    read_repository_file,
    stage_blocks,
    stage_named,
)

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = ROOT / "Dockerfile"
BASE_IMAGE = re.compile(r"^python:3\.11\.\d+-(slim|slim-bookworm)$", re.IGNORECASE)


def dockerfile_text() -> str:
    return read_repository_file(ROOT, "Dockerfile")


def instructions() -> list[tuple[str, str]]:
    return parse_instructions(dockerfile_text())


def application_port() -> int:
    source = read_repository_file(ROOT, "app.py")
    match = re.search(r"^PORT\s*=\s*(\d+)$", source, re.MULTILINE)
    assert match, "app.py must define PORT as a module-level integer"
    return int(match.group(1))


def test_dockerfile_exists() -> None:
    assert DOCKERFILE.is_file()


def test_base_images_are_pinned() -> None:
    stages = stage_blocks(instructions())
    assert len(stages) >= 2, "the image must use a multi-stage build"
    for stage in stages:
        image = stage["image"].split()[0]
        assert BASE_IMAGE.match(image), f"unexpected base image {image!r}"


def test_builder_stage_installs_dependencies() -> None:
    stages = stage_blocks(instructions())
    builder = stage_named(stages, "builder")
    assert builder is not None, "a stage named 'builder' is required"
    commands = [arguments for instruction, arguments in builder["instructions"] if instruction == "RUN"]
    assert any("pip install" in command for command in commands), "builder must install dependencies"
    assert any("--no-cache-dir" in command for command in commands), "pip must run with --no-cache-dir"


def test_requirements_are_installed_before_application_sources() -> None:
    parsed = instructions()
    install_indexes = [
        index
        for index in instruction_indexes(parsed, "RUN")
        if "pip install" in parsed[index][1]
    ]
    assert install_indexes, "no pip install instruction found"
    install_index = install_indexes[0]

    requirements_indexes = [
        index
        for index in instruction_indexes(parsed, "COPY")
        if "requirements.txt" in parsed[index][1]
    ]
    assert requirements_indexes, "requirements.txt must be copied explicitly"
    assert requirements_indexes[0] < install_index, "copy requirements before installing them"

    source_indexes = [
        index
        for index in instruction_indexes(parsed, "COPY")
        if re.search(r"\bapp\.py\b", parsed[index][1]) or parsed[index][1].strip() in {".", "./"}
    ]
    assert source_indexes, "application sources must be copied into the image"
    assert min(source_indexes) > install_index, "source must be copied after dependency installation"


def test_final_stage_copies_from_builder() -> None:
    stages = stage_blocks(instructions())
    final = stages[-1]
    copies = [arguments for instruction, arguments in final["instructions"] if instruction == "COPY"]
    assert any("--from=builder" in arguments for arguments in copies), (
        "the final stage must copy installed packages from the builder stage"
    )


def test_runtime_uses_an_unprivileged_user() -> None:
    stages = stage_blocks(instructions())
    final = stages[-1]
    users = [arguments for instruction, arguments in final["instructions"] if instruction == "USER"]
    assert users, "the final stage must declare a USER"
    last_user = users[-1].split(":")[0].strip().lower()
    assert last_user and last_user not in {"root", "0"}, "the container must not run as root"


def test_command_uses_exec_form() -> None:
    parsed = instructions()
    commands = [arguments for instruction, arguments in parsed if instruction == "CMD"]
    assert commands, "CMD is required"
    command = commands[-1]
    assert is_exec_form(command), "CMD must use the JSON array form"
    assert "app.py" in command
    assert "python" in command
    assert "--debug" not in command


def test_exposed_port_matches_the_application() -> None:
    port = application_port()
    exposed = [
        int(match.group(1))
        for instruction, arguments in instructions()
        if instruction == "EXPOSE"
        for match in [re.search(r"(\d+)", arguments)]
        if match
    ]
    assert exposed, "EXPOSE is required"
    assert exposed[-1] == port, f"EXPOSE declares {exposed[-1]} but app.py listens on {port}"


def test_environment_port_matches_the_application() -> None:
    port = application_port()
    environment: dict[str, str] = {}
    for instruction, arguments in instructions():
        if instruction == "ENV":
            environment.update(parse_env(arguments))
    if "PORT" in environment:
        assert environment["PORT"].strip('"') == str(port)


def test_healthcheck_probes_the_health_endpoint() -> None:
    checks = [arguments for instruction, arguments in instructions() if instruction == "HEALTHCHECK"]
    assert checks, "HEALTHCHECK is required"
    assert any("/healthz" in arguments for arguments in checks)


def test_no_add_instruction_is_used() -> None:
    assert not instruction_indexes(instructions(), "ADD"), "use COPY instead of ADD"


def test_requirements_are_pinned() -> None:
    lines = [
        line.strip()
        for line in read_repository_file(ROOT, "requirements.txt").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert lines, "requirements.txt must not be empty"
    for line in lines:
        assert re.match(r"^[A-Za-z0-9_.-]+==[0-9]", line), f"unpinned requirement: {line!r}"


def test_dockerignore_excludes_build_noise() -> None:
    patterns = dockerignore_patterns(read_repository_file(ROOT, ".dockerignore"))
    lowered = {pattern.lower().rstrip("/") for pattern in patterns}
    assert ".git" in lowered
    assert "__pycache__" in lowered
    assert "tests" in lowered
    assert any(pattern.endswith(".pyc") for pattern in lowered)
    assert any(pattern in {".venv", "venv"} for pattern in lowered)
