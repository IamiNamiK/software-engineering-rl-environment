"""Command execution backends.

Two backends implement the same contract: ``local`` runs commands in a
temporary directory on the host (used by unit tests and lightweight CI), while
``docker`` runs them inside a hardened container with no network access.
"""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Protocol, runtime_checkable

from evaluator.errors import SandboxError


@dataclass(frozen=True)
class RunResult:
    """Outcome of one sandboxed command."""

    command: str
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float
    peak_memory_mb: float | None = None
    timed_out: bool = False


@runtime_checkable
class CommandRunner(Protocol):
    """Minimal execution interface shared by all backends."""

    def run(
        self,
        command: str,
        *,
        cwd: Path,
        env: Mapping[str, str],
        timeout_seconds: float,
        memory_mb: int | None = None,
        cpus: float | None = None,
    ) -> RunResult: ...


def _quote_executable(executable: str) -> str:
    if os.name == "nt":
        return f'"{executable}"'
    return shlex.quote(executable)


def _sample_peak_memory(pid: int, stop: threading.Event, sink: list[float]) -> None:
    try:
        import psutil  # imported lazily so the harness works without it
    except ImportError:  # pragma: no cover - optional dependency
        return
    try:
        process = psutil.Process(pid)
    except psutil.Error:  # pragma: no cover - process disappeared
        return

    peak = 0.0
    while not stop.wait(0.05):
        total = 0
        try:
            total += process.memory_info().rss
            for child in process.children(recursive=True):
                try:
                    total += child.memory_info().rss
                except psutil.Error:
                    continue
        except psutil.Error:
            break
        peak = max(peak, float(total))
    sink.append(peak / (1024 * 1024))


def _terminate(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        else:  # pragma: no cover - Windows only
            process.kill()
    except (OSError, ProcessLookupError):  # pragma: no cover - race on exit
        try:
            process.kill()
        except OSError:
            pass


class LocalBackend:
    """Runs commands directly on the host inside a staged workspace."""

    name = "local"

    def __init__(self, *, python_executable: str | None = None) -> None:
        self.python_executable = python_executable or sys.executable

    def _resolve_interpreter(self, command: str) -> str:
        stripped = command.lstrip()
        if stripped == "python":
            return _quote_executable(self.python_executable)
        if stripped.startswith("python "):
            remainder = stripped[len("python") :]
            return f"{_quote_executable(self.python_executable)}{remainder}"
        return command

    def run(
        self,
        command: str,
        *,
        cwd: Path,
        env: Mapping[str, str],
        timeout_seconds: float,
        memory_mb: int | None = None,
        cpus: float | None = None,
    ) -> RunResult:
        resolved = self._resolve_interpreter(command)
        popen_kwargs: dict[str, object] = {
            "shell": True,
            "cwd": str(cwd),
            "env": dict(env),
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
        }
        if os.name == "posix":
            popen_kwargs["start_new_session"] = True

        started = time.perf_counter()
        try:
            process = subprocess.Popen(resolved, **popen_kwargs)  # type: ignore[arg-type]
        except OSError as exc:
            raise SandboxError(f"cannot start command {command!r}: {exc}") from exc

        peak_sink: list[float] = []
        stop_sampling = threading.Event()
        sampler = threading.Thread(
            target=_sample_peak_memory,
            args=(process.pid, stop_sampling, peak_sink),
            daemon=True,
        )
        sampler.start()

        timed_out = False
        try:
            stdout, stderr = process.communicate(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            _terminate(process)
            stdout, stderr = process.communicate()
        finally:
            stop_sampling.set()
            sampler.join(timeout=2.0)

        duration = time.perf_counter() - started
        exit_code = process.returncode if process.returncode is not None else -1
        return RunResult(
            command=command,
            exit_code=exit_code,
            stdout=stdout or "",
            stderr=stderr or "",
            duration_seconds=duration,
            peak_memory_mb=peak_sink[0] if peak_sink else None,
            timed_out=timed_out,
        )


class DockerBackend:
    """Runs commands in a locked-down container built from the harness image."""

    name = "docker"
    container_workdir = "/workspace"

    def __init__(self, image: str, *, docker_executable: str = "docker") -> None:
        if not image:
            raise SandboxError("a Docker image reference is required")
        self.image = image
        self.docker_executable = docker_executable

    def _command_arguments(
        self,
        command: str,
        *,
        cwd: Path,
        memory_mb: int | None,
        cpus: float | None,
    ) -> list[str]:
        host_path = str(cwd.resolve())
        arguments = [
            self.docker_executable,
            "run",
            "--rm",
            "--network",
            "none",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--pids-limit",
            "512",
            "--tmpfs",
            "/tmp:rw,size=256m",
            "-v",
            f"{host_path}:{self.container_workdir}",
            "-w",
            self.container_workdir,
            "-e",
            f"PYTHONPATH={self.container_workdir}",
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-e",
            "PYTHONUNBUFFERED=1",
            "-e",
            "NO_COLOR=1",
        ]
        if memory_mb is not None:
            arguments += ["--memory", f"{int(memory_mb)}m", "--memory-swap", f"{int(memory_mb)}m"]
        if cpus is not None:
            arguments += ["--cpus", str(cpus)]
        arguments += [self.image, "bash", "-lc", command]
        return arguments

    def run(
        self,
        command: str,
        *,
        cwd: Path,
        env: Mapping[str, str],
        timeout_seconds: float,
        memory_mb: int | None = None,
        cpus: float | None = None,
    ) -> RunResult:
        arguments = self._command_arguments(command, cwd=cwd, memory_mb=memory_mb, cpus=cpus)
        started = time.perf_counter()
        try:
            completed = subprocess.run(
                arguments,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return RunResult(
                command=command,
                exit_code=-1,
                stdout="",
                stderr=f"container exceeded {timeout_seconds}s",
                duration_seconds=time.perf_counter() - started,
                timed_out=True,
            )
        except FileNotFoundError as exc:
            raise SandboxError(
                f"docker executable {self.docker_executable!r} is not available"
            ) from exc
        duration = time.perf_counter() - started
        if completed.returncode == 125:
            raise SandboxError(
                f"docker could not start the container: {completed.stderr.strip()[:500]}"
            )
        return RunResult(
            command=command,
            exit_code=completed.returncode,
            stdout=completed.stdout or "",
            stderr=completed.stderr or "",
            duration_seconds=duration,
            peak_memory_mb=None,
            timed_out=False,
        )


def build_backend(
    kind: str,
    *,
    image: str | None = None,
    python_executable: str | None = None,
) -> CommandRunner:
    normalized = kind.strip().lower()
    if normalized == "local":
        return LocalBackend(python_executable=python_executable)
    if normalized == "docker":
        if not image:
            raise SandboxError("the docker backend requires an --image reference")
        return DockerBackend(image)
    raise SandboxError(f"unknown sandbox backend {kind!r}; expected 'local' or 'docker'")
