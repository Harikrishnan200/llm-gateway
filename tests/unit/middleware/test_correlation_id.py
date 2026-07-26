from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.middleware.correlation_id import CORRELATION_ID_HEADER, CorrelationIdMiddleware


def make_app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(CorrelationIdMiddleware)

    @app.get("/ping")
    async def ping() -> dict[str, str]:
        return {"status": "ok"}

    return app


async def test_generates_a_correlation_id_when_none_provided() -> None:
    transport = ASGITransport(app=make_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/ping")

    assert CORRELATION_ID_HEADER in response.headers
    assert len(response.headers[CORRELATION_ID_HEADER]) > 0


async def test_echoes_back_a_caller_provided_correlation_id() -> None:
    transport = ASGITransport(app=make_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/ping", headers={CORRELATION_ID_HEADER: "my-trace-123"})

    assert response.headers[CORRELATION_ID_HEADER] == "my-trace-123"


async def test_different_requests_get_different_ids() -> None:
    transport = ASGITransport(app=make_app())
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get("/ping")
        second = await client.get("/ping")

    assert first.headers[CORRELATION_ID_HEADER] != second.headers[CORRELATION_ID_HEADER]
