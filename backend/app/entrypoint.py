import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ProcessSpec:
    name: str
    cmd: tuple[str, ...]


def build_process_specs(settings: Settings, *, port: str) -> list[ProcessSpec]:
    """Build supervised command specs for API and optional embedded OCR worker."""
    specs = [
        ProcessSpec(
            name="api",
            cmd=(
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "0.0.0.0",  # noqa: S104
                "--port",
                port,
            ),
        )
    ]
    if settings.run_embedded_worker:
        specs.append(
            ProcessSpec(
                name="worker",
                cmd=(
                    sys.executable,
                    "-m",
                    "arq",
                    "app.workers.main.WorkerSettings",
                ),
            )
        )
    return specs


def _terminate_children(children: Sequence[tuple[str, subprocess.Popen[bytes]]]) -> None:
    for name, proc in children:
        if proc.poll() is None:
            logger.info("stopping_child_process", process=name, pid=proc.pid)
            proc.terminate()

    deadline = time.monotonic() + 10.0
    for name, proc in children:
        if proc.poll() is not None:
            continue
        remaining = max(0.1, deadline - time.monotonic())
        try:
            proc.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            logger.warning("killing_unresponsive_child", process=name, pid=proc.pid)
            proc.kill()
            proc.wait(timeout=2.0)


def run_supervisor(
    specs: Sequence[ProcessSpec],
    *,
    poll_interval_seconds: float = 0.25,
) -> int:
    """Supervise child processes so neither API nor embedded worker fails silently."""
    children: list[tuple[str, subprocess.Popen[bytes]]] = []
    shutting_down = False

    def _handle_signal(signum: int, _frame: object) -> None:
        nonlocal shutting_down
        logger.info("supervisor_signal_received", signal=signum)
        shutting_down = True

    is_main_thread = threading.current_thread() is threading.main_thread()
    prev_sigterm = signal.signal(signal.SIGTERM, _handle_signal) if is_main_thread else None
    prev_sigint = signal.signal(signal.SIGINT, _handle_signal) if is_main_thread else None

    try:
        for spec in specs:
            proc = subprocess.Popen(spec.cmd)  # noqa: S603
            children.append((spec.name, proc))
            logger.info("supervised_process_started", process=spec.name, pid=proc.pid)

        while not shutting_down:
            for name, proc in children:
                code = proc.poll()
                if code is not None:
                    logger.error(
                        "supervised_process_exited",
                        process=name,
                        returncode=code,
                    )
                    _terminate_children(children)
                    return code if code != 0 else 1
            time.sleep(poll_interval_seconds)

        _terminate_children(children)
        return 0
    finally:
        _terminate_children(children)
        if prev_sigterm is not None:
            signal.signal(signal.SIGTERM, prev_sigterm)
        if prev_sigint is not None:
            signal.signal(signal.SIGINT, prev_sigint)


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    port = os.environ.get("PORT", "8000").strip() or "8000"
    specs = build_process_specs(settings, port=port)
    logger.info(
        "entrypoint_booting",
        environment=settings.environment,
        port=port,
        embedded_worker=settings.run_embedded_worker,
    )
    return run_supervisor(specs)


if __name__ == "__main__":
    raise SystemExit(main())
