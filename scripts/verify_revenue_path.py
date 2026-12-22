#!/usr/bin/env python3
"""Refuse a revenue claim its own evidence does not support.

Four distinct failures are worth catching, split across two modes:

  static (default, no network)
      1. A surface declared `sellable: true` whose rail has no available provider.
         This is the defect where a storefront advertises a price and the endpoint
         returns 503 — the buyer is told the product exists and cannot buy it.
      2. A surface that names a provider instead of a rail. Surfaces must stay
         provider-agnostic so that swapping VALR for PayFast, or LNbits for NWC,
         is a registry entry and never a surface edit.
      3. A provider that converts or custodies client assets but is marked
         available. Those activities need our own authorisation, and a
         counterparty's licence does not extend to them.
      4. A non-sellable surface with no recorded reason, so "we do not sell that
         yet" cannot be silent.

  --live
      Probe the gateway. Every paid plan must quote and the gateway must answer.
      This is the go/no-go check to run before announcing a price, because it
      measures production rather than intent.

Inputs:
    platform/revenue-path.json       what we sell, and how money moves
    platform/payment-providers.json  who may execute each rail, and at what cost
    platform/crypto-rail.evidence.json  the measured state of the crypto rail
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REVENUE = ROOT / "platform/revenue-path.json"
PROVIDERS = ROOT / "platform/payment-providers.json"
CRYPTO = ROOT / "platform/crypto-rail.evidence.json"

DISPOSITIONS = {"unavailable", "armed-unqualified", "qualified"}
ALLOWED_FOR_SALE = {"collection"}
DEFAULT_BASE_URL = "https://api.conxian-labs.com"
PROBE_TIMEOUT_SECONDS = 15

failures: list[str] = []


def fail(message: str) -> None:
    failures.append(message)


def load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(f"missing {path.relative_to(ROOT)}")
    except json.JSONDecodeError as error:
        fail(f"{path.relative_to(ROOT)} is not valid JSON: {error}")
    return None


def check_providers(providers_doc: dict, rails: dict) -> dict[str, list[dict]]:
    """Validate the provider registry and group usable providers by rail."""
    classes = providers_doc.get("activityClasses")
    providers = providers_doc.get("providers")
    if not isinstance(classes, dict) or not classes:
        fail("payment-providers: activityClasses must be a non-empty object")
        return {}
    if not isinstance(providers, list) or not providers:
        fail("payment-providers: providers must be a non-empty array")
        return {}

    by_rail: dict[str, list[dict]] = {}
    seen: set[str] = set()

    for provider in providers:
        pid = provider.get("id")
        if not pid:
            fail("payment-providers: every provider needs an id")
            continue
        if pid in seen:
            fail(f"payment-providers: duplicate provider id {pid!r}")
        seen.add(pid)

        rail = provider.get("rail")
        if rail not in rails:
            fail(f"payment-providers: {pid!r} references undeclared rail {rail!r}")
            continue

        activity = provider.get("activity")
        if activity not in classes:
            fail(f"payment-providers: {pid!r} declares unknown activity {activity!r}")
            continue

        if not provider.get("custody"):
            fail(f"payment-providers: {pid!r} must declare who holds the funds")
        if not provider.get("status"):
            fail(f"payment-providers: {pid!r} must declare a status")

        # The core rule: an activity the doctrine gates cannot be quietly available.
        gated = classes[activity].get("counselRequired") is True
        if gated:
            if provider.get("counselRequired") is not True:
                fail(
                    f"payment-providers: {pid!r} performs {activity!r} but does not "
                    f"declare counselRequired"
                )
            if provider.get("status") == "available":
                fail(
                    f"payment-providers: {pid!r} performs {activity!r} and cannot be "
                    f"marked available before counsel; use blocked-on-counsel"
                )
            if classes[activity].get("doctrineStatus") == "prohibited" and provider.get(
                "status"
            ) not in {"blocked-on-counsel", "unavailable"}:
                fail(f"payment-providers: {pid!r} performs prohibited activity {activity!r}")

        by_rail.setdefault(rail, []).append(provider)

    for rail_id in rails:
        if rail_id not in by_rail:
            fail(f"payment-providers: rail {rail_id!r} has no provider")

    return by_rail


def check_static(
    document: dict, crypto: dict, by_rail: dict[str, list[dict]]
) -> list[dict]:
    rails = document.get("rails")
    surfaces = document.get("surfaces")
    blocked_values = document.get("blockedByValues")
    if not isinstance(rails, dict) or not rails:
        fail("rails must be a non-empty object")
        return []
    if not isinstance(surfaces, list) or not surfaces:
        fail("surfaces must be a non-empty array")
        return []
    if not isinstance(blocked_values, dict) or not blocked_values:
        fail("blockedByValues must be a non-empty object")
        return []

    disposition = crypto.get("disposition")
    if disposition not in DISPOSITIONS:
        fail(f"crypto-rail disposition must be one of {sorted(DISPOSITIONS)}")
        disposition = "unavailable"

    for rail_id, rail in rails.items():
        evidence = rail.get("evidence")
        if evidence is not None and not (ROOT / evidence).exists():
            fail(f"rail {rail_id!r} points at missing evidence {evidence}")

    provider_ids = {
        provider.get("id") for group in by_rail.values() for provider in group if provider.get("id")
    }
    sellable: list[dict] = []
    seen: set[str] = set()

    for surface in surfaces:
        sid = surface.get("id")
        if not sid:
            fail("every surface needs an id")
            continue
        if sid in seen:
            fail(f"duplicate surface id {sid!r}")
        seen.add(sid)

        rail_id = surface.get("rail")
        if rail_id not in rails:
            fail(f"surface {sid!r} references undeclared rail {rail_id!r}")
            continue

        # Lock-in is a CI failure, not a code review opinion.
        leaked = provider_ids & {str(value) for value in surface.values()}
        if leaked:
            fail(
                f"surface {sid!r} names provider(s) {sorted(leaked)}; surfaces must name a "
                f"rail, so providers stay swappable"
            )

        is_sellable = surface.get("sellable")
        if not isinstance(is_sellable, bool):
            fail(f"surface {sid!r} must declare sellable as a boolean")
            continue

        if is_sellable:
            sellable.append(surface)
            if disposition == "unavailable":
                fail(
                    f"surface {sid!r} is sellable but the crypto rail disposition is "
                    f"'unavailable'; a buyer would reach a 503"
                )
            usable = [
                provider
                for provider in by_rail.get(rail_id, [])
                if provider.get("status") == "available"
                and provider.get("activity") in ALLOWED_FOR_SALE
            ]
            if not usable:
                fail(
                    f"surface {sid!r} is sellable but rail {rail_id!r} has no available "
                    f"provider with an activity the doctrine permits"
                )
        else:
            if not str(surface.get("reason") or "").strip():
                fail(f"surface {sid!r} is not sellable and records no reason")
            if not str(surface.get("requires") or "").strip():
                fail(f"surface {sid!r} is not sellable and does not say what would unblock it")
            blocked = surface.get("blockedBy")
            if blocked not in blocked_values:
                fail(
                    f"surface {sid!r} blockedBy {blocked!r} is not one of "
                    f"{sorted(blocked_values)}"
                )
    return sellable


def probe(base_url: str, path: str, payload: dict | None) -> tuple[int, str]:
    url = base_url.rstrip("/") + path
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST" if data is not None else "GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=PROBE_TIMEOUT_SECONDS) as response:
            return response.status, response.read(400).decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read(400).decode("utf-8", "replace")
    except Exception as error:  # noqa: BLE001 - any transport failure is a failure
        return 0, str(error)


def check_live(document: dict, base_url: str) -> None:
    plans = sorted(
        {
            surface["plan"]
            for surface in document.get("surfaces", [])
            if surface.get("plan") and surface.get("rail") == "lightning-invoice"
        }
    )
    for plan in plans:
        status, body = probe(base_url, "/api/v1/billing/quote", {"plan": plan})
        if status != 200:
            fail(
                f"paid plan {plan!r} does not quote: HTTP {status} from "
                f"{base_url}/api/v1/billing/quote — {body[:160]}"
            )

    status, body = probe(base_url, "/api/v1/agent/capabilities", None)
    if status == 0:
        fail(f"gateway unreachable at {base_url}: {body[:160]}")
    elif status >= 500:
        fail(f"gateway /api/v1/agent/capabilities returned HTTP {status}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="also probe the gateway; fails when a paid plan does not quote",
    )
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"gateway base URL for --live (default: {DEFAULT_BASE_URL})",
    )
    args = parser.parse_args()

    document = load_json(REVENUE)
    providers_doc = load_json(PROVIDERS)
    crypto = load_json(CRYPTO)
    if not all(isinstance(doc, dict) for doc in (document, providers_doc, crypto)):
        for message in failures:
            print(f"revenue-path: {message}", file=sys.stderr)
        return 1

    rails = document.get("rails") or {}
    by_rail = check_providers(providers_doc, rails if isinstance(rails, dict) else {})
    sellable = check_static(document, crypto, by_rail)
    if args.live:
        check_live(document, args.base_url)

    if failures:
        for message in failures:
            print(f"revenue-path: {message}", file=sys.stderr)
        print(f"revenue-path: FAIL ({len(failures)} problem(s))", file=sys.stderr)
        return 1

    by_rail_summary = ", ".join(
        f"{rail}={len(group)}" for rail, group in sorted(by_rail.items())
    )
    awaiting = {}
    for surface in document["surfaces"]:
        awaiting[surface["blockedBy"]] = awaiting.get(surface["blockedBy"], 0) + 1
    blocked_summary = ", ".join(f"{k}={v}" for k, v in sorted(awaiting.items()))

    mode = "static+live" if args.live else "static"
    print(
        f"revenue-path: PASS ({mode}); {len(document['surfaces'])} surface(s), "
        f"{len(sellable)} sellable; rails [{by_rail_summary}]; blocked [{blocked_summary}]"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
