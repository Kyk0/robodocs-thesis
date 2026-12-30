"""Run the web server: "python -m robodocs"."""

import asyncio

import h11
import uvicorn
from uvicorn.protocols.http.h11_impl import H11Protocol

from robodocs.config import SettingsError, get_settings

READ_TIMEOUT_S = 10
KEEP_ALIVE_S = 5


class ReadTimeoutProtocol(H11Protocol):
    read_timeout_s = READ_TIMEOUT_S
    _read_deadline: asyncio.TimerHandle | None = None

    def connection_made(self, transport) -> None:
        super().connection_made(transport)
        self._start_deadline()

    def data_received(self, data: bytes) -> None:
        if self._read_deadline is None and self.conn.their_state is h11.IDLE:
            self._start_deadline()
        super().data_received(data)
        if self.conn.their_state not in (h11.IDLE, h11.SEND_BODY):
            self._stop_deadline()

    def connection_lost(self, exc) -> None:
        self._stop_deadline()
        super().connection_lost(exc)

    def _start_deadline(self) -> None:
        self._stop_deadline()
        self._read_deadline = self.loop.call_later(self.read_timeout_s, self._read_timed_out)

    def _stop_deadline(self) -> None:
        if self._read_deadline is not None:
            self._read_deadline.cancel()
            self._read_deadline = None

    def _read_timed_out(self) -> None:
        self._read_deadline = None
        if self.transport.is_closing():
            return
        if self.conn.our_state is h11.IDLE and self.cycle is None:
            self.transport.write(
                b"HTTP/1.1 408 Request Timeout\r\ncontent-type: application/json\r\n"
                b"content-length: 30\r\nconnection: close\r\n\r\n"
                b'{"error": "request too slow"}\n'
            )
        self.transport.close()


def config(app, host: str, port: int) -> uvicorn.Config:
    return uvicorn.Config(
        app,
        host=host,
        port=port,
        http=ReadTimeoutProtocol,
        timeout_keep_alive=KEEP_ALIVE_S,
        access_log=False,
        server_header=False,
        log_level="warning",
        lifespan="on",
    )


def main() -> None:
    from robodocs.main import create_app

    settings = get_settings()
    try:
        settings.server.check_exposure()
    except SettingsError as error:
        raise SystemExit(str(error)) from None
    server = settings.server
    uvicorn.Server(config(create_app(settings), server.host, server.port)).run()


if __name__ == "__main__":
    main()
