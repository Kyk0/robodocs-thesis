"""Errors raised by the model clients."""


class ModelServerError(RuntimeError):
    def __init__(self, message: str, *, url: str) -> None:
        super().__init__(f"{message} ({url})")
        self.url = url


class ModelServerUnavailable(ModelServerError):
    def __init__(self, message: str, *, url: str, kind: str = "unreachable") -> None:
        super().__init__(message, url=url)
        self.kind = kind


class ModelServerResponseError(ModelServerError):
    def __init__(self, message: str, *, url: str, status_code: int | None = None) -> None:
        super().__init__(message, url=url)
        self.status_code = status_code
