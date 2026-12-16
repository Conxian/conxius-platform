#!/usr/bin/env python3
"""Probe a running gateway and emit a crypto-rail observation.

This is the operator half of the crypto rail gate. It performs the measurements
that `scripts/verify_crypto_rail.py` later validates, so a disposition can only
change when something actually answered:

    python3 scripts/crypto_rail_probe.py \
        --base-url https://api.conxian-labs.com \
        --environment production \
        --api-token "$API_TOKEN" \
        --out /tmp/observation.json

The protected route needs a bearer token because authentication is evaluated
before the payment challenge; without one the probe cannot tell an armed backend
from a disarmed one, so it refuses to guess and exits 2.

Exit codes: 0 measurement recorded, 2 indeterminate (auth or request shape),
1 the deployment could not be reached.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

DISCOVERY_PATHS = ("/.well-known/l402", "/.well-known/x402")
DISARMED_CODE = "lightning_backend_unavailable"
ARMED_STATUSES = {200, 402, 504}


def request(url: str, method: str, token: str | None, body: bytes | None) -> tuple[int, str]:
    headers = {"accept": "application/json"}
    if body is not None:
        headers["content-type"] = "application/json"
    if token:
        headers["authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError) as error:
        raise SystemExit(f"probe: cannot reach {url}: {error}") from error


def error_code_of(payload: str) -> str | None:
    try:
        parsed = json.loads(payload)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    for key in ("code", "error", "reason"):
        value = parsed.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe a gateway crypto rail and emit an observation")
    parser.add_argument("--base-url", required=True, help="gateway base URL, for example https://api.conxian-labs.com")
    parser.add_argument("--environment", choices=("local", "production"), default="local")
    parser.add_argument("--deployment", default=None, help="human description of the deployment under test")
    parser.add_argument("--api-token", default=os.environ.get("API_TOKEN"), help="bearer token (defaults to $API_TOKEN)")
    parser.add_argument("--route", default="/api/v1/settle", help="protected route that issues the payment challenge")
    parser.add_argument("--out", default=None, help="write the observation here instead of stdout")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    discovery: dict[str, int] = {}
    for path in DISCOVERY_PATHS:
        status, _ = request(f"{base}{path}", "GET", None, None)
        discovery[path.rsplit("/", 1)[-1]] = status

    if discovery.get("l402") != 200:
        print(
            f"probe: {base}/.well-known/l402 returned {discovery.get('l402')}, so the rail is not served",
            file=sys.stderr,
        )
        return 1

    status, payload = request(f"{base}{args.route}", "POST", args.api_token, b"{}")
    code = error_code_of(payload)

    if status in (401, 403):
        print(
            f"probe: {args.route} returned {status}; authentication precedes the payment challenge, "
            "so an armed backend cannot be distinguished from a disarmed one. Pass --api-token.",
            file=sys.stderr,
        )
        return 2

    if status == 503 and code == DISARMED_CODE:
        backend = {"provider": "fail-closed", "state": "disarmed"}
        reasons = [
            f"{args.route} refused with {DISARMED_CODE}: no Lightning backend is configured.",
            "Set NWC_URI (Nostr Wallet Connect) or STRIKE_API_KEY to arm the rail.",
        ]
        settlement = {"qualified": False}
    elif status in ARMED_STATUSES:
        backend = {"provider": "configured", "state": "armed"}
        reasons = [
            f"{args.route} returned {status} with {code or 'no error code'}, which is past the backend "
            "refusal, so an invoice was attempted.",
        ]
        settlement = {"qualified": False}
        if status == 504:
            reasons.append("The backend timed out: the wallet or relay did not answer, so no invoice was issued.")
    else:
        print(
            f"probe: {args.route} returned {status} with {code or 'no error code'}, which does not "
            "distinguish an armed backend from a rejected request. Nothing was recorded.",
            file=sys.stderr,
        )
        return 2

    observation = {
        "id": f"{datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}-{args.environment}-probe",
        "observedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": args.environment,
        "deployment": args.deployment or base,
        "baseUrl": base,
        "discovery": discovery,
        "backend": backend,
        "probe": {"route": f"POST {args.route}", "httpStatus": status, "errorCode": code},
        "settlement": settlement,
        "reasons": reasons,
    }

    rendered = json.dumps(observation, indent=2) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(rendered)
        print(f"probe: wrote {args.out} (backend={backend['state']}, status={status})")
    else:
        sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
