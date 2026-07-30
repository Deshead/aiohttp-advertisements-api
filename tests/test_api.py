from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from aiohttp.test_utils import TestClient, TestServer

from app import create_app


@pytest.fixture
async def client(tmp_path) -> AsyncIterator[TestClient]:
    database_path = tmp_path / "test.db"
    app = create_app(
        f"sqlite+aiosqlite:///{database_path.as_posix()}",
    )
    client = TestClient(TestServer(app))
    await client.start_server()

    try:
        yield client
    finally:
        await client.close()


async def test_api_index_describes_aiohttp_and_editing(
    client: TestClient,
) -> None:
    response = await client.get("/")

    assert response.status == 200
    body = await response.json()
    assert body["name"] == "Advertisements API"
    assert body["framework"] == "aiohttp"
    assert {"title", "description", "owner"} == set(body["editable_fields"])
    assert {"GET", "POST", "PATCH", "PUT", "DELETE"} <= {
        endpoint["method"] for endpoint in body["endpoints"]
    }


async def test_health(client: TestClient) -> None:
    response = await client.get("/health")

    assert response.status == 200
    assert await response.json() == {
        "status": "ok",
        "framework": "aiohttp",
    }


async def test_full_crud(client: TestClient) -> None:
    create_response = await client.post(
        "/advertisements",
        json={
            "title": "Продам велосипед",
            "description": "В хорошем состоянии",
            "owner": "Иван",
        },
    )

    assert create_response.status == 201
    created = await create_response.json()
    advertisement_id = created["id"]
    assert created["title"] == "Продам велосипед"
    assert created["created_at"]
    assert create_response.headers["Location"] == (
        f"/advertisements/{advertisement_id}"
    )

    get_response = await client.get(
        f"/advertisements/{advertisement_id}",
    )
    assert get_response.status == 200
    assert await get_response.json() == created

    patch_response = await client.patch(
        f"/advertisements/{advertisement_id}",
        json={"title": "Продам городской велосипед"},
    )
    assert patch_response.status == 200
    patched = await patch_response.json()
    assert patched["title"] == "Продам городской велосипед"
    assert patched["description"] == created["description"]

    put_response = await client.put(
        f"/advertisements/{advertisement_id}",
        json={
            "title": "Велосипед продан",
            "description": "Объявление закрыто",
            "owner": "Иван",
        },
    )
    assert put_response.status == 200
    updated = await put_response.json()
    assert updated["title"] == "Велосипед продан"
    assert updated["description"] == "Объявление закрыто"

    list_response = await client.get("/advertisements")
    assert list_response.status == 200
    assert await list_response.json() == [updated]

    delete_response = await client.delete(
        f"/advertisements/{advertisement_id}",
    )
    assert delete_response.status == 200
    assert await delete_response.json() == {"status": "deleted"}

    missing_response = await client.get(
        f"/advertisements/{advertisement_id}",
    )
    assert missing_response.status == 404
    assert await missing_response.json() == {
        "error": "Advertisement not found",
    }


@pytest.mark.parametrize(
    ("payload", "expected_error"),
    [
        (
            {
                "title": "Объявление без владельца",
                "description": "Описание",
            },
            "Required fields are missing",
        ),
        (
            {
                "title": "",
                "description": "Описание",
                "owner": "Иван",
            },
            "Validation error",
        ),
        (
            {
                "title": "Заголовок",
                "description": "Описание",
                "owner": "Иван",
                "created_at": "2026-07-30",
            },
            "Unknown fields",
        ),
    ],
)
async def test_create_validation(
    client: TestClient,
    payload: dict[str, str],
    expected_error: str,
) -> None:
    response = await client.post("/advertisements", json=payload)

    assert response.status == 400
    assert (await response.json())["error"] == expected_error


async def test_invalid_json(client: TestClient) -> None:
    response = await client.post(
        "/advertisements",
        data="{not valid json}",
        headers={"Content-Type": "application/json"},
    )

    assert response.status == 400
    assert await response.json() == {"error": "Invalid JSON"}


async def test_non_json_content_type_is_rejected(
    client: TestClient,
) -> None:
    response = await client.post(
        "/advertisements",
        data="{}",
        headers={"Content-Type": "text/plain"},
    )

    assert response.status == 415
    assert await response.json() == {
        "error": "Content-Type must be application/json",
    }


async def test_unknown_charset_is_invalid_json(
    client: TestClient,
) -> None:
    response = await client.post(
        "/advertisements",
        data=b"{}",
        headers={
            "Content-Type": "application/json; charset=unknown-charset",
        },
    )

    assert response.status == 400
    assert await response.json() == {"error": "Invalid JSON"}


async def test_empty_patch_is_rejected(client: TestClient) -> None:
    create_response = await client.post(
        "/advertisements",
        json={
            "title": "Заголовок",
            "description": "Описание",
            "owner": "Иван",
        },
    )
    advertisement_id = (await create_response.json())["id"]

    response = await client.patch(
        f"/advertisements/{advertisement_id}",
        json={},
    )

    assert response.status == 400
    assert await response.json() == {
        "error": "At least one field is required",
    }


async def test_put_requires_all_fields(client: TestClient) -> None:
    create_response = await client.post(
        "/advertisements",
        json={
            "title": "Заголовок",
            "description": "Описание",
            "owner": "Иван",
        },
    )
    advertisement_id = (await create_response.json())["id"]

    response = await client.put(
        f"/advertisements/{advertisement_id}",
        json={"title": "Новый заголовок"},
    )

    assert response.status == 400
    assert (await response.json())["error"] == "Required fields are missing"


async def test_created_at_cannot_be_edited(client: TestClient) -> None:
    create_response = await client.post(
        "/advertisements",
        json={
            "title": "Заголовок",
            "description": "Описание",
            "owner": "Иван",
        },
    )
    advertisement_id = (await create_response.json())["id"]

    response = await client.patch(
        f"/advertisements/{advertisement_id}",
        json={"created_at": "2000-01-01T00:00:00+00:00"},
    )

    assert response.status == 400
    assert (await response.json())["error"] == "Unknown fields"


async def test_method_not_allowed_preserves_allow_header(
    client: TestClient,
) -> None:
    response = await client.put("/advertisements")

    assert response.status == 405
    allowed_methods = {
        method.strip() for method in response.headers["Allow"].split(",")
    }
    assert {"GET", "HEAD", "POST"} <= allowed_methods
    assert await response.json() == {"error": "Method Not Allowed"}


@pytest.mark.parametrize("advertisement_id", ["abc", "0", "-1"])
async def test_invalid_advertisement_id(
    client: TestClient,
    advertisement_id: str,
) -> None:
    response = await client.get(
        f"/advertisements/{advertisement_id}",
    )

    assert response.status == 400


async def test_singular_routes_are_supported(client: TestClient) -> None:
    create_response = await client.post(
        "/advertisement",
        json={
            "title": "Заголовок",
            "description": "Описание",
            "owner": "Иван",
        },
    )
    advertisement_id = (await create_response.json())["id"]

    assert create_response.status == 201
    get_response = await client.get(
        f"/advertisement/{advertisement_id}",
    )
    assert get_response.status == 200
    delete_response = await client.delete(
        f"/advertisement/{advertisement_id}",
    )
    assert delete_response.status == 200
