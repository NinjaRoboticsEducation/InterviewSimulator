"""Bounded cancellation for native speech tools and the model-server launcher."""

from __future__ import annotations

import signal
import subprocess
import threading
import time
from contextvars import ContextVar

native_cancel: ContextVar[threading.Event | None] = ContextVar("native_cancel", default=None)


def terminate(process: subprocess.Popen) -> None:
    """Terminate only this owned child process, then reap it within two seconds."""
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=2)


def run(args, *, timeout=None, check=False, capture_output=False, input=None, **kwargs):
    cancelled = native_cancel.get()
    if cancelled is None:
        return subprocess.run(
            args, timeout=timeout, check=check, capture_output=capture_output, input=input, **kwargs
        )
    if cancelled.is_set():
        raise InterruptedError("Native operation cancelled")
    if capture_output:
        kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if input is not None:
        kwargs["stdin"] = subprocess.PIPE
    began = time.monotonic()
    with subprocess.Popen(args, **kwargs) as process:
        stdout_chunks: list[object] = []
        stderr_chunks: list[object] = []
        io_threads: list[threading.Thread] = []

        def _write_stdin() -> None:
            if process.stdin is None:
                return
            try:
                process.stdin.write(input)
                process.stdin.flush()
            except OSError:
                pass
            finally:
                try:
                    process.stdin.close()
                except OSError:
                    pass

        def _drain(stream, bucket: list[object]) -> None:
            if stream is None:
                return
            try:
                bucket.append(stream.read())
            except OSError:
                pass
            finally:
                try:
                    stream.close()
                except OSError:
                    pass

        if input is not None:
            t_in = threading.Thread(target=_write_stdin, daemon=True)
            t_in.start()
            io_threads.append(t_in)
        if capture_output:
            t_out = threading.Thread(target=_drain, args=(process.stdout, stdout_chunks), daemon=True)
            t_err = threading.Thread(target=_drain, args=(process.stderr, stderr_chunks), daemon=True)
            t_out.start()
            t_err.start()
            io_threads.extend((t_out, t_err))

        while True:
            try:
                if cancelled.is_set():
                    raise InterruptedError("Native operation cancelled")
                if timeout is not None and time.monotonic() - began >= timeout:
                    raise subprocess.TimeoutExpired(args, timeout)
                process.wait(timeout=0.1)
                break
            except subprocess.TimeoutExpired:
                if timeout is not None and time.monotonic() - began >= timeout:
                    terminate(process)
                    for thread in io_threads:
                        thread.join(timeout=1)
                    raise
            except BaseException:
                terminate(process)
                for thread in io_threads:
                    thread.join(timeout=1)
                raise
        for thread in io_threads:
            thread.join(timeout=2)
        stdout = stdout_chunks[0] if stdout_chunks else None
        stderr = stderr_chunks[0] if stderr_chunks else None
        result = subprocess.CompletedProcess(args, process.returncode, stdout, stderr)
        if check:
            result.check_returncode()
        return result


def serve_native(args, *, env=None) -> None:
    """Forward Ctrl+C/termination to the child even when only the wrapper is signalled."""
    process = subprocess.Popen(args, env=env)
    previous = signal.getsignal(signal.SIGTERM)

    def interrupted(_signal, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupted)
    try:
        code = process.wait()
        if code and code not in {-signal.SIGINT, -signal.SIGTERM}:
            raise subprocess.CalledProcessError(code, args)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            terminate(process)
        finally:
            signal.signal(signal.SIGTERM, previous)
