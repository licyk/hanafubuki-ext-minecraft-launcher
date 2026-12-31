"""Transport-neutral domain failures (the v2 SDK has no RpcError)."""
INVALID_PARAMS = -32602
REQUEST_FAILED = -32003
UNAVAILABLE = -32001


class RpcError(RuntimeError):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code
        self.message = message
