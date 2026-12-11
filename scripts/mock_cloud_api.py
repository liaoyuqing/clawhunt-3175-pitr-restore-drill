#!/usr/bin/env python3
"""Mock cloud control-plane API for the AC3 white-list demonstration.

This is an interface stub, not a production console. It speaks the small
subset of the managed-PostgreSQL control-plane contract that the drill uses:

    POST   /instances              create a temporary instance
    GET    /instances/{name}       read it back
    DELETE /instances/{name}       delete it

The data plane is not simulated here. The drill separately proves physical
PITR on a real PostgreSQL 16 instance; this service only proves the control
plane shape and the bastion-only security-group policy. The default security
group is never bound: ingress contains exactly the bastion CIDR supplied by
the caller (the exercise contract uses 10.20.5.0/24).

Usage:
    python scripts/mock_cloud_api.py --port 18080 --bastion-cidr 10.20.5.0/24
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_BASTION = "10.20.5.0/24"
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _json_bytes(payload) -> bytes:
    return (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


class CloudState:
    """In-memory control-plane records; the demo creates one and deletes it."""

    def __init__(self, bastion_cidr: str, host: str = "127.0.0.1", port: int = 5432):
        network = ipaddress.ip_network(bastion_cidr, strict=False)
        if network.prefixlen == 0:
            raise ValueError("bastion_cidr must not be 0.0.0.0/0")
        self.bastion_cidr = str(network)
        self.host = host
        self.port = port
        self.lock = threading.Lock()
        self.instances: dict[str, dict] = {}

    def _record(self, name: str, request_id: str) -> dict:
        return {
            "request_id": request_id,
            "simulated": True,
            "mock": True,
            "note": "mock cloud API interface stub (not a production console)",
            "instance": {
                "name": name,
                "status": "available",
                "endpoint": {"host": self.host, "port": self.port,
                             "database": "restore_drill_" + name,
                             "dsn_masked": "postgresql://drill_user:***@" + self.host
                             + ":" + str(self.port) + "/restore_drill_" + name},
                "security_group": {
                    "name": "sg-" + name,
                    "policy": "bastion-only",
                    "default_sg_bound": False,
                    "ingress": [{"protocol": "tcp", "port": self.port,
                                 "cidr": self.bastion_cidr,
                                 "description": "bastion jump host only"}],
                },
            },
        }

    def create(self, payload: dict) -> tuple[int, dict]:
        name = str(payload.get("name") or "").strip()
        if not NAME_RE.match(name):
            return 400, {"error": {"code": "invalid_name",
                                   "message": "name must match " + NAME_RE.pattern},
                         "simulated": True}
        requested = payload.get("bastion_cidr") or DEFAULT_BASTION
        try:
            network = ipaddress.ip_network(str(requested), strict=False)
        except ValueError as exc:
            return 400, {"error": {"code": "invalid_bastion_cidr", "message": str(exc)}}
        if str(network) != self.bastion_cidr:
            return 422, {"error": {"code": "bastion_mismatch",
                                   "message": "expected " + self.bastion_cidr + ", got " + str(network)}}
        with self.lock:
            if name in self.instances:
                return 409, {"error": {"code": "already_exists", "message": name}}
            record = self._record(name, "req-" + uuid.uuid4().hex[:12])
            record["created_at"] = _now()
            self.instances[name] = record
        return 201, record

    def get(self, name: str) -> tuple[int, dict]:
        with self.lock:
            record = self.instances.get(name)
        if record is None:
            return 404, {"error": {"code": "not_found", "message": name}, "simulated": True}
        return 200, record

    def delete(self, name: str) -> tuple[int, dict]:
        with self.lock:
            record = self.instances.pop(name, None)
        if record is None:
            return 404, {"error": {"code": "not_found", "message": name}, "simulated": True}
        return 200, {"request_id": "req-" + uuid.uuid4().hex[:12], "simulated": True,
                     "instance": {"name": name, "status": "deleted"}, "deleted": True}


class CloudHandler(BaseHTTPRequestHandler):
    server_version = "MockCloudAPI/1.0"

    def log_message(self, fmt, *args):
        if getattr(self.server, "verbose", False):
            print("MOCK_CLOUD_API_LOG " + (fmt % args), flush=True)

    def _send(self, status: int, payload: dict) -> None:
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _name(self) -> str:
        prefix = "/instances/"
        return self.path[len(prefix):] if self.path.startswith(prefix) else ""

    def do_POST(self):
        if self.path != "/instances":
            self._send(404, {"error": {"code": "not_found", "message": self.path}})
            return
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send(400, {"error": {"code": "invalid_json", "message": str(exc)}})
            return
        status, body = self.server.state.create(payload)
        self._send(status, body)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, {"status": "ok", "simulated": True})
            return
        status, body = self.server.state.get(self._name())
        self._send(status, body)

    def do_DELETE(self):
        status, body = self.server.state.delete(self._name())
        self._send(status, body)


def create_server(host: str = "127.0.0.1", port: int = 0,
                  bastion_cidr: str = DEFAULT_BASTION, verbose: bool = False) -> ThreadingHTTPServer:
    state = CloudState(bastion_cidr, host=host)
    server = ThreadingHTTPServer((host, port), CloudHandler)
    server.state = state
    server.verbose = verbose
    return server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="mock cloud control-plane API (interface stub)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--bastion-cidr", default=DEFAULT_BASTION)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    server = create_server(args.host, args.port, args.bastion_cidr, args.verbose)
    host, port = server.server_address[:2]
    print("MOCK_CLOUD_API_LISTENING http://" + str(host) + ":" + str(port), flush=True)
    print("MOCK_CLOUD_API_BASTION " + server.state.bastion_cidr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())