from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiohttp import web


Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]


class APIError(Exception):
    """An expected client-facing API error."""

    def __init__(
        self,
        status: int,
        message: str,
        *,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details


@web.middleware
async def error_middleware(
    request: web.Request,
    handler: Handler,
) -> web.StreamResponse:
    try:
        return await handler(request)
    except APIError as error:
        payload: dict[str, Any] = {"error": error.message}
        if error.details is not None:
            payload["details"] = error.details
        return web.json_response(payload, status=error.status)
    except web.HTTPException as error:
        headers = {
            name: value
            for name, value in error.headers.items()
            if name.lower() not in {"content-length", "content-type"}
        }
        return web.json_response(
            {"error": error.reason or "HTTP error"},
            status=error.status,
            headers=headers,
        )
    except Exception:
        request.app.logger.exception("Unhandled error while processing request")
        return web.json_response(
            {"error": "Internal server error"},
            status=500,
        )
