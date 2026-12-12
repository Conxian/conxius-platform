"""Tests for the Babylon adapter fail-closed boundary."""

import pytest

from conxian_nexus.adapters.babylon import (
    BabylonAdapter,
    BabylonStakingIndexClient,
    BabylonStakingIndexError,
)
from conxian_nexus.types import NetworkMode, RollupType


_LIVE_STATS = {
    "data": {
        "active_tvl": 111,
        "total_active_tvl": 250_000_000_000,
        "active_finality_providers": 12,
        "total_finality_providers": 30,
        "btc_staking_apr": 0.035,
    }
}


def _client(payload=None, error=None) -> BabylonStakingIndexClient:
    async def fetcher(url: str):
        assert url.endswith("/v2/stats")
        if error is not None:
            raise error
        return payload

    return BabylonStakingIndexClient("https://index.invalid", fetcher=fetcher)


@pytest.fixture
def adapter():
    return BabylonAdapter(mode=NetworkMode.MAINNET)


@pytest.mark.asyncio
async def test_staking_metrics_are_labelled_declared(adapter):
    metrics = await adapter.get_staking_metrics()

    assert metrics.protocol == "babylon"
    assert metrics.data_source == "declared"
    assert metrics.is_active is False


@pytest.mark.asyncio
async def test_health_is_not_claimed_without_a_live_probe(adapter):
    assert await adapter.is_healthy() is False


@pytest.mark.asyncio
async def test_bridge_status_is_labelled_declared(adapter):
    status = await adapter.get_bridge_status()

    assert status.rollup_type == RollupType.BABYLON
    assert status.data_source == "declared"
    assert status.is_healthy is False


@pytest.mark.asyncio
async def test_block_and_network_methods_fail_closed(adapter):
    with pytest.raises(NotImplementedError):
        await adapter.get_block("latest")
    with pytest.raises(NotImplementedError):
        await adapter.get_latest_block_number()
    with pytest.raises(NotImplementedError):
        await adapter.get_transactions_by_block(1)
    with pytest.raises(NotImplementedError):
        await adapter.get_network_status()


# -- Live staking-index client ---------------------------------------------


@pytest.mark.asyncio
async def test_live_metrics_are_labelled_live_and_mapped():
    adapter = BabylonAdapter(staking_index_client=_client(_LIVE_STATS))

    metrics = await adapter.get_staking_metrics()

    assert metrics.data_source == "live"
    assert metrics.is_active is True
    assert metrics.tvl_sats == 250_000_000_000
    assert metrics.apy_bps == 350  # 0.035 APR -> 350 bps
    assert metrics.finality_provider_count == 12
    assert await adapter.is_healthy() is True


@pytest.mark.asyncio
async def test_malformed_payload_falls_back_to_declared():
    adapter = BabylonAdapter(
        staking_index_client=_client({"data": {"active_finality_providers": 3}})
    )

    metrics = await adapter.get_staking_metrics()

    assert metrics.data_source == "declared"
    assert metrics.is_active is False
    assert await adapter.is_healthy() is False


@pytest.mark.asyncio
async def test_missing_apr_falls_back_to_declared():
    adapter = BabylonAdapter(
        staking_index_client=_client(
            {"data": {"total_active_tvl": 5, "active_finality_providers": 1}}
        )
    )

    metrics = await adapter.get_staking_metrics()

    assert metrics.data_source == "declared"
    assert metrics.is_active is False


@pytest.mark.asyncio
async def test_transport_error_falls_back_to_declared():
    adapter = BabylonAdapter(
        staking_index_client=_client(error=BabylonStakingIndexError("boom"))
    )

    metrics = await adapter.get_staking_metrics()

    assert metrics.data_source == "declared"
    assert await adapter.is_healthy() is False


@pytest.mark.asyncio
async def test_bridge_status_reflects_live_source():
    adapter = BabylonAdapter(staking_index_client=_client(_LIVE_STATS))

    status = await adapter.get_bridge_status()

    assert status.data_source == "live"
    assert status.is_healthy is True
    assert status.locked_btc == 250_000_000_000
    assert status.operator_count == 12


async def _start_stats_server(handler):
    from aiohttp import web

    app = web.Application()
    app.router.add_get("/v2/stats", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    return runner, f"http://127.0.0.1:{port}"


@pytest.mark.asyncio
async def test_http_client_reads_a_real_response():
    from aiohttp import web

    async def stats(request):
        return web.json_response(_LIVE_STATS)

    runner, base_url = await _start_stats_server(stats)
    try:
        client = BabylonStakingIndexClient(base_url)
        metrics = await BabylonAdapter(staking_index_client=client).get_staking_metrics()
        assert metrics.data_source == "live"
        assert metrics.apy_bps == 350
    finally:
        await runner.cleanup()


@pytest.mark.asyncio
async def test_http_client_rejects_non_200():
    from aiohttp import web

    async def fail(request):
        return web.Response(status=503)

    runner, base_url = await _start_stats_server(fail)
    try:
        client = BabylonStakingIndexClient(base_url)
        assert await client.probe() is False
    finally:
        await runner.cleanup()
