#!/usr/bin/env python3
"""Verify a machine-readable release checklist against the repository.

Strict mode is the default: placeholders, zero SHAs, future release dates,
waivers without an owner and expiry, dwell below the minimum, and
unverifiable attestations are rejected. Use --lenient only for local
experimentation; CI runs --strict.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date as date_cls, datetime, timezone
from pathlib import Path

SCHEMA = "conxian.release-checklist.v1"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
ZERO_SHA = "0" * 40
PASS_VALUES = {"pass", "green", "ok"}
PLACEHOLDERS = {"", "@owner", "owner", "todo", "tbd", "changeme", "missing", "n/a"}
DEFAULT_MIN_DWELL_HOURS = 12


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _version_tuple(version: str) -> tuple[int, int, int]:
    parts = version.lstrip("v").split(".")
    return int(parts[0]), int(parts[1]), int(parts[2])


def _waiver_ok(waiver: object, today: date_cls) -> tuple[bool, str]:
    if not isinstance(waiver, dict):
        return False, "waiver must be an object with owner, reason, and expires"
    owner = str(waiver.get("owner", "")).strip()
    reason = str(waiver.get("reason", "")).strip()
    if not owner or owner.lower() in PLACEHOLDERS:
        return False, "waiver.owner is required"
    if not reason:
        return False, "waiver.reason is required"
    try:
        expiry = date_cls.fromisoformat(str(waiver.get("expires")))
    except ValueError:
        return False, "waiver.expires must be YYYY-MM-DD"
    if expiry < today:
        return False, "waiver.expires is in the past"
    return True, ""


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


def _verify_attestations(repo_root: Path, signing: dict) -> list[str]:
    errors: list[str] = []
    signer = Path(__file__).resolve().parent / "sign_test_attestation.py"
    trust_root = repo_root / str(signing.get("attestation_trust_root", ""))
    if not signer.is_file():
        return ["sign_test_attestation.py is required to verify attestations"]
    for relative in signing.get("attestation_files") or []:
        result = subprocess.run(
            [
                sys.executable,
                str(signer),
                "verify",
                "--attestation",
                str(repo_root / relative),
                "--trust-root",
                str(trust_root),
            ],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout).strip()
            errors.append(f"attestation verification failed for {relative}: {detail}")
    return errors


def _commit_exists(repo_root: Path, sha: str) -> bool:
    return (
        subprocess.run(
            ["git", "cat-file", "-e", f"{sha}^{{commit}}"],
            cwd=repo_root,
            capture_output=True,
            text=True,
        ).returncode
        == 0
    )


def _commit_age_hours(repo_root: Path, sha: str) -> float | None:
    result = subprocess.run(
        ["git", "log", "-1", "--format=%ct", sha],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not result.stdout.strip():
        return None
    commit_time = int(result.stdout.strip())
    return max(0.0, (datetime.now(timezone.utc).timestamp() - commit_time) / 3600)


def validate(
    repo_root: Path,
    checklist: dict,
    version: str,
    previous_tag: str | None = None,
    strict: bool = True,
    min_dwell_hours: int = DEFAULT_MIN_DWELL_HOURS,
    pr_number: int | None = None,
    today: date_cls | None = None,
    verify_attestations: bool = False,
) -> list[str]:
    today = today or date_cls.today()
    errors: list[str] = []
    if strict and min_dwell_hours < DEFAULT_MIN_DWELL_HOURS:
        errors.append(f"min_dwell_hours must be at least {DEFAULT_MIN_DWELL_HOURS}")
    if checklist.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA}")
    if checklist.get("version") != version:
        errors.append(f"checklist version {checklist.get('version')!r} does not match {version!r}")
    try:
        release_date = date_cls.fromisoformat(str(checklist.get("release_date")))
    except ValueError:
        release_date = None
        errors.append("release_date must be YYYY-MM-DD")
    if release_date and strict and release_date > today:
        errors.append(f"release_date {release_date} is in the future")
    release_owner = str(checklist.get("release_owner", "")).strip()
    if not release_owner:
        errors.append("release_owner is required")
    elif strict and release_owner.lower() in PLACEHOLDERS:
        errors.append(f"release_owner {release_owner!r} is a placeholder")
    release_pr = checklist.get("release_pr")
    if not isinstance(release_pr, int) or release_pr <= 0:
        if strict:
            errors.append("release_pr must be a positive integer")
        elif not release_pr:
            errors.append("release_pr is required")
    elif pr_number is not None and release_pr != pr_number:
        errors.append(f"release_pr {release_pr} does not match the pull request {pr_number}")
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
        if docs.get(key) is True:
            continue
        if strict:
            ok, reason = _waiver_ok(docs.get("waiver"), today)
            if not ok:
                errors.append(f"docs.{key} must be true or a valid docs.waiver ({reason})")
        elif not docs.get(f"{key}_reason"):
            errors.append(f"docs.{key} must be true or have a reason")

    quality = checklist.get("quality") or {}
    if quality.get("tests_passed") is not True:
        errors.append("quality.tests_passed must be true")
    for key in ("client_journey_matrix", "test_infra_audit"):
        value = quality.get(key)
        if value == "pass":
            continue
        if strict:
            ok, reason = _waiver_ok(quality.get("waiver"), today)
            if not ok:
                errors.append(f"quality.{key} must be pass or a valid quality.waiver ({reason})")
        elif value not in {"pass", "n/a"}:
            errors.append(f"quality.{key} must be 'pass' or 'n/a'")
        elif value == "n/a" and not quality.get(f"{key}_reason"):
            errors.append(f"quality.{key}=n/a requires {key}_reason")

    security = checklist.get("security") or {}
    for key in ("secret_scan", "dependency_review"):
        if str(security.get(key, "")).lower() not in PASS_VALUES:
            errors.append(f"security.{key} must be pass")
    if str(security.get("codeql", "")).lower() not in PASS_VALUES:
        if strict:
            errors.append("security.codeql must be pass")
        elif not security.get("codeql_reason"):
            errors.append("security.codeql must be pass or have codeql_reason")
    if not security.get("sbom"):
        errors.append("security.sbom is required")
    if not security.get("provenance"):
        errors.append("security.provenance is required")

    signing = checklist.get("signing") or {}
    trust_root = signing.get("attestation_trust_root")
    if not trust_root or not (repo_root / str(trust_root)).is_file():
        errors.append("signing.attestation_trust_root must point to an existing file")
    attestations = signing.get("attestation_files") or []
    if not attestations:
        errors.append("signing.attestation_files must list at least one attestation")
    for relative in attestations:
        if not (repo_root / relative).is_file():
            errors.append(f"signing.attestation_files missing: {relative}")
    bundles = signing.get("sigstore_bundles") or []
    if strict:
        if bundles:
            for bundle in bundles:
                if not (repo_root / bundle).is_file():
                    errors.append(f"signing.sigstore_bundles missing: {bundle}")
        else:
            ok, reason = _waiver_ok(signing.get("sigstore_waiver"), today)
            if not ok:
                errors.append(f"signing.sigstore_bundles is empty and sigstore_waiver is invalid ({reason})")
    elif not bundles and not signing.get("sigstore_waiver"):
        errors.append("signing.sigstore_bundles is empty and no sigstore_waiver is recorded")
    if str(signing.get("commit_signature_audit", "")).lower() not in PASS_VALUES:
        if strict:
            errors.append("signing.commit_signature_audit must be pass")
        elif not signing.get("commit_signature_audit_reason"):
            errors.append("signing.commit_signature_audit must be pass or have a reason")
    if verify_attestations:
        errors.extend(_verify_attestations(repo_root, signing))

    promotion = checklist.get("promotion") or {}
    for key in ("source_sha", "target_sha"):
        value = str(promotion.get(key, ""))
        if not SHA_RE.match(value):
            errors.append(f"promotion.{key} must be a 40-hex SHA")
        elif strict and value == ZERO_SHA:
            errors.append(f"promotion.{key} must not be the zero SHA")
    if str(promotion.get("residue_scan", "")).upper() != "PASS":
        errors.append("promotion.residue_scan must be PASS")
    if str(promotion.get("required_checks", "")).lower() not in PASS_VALUES:
        errors.append("promotion.required_checks must be green")
    dwell = promotion.get("dwell_hours")
    if not isinstance(dwell, int) or dwell < 0:
        errors.append("promotion.dwell_hours must be a non-negative integer")
    elif strict and dwell < min_dwell_hours:
        errors.append(f"promotion.dwell_hours must be at least {min_dwell_hours}")
    source = str(promotion.get("source_sha", ""))
    target = str(promotion.get("target_sha", ""))
    if strict and SHA_RE.match(source) and source != ZERO_SHA and _commit_exists(repo_root, source):
        age_hours = _commit_age_hours(repo_root, source)
        if age_hours is not None and age_hours < min_dwell_hours:
            errors.append(
                f"promotion.source_sha has {age_hours:.1f}h of dwell; at least {min_dwell_hours}h required"
            )
    if strict and SHA_RE.match(source) and SHA_RE.match(target) and source != ZERO_SHA and target != ZERO_SHA:
        if _commit_exists(repo_root, source) and _commit_exists(repo_root, target):
            ancestor = subprocess.run(
                ["git", "merge-base", "--is-ancestor", target, source],
                cwd=repo_root,
                capture_output=True,
                text=True,
            )
            if ancestor.returncode != 0:
                errors.append("promotion.target_sha is not an ancestor of promotion.source_sha")

    operations = checklist.get("operations") or {}
    rollback = operations.get("rollback_plan")
    if not rollback or not (repo_root / str(rollback)).is_file():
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
        if strict and actual <= prior:
            errors.append(f"version {version} must be greater than the previous tag {previous}")
        elif not strict and actual < prior:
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
            "runbooks_updated": False,
            "waiver": {"owner": "", "reason": "", "expires": ""},
        },
        "quality": {
            "tests_passed": False,
            "client_journey_matrix": "n/a",
            "test_infra_audit": "n/a",
            "waiver": {"owner": "", "reason": "", "expires": ""},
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
            "sigstore_waiver": {"owner": "", "reason": "", "expires": ""},
            "commit_signature_audit": "pass",
        },
        "promotion": {
            "source_sha": ZERO_SHA,
            "target_sha": ZERO_SHA,
            "residue_scan": "PASS",
            "required_checks": "green",
            "dwell_hours": DEFAULT_MIN_DWELL_HOURS,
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
    parser.add_argument("--strict", dest="strict", action="store_true", default=True)
    parser.add_argument("--lenient", dest="strict", action="store_false")
    parser.add_argument("--min-dwell-hours", type=int, default=DEFAULT_MIN_DWELL_HOURS)
    parser.add_argument("--pr-number", type=int)
    parser.add_argument("--today", type=date_cls.fromisoformat)
    parser.add_argument("--verify-attestations", action="store_true")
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
    errors = validate(
        repo_root,
        checklist,
        version,
        previous_tag=args.previous_tag,
        strict=args.strict,
        min_dwell_hours=args.min_dwell_hours,
        pr_number=args.pr_number,
        today=args.today,
        verify_attestations=args.verify_attestations,
    )
    report = {
        "ok": not errors,
        "strict": args.strict,
        "version": version,
        "checklist": str(checklist_path),
        "errors": errors,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if errors:
        print("FAIL")
        for error in errors:
            print(f" - {error}")
        return 1
    print(f"PASS: release checklist for {version} (strict={args.strict})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
