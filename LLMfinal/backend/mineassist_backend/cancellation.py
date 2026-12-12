"""Per-request cancellation: stop local model work when the game abandons a request.

The game cancels a question (`/ai cancel`, disconnect, dimension change) by closing
its HTTP connection. Without this module the Backend kept generating until the model
finished, holding one of the two assistant slots and answering "busy" to the next
question. A watcher notices the closed client socket, marks the request cancelled and
shuts down any outbound model connection opened for that request.
"""
from __future__ import annotations

import contextvars
import select
import socket
import threading
from contextlib import contextmanager
from typing import Iterator

WATCH_INTERVAL_SECONDS = 0.2


class RequestCancelled(Exception):
    """The client that asked for this work is gone; do not fall back or answer."""


class Cancellation:
    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._sockets: set[socket.socket] = set()

    @property
    def cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self) -> None:
        with self._lock:
            self._event.set()
            sockets = tuple(self._sockets)
        for sock in sockets:
            _shutdown(sock)

    def register(self, sock: socket.socket) -> None:
        with self._lock:
            if not self._event.is_set():
                self._sockets.add(sock)
                return
        _shutdown(sock)

    def unregister(self, sock: socket.socket) -> None:
        with self._lock:
            self._sockets.discard(sock)


_current: contextvars.ContextVar[Cancellation | None] = contextvars.ContextVar("mineassist_cancellation", default=None)


def current() -> Cancellation | None:
    return _current.get()


def check() -> None:
    token = _current.get()
    if token is not None and token.cancelled:
        raise RequestCancelled("Client abandoned the request")


def register_socket(sock: socket.socket) -> None:
    token = _current.get()
    if token is not None:
        token.register(sock)
        if token.cancelled:
            raise RequestCancelled("Client abandoned the request")


@contextmanager
def watch_client(connection: socket.socket) -> Iterator[Cancellation]:
    """Run the body with a cancellation token tied to the client's connection."""
    token = Cancellation()
    stop = threading.Event()
    watcher = threading.Thread(target=_watch, args=(connection, token, stop), name="MineAssist-cancel-watch", daemon=True)
    reset = _current.set(token)
    watcher.start()
    try:
        yield token
    finally:
        stop.set()
        _current.reset(reset)
        watcher.join(timeout=1.0)


def _watch(connection: socket.socket, token: Cancellation, stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            readable, _, errored = select.select([connection], [], [connection], WATCH_INTERVAL_SECONDS)
        except (OSError, ValueError):
            return
        if stop.is_set():
            return
        if not readable and not errored:
            continue
        try:
            # Peek only; a request body was already read, so readable means EOF or reset.
            data = connection.recv(1, socket.MSG_PEEK)
        except (BlockingIOError, InterruptedError, TimeoutError):
            continue
        except OSError:
            token.cancel()
            return
        if not data:
            token.cancel()
        # Unexpected early bytes (pipelining) are left for the HTTP handler.
        return


def _shutdown(sock: socket.socket) -> None:
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
