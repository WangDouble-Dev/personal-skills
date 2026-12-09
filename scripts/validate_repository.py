#!/usr/bin/env python3
"""Validate Skill metadata, local links, source layout and optional import hashes."""
import argparse
import ast
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules"}


def source_files(folder):
    return [p for p in sorted(folder.rglob("*")) if p.is_file()
            and not any(part in EXCLUDED for part in p.relative_to(folder).parts)
            and p.name != ".DS_Store" and p.suffix != ".pyc"]


def markdown_prose(text):
    lines, fence = [], None
    for line in text.splitlines():
        marker = re.match(r"^\s*(?:[-*+]\s+)?(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            continue
        if fence is None:
            lines.append(re.sub(r"`[^`]+`", "", line))
    return "\n".join(lines)


def validate(snapshot=False):
    errors, checked_links = [], 0
    lock = json.loads((ROOT/"sources-lock.json").read_text())
    expected = set(lock["skills"])
    actual = {p.parent.name for p in (ROOT/"skills").glob("*/SKILL.md")}
    if actual != expected or len(actual) != 9:
        errors.append("Expected exactly the nine imported personal skills")
    names = set()
    files_count = 0
    for skill in sorted(actual):
        folder = ROOT/"skills"/skill
        text = (folder/"SKILL.md").read_text()
        front = re.match(r"\A---\s*\n(.*?)\n---\s*(?:\n|$)", text, re.S)
        try:
            data = yaml.safe_load(front.group(1)) if front else None
        except yaml.YAMLError as exc:
            errors.append(f"{skill}: invalid YAML: {exc}")
            continue
        if not isinstance(data, dict) or not isinstance(data.get("description"), str) or not data["description"].strip():
            errors.append(f"{skill}: missing name/description metadata")
            continue
        name = data.get("name")
        if name != skill or name in names or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(name)):
            errors.append(f"{skill}: invalid, duplicate or mismatched name")
        names.add(name)
        entries = {p.relative_to(folder).as_posix(): p for p in source_files(folder)}
        files_count += len(entries)
        if snapshot:
            original = lock["skills"][skill]["files"]
            if set(entries) != set(original):
                errors.append(f"{skill}: file set differs from import snapshot")
            for name, p in entries.items():
                if name in original and hashlib.sha256(p.read_bytes()).hexdigest() != original[name]["sha256"]:
                    errors.append(f"{skill}/{name}: differs from import snapshot")
    for p in source_files(ROOT):
        if p.suffix == ".py":
            try:
                ast.parse(p.read_text(), filename=str(p.relative_to(ROOT)))
            except SyntaxError as exc:
                errors.append(f"{p.relative_to(ROOT)}: {exc}")
        if p.suffix != ".md":
            continue
        for target in re.findall(r"\[[^\]\n]*\]\(([^)\n]+)\)", markdown_prose(p.read_text())):
            target = target.strip().strip("<>")
            if urlsplit(target).scheme or target.startswith("#"):
                continue
            local = unquote(target.split("#")[0])
            if not local:
                continue
            checked_links += 1
            if not (p.parent/local).exists():
                errors.append(f"{p.relative_to(ROOT)}: missing link target {local}")
    return {"passed": not errors, "skill_count": len(actual), "skill_source_files": files_count,
            "relative_links_checked": checked_links, "snapshot_checked": snapshot, "errors": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", action="store_true", help="Compare all Skill files with the import snapshot")
    args = parser.parse_args()
    result = validate(args.snapshot)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["passed"] else 1)
