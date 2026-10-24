"""Leases for opt-in game-managed instances; manual servers never idle-exit."""
from __future__ import annotations

import threading
from time import monotonic
from uuid import UUID


class ManagedLifecycle:
    def __init__(self, instance_id: str, *, clock=monotonic) -> None:
        self.instance_id = str(UUID(instance_id))
        self.clock = clock
        self.lock = threading.Lock()
        self.leases: dict[str, float] = {}
        self.active_jobs = 0
        self.idle_since: float | None = clock()
        self.closing = False

    def status(self) -> dict:
        return {"instanceId": self.instance_id, "leaseProtocolVersion": 1}

    def lease(self, instance_id: str, client_id: str, action: str) -> None:
        if instance_id != self.instance_id or action not in {"renew", "release"}:
            raise ValueError("Invalid managed instance or lease action")
        client_id = str(UUID(client_id))
        with self.lock:
            if self.closing:
                raise ValueError("Managed instance is shutting down")
            now = self.clock()
            self.leases = {key: expiry for key, expiry in self.leases.items() if expiry > now}
            if action == "renew":
                if client_id not in self.leases and len(self.leases) >= 16:
                    raise ValueError("Managed client limit reached")
                self.leases[client_id] = now + 30
                self.idle_since = None
            else:
                self.leases.pop(client_id, None)

    def begin_job(self) -> bool:
        with self.lock:
            if self.closing:
                return False
            self.active_jobs += 1
            self.idle_since = None
            return True

    def end_job(self) -> None:
        with self.lock:
            self.active_jobs -= 1

    def should_exit(self) -> bool:
        with self.lock:
            now = self.clock()
            self.leases = {key: expiry for key, expiry in self.leases.items() if expiry > now}
            if self.leases or self.active_jobs:
                self.idle_since = None
                return False
            if self.idle_since is None:
                self.idle_since = now
            if not self.closing and now - self.idle_since >= 60:
                self.closing = True
                return True
            return False
