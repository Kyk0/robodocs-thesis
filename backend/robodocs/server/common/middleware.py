"""HTTP hardening around the whole app, as one ASGI middleware."""

import json
import time
import urllib.parse

from robodocs import logs as obs
from robodocs.config import Settings

INTERNAL_ERROR = "internal error; the administrator can find it in logs/app.log"
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; "
    "img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
PERMISSIONS = "camera=(), microphone=(), geolocation=(), payment=(), usb=()"
STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}
PUBLIC_GET_PREFIXES = ("/api/stats", "/api/examples", "/api/chunks", "/api/results/")


def security_headers(https: bool) -> list[tuple[bytes, bytes]]:
    out = [
        (b"content-security-policy", CSP.encode()),
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"no-referrer"),
        (b"cross-origin-opener-policy", b"same-origin"),
        (b"cross-origin-resource-policy", b"same-origin"),
        (b"permissions-policy", PERMISSIONS.encode()),
        (b"cache-control", b"no-store"),
    ]
    if https:
        out.append((b"strict-transport-security", b"max-age=31536000"))
    return out


class BodyTooLarge(Exception):
    pass


def origin_allowed(origin: str | None, host: str | None, allowed: tuple[str, ...]) -> bool:
    if not origin:
        return True
    return origin in allowed or urllib.parse.urlparse(origin).netloc == (host or "")


def needs_origin_check(method: str, path: str) -> bool:
    if not (path.startswith("/api/") or path == "/metrics"):
        return False
    if method in ("GET", "HEAD"):
        return not path.startswith(PUBLIC_GET_PREFIXES)
    return method != "OPTIONS"


class HardeningMiddleware:
    def __init__(self, app, settings: Settings, metrics: obs.Metrics):
        self.app = app
        self.limits = settings.limits
        self.cors_origins = settings.server.cors_origins
        self.metrics = metrics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = time.monotonic()
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        extra = security_headers(headers.get("x-forwarded-proto") == "https")
        reply = {"status": 0}
        scope.setdefault("state", {})["log_fields"] = {}

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                reply["status"] = message["status"]
                kept = [
                    (k, v)
                    for k, v in message.get("headers", [])
                    if k.lower() not in {name for name, _ in extra} and k.lower() != b"server"
                ]
                message = {**message, "headers": kept + extra}
            await send(message)

        async def answer(status: int, error: str, headers=()):
            body = json.dumps({"error": error}).encode()
            await send_with_headers(
                {
                    "type": "http.response.start",
                    "status": status,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                        (b"connection", b"close"),
                        *headers,
                    ],
                }
            )
            await send_with_headers({"type": "http.response.body", "body": body})

        try:
            refusal = self._refusal(scope, headers)
            if refusal:
                await answer(*refusal)
            else:
                await self.app(scope, self._limited(receive), send_with_headers)
        except BodyTooLarge:
            if not reply["status"]:
                await answer(413, self._too_large())
        except Exception as error:
            scope["state"]["log_fields"].update(
                error_kind="internal", error=f"{type(error).__name__}: {error}"
            )
            self.metrics.error("internal")
            if not reply["status"]:
                await answer(500, INTERNAL_ERROR)
        finally:
            self._log(scope, reply["status"], started)

    def _too_large(self) -> str:
        return f"send a JSON body of 1 to {self.limits.max_body_bytes} bytes"

    def _refusal(self, scope, headers) -> tuple[int, str] | None:
        limits = self.limits
        if len(scope["headers"]) > limits.max_header_count:
            return 431, f"more than {limits.max_header_count} request headers"
        if any(len(k) + len(v) > limits.max_header_bytes for k, v in scope["headers"]):
            return 431, f"a request header is longer than {limits.max_header_bytes} bytes"
        method, path = scope["method"], scope["path"]
        length = headers.get("content-length")
        if length is not None:
            if not length.isdigit():
                return 400, "Content-Length must be a number"
            if int(length) > limits.max_body_bytes:
                return 413, self._too_large()
        has_body = (length is not None and int(length) > 0) or "transfer-encoding" in headers
        if path.startswith("/api/") and method in STATE_CHANGING and has_body:
            content_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                return 415, "send the body as Content-Type: application/json"
        if needs_origin_check(method, path) and not origin_allowed(
            headers.get("origin"), headers.get("host"), self.cors_origins
        ):
            return 403, "requests from other sites are not allowed (CORS)"
        return None

    def _limited(self, receive):
        left = self.limits.max_body_bytes

        async def wrapped():
            nonlocal left
            message = await receive()
            if message["type"] == "http.request":
                left -= len(message.get("body", b""))
                if left < 0:
                    raise BodyTooLarge
            return message

        return wrapped

    def _log(self, scope, status: int, started: float) -> None:
        route = scope.get("route")
        path = getattr(route, "path", None) or scope["path"]
        self.metrics.request(path, status)
        obs.log(
            "request",
            method=scope["method"],
            path=scope["path"],
            status=status,
            ms=round((time.monotonic() - started) * 1000),
            **scope["state"]["log_fields"],
        )
