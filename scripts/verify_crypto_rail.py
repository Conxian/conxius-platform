#!/usr/bin/env python3
"""Refuse a crypto rail disposition that its own evidence does not support.

The gateway can take Lightning payments through L402 without a fiat rail, a
locally synced Bitcoin node, or an operator-run lnbits instance: `NWC_URI` selects
Nostr Wallet Connect and `STRIKE_API_KEY` selects hosted invoices. What cannot be
asserted without measurement is whether a given deployment actually has one of
them armed, and whether a payment has ever settled.

This gate enforces that separation. It validates `platform/crypto-rail.evidence.json`
and derives the disposition from the recorded observations:

- `unavailable`      no production backend is armed, so nothing can be paid.
- `armed-unqualified` a production backend issues invoices, but no preimage has
  been verified, so settlement is still unproven.
- `qualified`        a production probe verified a preimage; the claim decays.

An armed claim must be backed by a probe that got past the backend (not the
`lightning_backend_unavailable` refusal), and a qualified claim must name a
verified preimage. A disarmed observation must show the refusal, so a stale
"we are armed" line cannot survive a restart.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "platform/crypto-rail.evidence.json"

BOOT_SECRETS = {"API_TOKEN", "OFFLINE_QUEUE_SECRET", "SETTLEMENT_INGRESS_SECRET"}
STATES = {"armed", "disarmed", "unknown"}
ENVIRONMENTS = {"local", "production"}
DISPOSITIONS = {"unavailable", "armed-unqualified", "qualified"}
DISARMED_CODE = "lightning_backend_unavailable"

# A wallet-connect URI carries the wallet secret in its query string. It must
# never be committed, so its presence in evidence is a failure, not a warning.
WALLET_URI = re.compile(r"nostr\+walletconnect://")

failures: list[str] = []


def fail(message: str) -> None:
    failures.append(message)


def parse_timestamp(value: object, where: str) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        fail(f"{where}: observedAt must be a non-empty ISO-8601 string")
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        fail(f"{where}: observedAt {value!r} is not ISO-8601")
        return None
    if parsed.tzinfo is None:
        fail(f"{where}: observedAt must carry a timezone")
        return None
    return parsed.astimezone(timezone.utc)


def check_contract(document: dict) -> None:
    if not isinstance(document.get("contractVersion"), str):
        fail("contractVersion must be a string")

    if document.get("canonicalRail") != "l402":
        fail("canonicalRail must be 'l402': the gateway publishes x402 as deprecated and names l402 canonical")

    deprecated = document.get("deprecatedRails")
    if not isinstance(deprecated, list) or "x402" not in deprecated:
        fail("deprecatedRails must list 'x402', matching /.well-known/x402 reporting deprecated=true")

    environment = document.get("requiredEnvironment")
    if not isinstance(environment, dict):
        fail("requiredEnvironment must be an object")
        return
    boot = environment.get("boot")
    if not isinstance(boot, list) or set(boot) != BOOT_SECRETS:
        fail(
            "requiredEnvironment.boot must be exactly "
            f"{sorted(BOOT_SECRETS)}; the gateway names these three and refuses to start without them"
        )
    lightning = environment.get("lightning")
    if not isinstance(lightning, list) or "NWC_URI" not in lightning:
        fail("requiredEnvironment.lightning must include NWC_URI, the node-free Lightning backend")
    alternatives = environment.get("lightningAlternatives")
    if not isinstance(alternatives, list) or "STRIKE_API_KEY" not in alternatives:
        fail("requiredEnvironment.lightningAlternatives must include STRIKE_API_KEY")

    max_age = document.get("maxArmedEvidenceAgeSeconds")
    if not isinstance(max_age, int) or isinstance(max_age, bool) or max_age <= 0:
        fail("maxArmedEvidenceAgeSeconds must be a positive integer")


def check_observation(observation: dict, index: int) -> datetime | None:
    where = f"observations[{index}]"
    if not isinstance(observation, dict):
        fail(f"{where} must be an object")
        return None

    identifier = observation.get("id")
    if not isinstance(identifier, str) or not identifier.strip():
        fail(f"{where}.id must be a non-empty string")
    else:
        where = f"observations[{index}] ({identifier})"

    if observation.get("environment") not in ENVIRONMENTS:
        fail(f"{where}.environment must be one of {sorted(ENVIRONMENTS)}")

    if not isinstance(observation.get("baseUrl"), str) or not observation["baseUrl"].strip():
        fail(f"{where}.baseUrl must be a non-empty string")

    observed_at = parse_timestamp(observation.get("observedAt"), where)

    discovery = observation.get("discovery")
    if not isinstance(discovery, dict) or "l402" not in discovery:
        fail(f"{where}.discovery must be an object naming the l402 status")
    elif not all(isinstance(v, int) and not isinstance(v, bool) for v in discovery.values()):
        fail(f"{where}.discovery values must be integers (HTTP status codes)")

    backend = observation.get("backend")
    if not isinstance(backend, dict):
        fail(f"{where}.backend must be an object")
        backend = {}
    provider = backend.get("provider")
    state = backend.get("state")
    if not isinstance(provider, str) or not provider.strip():
        fail(f"{where}.backend.provider must be a non-empty string")
    if state not in STATES:
        fail(f"{where}.backend.state must be one of {sorted(STATES)}")

    probe = observation.get("probe")
    if not isinstance(probe, dict):
        fail(f"{where}.probe must be an object")
        probe = {}
    if not isinstance(probe.get("route"), str) or not probe["route"].strip():
        fail(f"{where}.probe.route must be a non-empty string")
    status = probe.get("httpStatus")
    if not isinstance(status, int) or isinstance(status, bool):
        fail(f"{where}.probe.httpStatus must be an integer")
        status = None
    error_code = probe.get("errorCode")

    settlement = observation.get("settlement")
    if not isinstance(settlement, dict):
        fail(f"{where}.settlement must be an object")
        settlement = {}
    qualified = settlement.get("qualified")
    if not isinstance(qualified, bool):
        fail(f"{where}.settlement.qualified must be a boolean")
        qualified = False

    reasons = observation.get("reasons", [])
    if not isinstance(reasons, list) or not all(isinstance(r, str) for r in reasons):
        fail(f"{where}.reasons must be a list of strings")
        reasons = []

    if state == "armed":
        if status == 503:
            fail(f"{where}: claims armed but the probe returned 503, which is the backend refusal")
        if error_code == DISARMED_CODE:
            fail(f"{where}: claims armed but the probe reported {DISARMED_CODE}")
    elif state == "disarmed":
        if status != 503 or error_code != DISARMED_CODE:
            fail(
                f"{where}: claims disarmed, so the probe must record HTTP 503 with "
                f"{DISARMED_CODE!r} (got {status!r} / {error_code!r})"
            )
        if not reasons:
            fail(f"{where}: a disarmed observation must say why, in reasons")
    elif state == "unknown":
        if status is not None and status < 500:
            fail(f"{where}: an unknown backend must come from an unreachable origin, so the status must be 5xx")
        if not reasons:
            fail(f"{where}: an unknown backend must record the evidence, in reasons")

    if qualified:
        if state != "armed":
            fail(f"{where}: settlement cannot be qualified while the backend is {state!r}")
        if settlement.get("preimageVerified") is not True:
            fail(f"{where}: settlement.qualified requires settlement.preimageVerified=true")

    return observed_at


def latest_production(observations: list[dict]) -> tuple[dict, datetime] | None:
    candidates: list[tuple[dict, datetime]] = []
    for observation in observations:
        if observation.get("environment") != "production":
            continue
        observed_at = parse_timestamp(observation.get("observedAt"), "production observation")
        if observed_at is not None:
            candidates.append((observation, observed_at))
    if not candidates:
        return None
    return max(candidates, key=lambda item: item[1])


def derive_disposition(observation: dict) -> str:
    settlement = observation.get("settlement") or {}
    backend = observation.get("backend") or {}
    if settlement.get("qualified") is True:
        return "qualified"
    if backend.get("state") == "armed":
        return "armed-unqualified"
    return "unavailable"


def main() -> int:
    if not EVIDENCE.exists():
        try:
            display = EVIDENCE.relative_to(ROOT)
        except ValueError:
            display = EVIDENCE
        print(f"crypto-rail: missing evidence file {display}", file=sys.stderr)
        return 1

    raw = EVIDENCE.read_text(encoding="utf-8")

    if WALLET_URI.search(raw):
        fail("evidence must not contain a wallet-connect URI: it carries the wallet secret")

    try:
        document = json.loads(raw)
    except json.JSONDecodeError as error:
        print(f"crypto-rail: evidence is not valid JSON: {error}", file=sys.stderr)
        return 1

    if not isinstance(document, dict):
        print("crypto-rail: evidence must be a JSON object", file=sys.stderr)
        return 1

    check_contract(document)

    observations = document.get("observations")
    if not isinstance(observations, list) or not observations:
        fail("observations must be a non-empty list")
        observations = []

    seen_ids: set[str] = set()
    parsed: list[dict] = []
    for index, observation in enumerate(observations):
        check_observation(observation, index)
        if not isinstance(observation, dict):
            continue
        identifier = observation.get("id")
        if isinstance(identifier, str):
            if identifier in seen_ids:
                fail(f"duplicate observation id {identifier!r}")
            seen_ids.add(identifier)
        parsed.append(observation)

    if parsed and not any(
        isinstance(o.get("discovery"), dict) and o["discovery"].get("l402") == 200 for o in parsed
    ):
        fail("no observation shows /.well-known/l402 returning 200, so the rail is never demonstrated")

    disposition = document.get("disposition")
    if disposition not in DISPOSITIONS:
        fail(f"disposition must be one of {sorted(DISPOSITIONS)}")

    latest = latest_production(parsed)
    if latest is None:
        fail("no production observation is recorded; the sell-side disposition needs one")
    else:
        observation, observed_at = latest
        derived = derive_disposition(observation)
        if disposition != derived:
            fail(
                f"disposition {disposition!r} contradicts the latest production observation "
                f"{observation.get('id')!r}, which derives {derived!r}"
            )

        if derived == "qualified":
            max_age = document.get("maxArmedEvidenceAgeSeconds")
            if isinstance(max_age, int) and not isinstance(max_age, bool):
                age = datetime.now(timezone.utc) - observed_at
                if age > timedelta(seconds=max_age):
                    fail(
                        "disposition is 'qualified' but the production evidence is "
                        f"{age.total_seconds():.0f}s old, beyond maxArmedEvidenceAgeSeconds={max_age}"
                    )

    if failures:
        print("crypto-rail: evidence does not support its disposition:\n", file=sys.stderr)
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1

    armed_local = sum(
        1 for o in parsed if (o.get("backend") or {}).get("state") == "armed"
    )
    print(
        f"crypto-rail: disposition={disposition} (canonical={document.get('canonicalRail')}), "
        f"{len(parsed)} observation(s), {armed_local} armed elsewhere; "
        "settlement is sellable only when a production preimage is verified"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
