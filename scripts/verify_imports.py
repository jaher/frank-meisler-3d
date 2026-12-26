#!/usr/bin/env python3
"""Verify every local asset referenced by the site exists, is git-tracked, and uses the current ASSET_VERSION."""

import json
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
        subprocess.run(["git", "-C", ROOT, "ls-files", "-z"], capture_output=True, text=True, check=True).stdout.rstrip("\0").split("\0")
    )

    missing, untracked, stale_vers = [], [], []
    refs_count = 0

    # Keep official photo comparisons and videos outside the Pages checkout.
    review = "screenshots/local-reference/"
    for name in sorted(tracked):
        if name.startswith((review, "screenshots/motion/", "meisler-store-refs/")) or name.lower().endswith(
            (".mp4", ".m4v", ".webm", ".mov", ".mkv", ".avi",
             ".ogv", ".mpeg", ".mpg", ".3gp", ".flv", ".wmv", ".m2ts", ".mpe", ".mts",
             ".qt", ".3g2", ".asf", ".mxf", ".divx", ".vob", ".m2v", ".h264", ".h265")
        ):
            print(f"PRIVATE MEDIA: {name}")
            return 1
    # Ignored snapshots can contain complete copies of previous builds.
    private = subprocess.run(
        ["git", "-C", ROOT, "check-ignore", "--quiet", review]
    ).returncode == 0
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if private and dirpath == os.path.join(ROOT, "screenshots", "local-reference"):
            dirnames.clear()
            continue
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

    # Also verify every .glb model for every room listed in BLENDER_ROOMS exists & is git-tracked
    glb_loader_path = os.path.join(ROOT, "js", "models", "glb-loader.js")
    glb_count = 0
    if os.path.isfile(glb_loader_path):
        glb_src = open(glb_loader_path, encoding="utf-8").read()
        m_rooms = re.search(r"BLENDER_ROOMS\s*=\s*new\s+Set\(\[(.*?)\]\)", glb_src, re.S)
        blender_rooms = set(re.findall(r"['\"]([a-z0-9-]+)['\"]", m_rooms.group(1))) if m_rooms else set()
        if blender_rooms:
            items = json.load(open(os.path.join(ROOT, "data", "catalog.json"), encoding="utf-8"))
            def _classify(p):
                cats = [c.lower() for c in (p.get("categories") or [])]
                has_cat = lambda *ns: any(any(n in c for n in ns) for c in cats)
                nm = (p.get("name") or "").lower()
                sk = (p.get("sku") or "").upper()
                if has_cat("jerusalem", "иерусалим"): return "jerusalem"
                if has_cat("mezuzah", "мезуз"): return "mezuzahs"
                if has_cat("candlestick", "подсвечник"): return "candlesticks"
                if has_cat("klezmer", "клезмер"): return "klezmers"
                if has_cat("jewish artifact", "артeфакт", "артефакт"): return "jewish-artifact"
                if has_cat("jewish figures", "еврейские фигуры"): return "jewish-figures"
                if sk.startswith("UAE") or any(k in nm for k in ("emirates", "эмират", "sheikh", "шейх")): return "gulf"
                if has_cat("meisler in color", "в цвете"): return "color"
                if has_cat("meisler modern", "майслер модерн", "wall art", "настенные", "frankie"): return "modern"
                if has_cat("jewelry", "украшения"): return "jewellery"
                if has_cat("professions", "профессии"): return "professions"
                if has_cat("universal sculptures", "универсальные скульптуры"): return "universal-sculptures"
                if has_cat("animals", "животные"): return "animals"
                if has_cat("new collections", "новые коллекции"): return "modern"
                if any(k in nm for k in ("candlestick", "menorah", "менора", "ханукальн", "insert for")): return "candlesticks"
                if any(k in nm for k in ("kiddush", "hamsa", "хамса", "klaf", "свиток")): return "jewish-artifact"
                if any(k in nm for k in ("flautist", "флейтист", "philharmonic", "филармони")): return "klezmers"
                if any(k in nm for k in ("chain", "pendant")): return "jewellery"
                if any(k in nm for k in ("sphere", "шар", "colombus", "колумб", "ben gurion", "бен-гурион", "plaque", "executive", "fiddler", "скрипач", "ark", "ковчег")): return "special"
                if has_cat("judaica", "иудаика"): return "jewish-artifact"
                if has_cat("universal", "универсальное"): return "universal-sculptures"
                return "special"

            checked_glbs = set()
            for p in items:
                rm = _classify(p)
                if rm not in blender_rooms:
                    continue
                fname = re.sub(r"[^A-Za-z0-9._-]+", "_", str(p.get("sku") or "unknown").strip())
                rel = os.path.join("models", rm, f"{fname}.glb")
                if rel in checked_glbs:
                    continue
                checked_glbs.add(rel)
                glb_count += 1
                full = os.path.join(ROOT, rel)
                if not os.path.isfile(full):
                    missing.append(("BLENDER_ROOMS", rel, rel))
                elif rel not in tracked:
                    untracked.append(("BLENDER_ROOMS", rel, rel))
                rel_lod = os.path.join("models_lod", rm, f"{fname}.glb")
                full_lod = os.path.join(ROOT, rel_lod)
                if not os.path.isfile(full_lod):
                    missing.append(("BLENDER_ROOMS_LOD1", rel_lod, rel_lod))
                elif rel_lod not in tracked:
                    untracked.append(("BLENDER_ROOMS_LOD1", rel_lod, rel_lod))

        # Also verify every registered POM companion heightmap in POM_HEIGHT_REGISTRY exists & is tracked
        m_pom = re.search(r"POM_HEIGHT_REGISTRY\s*=\s*\{(.*?)\};", glb_src, re.S)
        if m_pom:
            for m_ent in re.finditer(r"['\"]([A-Za-z0-9._-]+)['\"]\s*:\s*\{[^}]*room\s*:\s*['\"]([a-z0-9-]+)['\"]", m_pom.group(1)):
                sku_k, rm_k = m_ent.group(1), m_ent.group(2)
                fname_k = re.sub(r"[^A-Za-z0-9._-]+", "_", sku_k.strip())
                rel_h = os.path.join("models", rm_k, f"{fname_k}-height.webp")
                full_h = os.path.join(ROOT, rel_h)
                if not os.path.isfile(full_h):
                    missing.append(("POM_HEIGHT_REGISTRY", rel_h, rel_h))
                elif rel_h not in tracked:
                    untracked.append(("POM_HEIGHT_REGISTRY", rel_h, rel_h))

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
        print(f"verify_imports: OK — {refs_count} local refs + {glb_count} GLB models, all tracked, ASSET_VERSION={current_ver}.")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
