from __future__ import annotations

import argparse
import json
import threading
import socket
import os
import ipaddress
import traceback
from time import monotonic
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlsplit

from . import __version__, cancellation
from .graph import build_structure_graph
from .parser import RequestValidationError, parse_request
from .rules import analyze_request
from .rag import KnowledgeRetriever, load_documents, retrieval_query, retrieve_for_player
from .llm import LLMConfig, create_provider
from .embeddings import OllamaEmbeddingProvider
from .response import generate_response
from .router import route_question
from .transport import DeadlineSocket
from .managed import ManagedLifecycle
from .designs import DesignCatalog, valid_reference
from .intent import infer_goal
from .redstone_evidence import retrieval_hints
from .play_log import PlayLog

API_VERSION = 1
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MAX_REQUEST_BYTES = 1_048_576
REQUEST_READ_TIMEOUT = 5.0
REJECTION_READ_TIMEOUT = 0.05


class MineAssistRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "MineAssistBackend"

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(REQUEST_READ_TIMEOUT)

    def do_GET(self) -> None:
        if not self._validate_local_request():
            return
        if self._path() == "/build/catalog":
            self._send_json(HTTPStatus.OK, {"status": "ok", "buildSchemaVersion": 1, "designs": self.server.design_catalog.summaries()})
            return
        if self._path() != "/health":
            self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Endpoint not found")
            return

        self._send_json(
            HTTPStatus.OK,
            {
                "status": "ok",
                "service": "mineassist-backend",
                "version": __version__,
                "apiVersion": API_VERSION,
                "llm": None if urlsplit(self.path).query == "readiness=1" else self.server.llm_provider.status(),
                "retrieval": self.server.retriever.status(),
                "playLog": self.server.play_log is not None,
                "capabilities": ["build.catalog.v1"],
                "buildSchemaVersions": [1],
                "catalog": {"available": len(self.server.design_catalog.summaries()), "rejected": self.server.design_catalog.rejected_count},
                **({"managed": self.server.managed.status()} if self.server.managed else {}),
            },
        )

    def do_POST(self) -> None:
        if not self._validate_local_request():
            return
        path = self._path()
        if path not in {"/echo", "/parse", "/graph", "/analyze", "/retrieve", "/assist", "/route", "/managed/lease", "/build/resolve", "/logic/intent"}:
            self._send_error(HTTPStatus.NOT_FOUND, "not_found", "Endpoint not found")
            return

        request = self._read_json_object()
        if request is None:
            return

        if path == "/logic/intent":
            try:
                route_question(request.get("question"))  # Reuse the established question bounds.
            except RequestValidationError as error:
                self._send_error(HTTPStatus.UNPROCESSABLE_ENTITY, "invalid_request", str(error))
                return
            self._assistant_job(lambda: infer_goal(request["question"], self.server.llm_provider,
                                                  enabled=self.server.llm_config.provider != "disabled"), log_request=request)
            return

        if path == "/build/resolve":
            if set(request) != {"designId", "revision"} or not valid_reference(request["designId"], request["revision"]):
                self._send_error(HTTPStatus.UNPROCESSABLE_ENTITY, "invalid_design_ref", "Exact design ID and integer revision are required")
                return
            design = self.server.design_catalog.resolve(request["designId"], request["revision"])
            if design is None:
                self._send_error(HTTPStatus.NOT_FOUND, "design_not_available", "No verified design matches this reference")
                return
            self._send_json(HTTPStatus.OK, {"status": "ok", "buildSchemaVersion": 1, "blueprint": design})
            return

        if path == "/managed/lease":
            if self.server.managed is None:
                self._send_error(HTTPStatus.NOT_FOUND, "not_managed", "Manual Backend has no managed lifecycle")
                return
            try:
                if set(request) != {"instanceId", "clientId", "action"} or not all(isinstance(value, str) for value in request.values()):
                    raise ValueError("Invalid lease request")
                self.server.managed.lease(request["instanceId"], request["clientId"], request["action"])
            except (ValueError, AttributeError) as error:
                self._send_error(HTTPStatus.UNPROCESSABLE_ENTITY, "invalid_lease", str(error))
                return
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return

        if path == "/echo":
            self._send_json(HTTPStatus.OK, {"status": "ok", "request": request})
            return

        if path == "/route":
            try:
                route = route_question(request.get("question"))
            except RequestValidationError as error:
                self._send_error(HTTPStatus.UNPROCESSABLE_ENTITY, "invalid_request", str(error))
                return
            self._send_json(HTTPStatus.OK, {"status": "ok", **route.to_dict()})
            return

        try:
            parsed = parse_request(request)
        except RequestValidationError as error:
            self._send_error(HTTPStatus.UNPROCESSABLE_ENTITY, "invalid_request", str(error))
            return
        if path == "/parse":
            self._send_json(HTTPStatus.OK, {"status": "ok", "parsed": parsed.summary()})
            return

        if path == "/assist":
            self._assistant_job(lambda: {"status": "ok", "response": generate_response(parsed, self.server.retriever,
                self.server.llm_provider, llm_enabled=self.server.llm_config.provider != "disabled").to_dict()}, log_request=request)
            return

        if path == "/retrieve":
            findings = analyze_request(parsed).findings if parsed.mode == "engineering" else ()
            query = retrieval_query(parsed.question, tuple(finding.code for finding in findings), player_dimension=parsed.player.dimension if parsed.mode == "basic" else None)
            if parsed.redstone is not None:
                query += " 레드스톤 논리 " + parsed.redstone.goal + " " + retrieval_hints(parsed)
            if parsed.mode == "basic":
                hits = retrieve_for_player(self.server.retriever, parsed.question, parsed.player.dimension)
            else:
                hits = self.server.retriever.retrieve(query, parsed.mode, mechanic_prefix="redstone_") if parsed.redstone is not None else self.server.retriever.retrieve(query, parsed.mode)
            self._send_json(HTTPStatus.OK, {"status": "ok", "retrieval": {"method": hits[0].method if hits else "none", "documents": [hit.to_dict() for hit in hits]}})
            return

        if path == "/analyze":
            self._send_json(
                HTTPStatus.OK,
                {"status": "ok", "analysis": analyze_request(parsed).to_dict()},
            )
            return

        if parsed.structure is None:
            self._send_error(
                HTTPStatus.UNPROCESSABLE_ENTITY,
                "structure_required",
                "Structure context is required to build a graph",
            )
            return
        graph = build_structure_graph(parsed.structure)
        self._send_json(HTTPStatus.OK, {"status": "ok", "graph": graph.summary()})

    def _assistant_job(self, operation, log_request: dict[str, Any] | None = None) -> None:
        if not self.server.assistant_slots.acquire(blocking=False):
            self._send_error(HTTPStatus.TOO_MANY_REQUESTS, "assistant_busy", "Assistant is busy; retry later")
            return
        managed_job = False
        try:
            if self.server.managed is not None:
                managed_job = self.server.managed.begin_job()
                if not managed_job:
                    self._send_error(HTTPStatus.SERVICE_UNAVAILABLE, "managed_stopping", "Managed Backend is stopping")
                    return
            started = monotonic()
            try:
                # Closing the game connection (/ai cancel, disconnect) stops model work and frees the slot.
                with cancellation.watch_client(self.connection):
                    result = operation()
            except cancellation.RequestCancelled:
                self.close_connection = True
                return
            except Exception:  # noqa: BLE001
                # A bug in analysis must still answer the game instead of dropping the connection.
                # The traceback goes to the console only; the response never carries details or context.
                self.log_error("assistant job failed:\n%s", traceback.format_exc())
                self._record_play(log_request, None, monotonic() - started, "internal_error")
                self._send_error(HTTPStatus.INTERNAL_SERVER_ERROR, "internal_error", "Assistant failed to process the request")
                return
            self._record_play(log_request, result, monotonic() - started)
            self._send_json(HTTPStatus.OK, result)
        finally:
            if managed_job:
                self.server.managed.end_job()
            self.server.assistant_slots.release()

    def _record_play(self, request: dict[str, Any] | None, result: dict[str, Any] | None, elapsed: float, error: str | None = None) -> None:
        # Opt-in real-play evaluation log (start-play-log.cmd). Cancelled requests are not recorded.
        if self.server.play_log is not None and request is not None:
            self.server.play_log.record(self._path(), request, result, elapsed, error)

    def log_message(self, format: str, *args: Any) -> None:
        # Avoid logging request bodies or player context. Keep only standard metadata.
        super().log_message(format, *args)

    def _path(self) -> str:
        return urlsplit(self.path).path

    def do_OPTIONS(self) -> None:
        self._send_error(HTTPStatus.FORBIDDEN, "browser_request_forbidden", "Browser API access is not supported")

    def _validate_local_request(self) -> bool:
        hosts = self.headers.get_all("Host", [])
        try:
            parsed = urlsplit("http://" + hosts[0]) if len(hosts) == 1 else None
            valid = (parsed is not None and _is_loopback_host(parsed.hostname or "")
                     and parsed.username is None and parsed.password is None
                     and not parsed.path and not parsed.query and not parsed.fragment
                     and (80 if parsed.port is None else parsed.port) == self.server.server_port)
        except ValueError:
            valid = False
        if not valid:
            self._send_error(HTTPStatus.FORBIDDEN, "invalid_host", "A local Host with the listening port is required")
            return False
        if "Origin" in self.headers or any(value.strip().lower() != "none" for value in self.headers.get_all("Sec-Fetch-Site", [])):
            self._send_error(HTTPStatus.FORBIDDEN, "browser_request_forbidden", "Browser API access is not supported")
            return False
        return True

    def _read_json_object(self) -> dict[str, Any] | None:
        media_types = self.headers.get_all("Content-Type", [])
        if len(media_types) != 1 or media_types[0].split(";", 1)[0].strip().lower() != "application/json":
            self._send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type", "Content-Type must be application/json")
            return None
        if "Transfer-Encoding" in self.headers:
            self._send_error(HTTPStatus.BAD_REQUEST, "unsupported_transfer_encoding", "Transfer-Encoding is not supported")
            return None
        lengths = self.headers.get_all("Content-Length", [])
        if not lengths:
            self._send_error(HTTPStatus.LENGTH_REQUIRED, "length_required", "Content-Length is required")
            return None
        if len(lengths) != 1 or not lengths[0].strip().isascii() or not lengths[0].strip().isdecimal():
            self._send_error(HTTPStatus.BAD_REQUEST, "invalid_length", "Invalid Content-Length")
            return None
        # Compare decimal strings first; hostile huge integers must not reach int().
        normalized_length = lengths[0].strip().lstrip("0") or "0"
        if len(normalized_length) > len(str(MAX_REQUEST_BYTES)):
            self._send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "payload_too_large", "Request body is too large")
            return None
        length = int(normalized_length)
        if length > MAX_REQUEST_BYTES:
            self._send_error(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "payload_too_large", "Request body is too large")
            return None

        try:
            body = self.rfile.read(length)
            if len(body) != length:
                self._send_error(HTTPStatus.BAD_REQUEST, "incomplete_body", "Incomplete request body")
                return None
            payload = json.loads(body.decode("utf-8"), parse_constant=_reject_json_constant)
            _check_json_depth(payload)
        except TimeoutError:
            self._send_error(HTTPStatus.REQUEST_TIMEOUT, "request_timeout", "Request body read timed out")
            return None
        except OSError:
            self.close_connection = True
            return None
        except (UnicodeDecodeError, ValueError, RecursionError):
            self._send_error(HTTPStatus.BAD_REQUEST, "invalid_json", "Request body must be valid UTF-8 JSON")
            return None

        if not isinstance(payload, dict):
            self._send_error(HTTPStatus.BAD_REQUEST, "invalid_payload", "JSON root must be an object")
            return None
        return payload

    def _send_error(self, status: HTTPStatus, code: str, message: str) -> None:
        self._send_json(status, {"status": "error", "code": code, "message": message})

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        try:
            if isinstance(self.connection, DeadlineSocket):
                # Request receipt and model processing have different budgets.
                self.connection.clear_deadline(timeout=REQUEST_READ_TIMEOUT)
            self.send_response(status.value)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            # Disconnects during response delivery are not backend failures.
            self.close_connection = True


class MineAssistServer(ThreadingHTTPServer):
    def __init__(self, host: str, port: int, llm_config: LLMConfig, embedding_config: LLMConfig | None = None, managed_instance: str | None = None,
                 play_log: PlayLog | None = None) -> None:
        if not _is_loopback_host(host):
            raise ValueError("MineAssist Backend must bind to a loopback host")
        # Load once at startup, never read files on every game request.
        self.retriever = KnowledgeRetriever(load_documents(), None if embedding_config is None else OllamaEmbeddingProvider(embedding_config))
        self.design_catalog = DesignCatalog.load()
        self.llm_config = llm_config
        self.llm_provider = create_provider(llm_config)
        self.assistant_slots = threading.BoundedSemaphore(2)
        self.connection_slots = threading.BoundedSemaphore(8)
        self.managed = ManagedLifecycle(managed_instance) if managed_instance is not None else None
        self.play_log = play_log
        super().__init__((host, port), MineAssistRequestHandler)

    def service_actions(self) -> None:
        if self.managed is not None and self.managed.should_exit():
            # shutdown must run outside the serve_forever thread.
            threading.Thread(target=self.shutdown, daemon=True).start()

    def process_request(self, request: socket.socket, client_address: tuple[str, int]) -> None:
        if not self.connection_slots.acquire(blocking=False):
            body = b'{"status":"error","code":"server_busy","message":"Server is busy"}'
            try:
                # Closing before a fast client finishes its headers can reset the
                # connection on Windows and discard the 503. Drain only bounded
                # headers; never wait on a full request body or start a new worker.
                deadline = monotonic() + REJECTION_READ_TIMEOUT
                received = bytearray()
                while len(received) < 8192 and b"\r\n\r\n" not in received:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        break
                    request.settimeout(remaining)
                    chunk = request.recv(8192 - len(received))
                    if not chunk:
                        break
                    received.extend(chunk)
            except OSError:
                pass
            try:
                request.settimeout(REJECTION_READ_TIMEOUT)
                request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json\r\nConnection: close\r\nContent-Length: " + str(len(body)).encode("ascii") + b"\r\n\r\n" + body)
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        bounded_request = request
        try:
            bounded_request = DeadlineSocket.wrap(request, deadline=monotonic() + REQUEST_READ_TIMEOUT)
            super().process_request(bounded_request, client_address)
        except Exception:
            bounded_request.close()
            self.connection_slots.release()
            raise

    def process_request_thread(self, request: socket.socket, client_address: tuple[str, int]) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.connection_slots.release()


def _is_loopback_host(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _reject_json_constant(value: str) -> None:
    raise ValueError("JSON numeric constants must be finite")


def _check_json_depth(value: Any) -> None:
    pending = [(value, 0)]
    while pending:
        current, depth = pending.pop()
        if depth > 32:
            raise ValueError("JSON nesting is too deep")
        if isinstance(current, dict):
            pending.extend((child, depth + 1) for child in current.values())
        elif isinstance(current, list):
            pending.extend((child, depth + 1) for child in current)


def create_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, *, llm_config: LLMConfig | None = None, embedding_config: LLMConfig | None = None, managed_instance: str | None = None,
                  play_log: PlayLog | None = None) -> MineAssistServer:
    return MineAssistServer(host, port, LLMConfig.from_environment() if llm_config is None else llm_config, embedding_config, managed_instance, play_log)


def main() -> None:
    parser = argparse.ArgumentParser(description="MineAssist local backend")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--managed-instance")
    args = parser.parse_args()

    embedding_model = os.environ.get("MINEASSIST_EMBEDDING_MODEL", "").strip()
    embedding_config = None if not embedding_model else LLMConfig("ollama", embedding_model, os.environ.get("MINEASSIST_EMBEDDING_URL", "http://127.0.0.1:11434"))
    llm_config = LLMConfig.from_environment()
    play_log = PlayLog.from_environment({"provider": llm_config.provider, "model": llm_config.model, "temperature": llm_config.temperature})
    server = create_server(args.host, args.port, llm_config=llm_config, embedding_config=embedding_config,
                           managed_instance=args.managed_instance, play_log=play_log)
    print(f"MineAssist Backend {__version__} listening on http://{args.host}:{server.server_port}", flush=True)
    if play_log is not None:
        print(f"실제 플레이 기록을 저장합니다: {play_log.directory}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
