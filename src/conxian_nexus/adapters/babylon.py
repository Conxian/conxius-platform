"""Babylon Bitcoin staking adapter for Conxian Nexus.

Babylon enables native BTC staking via UTXO timelocks and Extractable One-Time
Signatures (EOTS) without bridging or wrapping. This adapter provides staking
yield metrics for treasury allocation and SFO dashboard integration.

Unlike EVM-based rollup adapters, Babylon operates directly on Bitcoin L1 with
its own PoS chain (Babylon Genesis) for finality provider coordination. The
adapter queries Babylon's staking index for TVL, APY, and provider metrics.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import aiohttp

from conxian_nexus.adapters.base import BaseAdapter
from conxian_nexus.types import (
    BlockData,
    BridgeStatus,
    MonitorMode,
    NetworkMode,
    NetworkStatus,
    RollupType,
    StakingMetrics,
    TransactionData,
)

logger = logging.getLogger(__name__)

# Babylon mainnet: ~4,300 Babylon blocks/day; declared reference values only.
_DEFAULT_STAKING_INDEX_URL = "https://staking-api.babylonlabs.io"
_DEFAULT_TIMEOUT_SECONDS = 10.0


class BabylonStakingIndexError(RuntimeError):
    """Raised when a staking-index response cannot be trusted as live data."""


class BabylonStakingIndexClient:
    """Read-only client for the public Babylon staking-index REST API.

    ``fetcher`` is injectable so tests can drive the parsing and failure paths
    through the HTTP boundary rather than mocking the adapter's return value.
    """

    def __init__(
        self,
        base_url: str = _DEFAULT_STAKING_INDEX_URL,
        *,
        fetcher: Callable[[str], Awaitable[Any]] | None = None,
        timeout: float = _DEFAULT_TIMEOUT_SECONDS,
    ):
        self.base_url = base_url.rstrip("/")
        self._fetcher = fetcher or self._http_get_json
        self._timeout = timeout

    async def _http_get_json(self, url: str) -> Any:
        timeout = aiohttp.ClientTimeout(total=self._timeout)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as response:
                if response.status != 200:
                    raise BabylonStakingIndexError(
                        f"staking index returned HTTP {response.status}"
                    )
                return await response.json()

    async def fetch_stats(self) -> dict[str, Any]:
        """Fetch and validate ``/v2/stats``; raise when the payload is unusable."""
        payload = await self._fetcher(f"{self.base_url}/v2/stats")
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            raise BabylonStakingIndexError("staking index response is missing a data object")
        tvl = data.get("total_active_tvl", data.get("active_tvl"))
        if not isinstance(tvl, int) or isinstance(tvl, bool) or tvl < 0:
            raise BabylonStakingIndexError("staking index response has no usable active TVL")
        return data

    async def probe(self) -> bool:
        """Return True only when a live stats fetch succeeds."""
        try:
            await self.fetch_stats()
        except Exception as exc:  # noqa: BLE001 - probe reports liveness only
            logger.warning("babylon: staking-index probe failed: %s", exc)
            return False
        return True

_DECLARED_STAKING_METRICS_MAINNET: StakingMetrics = StakingMetrics(
    protocol="babylon",
    tvl_sats=400_000_000_000,  # ~4,000 BTC equivalent
    apy_bps=650,  # 6.50%
    active_stakers=18_500,
    finality_provider_count=240,
    min_stake_sats=5_000_000,  # 0.05 BTC
    max_stake_sats=50_000_000_000,  # 500 BTC
    is_active=False,
    updated_at_iso=datetime.now(timezone.utc).isoformat(),
    data_source="declared",
)

_DECLARED_STAKING_METRICS_TESTNET: StakingMetrics = StakingMetrics(
    protocol="babylon",
    tvl_sats=50_000_000_000,
    apy_bps=850,
    active_stakers=3_200,
    finality_provider_count=85,
    min_stake_sats=1_000_000,
    max_stake_sats=10_000_000_000,
    is_active=False,
    updated_at_iso=datetime.now(timezone.utc).isoformat(),
    data_source="declared",
)


class BabylonAdapter(BaseAdapter):
    """Adapter for Babylon Bitcoin staking protocol.

    Provides staking metrics (TVL, APY, provider count) for the SFO
    dashboard and treasury yield allocation. Babylon is a Bitcoin-native
    staking protocol — this adapter does NOT use EVM JSON-RPC.

    When a staking-index client is configured, metrics come from the live
    ``/v2/stats`` endpoint and are labelled ``data_source="live"``. Without a
    client, or when the live fetch fails, the adapter returns declared
    reference values labelled ``data_source="declared"``.
    """

    def __init__(
        self,
        rpc_url: str = "",
        mode: NetworkMode = NetworkMode.MAINNET,
        monitor_mode: MonitorMode = MonitorMode.SHADOW,
        staking_index_client: BabylonStakingIndexClient | None = None,
    ):
        super().__init__(rpc_url or _DEFAULT_STAKING_INDEX_URL, mode, monitor_mode)
        self._metrics = (
            _DECLARED_STAKING_METRICS_MAINNET
            if mode == NetworkMode.MAINNET
            else _DECLARED_STAKING_METRICS_TESTNET
        )
        if staking_index_client is not None:
            self._staking_index: BabylonStakingIndexClient | None = staking_index_client
        elif rpc_url:
            self._staking_index = BabylonStakingIndexClient(rpc_url)
        else:
            self._staking_index = None

    @property
    def rollup_type(self) -> RollupType:
        return RollupType.BABYLON

    @property
    def bridge_name(self) -> str:
        return "Babylon BTC Staking (Native)"

    # -- Staking metrics (primary interface) --------------------------------

    async def get_staking_metrics(self) -> StakingMetrics:
        """Return live metrics when a staking-index client is configured.

        A live client is only trusted after ``/v2/stats`` returns a payload with
        usable TVL and APR. Any failure falls back to the declared reference
        values with ``data_source="declared"`` and ``is_active=False`` so
        callers cannot treat them as live health evidence.
        """
        if self._staking_index is not None:
            try:
                data = await self._staking_index.fetch_stats()
                return self._live_metrics(data)
            except Exception as exc:  # noqa: BLE001 - fail closed to declared data
                logger.warning(
                    "babylon: live staking-index fetch failed; using declared metrics: %s", exc
                )
        return replace(
            self._metrics,
            updated_at_iso=datetime.now(timezone.utc).isoformat(),
            is_active=False,
            data_source="declared",
        )

    def _live_metrics(self, data: dict[str, Any]) -> StakingMetrics:
        tvl = data.get("total_active_tvl", data.get("active_tvl"))
        apr = data.get("btc_staking_apr")
        if not isinstance(apr, (int, float)) or isinstance(apr, bool):
            raise BabylonStakingIndexError("staking index response has no usable staking APR")

        providers = data.get("active_finality_providers", data.get("total_finality_providers"))
        provider_count = (
            providers if isinstance(providers, int) and not isinstance(providers, bool) else 0
        )
        stakers = data.get("active_stakers")
        active_stakers = stakers if isinstance(stakers, int) and not isinstance(stakers, bool) else 0

        source = "live"
        return replace(
            self._metrics,
            tvl_sats=int(tvl),
            apy_bps=int(round(float(apr) * 10_000)),
            active_stakers=active_stakers,
            finality_provider_count=provider_count,
            is_active=(source == "live"),
            updated_at_iso=datetime.now(timezone.utc).isoformat(),
            data_source=source,
        )

    # -- BaseAdapter abstract methods (stubs) -------------------------------

    async def get_block(self, block_identifier: int | str = "latest") -> BlockData:
        raise NotImplementedError("Babylon does not expose EVM-style block RPC")

    async def get_latest_block_number(self) -> int:
        raise NotImplementedError("Babylon does not expose EVM-style block RPC")

    async def get_transaction(self, tx_hash: str) -> TransactionData:
        raise NotImplementedError("Babylon does not expose per-transaction RPC")

    async def get_transactions_by_block(self, block_number: int) -> list[TransactionData]:
        raise NotImplementedError("Babylon does not expose EVM-style block RPC")

    async def get_bridge_status(self) -> BridgeStatus:
        metrics = await self.get_staking_metrics()
        return BridgeStatus(
            rollup_type=self.rollup_type,
            bridge_name=self.bridge_name,
            locked_btc=metrics.tvl_sats,
            pending_deposits=0,
            pending_withdrawals=0,
            operator_count=metrics.finality_provider_count,
            is_healthy=metrics.data_source == "live",
            data_source=metrics.data_source,
        )

    async def get_network_status(self) -> NetworkStatus:
        raise NotImplementedError("Babylon network status requires a live staking-index client")

    async def subscribe_blocks(self):
        logger.info("babylon: block subscription not applicable (Bitcoin-native staking)")

    async def subscribe_pending_transactions(self):
        logger.info("babylon: pending-tx subscription not applicable (Bitcoin-native staking)")

    async def is_healthy(self) -> bool:
        """Probe the staking index; no client configured means fail closed."""
        if self._staking_index is None:
            return False
        return await self._staking_index.probe()
