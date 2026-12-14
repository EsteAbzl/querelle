import asyncio
import logging
from uuid import uuid4

import httpx2
import pytest
from fastapi.testclient import TestClient
from querelle_common.logs import request_id_var

from app.main import create_app
from app.membership import Membership, MembershipClient

SERVER = uuid4()
USER = uuid4()


def client_answering(handler, timeout=2.0):
    return MembershipClient(
        "http://chat", timeout=timeout, transport=httpx2.MockTransport(handler)
    )


async def test_asks_chat_internal_route():
    seen = []

    def handler(request):
        seen.append(request.url)
        return httpx2.Response(200, json={"role": "user"})

    membership = client_answering(handler)
    assert await membership.check(SERVER, USER) is Membership.MEMBER
    await membership.aclose()

    assert str(seen[0]) == f"http://chat/internal/servers/{SERVER}/members/{USER}"


async def test_forwards_the_request_id_to_chat():
    seen = []

    def handler(request):
        seen.append(request.headers.get("X-Request-ID"))
        return httpx2.Response(200)

    membership = client_answering(handler)
    await membership.check(SERVER, USER)
    token = request_id_var.set("conn-1")
    try:
        await membership.check(SERVER, USER)
    finally:
        request_id_var.reset(token)
    await membership.aclose()

    assert seen == [None, "conn-1"]


@pytest.mark.parametrize("status", [403, 404])
async def test_refused_by_chat_means_not_member(status):
    membership = client_answering(lambda request: httpx2.Response(status))

    assert await membership.check(SERVER, USER) is Membership.NOT_MEMBER
    await membership.aclose()


@pytest.mark.parametrize("status", [500, 502, 503, 401])
async def test_unexpected_answer_means_unavailable(status, caplog):
    membership = client_answering(lambda request: httpx2.Response(status))

    with caplog.at_level(logging.WARNING):
        assert await membership.check(SERVER, USER) is Membership.UNAVAILABLE
    await membership.aclose()

    assert "membership_check_failed" in caplog.messages


async def test_chat_down_means_unavailable():
    def handler(request):
        raise httpx2.ConnectError("connexion refusée", request=request)

    membership = client_answering(handler)
    assert await membership.check(SERVER, USER) is Membership.UNAVAILABLE
    await membership.aclose()


async def test_slow_chat_means_unavailable():
    async def handler(request):
        await asyncio.sleep(5)
        return httpx2.Response(200)

    membership = client_answering(handler, timeout=0.1)
    started = asyncio.get_running_loop().time()
    assert await membership.check(SERVER, USER) is Membership.UNAVAILABLE
    await membership.aclose()

    assert asyncio.get_running_loop().time() - started < 1


def test_app_creates_and_closes_the_client():
    app = create_app()
    with TestClient(app):
        assert isinstance(app.state.membership, MembershipClient)
    assert app.state.membership._client.is_closed
