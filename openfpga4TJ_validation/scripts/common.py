"""Shared integrity and process helpers for the frozen-fabric test workspace."""

from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_manifest() -> dict:
    with (ROOT / "manifest.json").open(encoding="utf-8") as stream:
        return json.load(stream)


def sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def tool_path(name: str) -> str:
    return load_manifest()["tools"][name]["path"]


def verify_baseline() -> None:
    """Reject changes to the snapshot, original design dependencies, or tools."""
    manifest = load_manifest()
    for record in manifest["frozen_files"]:
        for path in (ROOT / record["path"], Path(record["source"])):
            if not path.is_file():
                raise RuntimeError(f"Missing frozen dependency: {path}")
            if sha256(path) != record["sha256"]:
                raise RuntimeError(f"Frozen dependency changed: {path}")
    for name, record in manifest["tools"].items():
        path = Path(record["path"])
        if not path.is_file() or sha256(path) != record["sha256"]:
            raise RuntimeError(f"Frozen tool changed or unavailable: {name}: {path}")
    support = manifest["iverilog_support"]
    for name, digest in support["files"].items():
        path = Path(support["base"]) / name
        if not path.is_file() or sha256(path) != digest:
            raise RuntimeError(f"Frozen Icarus component changed: {path}")


def write_json(path: str | Path, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def run_logged(
    argv: list[str],
    cwd: str | Path,
    log_path: str | Path,
    timeout: float = 300,
) -> dict:
    """Run a real tool without a shell; preserve complete output in its log."""
    cwd, log_path = Path(cwd), Path(log_path)
    cwd.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with log_path.open("w", encoding="utf-8", newline="\n") as log:
        log.write("command: " + json.dumps([str(arg) for arg in argv]) + "\n")
        log.write(f"cwd: {cwd}\n")
        log.flush()
        with subprocess.Popen(
            [str(arg) for arg in argv],
            cwd=cwd,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        ) as process:
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired as error:
                # iverilog launches ivlpp/ivl children; terminate the whole tool.
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
                log.write(f"\nTIMEOUT after {timeout} seconds\n")
                raise RuntimeError(f"Tool timed out; see {log_path}") from error
        elapsed = time.monotonic() - started
        log.write(f"\nreturncode: {process.returncode}\nelapsed_seconds: {elapsed:.6f}\n")
    if process.returncode:
        raise RuntimeError(f"Tool exited {process.returncode}; see {log_path}")
    return {"returncode": process.returncode, "elapsed_seconds": elapsed}
