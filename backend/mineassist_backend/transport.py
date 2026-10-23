"""Local HTTP transport with one deadline across socket reads and writes."""
from __future__ import annotations

import math
import socket
from http.client import HTTPConnection
from time import monotonic
from urllib.request import HTTPHandler


class _DeadlineSocket(socket.socket):
    def __init__(self, *args, deadline: float, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.deadline = deadline

    def _remaining_timeout(self) -> None:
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
        super().connect()
        original = self.sock
        # Transfer the connected handle; no duplicate connection or timer thread.
        family, kind, protocol = original.family, original.type, original.proto
        handle = original.detach()
        try:
            self.sock = _DeadlineSocket(family, kind, protocol, fileno=handle, deadline=self.deadline)
        except OSError:
            socket.close(handle)
            raise
        self.sock._remaining_timeout()


class DeadlineHTTPHandler(HTTPHandler):
    def http_open(self, request):
        return self.do_open(_DeadlineHTTPConnection, request)
