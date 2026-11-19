"""Local HTTP transport with one deadline across socket reads and writes."""
from __future__ import annotations

import math
import socket
from http.client import HTTPConnection
from time import monotonic
from urllib.request import HTTPHandler

from . import cancellation


class DeadlineSocket(socket.socket):
    def __init__(self, *args, deadline: float, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.deadline: float | None = deadline

    @classmethod
    def wrap(cls, original: socket.socket, *, deadline: float) -> DeadlineSocket:
        # Transfer ownership; the receiving HTTP worker closes this exact socket.
        family, kind, protocol = original.family, original.type, original.proto
        handle = original.detach()
        try:
            return cls(family, kind, protocol, fileno=handle, deadline=deadline)
        except OSError:
            socket.close(handle)
            raise

    def clear_deadline(self, *, timeout: float) -> None:
        # Response writes use an ordinary timeout, not the expired read budget.
        self.deadline = None
        self.settimeout(timeout)

    def _remaining_timeout(self) -> None:
        if self.deadline is None:
            return
        remaining = self.deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("Local HTTP deadline exceeded")
        self.settimeout(remaining)

    def recv_into(self, buffer, nbytes=0, flags=0):
        # SocketIO (used by HTTPResponse.makefile) delegates each raw read here.
        self._remaining_timeout()
        return super().recv_into(buffer, nbytes, flags)

    def sendall(self, data, flags=0):
        self._remaining_timeout()
        return super().sendall(data, flags)


class _DeadlineHTTPConnection(HTTPConnection):
    def __init__(self, host, *, timeout: float, **kwargs) -> None:
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("A finite positive HTTP deadline is required")
        super().__init__(host, timeout=timeout, **kwargs)
        self.deadline = monotonic() + timeout

    def connect(self) -> None:
        cancellation.check()
        super().connect()
        self.sock = DeadlineSocket.wrap(self.sock, deadline=self.deadline)
        # A cancelled game request shuts this socket down, which ends the model call.
        self._cancellation = cancellation.current()
        cancellation.register_socket(self.sock)
        self.sock._remaining_timeout()

    def close(self) -> None:
        token = getattr(self, "_cancellation", None)
        if token is not None and self.sock is not None:
            token.unregister(self.sock)
        super().close()


class DeadlineHTTPHandler(HTTPHandler):
    def http_open(self, request):
        return self.do_open(_DeadlineHTTPConnection, request)
