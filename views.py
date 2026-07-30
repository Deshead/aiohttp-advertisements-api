from __future__ import annotations

import json
from typing import Any

from aiohttp import web
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import SESSION_FACTORY_KEY
from errors import APIError
from models import Advertisement
from schemas import validate_advertisement


routes = web.RouteTableDef()


def get_advertisement_id(request: web.Request) -> int:
    raw_id = request.match_info["advertisement_id"]
    try:
        advertisement_id = int(raw_id)
    except ValueError as error:
        raise APIError(400, "Advertisement id must be an integer") from error

    if advertisement_id < 1:
        raise APIError(400, "Advertisement id must be greater than zero")
    return advertisement_id


async def read_json(request: web.Request) -> Any:
    content_type = request.content_type.lower()
    if content_type != "application/json" and not content_type.endswith("+json"):
        raise APIError(415, "Content-Type must be application/json")

    try:
        return await request.json()
    except (json.JSONDecodeError, UnicodeError, LookupError) as error:
        raise APIError(400, "Invalid JSON") from error


async def get_advertisement(
    session: AsyncSession,
    advertisement_id: int,
) -> Advertisement:
    advertisement = await session.get(Advertisement, advertisement_id)
    if advertisement is None:
        raise APIError(404, "Advertisement not found")
    return advertisement


@routes.get("/")
async def api_index(_: web.Request) -> web.Response:
    return web.json_response(
        {
            "name": "Advertisements API",
            "framework": "aiohttp",
            "message": (
                "API is running. Use Postman, curl or another HTTP client "
                "for POST, PATCH, PUT and DELETE requests."
            ),
            "editable_fields": ["title", "description", "owner"],
            "endpoints": [
                {
                    "method": "GET",
                    "path": "/advertisements",
                    "description": "List all advertisements",
                },
                {
                    "method": "POST",
                    "path": "/advertisements",
                    "description": "Create an advertisement",
                },
                {
                    "method": "GET",
                    "path": "/advertisements/{id}",
                    "description": "Get one advertisement",
                },
                {
                    "method": "PATCH",
                    "path": "/advertisements/{id}",
                    "description": "Edit selected fields",
                },
                {
                    "method": "PUT",
                    "path": "/advertisements/{id}",
                    "description": "Replace all editable fields",
                },
                {
                    "method": "DELETE",
                    "path": "/advertisements/{id}",
                    "description": "Delete an advertisement",
                },
            ],
        },
    )


@routes.get("/health")
async def health(_: web.Request) -> web.Response:
    return web.json_response({"status": "ok", "framework": "aiohttp"})


@routes.post("/advertisement")
@routes.post("/advertisements")
async def create_advertisement(request: web.Request) -> web.Response:
    payload = validate_advertisement(await read_json(request))
    session_factory = request.app[SESSION_FACTORY_KEY]

    async with session_factory() as session:
        advertisement = Advertisement(**payload)
        session.add(advertisement)
        await session.commit()
        await session.refresh(advertisement)
        result = advertisement.to_dict()

    return web.json_response(
        result,
        status=201,
        headers={
            "Location": f"/advertisements/{advertisement.id}",
        },
    )


@routes.get("/advertisement")
@routes.get("/advertisements")
async def list_advertisements(request: web.Request) -> web.Response:
    session_factory = request.app[SESSION_FACTORY_KEY]

    async with session_factory() as session:
        result = await session.scalars(
            select(Advertisement).order_by(Advertisement.id),
        )
        advertisements = [
            advertisement.to_dict() for advertisement in result.all()
        ]

    return web.json_response(advertisements)


@routes.get("/advertisement/{advertisement_id}")
@routes.get("/advertisements/{advertisement_id}")
async def retrieve_advertisement(request: web.Request) -> web.Response:
    advertisement_id = get_advertisement_id(request)
    session_factory = request.app[SESSION_FACTORY_KEY]

    async with session_factory() as session:
        advertisement = await get_advertisement(session, advertisement_id)
        payload = advertisement.to_dict()

    return web.json_response(payload)


@routes.patch("/advertisement/{advertisement_id}")
@routes.put("/advertisement/{advertisement_id}")
@routes.patch("/advertisements/{advertisement_id}")
@routes.put("/advertisements/{advertisement_id}")
async def update_advertisement(request: web.Request) -> web.Response:
    advertisement_id = get_advertisement_id(request)
    payload = validate_advertisement(
        await read_json(request),
        partial=request.method == "PATCH",
    )
    session_factory = request.app[SESSION_FACTORY_KEY]

    async with session_factory() as session:
        advertisement = await get_advertisement(session, advertisement_id)

        for field, value in payload.items():
            setattr(advertisement, field, value)

        await session.commit()
        result = advertisement.to_dict()

    return web.json_response(result)


@routes.delete("/advertisement/{advertisement_id}")
@routes.delete("/advertisements/{advertisement_id}")
async def delete_advertisement(request: web.Request) -> web.Response:
    advertisement_id = get_advertisement_id(request)
    session_factory = request.app[SESSION_FACTORY_KEY]

    async with session_factory() as session:
        advertisement = await get_advertisement(session, advertisement_id)
        await session.delete(advertisement)
        await session.commit()

    return web.json_response({"status": "deleted"})
