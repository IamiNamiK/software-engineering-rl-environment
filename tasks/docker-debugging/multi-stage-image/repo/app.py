"""Inventory service HTTP entry point."""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pydantic import BaseModel

PORT = 8000
SERVICE_NAME = "inventory-api"


class ServiceInfo(BaseModel):
    """Payload returned by the root endpoint."""

    service: str
    version: str


class InventoryHandler(BaseHTTPRequestHandler):
    server_version = "InventoryService/1.0"

    def do_GET(self) -> None:  # noqa: N802 - required by http.server
        if self.path == "/healthz":
            self._respond(200, {"status": "ok"})
            return
        if self.path == "/":
            info = ServiceInfo(
                service=SERVICE_NAME,
                version=os.environ.get("APP_VERSION", "0.1.0"),
            )
            self._respond(200, info.model_dump())
            return
        self._respond(404, {"error": "not found"})

    def _respond(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), InventoryHandler)
    server.serve_forever()


if __name__ == "__main__":
    main()
