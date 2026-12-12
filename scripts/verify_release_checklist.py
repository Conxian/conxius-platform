#!/usr/bin/env python3
"""Verify a machine-readable release checklist against the repository.

The checklist is the single gate for the release cycle: docs, changelog,
version manifests, tests, security scans, SBOM/provenance, attestations,
Sigstore bundles, promotion evidence, rollback, and post-release verification.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date as date_cls
from pathlib import Path

SCHEMA = "conxian.release-checklist.v1"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
PASS_VALUES = {"pass", "green", "ok"}


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _version_tuple(version: str) -> tuple[int, int, int]:
    parts = version.lstrip("v").split(".")
    return int(parts[0]), int(parts[1]), int(parts[2])


def _expected_bump(repo_root: Path, previous_tag: str | None = None) -> tuple[str, str | None]:
    if previous_tag:
        previous = previous_tag
    else:
        result = subprocess.run(
            ["git", "describe", "--tags", "--abbrev=0", "--exclude", "attestations-*"],
            cwd=repo_root,
            capture_output=True,
            text=True,
        )
        previous = result.stdout.strip() if result.returncode == 0 else None
    if not previous:
        return "none", None
    log = subprocess.run(
        ["git", "log", "--no-merges", "--format=%H%x1f%s%x1f%b%x1e", f"{previous}..HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import release_notes

    return release_notes.semver_bump(release_notes.parse_log(log.stdout)), previous


def validate(repo_root: Path, checklist: dict, version: str, previous_tag: str | None = None) -> list[str]:
    errors: list[str] = []
    if checklist.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA}")
    if checklist.get("version") != version:
        errors.append(f"checklist version {checklist.get('version')!r} does not match {version!r}")
    try:
        date_cls.fromisoformat(str(checklist.get("release_date")))
    except ValueError:
        errors.append("release_date must be YYYY-MM-DD")
    if not checklist.get("release_owner"):
        errors.append("release_owner is required")
    if not checklist.get("release_pr"):
        errors.append("release_pr is required")
    release_type = checklist.get("release_type")
    if release_type not in {"major", "minor", "patch"}:
        errors.append("release_type must be major, minor, or patch")

    package = repo_root / "package.json"
    if package.is_file():
        package_version = _load_json(package).get("version")
        if package_version != version:
            errors.append(f"package.json version {package_version!r} does not match {version!r}")
    pyproject = repo_root / "pyproject.toml"
    if pyproject.is_file():
        import tomllib

        project_version = tomllib.loads(pyproject.read_text(encoding="utf-8")).get("project", {}).get("version")
        if project_version and project_version != version:
            errors.append(f"pyproject.toml version {project_version!r} does not match {version!r}")

    changelog = repo_root / "CHANGELOG.md"
    if not changelog.is_file():
        errors.append("CHANGELOG.md is missing")
    elif f"## [{version}]" not in changelog.read_text(encoding="utf-8"):
        errors.append(f"CHANGELOG.md is missing a '## [{version}]' section")

    docs = checklist.get("docs") or {}
    if docs.get("changelog_updated") is not True:
        errors.append("docs.changelog_updated must be true")
    if docs.get("release_notes_updated") is not True:
        errors.append("docs.release_notes_updated must be true")
    for key in ("docs_updated", "runbooks_updated"):
        if docs.get(key) is not True and not docs.get(f"{key}_reason"):
            errors.append(f"docs.{key} must be true or have a reason")

    quality = checklist.get("quality") or {}
    if quality.get("tests_passed") is not True:
        errors.append("quality.tests_passed must be true")
    for key in ("client_journey_matrix", "test_infra_audit"):
        value = quality.get(key)
        if value not in {"pass", "n/a"}:
            errors.append(f"quality.{key} must be 'pass' or 'n/a'")
        elif value == "n/a" and not quality.get(f"{key}_reason"):
            errors.append(f"quality.{key}=n/a requires {key}_reason")

    security = checklist.get("security") or {}
    for key in ("secret_scan", "dependency_review"):
        if str(security.get(key, "")).lower() not in PASS_VALUES:
            errors.append(f"security.{key} must be pass")
    if str(security.get("codeql", "")).lower() not in PASS_VALUES and not security.get("codeql_reason"):
        errors.append("security.codeql must be pass or have codeql_reason")
    if not security.get("sbom"):
        errors.append("security.sbom is required")
    if not security.get("provenance"):
        errors.append("security.provenance is required")

    signing = checklist.get("signing") or {}
    trust_root = signing.get("attestation_trust_root")
    if not trust_root or not (repo_root / trust_root).is_file():
        errors.append("signing.attestation_trust_root must point to an existing file")
    attestations = signing.get("attestation_files") or []
    if not attestations:
        errors.append("signing.attestation_files must list at least one attestation")
    for relative in attestations:
        if not (repo_root / relative).is_file():
            errors.append(f"signing.attestation_files missing: {relative}")
    if not signing.get("sigstore_bundles") and not signing.get("sigstore_waiver"):
        errors.append("signing.sigstore_bundles is empty and no sigstore_waiver is recorded")
    if str(signing.get("commit_signature_audit", "")).lower() not in PASS_VALUES and not signing.get(
        "commit_signature_audit_reason"
    ):
        errors.append("signing.commit_signature_audit must be pass or have a reason")

    promotion = checklist.get("promotion") or {}
    for key in ("source_sha", "target_sha"):
        if not SHA_RE.match(str(promotion.get(key, ""))):
            errors.append(f"promotion.{key} must be a 40-hex SHA")
    if str(promotion.get("residue_scan", "")).upper() != "PASS":
        errors.append("promotion.residue_scan must be PASS")
    if str(promotion.get("required_checks", "")).lower() not in PASS_VALUES:
        errors.append("promotion.required_checks must be green")
    if not isinstance(promotion.get("dwell_hours"), int) or promotion["dwell_hours"] < 0:
        errors.append("promotion.dwell_hours must be a non-negative integer")

    operations = checklist.get("operations") or {}
    rollback = operations.get("rollback_plan")
    if not rollback or not (repo_root / rollback).is_file():
        errors.append("operations.rollback_plan must point to an existing file")
    if not operations.get("post_release_verification"):
        errors.append("operations.post_release_verification is required")

    expected, previous = _expected_bump(repo_root, previous_tag)
    breaking = bool(checklist.get("breaking_changes"))
    if expected == "major" and not breaking:
        errors.append("commits contain breaking changes but checklist.breaking_changes is false")
    if breaking:
        if not checklist.get("migration_guide"):
            errors.append("breaking_changes=true requires migration_guide")
        else:
            guide = str(checklist["migration_guide"])
            if not guide.startswith(("http://", "https://")) and not (repo_root / guide).is_file():
                errors.append(f"migration_guide not found: {guide}")
        if release_type == "patch":
            errors.append("breaking_changes=true cannot be a patch release")
    if expected == "major" and release_type == "patch":
        errors.append("breaking commits require at least a minor release (major after 1.0)")
    if previous:
        actual = _version_tuple(version)
        prior = _version_tuple(previous)
        if actual < prior:
            errors.append(f"version {version} is lower than previous tag {previous}")
        if expected == "major" and prior[0] >= 1 and actual[0] == prior[0]:
            errors.append("breaking changes require a major version bump after 1.0")
    return errors


def init_template(version: str) -> dict:
    return {
        "schema": SCHEMA,
        "version": version,
        "release_date": date_cls.today().isoformat(),
        "release_owner": "@owner",
        "release_pr": 0,
        "release_type": "patch",
        "breaking_changes": False,
        "migration_guide": None,
        "docs": {
            "changelog_updated": False,
            "release_notes_updated": False,
            "docs_updated": False,
            "docs_updated_reason": "",
            "runbooks_updated": False,
            "runbooks_updated_reason": "",
        },
        "quality": {
            "tests_passed": False,
            "client_journey_matrix": "n/a",
            "client_journey_matrix_reason": "",
            "test_infra_audit": "pass",
        },
        "security": {
            "secret_scan": "pass",
            "dependency_review": "pass",
            "codeql": "pass",
            "sbom": f"sbom-v{version}.cdx.json",
            "provenance": "actions/attest-build-provenance",
        },
        "signing": {
            "attestation_trust_root": "attestations/trust/keys.json",
            "attestation_files": [],
            "sigstore_bundles": [],
            "sigstore_waiver": "Bundles are generated by release.yml and attached to the GitHub Release.",
            "commit_signature_audit": "pass",
        },
        "promotion": {
            "source_sha": "0" * 40,
            "target_sha": "0" * 40,
            "residue_scan": "PASS",
            "required_checks": "green",
            "dwell_hours": 12,
        },
        "operations": {
            "rollback_plan": "docs/runbooks/ROLLBACK.md",
            "post_release_verification": "release.yml#post-release-verification",
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--checklist", type=Path)
    parser.add_argument("--version")
    parser.add_argument("--tag")
    parser.add_argument("--previous-tag")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--init-out", type=Path)
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    version = args.version or (args.tag.lstrip("v") if args.tag else None)
    if not version:
        package = repo_root / "package.json"
        if package.is_file():
            version = _load_json(package).get("version")
    if not version:
        parser.error("--version or --tag is required (or package.json must have a version)")

    if args.init_out:
        args.init_out.parent.mkdir(parents=True, exist_ok=True)
        args.init_out.write_text(json.dumps(init_template(version), indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.init_out}")
        return 0

    checklist_path = args.checklist or repo_root / "release/checklist.json"
    if not checklist_path.is_file():
        print(f"FAIL: checklist not found: {checklist_path}")
        return 1
    checklist = _load_json(checklist_path)
    errors = validate(repo_root, checklist, version, args.previous_tag)
    report = {"ok": not errors, "version": version, "checklist": str(checklist_path), "errors": errors}
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if errors:
        print("FAIL")
        for error in errors:
            print(f" - {error}")
        return 1
    print(f"PASS: release checklist for {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
