"""Tests for the Babylon adapter fail-closed boundary."""

import pytest

from conxian_nexus.adapters.babylon import BabylonAdapter
from conxian_nexus.types import NetworkMode, RollupType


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
