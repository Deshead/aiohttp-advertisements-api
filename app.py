from __future__ import annotations

import os

from aiohttp import web

from database import setup_database
from errors import error_middleware
from views import routes


def create_app(database_url: str | None = None) -> web.Application:
    """Create and configure the aiohttp application."""
    app = web.Application(middlewares=[error_middleware])
    setup_database(app, database_url)
    app.add_routes(routes)
    return app


if __name__ == "__main__":
    web.run_app(
        create_app(),
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8080")),
    )
