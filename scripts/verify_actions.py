#!/usr/bin/env python3
"""Verify every GitHub Actions ``uses:`` resolves, including nested dependencies.

CI went red twice because a pin *looked* fine but did not resolve. Pinning an
outer action by SHA is not enough when that action itself calls a nested
dependency pinned to a tag that was later deleted upstream
(``trivy-action@v0.28.0 -> setup-trivy@v0.2.1``). This script:

1. Reads every ``uses:`` in ``.github/workflows/*.yml`` / ``*.yaml``.
2. Fetches the action's ``action.yml`` / ``action.yaml`` at the pinned ref from
   ``raw.githubusercontent.com`` (proves the ref and manifest exist).
3. Parses nested ``uses:`` from that manifest and confirms each nested ref
   exists via ``git ls-remote`` (with a GitHub commit-API fallback for a pinned
   commit SHA that is not the tip of any ref).
4. Prints tables and exits **1** if anything is unresolvable.

Network is required. Stdlib only. Deliberately **not** part of the unit-test
suite (``tests/`` is discovered, ``scripts/`` is not) so CI never depends on
network flakiness. Run it before changing or pushing a workflow::

    python scripts/verify_actions.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_DIR = ROOT / ".github" / "workflows"
SHA_RE = re.compile(r"^[0-9a-f]{40}$")
# owner/name@ref, optionally quoted; stops at whitespace or an inline comment.
USES_RE = re.compile(r"""^\s*-?\s*uses:\s*(['"]?)(?P<value>[^'"\s#]+)\1""")
ACTION_FILES = ("action.yml", "action.yaml")
UA = {"User-Agent": "aegis-verify-actions/1.0"}
GIT_TIMEOUT = 90


def fetch_raw(owner: str, repo: str, ref: str, filename: str):
    """Return (status, text) for a file at a ref; status 0 means not found."""
    url = f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{filename}"
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception as exc:  # noqa: BLE001 - network is best-effort here
        return 0, f"ERROR: {exc}"


def fetch_manifest(owner: str, repo: str, ref: str):
    """Try action.yml then action.yaml. Return (filename, status, text)."""
    last = (ACTION_FILES[0], 404, "")
    for filename in ACTION_FILES:
        status, text = fetch_raw(owner, repo, ref, filename)
        if status == 200:
            return filename, status, text
        last = (filename, status, text)
    return last


def parse_uses(text: str):
    """Extract nested ``uses:`` values from an action manifest."""
    values = []
    for line in text.splitlines():
        match = USES_RE.match(line)
        if not match:
            continue
        value = match.group("value")
        if "${{" in value or value.startswith("./") or value.startswith("docker://"):
            continue
        values.append(value)
    return values


def split_action(value: str):
    """Return (owner, repo, ref) or None for a malformed reference."""
    if "@" not in value:
        return None
    slug, ref = value.rsplit("@", 1)
    if "/" not in slug:
        return None
    owner, repo = slug.split("/", 1)
    return owner, repo, ref


_LS_REMOTE_CACHE: dict[str, dict[str, str] | None] = {}


def ls_remote(url: str):
    """Return {ref: sha} for a remote, or None on failure. Cached per URL."""
    if url in _LS_REMOTE_CACHE:
        return _LS_REMOTE_CACHE[url]
    try:
        proc = subprocess.run(
            ["git", "ls-remote", url],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=GIT_TIMEOUT,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        _LS_REMOTE_CACHE[url] = None
        return None
    if proc.returncode != 0:
        _LS_REMOTE_CACHE[url] = None
        return None
    refs: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2:
            refs[parts[1]] = parts[0]
    _LS_REMOTE_CACHE[url] = refs
    return refs


def github_commit_exists(owner: str, repo: str, sha: str) -> bool:
    """Fallback for a pinned SHA that is not the tip of any ref."""
    url = f"https://api.github.com/repos/{owner}/{repo}/commits/{sha}"
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status == 200
    except urllib.error.HTTPError as exc:
        return exc.code == 200
    except Exception:  # noqa: BLE001
        return False


def ref_exists(owner: str, repo: str, ref: str):
    """Return (method, ok). Uses git ls-remote first, API for bare commits."""
    url = f"https://github.com/{owner}/{repo}.git"
    refs = ls_remote(url)
    if refs is None:
        return "ls-remote", False
    if SHA_RE.match(ref):
        if ref in refs.values():
            return "ls-remote", True
        return "api-commit", github_commit_exists(owner, repo, ref)
    candidates = {ref, f"refs/tags/{ref}", f"refs/heads/{ref}"}
    return "ls-remote", any(c in refs for c in candidates)


def iter_workflow_uses():
    """Yield (workflow name, value) for every uses: in the workflow files."""
    files = sorted(WORKFLOW_DIR.glob("*.yml")) + sorted(WORKFLOW_DIR.glob("*.yaml"))
    for path in files:
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            match = USES_RE.match(line)
            if match:
                yield path.name, match.group("value")


def main() -> int:
    if not WORKFLOW_DIR.is_dir():
        print(f"ERROR: {WORKFLOW_DIR} not found", file=sys.stderr)
        return 1

    top_level = list(iter_workflow_uses())
    if not top_level:
        print(f"ERROR: no uses: found under {WORKFLOW_DIR}", file=sys.stderr)
        return 1

    failures = 0
    nested_rows = []

    print("== Top-level actions ==")
    print(f"{'ACTION':<62} {'WORKFLOW':<16} {'MANIFEST':<12} {'HTTP':>4}  STATUS")
    print("-" * 108)

    for workflow, value in top_level:
        parsed = split_action(value)
        if parsed is None:
            print(f"{value:<62} {workflow:<16} {'-':<12} {'-':>4}  MISSING (bad ref)")
            failures += 1
            continue
        owner, repo, ref = parsed
        filename, status, text = fetch_manifest(owner, repo, ref)
        action = f"{owner}/{repo}@{ref[:12]}"
        ok = status == 200
        if not ok:
            failures += 1
        print(f"{action:<62} {workflow:<16} {filename:<12} {status:>4}  "
              f"{'OK' if ok else 'MISSING'}")

        if not ok:
            continue
        for nested in parse_uses(text):
            nested_rows.append((nested, f"{owner}/{repo}@{ref[:12]}", workflow))

    print()
    if nested_rows:
        print("== Nested dependencies ==")
        print(f"{'NESTED ACTION':<62} {'PARENT':<40} {'METHOD':<11} STATUS")
        print("-" * 130)
        seen = set()
        for nested, parent, workflow in nested_rows:
            key = (nested, parent)
            if key in seen:
                continue
            seen.add(key)
            parsed = split_action(nested)
            if parsed is None:
                failures += 1
                print(f"{nested:<62} {parent:<40} {'-':<11} MISSING (bad ref)")
                continue
            n_owner, n_repo, n_ref = parsed
            method, ok = ref_exists(n_owner, n_repo, n_ref)
            if not ok:
                failures += 1
            print(f"{nested:<62} {parent:<40} {method:<11} "
                  f"{'OK' if ok else 'MISSING'}")
    else:
        print("== Nested dependencies ==")
        print("(none found in the fetched manifests)")

    print()
    if failures:
        print(f"RESULT: FAIL - {failures} unresolved reference(s)")
        return 1
    print(f"RESULT: OK - {len(top_level)} top-level action(s), "
          f"{len(set(n for n, *_ in nested_rows))} nested reference(s) resolved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
