"""Persistent `hk-rules batch` worker pool for pytest speed without altering CLI contracts.

Intercepts `subprocess.run([path/to/hk-rules(.exe), ...])` calls made by parity tests
when they use standard captured text mode, sending each argv as ASCII-escaped JSONL to a
long-lived `hk-rules batch <nonce>` process per `(pid, resolved_binary)`. Falls back to
the real `subprocess.run` whenever `HK_RULES_NO_BATCH=1`, on non-standard flags/kwargs,
or when an argument contains NUL or lone UTF-16 surrogates.
"""

from __future__ import annotations

import atexit
import json
import os
import queue
import secrets
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

ORIG_SUBPROCESS_RUN = subprocess.run
_ORIG_POPEN = subprocess.Popen

_WORKERS_LOCK = threading.Lock()
_WORKERS: dict[tuple[int, str], _LeanBatchWorker] = {}

_ALLOWED_KWARGS = frozenset(
    {
        "check",
        "text",
        "universal_newlines",
        "capture_output",
        "stdout",
        "stderr",
        "timeout",
        "encoding",
        "errors",
    }
)


def _drain_stream(stream: Any, out_q: queue.Queue[str | None]) -> None:
    try:
        for line in stream:
            out_q.put(line)
    except Exception:
        pass
    finally:
        out_q.put(None)


class _LeanBatchWorker:
    """Thread-safe persistent client for a single `hk-rules batch <nonce>` process."""

    def __init__(self, binary: Path) -> None:
        self.binary = binary
        self.pid = os.getpid()
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._nonce: str = ""
        self._stdout_q: queue.Queue[str | None] = queue.Queue()
        self._stderr_q: queue.Queue[str | None] = queue.Queue()
        self._out_marker_prefix: str = ""
        self._err_marker: str = ""

    def _start_locked(self) -> None:
        self._stop_locked()
        self._nonce = secrets.token_hex(16)
        self._out_marker_prefix = f"{self._nonce}:OUT:"
        self._err_marker = f"{self._nonce}:ERR"
        self._stdout_q = queue.Queue()
        self._stderr_q = queue.Queue()
        proc = _ORIG_POPEN(
            [str(self.binary), "batch", self._nonce],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        self._proc = proc
        t_out = threading.Thread(
            target=_drain_stream, args=(proc.stdout, self._stdout_q), daemon=True
        )
        t_err = threading.Thread(
            target=_drain_stream, args=(proc.stderr, self._stderr_q), daemon=True
        )
        t_out.start()
        t_err.start()

    def _stop_locked(self) -> None:
        proc = self._proc
        self._proc = None
        if proc is None:
            return
        try:
            if proc.stdin is not None and not proc.stdin.closed:
                proc.stdin.close()
        except OSError:
            pass
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
        except OSError:
            pass
        for stream in (proc.stdout, proc.stderr):
            if stream is not None and not stream.closed:
                try:
                    stream.close()
                except OSError:
                    pass

    def close(self) -> None:
        with self._lock:
            self._stop_locked()

    def _read_until_sentinel(
        self,
        out_q: queue.Queue[str | None],
        deadline: float | None,
        is_stdout: bool,
        orig_args: list[str],
        timeout: float | None,
    ) -> tuple[str, int | None]:
        lines: list[str] = []
        while True:
            remaining = None if deadline is None else max(0.0, deadline - time.monotonic())
            if deadline is not None and remaining <= 0.0:
                raise subprocess.TimeoutExpired(orig_args, timeout if timeout is not None else 0)
            try:
                line = out_q.get(timeout=remaining)
            except queue.Empty as exc:
                raise subprocess.TimeoutExpired(orig_args, timeout if timeout is not None else 0) from exc
            if line is None:
                raise EOFError("hk-rules batch worker closed stream unexpectedly")
            stripped = line.rstrip("\r\n")
            if is_stdout:
                if stripped.startswith(self._out_marker_prefix):
                    rc_str = stripped[len(self._out_marker_prefix) :]
                    return "".join(lines), int(rc_str)
            else:
                if stripped == self._err_marker:
                    return "".join(lines), None
            lines.append(line)

    def invoke(
        self, argv: list[str], orig_args: list[str], timeout: float | None
    ) -> tuple[int, str, str]:
        payload = json.dumps(argv, ensure_ascii=True) + "\n"
        with self._lock:
            last_exc: Exception | None = None
            for attempt in range(2):
                if self._proc is None or self._proc.poll() is not None or self.pid != os.getpid():
                    self.pid = os.getpid()
                    self._start_locked()
                assert self._proc is not None and self._proc.stdin is not None
                deadline = None if timeout is None else (time.monotonic() + float(timeout))
                try:
                    self._proc.stdin.write(payload)
                    self._proc.stdin.flush()
                    out_text, rc = self._read_until_sentinel(
                        self._stdout_q, deadline, True, orig_args, timeout
                    )
                    err_text, _ = self._read_until_sentinel(
                        self._stderr_q, deadline, False, orig_args, timeout
                    )
                    assert rc is not None
                    return rc, out_text, err_text
                except subprocess.TimeoutExpired:
                    self._stop_locked()
                    raise
                except (BrokenPipeError, EOFError, OSError, ValueError) as exc:
                    last_exc = exc
                    self._stop_locked()
                    if attempt == 1:
                        break
            assert last_exc is not None
            raise last_exc


def _get_worker(binary: Path, *, is_bare: bool | None = None) -> _LeanBatchWorker:
    raw = os.fspath(binary)
    bare = (os.path.dirname(raw) == "") if is_bare is None else is_bare
    if bare:
        which_path = shutil.which(raw)
        if not which_path:
            raise FileNotFoundError(f"Executable not found on PATH: {raw}")
        resolved = str(Path(which_path).resolve())
    else:
        resolved = str(Path(raw).resolve())
    key = (os.getpid(), resolved)
    with _WORKERS_LOCK:
        worker = _WORKERS.get(key)
        if worker is None:
            worker = _LeanBatchWorker(Path(resolved))
            _WORKERS[key] = worker
        return worker


def shutdown_all_workers() -> None:
    with _WORKERS_LOCK:
        workers = list(_WORKERS.values())
        _WORKERS.clear()
    for worker in workers:
        worker.close()


atexit.register(shutdown_all_workers)


def _is_batch_eligible(args: Any, kwargs: dict[str, Any]) -> tuple[Path, list[str], bool] | None:
    if os.environ.get("HK_RULES_NO_BATCH") == "1":
        return None
    if not isinstance(args, (list, tuple)) or len(args) < 2:
        return None
    if not set(kwargs.keys()).issubset(_ALLOWED_KWARGS):
        return None

    enc = kwargs.get("encoding")
    if enc is not None and str(enc).lower() not in ("utf-8", "utf8"):
        return None
    is_text = bool(kwargs.get("text") or kwargs.get("universal_newlines") or enc)
    if not is_text:
        return None

    capture_output = bool(kwargs.get("capture_output"))
    if not capture_output:
        if kwargs.get("stdout") is not subprocess.PIPE or kwargs.get("stderr") is not subprocess.PIPE:
            return None

    try:
        exe_str = os.fspath(args[0])
    except TypeError:
        return None
    if not isinstance(exe_str, str):
        return None
    is_bare = os.path.dirname(exe_str) == ""
    exe_path = Path(exe_str)
    if exe_path.name not in ("hk-rules", "hk-rules.exe"):
        return None

    argv: list[str] = []
    for item in args[1:]:
        if not isinstance(item, str):
            return None
        for ch in item:
            code = ord(ch)
            if code == 0 or 0xD800 <= code <= 0xDFFF:
                return None
        argv.append(item)

    if argv[0] == "batch":
        return None

    return exe_path, argv, is_bare


def run_lean_or_passthrough(args: Any, *pargs: Any, **kwargs: Any) -> subprocess.CompletedProcess[Any]:
    if pargs:
        return ORIG_SUBPROCESS_RUN(args, *pargs, **kwargs)
    eligible = _is_batch_eligible(args, kwargs)
    if eligible is None:
        return ORIG_SUBPROCESS_RUN(args, **kwargs)

    exe_path, argv, is_bare = eligible
    timeout = kwargs.get("timeout")
    check = bool(kwargs.get("check"))
    orig_list = [os.fspath(args[0]), *argv]

    try:
        worker = _get_worker(exe_path, is_bare=is_bare)
        rc, out_text, err_text = worker.invoke(argv, orig_list, timeout)
    except subprocess.TimeoutExpired:
        raise
    except (OSError, EOFError, BrokenPipeError, ValueError):
        return ORIG_SUBPROCESS_RUN(args, **kwargs)

    if check and rc != 0:
        raise subprocess.CalledProcessError(rc, orig_list, output=out_text, stderr=err_text)
    return subprocess.CompletedProcess(orig_list, rc, stdout=out_text, stderr=err_text)
