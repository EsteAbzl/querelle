import pytest


@pytest.fixture
def anyio_backend():
    # Les tests marqués @pytest.mark.anyio tournent sur asyncio (comme FastAPI).
    return "asyncio"