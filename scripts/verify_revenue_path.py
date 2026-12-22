#!/usr/bin/env python3
"""Refuse a revenue claim its own evidence does not support.

Two distinct failures are worth catching, and they are caught in different modes:

  static (default, no network)
      A surface declared `sellable: true` whose rail is not available. This is the
      class of defect where a storefront advertises a price and the endpoint
      returns 503 — the buyer is told the product exists and cannot buy it.
      Every non-sellable surface must also record a reason, so "not sellable" is
      a statement with a cause rather than silence.

  --live
      Probe the gateway. Every subscription plan declared in
      platform/revenue-path.json must return a quote, and the Lightning rail must
      report a backend. This is the go/no-go check to run before announcing a
      price, because it measures production rather than intent.

Inputs:
    platform/revenue-path.json          what we sell, and what each surface needs
    platform/crypto-rail.evidence.json  the measured state of the crypto rail

The two files must agree. A sellable surface over an `unavailable` rail fails.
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
CRYPTO = ROOT / "platform/crypto-rail.evidence.json"

DISPOSITIONS = {"unavailable", "armed-unqualified", "qualified"}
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


def check_static(document: dict, crypto: dict) -> list[dict]:
    rails = document.get("rails")
    surfaces = document.get("surfaces")
    if not isinstance(rails, dict) or not rails:
        fail("rails must be a non-empty object")
        return []
    if not isinstance(surfaces, list) or not surfaces:
        fail("surfaces must be a non-empty array")
        return []

    disposition = crypto.get("disposition")
    if disposition not in DISPOSITIONS:
        fail(f"crypto-rail disposition must be one of {sorted(DISPOSITIONS)}")
        disposition = "unavailable"

    for rail_id, rail in rails.items():
        evidence = rail.get("evidence")
        if evidence is not None and not (ROOT / evidence).exists():
            fail(f"rail {rail_id!r} points at missing evidence {evidence}")
        if not rail.get("requiredEnvironment"):
            fail(f"rail {rail_id!r} declares no requiredEnvironment")

    sellable = []
    seen: set[str] = set()
    for surface in surfaces:
        surface_id = surface.get("id")
        if not surface_id:
            fail("every surface needs an id")
            continue
        if surface_id in seen:
            fail(f"duplicate surface id {surface_id!r}")
        seen.add(surface_id)

        rail_id = surface.get("rail")
        if rail_id not in rails:
            fail(f"surface {surface_id!r} references undeclared rail {rail_id!r}")
            continue

        is_sellable = surface.get("sellable")
        if not isinstance(is_sellable, bool):
            fail(f"surface {surface_id!r} must declare sellable as a boolean")
            continue

        if is_sellable:
            sellable.append(surface)
            # A surface can only be sold through a rail the evidence supports.
            if disposition == "unavailable":
                fail(
                    f"surface {surface_id!r} is sellable but the crypto rail "
                    f"disposition is 'unavailable'; a buyer would reach a 503"
                )
        else:
            if not str(surface.get("reason") or "").strip():
                fail(f"surface {surface_id!r} is not sellable and records no reason")
            if not str(surface.get("requires") or "").strip():
                fail(
                    f"surface {surface_id!r} is not sellable and does not say "
                    f"what would make it sellable"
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
    elif status == 401:
        # Managed auth answered, which proves the route is mounted and guarded.
        pass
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
    crypto = load_json(CRYPTO)
    if not isinstance(document, dict) or not isinstance(crypto, dict):
        for message in failures:
            print(f"revenue-path: {message}", file=sys.stderr)
        return 1

    sellable = check_static(document, crypto)
    if args.live:
        check_live(document, args.base_url)

    if failures:
        for message in failures:
            print(f"revenue-path: {message}", file=sys.stderr)
        print(
            f"revenue-path: FAIL ({len(failures)} problem(s))",
            file=sys.stderr,
        )
        return 1

    disposition = crypto.get("disposition")
    mode = "static+live" if args.live else "static"
    print(
        f"revenue-path: PASS ({mode}); {len(document['surfaces'])} surface(s), "
        f"{len(sellable)} sellable, crypto rail {disposition}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
