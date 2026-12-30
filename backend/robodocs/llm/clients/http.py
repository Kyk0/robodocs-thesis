"""HTTP layer of the model clients: one client, timeouts, deadline, retries, errors."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import Any, TypeVar

import httpx
from tenacity import (
    RetryCallState,
    RetryError,
    Retrying,
    retry_if_exception_type,
    stop_after_attempt,
    stop_after_delay,
)

from robodocs.llm.errors import ModelServerResponseError, ModelServerUnavailable
from robodocs.llm.settings import EndpointSettings

_RETRY_STATUS = frozenset({408, 429, 500, 502, 503, 504})
_MAX_WAIT_S = 10.0

T = TypeVar("T")
R = TypeVar("R")


class _RetryableStatus(Exception):
    def __init__(self, response: httpx.Response) -> None:
        super().__init__(f"HTTP {response.status_code}")
        self.response = response


def _kind(error: BaseException | None) -> str:
    if isinstance(error, _DeadlineReached | httpx.TimeoutException):
        return "timeout"
    return "status" if isinstance(error, _RetryableStatus) else "unreachable"


class _DeadlineReached(Exception):
    def __init__(self, last_error: BaseException | None) -> None:
        super().__init__("deadline reached")
        self.last_error = last_error


class Deadline:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self._end = time.monotonic() + seconds

    def left(self) -> float:
        return self._end - time.monotonic()

    def passed(self) -> bool:
        return self.left() <= 0


def _retry_after_s(error: BaseException | None) -> float | None:
    if not isinstance(error, _RetryableStatus):
        return None
    raw = error.response.headers.get("retry-after", "")
    try:
        return max(0.0, float(raw))
    except ValueError:
        return None


class HttpEndpoint:
    def __init__(self, settings: EndpointSettings, *, transport: httpx.BaseTransport | None = None):
        self.settings = settings
        headers = {"Authorization": f"Bearer {settings.api_key}"} if settings.api_key else {}
        self._client = httpx.Client(
            base_url=settings.base_url,
            headers=headers,
            timeout=self._timeout(settings.deadline_s),
            transport=transport,
        )

    def url(self, path: str) -> str:
        return f"{self.settings.base_url}{path}"

    def close(self) -> None:
        self._client.close()

    def _timeout(self, left: float) -> httpx.Timeout:
        s = self.settings
        return httpx.Timeout(min(s.read_timeout_s, left), connect=min(s.connect_timeout_s, left))

    def _retrying(self, deadline: Deadline) -> Retrying:
        def wait(state: RetryCallState) -> float:
            error = state.outcome.exception() if state.outcome else None
            backoff = self.settings.backoff_s * 2 ** (state.attempt_number - 1)
            wanted = _retry_after_s(error)
            return max(
                0.0, min(backoff if wanted is None else wanted, _MAX_WAIT_S, deadline.left())
            )

        return Retrying(
            stop=stop_after_attempt(self.settings.retries + 1) | stop_after_delay(deadline.seconds),
            wait=wait,
            retry=retry_if_exception_type((httpx.TransportError, _RetryableStatus)),
            reraise=False,
        )

    def _reason(self, error: BaseException | None) -> str:
        if isinstance(error, _DeadlineReached):
            reason = f"gave no answer within the {self.settings.deadline_s:g} s deadline"
            if error.last_error is not None:
                reason += f"; last attempt {self._reason(error.last_error)}"
            return reason
        if isinstance(error, _RetryableStatus):
            return f"answered HTTP {error.response.status_code}"
        if isinstance(error, httpx.TimeoutException):
            return f"timed out ({type(error).__name__})"
        return f"could not be reached ({type(error).__name__})"

    def _unavailable(
        self, path: str, error: BaseException | None, attempts: int = 0
    ) -> ModelServerUnavailable:
        after = f" after {attempts} attempt(s)" if attempts else ""
        return ModelServerUnavailable(
            f"model server {self._reason(error)}{after}", url=self.url(path), kind=_kind(error)
        )

    def _check_status(self, path: str, response: httpx.Response) -> None:
        if response.status_code in _RETRY_STATUS:
            raise _RetryableStatus(response)
        if response.is_error:
            response.read()
            raise ModelServerResponseError(
                f"model server rejected the request with HTTP {response.status_code}: "
                f"{response.text[:300]}",
                url=self.url(path),
                status_code=response.status_code,
            )

    def _with_retries(self, path: str, deadline: Deadline, attempt: Callable[[], T]) -> T:
        last_error: list[BaseException] = []

        def guarded() -> T:
            if deadline.passed():
                raise _DeadlineReached(last_error[-1] if last_error else None)
            try:
                return attempt()
            except Exception as e:
                last_error.append(e)
                raise

        try:
            return self._retrying(deadline)(guarded)
        except _DeadlineReached as e:
            raise self._unavailable(path, e) from e.last_error
        except RetryError as e:
            last = e.last_attempt
            raise self._unavailable(path, last.exception(), last.attempt_number) from e

    def post_json(self, path: str, body: dict[str, Any]) -> Any:
        deadline = Deadline(self.settings.deadline_s)

        def attempt() -> httpx.Response:
            response = self._client.post(path, json=body, timeout=self._timeout(deadline.left()))
            self._check_status(path, response)
            return response

        response = self._with_retries(path, deadline, attempt)
        try:
            return response.json()
        except ValueError as e:
            raise ModelServerResponseError(
                "model server answered with a body that is not JSON",
                url=self.url(path),
                status_code=response.status_code,
            ) from e

    @contextmanager
    def stream_post(
        self, path: str, body: dict[str, Any]
    ) -> Iterator[tuple[httpx.Response, Deadline]]:
        deadline = Deadline(self.settings.deadline_s)

        def attempt() -> httpx.Response:
            request = self._client.build_request(
                "POST", path, json=body, timeout=self._timeout(deadline.left())
            )
            response = self._client.send(request, stream=True)
            try:
                self._check_status(path, response)
            except BaseException:
                response.close()
                raise
            return response

        response = self._with_retries(path, deadline, attempt)
        try:
            yield response, deadline
        except httpx.TimeoutException as e:
            raise ModelServerUnavailable(
                "model server stopped sending in the middle of the answer", url=self.url(path)
            ) from e
        except httpx.TransportError as e:
            raise ModelServerUnavailable(
                f"connection lost in the middle of the answer ({type(e).__name__})",
                url=self.url(path),
            ) from e
        finally:
            response.close()

    def deadline_error(self, path: str) -> ModelServerUnavailable:
        return ModelServerUnavailable(
            f"answer not complete within the {self.settings.deadline_s:g} s deadline",
            url=self.url(path),
            kind="timeout",
        )

    def is_healthy(self) -> bool:
        try:
            response = self._client.get("/health", timeout=self.settings.connect_timeout_s)
        except httpx.HTTPError:
            return False
        return response.status_code == 200


class HttpModelClient:
    def __init__(
        self, settings: EndpointSettings, *, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._http = HttpEndpoint(settings, transport=transport)

    @property
    def settings(self) -> EndpointSettings:
        return self._http.settings

    def is_healthy(self) -> bool:
        return self._http.is_healthy()

    def close(self) -> None:
        self._http.close()

    @staticmethod
    def _in_batches(items: Sequence[T], size: int, call: Callable[[list[T]], list[R]]) -> list[R]:
        out: list[R] = []
        for start in range(0, len(items), size):
            out += call(list(items[start : start + size]))
        return out
