#!/usr/bin/env python3
"""Check the current research tree."""

import json
import posixpath
from pathlib import Path
import re
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1] / "research"
CHAPTERS = ROOT / "country"
LINK = re.compile(r"\]\(([^)]+)\)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


def current_files():
    return ROOT.rglob("*.md")


def check_commitments(failures):
    folder = ROOT / "settlement" / "commitments"
    maps = [folder / "README.md", *folder.glob("topics-*.md")]
    linked = {url for page in maps for url in LINK.findall(page.read_text())}
    for path in folder.glob("*.md"):
        if path.name != "README.md" and path.name not in linked:
            failures.append(f"{path}: missing from commitment navigation")

    inventory = json.loads((folder / "inventory.json").read_text())
    functions = inventory["functions"]
    ids = {row["id"] for row in functions}
    if len(ids) != len(functions):
        failures.append("commitments: duplicate function ID")
    for row in functions:
        for source in [row["coverage_source"], *row["canonical_sources"]]:
            if not (ROOT / source).is_file():
                failures.append(f"{row['id']}: missing function source {source}")
    for row in inventory["selections"]:
        if not (ROOT / row["source"]).is_file():
            failures.append(f"{row['selection']}: missing selection source")
        for code in row["functions"]:
            if code not in ids:
                failures.append(f"{row['selection']}: unknown function {code}")


def table_rows(path):
    return [
        line for line in path.read_text().splitlines()
        if line.startswith("| ") and not line.startswith("|---")
    ][1:]


def local_links(body):
    """Local Markdown destinations, relative to the page containing the links."""
    links = set()
    for target in LINK.findall(body):
        raw = target.strip("<>").split("#", 1)[0].split("?", 1)[0]
        if raw and not SCHEME.match(raw):
            links.add(unquote(raw))
    return links


def check_chapters(failures):
    # Compare two public maps with both sides of each chapter on disk.
    maps = {}
    for name in ("README.md", "AUTHORITY.md"):
        path = CHAPTERS / name
        if path.is_file():
            maps[name] = {posixpath.normpath(link) for link in local_links(path.read_text())}
        else:
            failures.append(f"country: missing {name}")

    entrances = {}
    numbers = set()
    for path in CHAPTERS.iterdir():
        pattern = r"(C[0-9]+)" if path.is_dir() else r"(C[0-9]+)-.+\.md"
        match = re.fullmatch(pattern, path.name)
        if not match:
            continue
        code = match[1]
        number = int(code[1:])
        if not number or code != f"C{number:02d}":
            failures.append(f"{path}: invalid chapter number")
            continue
        numbers.add(number)
        if path.is_file():
            entrances.setdefault(code, []).append(path)

    if not numbers:
        failures.append("country: no chapters found")
    previous = 0
    for number in sorted(numbers):
        if number != previous + 1:
            failures.append(f"country: missing C{previous + 1:02d} before C{number:02d}")
        previous = number
        prefix = f"C{number:02d}"
        entries = entrances.get(prefix, [])
        if len(entries) != 1:
            failures.append(f"{prefix}: expected one chapter entrance, found {len(entries)}")
            continue
        entry = entries[0]
        for name, links in maps.items():
            if entry.name not in links:
                failures.append(f"{entry.name}: missing from country/{name}")
        linked = {posixpath.normpath(link) for link in local_links(entry.read_text())}
        topics = list((CHAPTERS / prefix).glob("*.md"))
        if not topics:
            failures.append(f"{prefix}: expected at least one chapter topic")
        for topic in topics:
            if f"{prefix}/{topic.name}" not in linked:
                failures.append(f"{entry}: topic absent from chapter map: {topic.name}")
    return len(numbers)


def main():
    failures = []
    check_commitments(failures)
    files = list(current_files())
    for path in files:
        body = path.read_text()
        if len(body.splitlines()) > 150:
            failures.append(f"{path}: current file exceeds 150 lines")
        for target in sorted(local_links(body)):
            if not (path.parent / target).exists():
                failures.append(f"{path}: missing local link {target}")

    chapter_count = check_chapters(failures)

    audit_files = sorted((ROOT / "coverage").glob("*.md"))
    if len(audit_files) != 4:
        failures.append(f"coverage: expected four system files, found {len(audit_files)}")
    findings = []
    for path in audit_files:
        findings.extend(row.split(" | ", 1)[0][2:] for row in table_rows(path))
    if len(findings) != len(set(findings)):
        failures.append("coverage: a state function has more than one owner")
    if not findings:
        failures.append("coverage: no functional findings")

    if failures:
        print("Research organization check failed:")
        for failure in failures:
            print(f"- {failure}")
        raise SystemExit(1)
    print(f"Research organization OK: {len(files)} current files, {chapter_count} chapters, "
          f"{len(findings)} single-owned audit findings, local links resolved.")


if __name__ == "__main__":
    main()
