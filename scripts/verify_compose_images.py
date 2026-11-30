#!/usr/bin/env python3
"""Classify every image in docker-compose.yml so a stub is never mistaken for a real service.

#1555 recorded that the self-host compose runs nginx placeholders for gateway and the
protocol profiles. That posture is a known, owner-blocked gap (the OCI images do not
exist yet), not something this repository can fix by editing a default. What this
repository *can* do is refuse to let a placeholder pass silently:

* an image with no tag is a defect and fails, because a mutable default makes a
  deployment unreproducible;
* a known stub image is reported explicitly, with the variable that overrides it, so
  an operator reading CI output cannot conclude the real service is running;
* setting CONXIAN_REQUIRE_REAL_IMAGES=1 turns every placeholder into a failure, for
  pipelines that must prove a real stack.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "docker-compose.yml"

# Images that are deliberately not the Conxian service they sit behind.
STUB_IMAGES = {
    "nginx:1.27-alpine": "placeholder HTTP stub",
}

SERVICE_RE = re.compile(r"^  ([a-zA-Z0-9_-]+):\s*$")
IMAGE_RE = re.compile(r"^\s+image:\s*(.+?)\s*$")


def fail(message: str) -> None:
    print(f"compose-images: {message}", file=sys.stderr)
    raise SystemExit(1)


def parse_services(text: str) -> list[tuple[str, str]]:
    """Returns (service, raw image expression) pairs in file order."""
    services: list[tuple[str, str]] = []
    current: str | None = None
    for line in text.splitlines():
        service_match = SERVICE_RE.match(line)
        if service_match:
            current = service_match.group(1)
            continue
        image_match = IMAGE_RE.match(line)
        if image_match and current:
            services.append((current, image_match.group(1).strip().strip('"')))
            current = None
    return services


def override_variable(expression: str) -> str | None:
    """Extracts the variable from ${VAR:-default} so the report names the knob."""
    match = re.match(r"^\$\{([A-Z0-9_]+)(?::-.*)?\}$", expression)
    return match.group(1) if match else None


def main() -> int:
    if not COMPOSE.is_file():
        fail(f"cannot read {COMPOSE}")
    services = parse_services(COMPOSE.read_text())
    if not services:
        fail("no services with images found in docker-compose.yml")

    require_real = os.environ.get("CONXIAN_REQUIRE_REAL_IMAGES", "").strip() == "1"
    placeholders: list[str] = []
    unpinned: list[str] = []

    for service, expression in services:
        variable = override_variable(expression)
        default = expression
        if variable:
            parts = expression[len("${") : -1].split(":-", 1)
            default = parts[1] if len(parts) == 2 else ""

        if default in STUB_IMAGES:
            knob = f"override with {variable}" if variable else "no override variable; edit the compose file"
            placeholders.append(f"{service} -> {default} ({STUB_IMAGES[default]}), {knob}")
            continue
        if default and ":" not in default.rsplit("/", 1)[-1]:
            unpinned.append(f"{service} -> {default}")

    if unpinned:
        fail(
            "images without an explicit tag (a deployment must be reproducible):\n  "
            + "\n  ".join(unpinned)
        )

    if placeholders and require_real:
        fail(
            "CONXIAN_REQUIRE_REAL_IMAGES=1 but these services are still placeholders:\n  "
            + "\n  ".join(placeholders)
        )

    if placeholders:
        print(
            f"compose-images: PASS with {len(placeholders)} declared placeholder(s) "
            f"out of {len(services)} services:"
        )
        for entry in placeholders:
            print(f"  - {entry}")
        print(
            "  These are known gaps tracked by #1555, not working services. "
            "Set CONXIAN_REQUIRE_REAL_IMAGES=1 to fail instead."
        )
        return 0

    print(f"compose-images: PASS ({len(services)} services, all images pinned and real)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
