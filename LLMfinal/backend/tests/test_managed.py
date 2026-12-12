from __future__ import annotations

from http.client import HTTPConnection
import json
import threading
import unittest
from unittest.mock import patch
from uuid import uuid4

from mineassist_backend.llm import LLMConfig
from mineassist_backend.managed import ManagedLifecycle
from mineassist_backend.server import create_server


class ManagedLifecycleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.now = 0.0
        self.instance = str(uuid4())
        self.lifecycle = ManagedLifecycle(self.instance, clock=lambda: self.now)
        self.first = str(uuid4())
        self.second = str(uuid4())

    def test_unclaimed_instance_exits_once_after_idle_grace(self) -> None:
        self.now = 59
        self.assertFalse(self.lifecycle.should_exit())
        self.now = 60
        self.assertTrue(self.lifecycle.should_exit())
        self.assertFalse(self.lifecycle.should_exit())
        self.assertFalse(self.lifecycle.begin_job())
        with self.assertRaises(ValueError):
            self.lifecycle.lease(self.instance, self.first, "renew")

    def test_other_client_keeps_creator_instance_alive(self) -> None:
        self.lifecycle.lease(self.instance, self.first, "renew")
        self.lifecycle.lease(self.instance, self.second, "renew")
        self.lifecycle.lease(self.instance, self.first, "release")
        self.now = 20
        self.lifecycle.lease(self.instance, self.second, "renew")
        self.assertFalse(self.lifecycle.should_exit())
        self.now = 49
        self.assertFalse(self.lifecycle.should_exit())
        self.now = 51
        self.assertFalse(self.lifecycle.should_exit())
        self.now = 110
        self.assertFalse(self.lifecycle.should_exit())
        self.now = 111
        self.assertTrue(self.lifecycle.should_exit())

    def test_active_analysis_survives_expired_leases(self) -> None:
        self.lifecycle.lease(self.instance, self.first, "renew")
        self.assertTrue(self.lifecycle.begin_job())
        self.now = 200
        self.assertFalse(self.lifecycle.should_exit())
        self.lifecycle.end_job()
        self.assertFalse(self.lifecycle.should_exit())
        self.now = 260
        self.assertTrue(self.lifecycle.should_exit())

    def test_invalid_ids_actions_and_instance_are_rejected(self) -> None:
        for instance, client, action in ((str(uuid4()), self.first, "renew"), (self.instance, "not-a-uuid", "renew"), (self.instance, self.first, "kill")):
            with self.assertRaises(ValueError):
                self.lifecycle.lease(instance, client, action)
        self.assertEqual({}, self.lifecycle.leases)

    def test_client_limit_and_expiry_recovery(self) -> None:
        for _ in range(16):
            self.lifecycle.lease(self.instance, str(uuid4()), "renew")
        with self.assertRaises(ValueError):
            self.lifecycle.lease(self.instance, self.first, "renew")
        self.now = 31
        self.lifecycle.lease(self.instance, self.first, "renew")
        self.assertEqual(1, len(self.lifecycle.leases))


class ManagedHttpTest(unittest.TestCase):
    def setUp(self) -> None:
        self.instance = str(uuid4())
        self.server = create_server(port=0, llm_config=LLMConfig(), managed_instance=self.instance)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.cleanup_server)

    def cleanup_server(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, method: str, path: str, data: dict | None = None, origin: str | None = None) -> tuple[int, dict]:
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        headers = {"Content-Type": "application/json"}
        if origin is not None:
            headers["Origin"] = origin
        connection.request(method, path, body=None if data is None else json.dumps(data).encode(), headers=headers)
        response = connection.getresponse()
        payload = json.loads(response.read())
        status = response.status
        connection.close()
        return status, payload

    def test_health_and_lease_roundtrip(self) -> None:
        status, payload = self.request("GET", "/health")
        self.assertEqual(200, status)
        self.assertEqual({"instanceId": self.instance, "leaseProtocolVersion": 1}, payload["managed"])
        data = {"instanceId": self.instance, "clientId": str(uuid4()), "action": "renew"}
        self.assertEqual((200, {"status": "ok"}), self.request("POST", "/managed/lease", data))
        self.assertFalse(self.server.managed.should_exit())
        data["action"] = "release"
        self.assertEqual(200, self.request("POST", "/managed/lease", data)[0])

    def test_readiness_does_not_probe_or_restart_the_model(self) -> None:
        with patch.object(self.server.llm_provider, "status", side_effect=AssertionError("Readiness must not inspect the model")):
            status, payload = self.request("GET", "/health?readiness=1")
        self.assertEqual(200, status)
        self.assertIsNone(payload["llm"])
        self.assertEqual(self.instance, payload["managed"]["instanceId"])

    def test_lease_keeps_existing_origin_and_input_guards(self) -> None:
        data = {"instanceId": self.instance, "clientId": str(uuid4()), "action": "renew"}
        self.assertEqual(403, self.request("POST", "/managed/lease", data, "https://example.com")[0])
        for malformed in ({}, {**data, "pid": 123}, {**data, "clientId": None}, {**data, "instanceId": str(uuid4())}):
            self.assertEqual(422, self.request("POST", "/managed/lease", malformed)[0])

    def test_manual_backend_has_no_lease_or_idle_exit(self) -> None:
        self.server.managed = None
        self.assertNotIn("managed", self.request("GET", "/health")[1])
        self.assertEqual(404, self.request("POST", "/managed/lease", {})[0])
        self.server.service_actions()
        self.assertEqual(200, self.request("GET", "/health")[0])
