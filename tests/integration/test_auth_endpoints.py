from httpx import AsyncClient


async def test_register_creates_user_and_organization(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@acme.com",
            "password": "hunter2-hunter2",
            "organization_name": "Acme Corp",
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "owner@acme.com"
    assert body["role"] == "admin"


async def test_register_rejects_duplicate_email(client: AsyncClient) -> None:
    payload = {
        "email": "owner@acme.com",
        "password": "hunter2-hunter2",
        "organization_name": "Acme Corp",
    }
    await client.post("/api/v1/auth/register", json=payload)

    response = await client.post("/api/v1/auth/register", json=payload)

    assert response.status_code == 409


async def test_login_returns_jwt_for_correct_credentials(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@acme.com",
            "password": "hunter2-hunter2",
            "organization_name": "Acme Corp",
        },
    )

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@acme.com", "password": "hunter2-hunter2"},
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


async def test_login_rejects_wrong_password(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@acme.com",
            "password": "hunter2-hunter2",
            "organization_name": "Acme Corp",
        },
    )

    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@acme.com", "password": "wrong-password"},
    )

    assert response.status_code == 401


async def test_create_api_key_requires_authentication(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/api-keys", json={"name": "ci-key"})

    assert response.status_code == 401


async def test_create_api_key_with_jwt_then_use_it(client: AsyncClient) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@acme.com",
            "password": "hunter2-hunter2",
            "organization_name": "Acme Corp",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "owner@acme.com", "password": "hunter2-hunter2"},
    )
    token = login.json()["access_token"]

    create_key = await client.post(
        "/api/v1/auth/api-keys",
        json={"name": "ci-key"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert create_key.status_code == 201
    body = create_key.json()
    assert body["api_key"].startswith("gw_")

    # The freshly issued API key should itself authenticate on a follow-up call.
    second_key = await client.post(
        "/api/v1/auth/api-keys",
        json={"name": "second-key"},
        headers={"X-API-Key": body["api_key"]},
    )
    assert second_key.status_code == 201
