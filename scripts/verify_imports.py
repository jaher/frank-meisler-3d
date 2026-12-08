#!/usr/bin/env python3
"""Verify every local asset referenced by the site exists, is git-tracked, and uses the current ASSET_VERSION."""

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".github", "scripts"}
SCAN_EXTS = {".html", ".js", ".css"}

PATTERNS = [
    re.compile(r"""\bfrom\s+['"]([^'"]+)['"]"""),
    re.compile(r"""\bimport\s*\(\s*['"]([^'"]+)['"]"""),
    re.compile(r"""\b(?:src|href)\s*=\s*['"]([^'"]+)['"]"""),
    re.compile(r"""\bfetch\s*\(\s*[`'"]([^`'"]+)[`'"]"""),
]


def is_external(ref):
    return ref.startswith(("http://", "https://", "data:", "#", "blob:", "mailto:"))


def is_bare_specifier(ref):
    if ref == "three" or ref.startswith("three/"):
        return True
    return not ref.startswith((".", "/")) and not any(
        ref.split("?", 1)[0].endswith(ext) for ext in (".js", ".css", ".json", ".png", ".jpg", ".svg")
    )


def main():
    main_js = open(os.path.join(ROOT, "js", "main.js"), encoding="utf-8").read()
    m_ver = re.search(r"""ASSET_VERSION\s*=\s*['"]([^'"]+)['"]""", main_js)
    if not m_ver:
        print("FAIL: ASSET_VERSION not found in js/main.js")
        return 1
    current_ver = m_ver.group(1)

    tracked = set(
        subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
    )

    missing, untracked, stale_vers = [], [], []
    refs_count = 0

    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if os.path.splitext(name)[1] not in SCAN_EXTS:
                continue
            src = os.path.join(dirpath, name)
            rel_src = os.path.relpath(src, ROOT)
            text = open(src, encoding="utf-8", errors="ignore").read()

            # Check every ?v=... cache-buster matches ASSET_VERSION
            for mv in re.finditer(r"""\?v=([0-9]{8}-[0-9]{2})""", text):
                if mv.group(1) != current_ver:
                    stale_vers.append((rel_src, mv.group(1)))

            for pat in PATTERNS:
                for m in pat.finditer(text):
                    raw = m.group(1)
                    if not raw or is_external(raw) or is_bare_specifier(raw):
                        continue
                    path = raw.split("?", 1)[0].split("#", 1)[0]
                    if "${" in path or not path:
                        continue
                    if path.startswith("/"):
                        resolved = os.path.join(ROOT, path.lstrip("/"))
                    elif name.endswith(".html") or raw.startswith("data/"):
                        resolved = os.path.normpath(os.path.join(ROOT, path))
                    else:
                        resolved = os.path.normpath(os.path.join(os.path.dirname(src), path))
                    refs_count += 1
                    rel = os.path.relpath(resolved, ROOT)
                    if not os.path.isfile(resolved):
                        missing.append((rel_src, raw, rel))
                    elif rel not in tracked:
                        untracked.append((rel_src, raw, rel))

    ok = True
    if missing:
        ok = False
        for src, raw, rel in missing:
            print(f"MISSING: {rel} (referenced as {raw!r} in {src})")
    if untracked:
        ok = False
        for src, raw, rel in untracked:
            print(f"UNTRACKED: {rel} (referenced as {raw!r} in {src}) — commit before pushing!")
    if stale_vers:
        ok = False
        for src, v in stale_vers:
            print(f"STALE ASSET_VERSION: {v} in {src} (expected {current_ver})")

    if ok:
        print(f"verify_imports: OK — {refs_count} local refs, all tracked, ASSET_VERSION={current_ver}.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
