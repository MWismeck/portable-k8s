import asyncio
import json
from http import HTTPStatus

from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from orders_worker.application.use_cases import CheckReadiness


class ProbeServer:
    def __init__(self, check_readiness: CheckReadiness, port: int) -> None:
        self._check_readiness = check_readiness
        self._port = port
        self._server: asyncio.Server | None = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, host="0.0.0.0", port=self._port)

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            request_line = await asyncio.wait_for(reader.readline(), timeout=5)
            parts = request_line.decode(errors="replace").split()
            path = parts[1] if len(parts) >= 2 else ""
            status, content_type, body = await self._route(path)
            writer.write(
                f"HTTP/1.1 {status.value} {status.phrase}\r\n"
                f"Content-Type: {content_type}\r\n"
                f"Content-Length: {len(body)}\r\n"
                "Connection: close\r\n\r\n".encode()
                + body
            )
            await writer.drain()
        except (TimeoutError, ConnectionError):
            pass
        finally:
            writer.close()

    async def _route(self, path: str) -> tuple[HTTPStatus, str, bytes]:
        if path == "/healthz":
            return HTTPStatus.OK, "application/json", b'{"status":"ok"}'
        if path == "/readyz":
            checks = await self._check_readiness()
            status = HTTPStatus.OK if all(checks.values()) else HTTPStatus.SERVICE_UNAVAILABLE
            return status, "application/json", json.dumps(checks).encode()
        if path == "/metrics":
            return HTTPStatus.OK, CONTENT_TYPE_LATEST, generate_latest()
        return HTTPStatus.NOT_FOUND, "text/plain", b"not found"
