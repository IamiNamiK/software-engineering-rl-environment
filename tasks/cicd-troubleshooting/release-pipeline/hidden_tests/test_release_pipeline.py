"""Hidden grading suite for the release pipeline task."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / ".github" / "workflows"


def load_workflow(name: str) -> dict[str, Any]:
    path = WORKFLOW_DIR / name
    assert path.is_file(), f"{name} is missing"
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(document, dict), f"{name} must be a YAML mapping"
    return document


def triggers(document: dict[str, Any]) -> Any:
    return document.get("on", document.get(True))


def jobs(document: dict[str, Any]) -> dict[str, Any]:
    return document["jobs"]


def steps(job: dict[str, Any]) -> list[dict[str, Any]]:
    return job.get("steps") or []


def uses(job: dict[str, Any]) -> list[str]:
    return [str(step.get("uses", "")) for step in steps(job)]


def run_text(job: dict[str, Any]) -> str:
    return "\n".join(str(step.get("run", "")) for step in steps(job))


def find_step(job: dict[str, Any], prefix: str) -> dict[str, Any]:
    for step in steps(job):
        if str(step.get("uses", "")).startswith(prefix):
            return step
    raise AssertionError(f"no step using {prefix} in job {job.get('name', '?')}")


def assert_acyclic(graph: dict[str, Any]) -> None:
    state: dict[str, int] = {}

    def visit(name: str, stack: list[str]) -> None:
        if state.get(name) == 2:
            return
        if state.get(name) == 1:
            raise AssertionError(f"dependency cycle: {' -> '.join(stack + [name])}")
        state[name] = 1
        for dependency in graph[name].get("needs") or []:
            assert dependency in graph, f"{name} needs unknown job {dependency!r}"
            visit(dependency, stack + [name])
        state[name] = 2

    for name in graph:
        visit(name, [])


# ----------------------------------------------------------------- release caller


def test_release_triggers_only_on_version_tags() -> None:
    configured = triggers(load_workflow("release.yml"))
    assert isinstance(configured, dict)
    assert "pull_request" not in configured
    push = configured.get("push") or {}
    assert "v*" in (push.get("tags") or [])


def test_release_permissions_allow_publishing() -> None:
    permissions = load_workflow("release.yml").get("permissions") or {}
    assert permissions.get("contents") == "write"
    assert permissions.get("packages") == "write"


def test_release_concurrency_is_configured() -> None:
    concurrency = load_workflow("release.yml").get("concurrency") or {}
    assert "github.ref" in str(concurrency.get("group", ""))
    assert concurrency.get("cancel-in-progress") is True


def test_release_job_graph_is_valid() -> None:
    graph = jobs(load_workflow("release.yml"))
    assert {"build", "publish", "announce"} <= set(graph)
    assert graph["publish"].get("needs") == ["build"]
    assert {"build", "publish"} <= set(graph["announce"].get("needs") or [])
    assert_acyclic(graph)


def test_build_job_installs_verifies_and_uploads() -> None:
    build = jobs(load_workflow("release.yml"))["build"]
    assert "actions/checkout@v4" in uses(build)
    setup = find_step(build, "actions/setup-node@")
    assert str(setup["uses"]) == "actions/setup-node@v4"
    assert (setup.get("with") or {}).get("node-version") == "20"

    commands = run_text(build)
    assert "npm ci" in commands
    assert "npm install" not in commands
    assert "node scripts/verify-version.mjs" in commands
    assert "npm run build" in commands

    upload = find_step(build, "actions/upload-artifact@")
    assert (upload.get("with") or {}).get("name") == "dist-bundle"


def test_reusable_call_matches_the_declared_contract() -> None:
    caller = jobs(load_workflow("release.yml"))["publish"]
    assert caller.get("uses") == "./.github/workflows/publish.yml"
    passed = caller.get("with") or {}
    assert passed.get("release_version") == "${{ github.ref_name }}"
    assert passed.get("artifact_name") == "dist-bundle"

    callee_trigger = triggers(load_workflow("publish.yml"))
    assert isinstance(callee_trigger, dict)
    contract = callee_trigger["workflow_call"]
    declared = contract["inputs"]
    assert set(passed) == set(declared), "caller inputs must exactly match workflow_call inputs"
    assert declared["release_version"]["required"] is True
    assert declared["release_version"]["type"] == "string"
    assert declared["artifact_name"]["required"] is True
    assert contract["secrets"]["NPM_TOKEN"]["required"] is True


# ------------------------------------------------------------------- publish callee


def test_publish_job_is_protected_and_can_sign() -> None:
    publish = jobs(load_workflow("publish.yml"))["publish"]
    assert publish.get("environment") == "release"
    permissions = publish.get("permissions") or {}
    assert permissions.get("contents") == "read"
    assert permissions.get("id-token") == "write"


def test_publish_downloads_the_requested_artifact() -> None:
    publish = jobs(load_workflow("publish.yml"))["publish"]
    download = find_step(publish, "actions/download-artifact@")
    assert (download.get("with") or {}).get("name") == "${{ inputs.artifact_name }}"


def test_publish_configures_registry_and_provenance() -> None:
    publish = jobs(load_workflow("publish.yml"))["publish"]
    setup = find_step(publish, "actions/setup-node@")
    options = setup.get("with") or {}
    assert "registry.npmjs.org" in str(options.get("registry-url", ""))
    assert options.get("cache") == "npm"

    commands = run_text(publish)
    assert "npm ci" in commands
    assert "npm publish" in commands
    assert "--provenance" in commands
    assert "--access public" in commands

    publish_step = next(
        step for step in steps(publish) if "npm publish" in str(step.get("run", ""))
    )
    environment = publish_step.get("env") or {}
    assert environment.get("NODE_AUTH_TOKEN") == "${{ secrets.NPM_TOKEN }}"


# --------------------------------------------------------------------- repository


def test_version_verification_script_exists() -> None:
    script = ROOT / "scripts" / "verify-version.mjs"
    assert script.is_file(), "scripts/verify-version.mjs is required"
    source = script.read_text(encoding="utf-8")
    assert "GITHUB_REF_NAME" in source
    assert "package.json" in source
    assert "process.exit(1)" in source


def test_monorepo_metadata_is_complete() -> None:
    manifest = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
    assert manifest.get("private") is True
    assert manifest.get("workspaces") == ["packages/*"]

    lockfile = json.loads((ROOT / "package-lock.json").read_text(encoding="utf-8"))
    assert lockfile.get("lockfileVersion") == 3

    tsconfig = json.loads((ROOT / "tsconfig.json").read_text(encoding="utf-8"))
    assert tsconfig["compilerOptions"]["strict"] is True


@pytest.mark.parametrize("name", ["release.yml", "publish.yml"])
def test_no_continue_on_error(name: str) -> None:
    document = load_workflow(name)
    for job in jobs(document).values():
        assert job.get("continue-on-error") is not True
        for step in steps(job):
            assert step.get("continue-on-error") is not True
