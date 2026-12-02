#!/usr/bin/env python3
"""Run the API, Celery worker, and Celery Beat as supervised child processes."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time


shutdown_requested = False
processes: list[subprocess.Popen] = []


def request_shutdown(signum: int, _frame: object) -> None:
    global shutdown_requested
    shutdown_requested = True


def stop_processes() -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()

    deadline = time.monotonic() + 20
    for process in processes:
        if process.poll() is None:
            remaining = max(0.0, deadline - time.monotonic())
            try:
                process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                process.kill()

    for process in processes:
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def main() -> int:
    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)

    celery_app = "app.workers.celery_app.celery_app"
    concurrency = os.getenv("CELERY_WORKER_CONCURRENCY", "1")
    schedule_file = os.getenv(
        "CELERY_BEAT_SCHEDULE_FILE", "/tmp/celerybeat-schedule"
    )
    port = os.getenv("PORT", "8000")

    commands = [
        [
            sys.executable, "-m", "uvicorn", "app.main:app",
            "--host", "0.0.0.0", "--port", port,
        ],
        [
            "celery", "-A", celery_app, "worker",
            "--loglevel=info", f"--concurrency={concurrency}",
        ],
        [
            "celery", "-A", celery_app, "beat",
            "--loglevel=info", f"--schedule={schedule_file}",
        ],
    ]

    try:
        for command in commands:
            print(f"[supervisor] Starting: {' '.join(command)}", flush=True)
            processes.append(subprocess.Popen(command))

        while not shutdown_requested:
            for process in processes:
                return_code = process.poll()
                if return_code is not None:
                    print(
                        f"[supervisor] Child process {process.pid} exited "
                        f"with code {return_code}; stopping all processes.",
                        file=sys.stderr,
                        flush=True,
                    )
                    return return_code or 1
            time.sleep(0.5)

        return 0
    finally:
        stop_processes()


if __name__ == "__main__":
    raise SystemExit(main())
