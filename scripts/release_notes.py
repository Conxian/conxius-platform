#!/usr/bin/env python3
"""Generate release notes and CHANGELOG sections from conventional commits.

Commands:
    --bump                 print major/minor/patch/none from commits since the last tag
    --format changelog     print a Keep a Changelog section
    --format notes         print a GitHub Release body
    --write-changelog      insert or replace the version section in CHANGELOG.md

Breaking changes are detected from ``!`` in the conventional header and from
``BREAKING CHANGE:`` footers. They are surfaced first in both formats.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date as date_cls
from pathlib import Path

CONVENTIONAL_RE = re.compile(
    r"^(?P<type>[a-zA-Z]+)(?:\((?P<scope>[^)]+)\))?(?P<breaking>!)?:\s+(?P<subject>.+)$"
)
PR_RE = re.compile(r"\s*\(#(?P<pr>\d+)\)\s*$")
BREAKING_RE = re.compile(r"^BREAKING[ -]CHANGE:\s*(?P<text>.+)$", re.MULTILINE | re.IGNORECASE)

SECTION_TITLES = {
    "feat": "Added",
    "fix": "Fixed",
    "perf": "Performance",
    "refactor": "Changed",
    "security": "Security",
    "docs": "Documentation",
    "build": "Build",
    "ci": "CI",
    "test": "Tests",
    "chore": "Maintenance",
    "style": "Style",
    "revert": "Reverted",
}
SECTION_ORDER = list(SECTION_TITLES)


@dataclass(frozen=True)
class Commit:
    sha: str
    type: str
    scope: str | None
    subject: str
    body: str
    breaking: bool
    pr: int | None

    @property
    def breaking_text(self) -> str | None:
        match = BREAKING_RE.search(self.body)
        return match.group("text").strip() if match else None


def parse_commit(sha: str, subject: str, body: str = "") -> Commit:
    match = CONVENTIONAL_RE.match(subject.strip())
    if not match:
        return Commit(sha=sha, type="other", scope=None, subject=subject.strip(), body=body, breaking=False, pr=None)
    pr_match = PR_RE.search(match.group("subject"))
    pr = int(pr_match.group("pr")) if pr_match else None
    clean_subject = PR_RE.sub("", match.group("subject")).strip()
    breaking = bool(match.group("breaking")) or bool(BREAKING_RE.search(body))
    return Commit(
        sha=sha,
        type=match.group("type").lower(),
        scope=match.group("scope"),
        subject=clean_subject,
        body=body,
        breaking=breaking,
        pr=pr,
    )


def parse_log(output: str) -> list[Commit]:
    commits: list[Commit] = []
    for record in output.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        parts = record.split("\x1f")
        if len(parts) < 2:
            continue
        body = parts[2].strip() if len(parts) > 2 else ""
        commits.append(parse_commit(parts[0].strip(), parts[1].strip(), body))
    return commits


def semver_bump(commits: list[Commit]) -> str:
    if any(commit.breaking for commit in commits):
        return "major"
    if any(commit.type == "feat" for commit in commits):
        return "minor"
    return "patch" if commits else "none"


def _pr_link(commit: Commit, repo: str) -> str:
    if not commit.pr:
        return ""
    return f" ([#{commit.pr}](https://github.com/{repo}/pull/{commit.pr}))"


def _line(commit: Commit, repo: str) -> str:
    scope = f"**{commit.scope}**: " if commit.scope else ""
    return f"- {scope}{commit.subject}{_pr_link(commit, repo)}"


def render_changelog(commits: list[Commit], version: str, release_date: str, repo: str) -> str:
    lines = [f"## [{version}] - {release_date}", ""]
    breaking = [commit for commit in commits if commit.breaking]
    if breaking:
        lines.append("### Breaking Changes")
        for commit in breaking:
            lines.append(_line(commit, repo))
            if commit.breaking_text:
                lines.append(f"  > {commit.breaking_text}")
        lines.append("")
    for commit_type in SECTION_ORDER:
        selected = [commit for commit in commits if commit.type == commit_type]
        if not selected:
            continue
        lines.append(f"### {SECTION_TITLES[commit_type]}")
        lines.extend(_line(commit, repo) for commit in selected)
        lines.append("")
    other = [commit for commit in commits if commit.type not in SECTION_TITLES]
    if other:
        lines.append("### Other")
        lines.extend(_line(commit, repo) for commit in other)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_notes(commits: list[Commit], version: str, previous_tag: str | None, repo: str) -> str:
    lines = [f"## v{version}", ""]
    breaking = [commit for commit in commits if commit.breaking]
    if breaking:
        lines.append("### Breaking Changes")
        lines.extend(_line(commit, repo) for commit in breaking)
        lines.append("")
    highlights = [commit for commit in commits if commit.type == "feat" and not commit.breaking]
    if highlights:
        lines.append("### Highlights")
        lines.extend(_line(commit, repo) for commit in highlights)
        lines.append("")
    fixes = [commit for commit in commits if commit.type == "fix"]
    if fixes:
        lines.append("### Fixes")
        lines.extend(_line(commit, repo) for commit in fixes)
        lines.append("")
    other = [commit for commit in commits if commit.type not in {"feat", "fix"} and not commit.breaking]
    if other:
        lines.append("### Other changes")
        lines.extend(_line(commit, repo) for commit in other)
        lines.append("")
    if previous_tag:
        lines.append(f"**Full changelog:** https://github.com/{repo}/compare/{previous_tag}...v{version}")
    return "\n".join(lines).rstrip() + "\n"


def git_log(from_ref: str | None, to_ref: str) -> str:
    range_spec = f"{from_ref}..{to_ref}" if from_ref else to_ref
    result = subprocess.run(
        ["git", "log", "--no-merges", "--format=%H%x1f%s%x1f%b%x1e", range_spec],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def last_tag() -> str | None:
    result = subprocess.run(
        ["git", "describe", "--tags", "--abbrev=0", "--exclude", "attestations-*"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip() or None


def write_changelog(path: Path, section: str, version: str) -> None:
    content = path.read_text(encoding="utf-8")
    existing = re.compile(rf"^## \[{re.escape(version)}\].*?(?=^## \[|\Z)", re.MULTILINE | re.DOTALL)
    if existing.search(content):
        content = existing.sub(section + "\n", content, count=1)
    else:
        unreleased = re.compile(r"^## \[Unreleased\].*?(?=^## \[|\Z)", re.MULTILINE | re.DOTALL)
        match = unreleased.search(content)
        if not match:
            raise SystemExit("CHANGELOG.md is missing a '## [Unreleased]' section")
        block = match.group(0)
        unreleased_content = block.split("\n", 1)[1].strip() if "\n" in block else ""
        if unreleased_content:
            section = section.rstrip() + "\n\n### Notes\n" + unreleased_content + "\n"
        content = content[: match.start()] + "## [Unreleased]\n\n" + section + "\n" + content[match.end() :]
    path.write_text(content.rstrip() + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-tag")
    parser.add_argument("--to-ref", default="HEAD")
    parser.add_argument("--version")
    parser.add_argument("--date", default=date_cls.today().isoformat())
    parser.add_argument("--repo", default="Conxian/conxius-platform")
    parser.add_argument("--format", choices=["changelog", "notes", "json"], default="notes")
    parser.add_argument("--bump", action="store_true")
    parser.add_argument("--write-changelog", action="store_true")
    parser.add_argument("--changelog", type=Path, default=Path("CHANGELOG.md"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    previous = args.from_tag or last_tag()
    commits = parse_log(git_log(previous, args.to_ref))
    if args.bump:
        print(semver_bump(commits))
        return 0
    if not args.version:
        parser.error("--version is required unless --bump is set")

    if args.format == "json":
        text = json.dumps(
            {
                "version": args.version,
                "previous_tag": previous,
                "bump": semver_bump(commits),
                "commits": [commit.__dict__ for commit in commits],
            },
            indent=2,
        ) + "\n"
    elif args.format == "changelog":
        text = render_changelog(commits, args.version, args.date, args.repo)
    else:
        text = render_notes(commits, args.version, previous, args.repo)

    if args.write_changelog:
        write_changelog(args.changelog, render_changelog(commits, args.version, args.date, args.repo), args.version)
    if args.out:
        args.out.write_text(text, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
