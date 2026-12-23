"""The same typefaces and logos from the npm registry, for places that let programs reach it and not Google Fonts or
jsDelivr. The code sandboxes of chat apps are often like that. looks.py and build.py ask here only after the usual way failed.
Reads the packages in memory: nothing is installed, and no code from them runs.
"""

from __future__ import annotations

import io
import json
import re
import tarfile
import urllib.parse
from functools import lru_cache
from pathlib import Path

ADDRESS = "https://registry.npmjs.org/{}/{}"


@lru_cache(maxsize=None)
def package(name: str, version: str, cache: Path) -> dict[str, bytes]:
    """The files of a package that a board can use."""
    from looks import fetch

    about = json.loads(fetch(ADDRESS.format(urllib.parse.quote(name, safe="@/"), version), cache))
    with tarfile.open(fileobj=io.BytesIO(fetch(about["dist"]["tarball"], cache)), mode="r:gz") as packed:
        return {
            entry.name.split("/", 1)[1]: packed.extractfile(entry).read()
            for entry in packed
            if entry.isfile() and re.search(r"^package/(\d+\.css|files/.+\.woff2|icons/[^/]+\.svg)$", entry.name)
        }


def typeface(family: str, weights: set[int], cache: Path) -> tuple[str, dict[str, bytes]]:
    """Its CSS, written like the one of Google Fonts, and the files that CSS names."""
    files = package("@fontsource/" + re.sub(r"\s+", "-", family.strip().lower()), "latest", cache)
    missing = [w for w in sorted(weights) if f"{w}.css" not in files]
    if missing:
        raise ValueError(f"'{family}' has no weight {missing[0]}")
    css = "".join(files[f"{w}.css"].decode() for w in sorted(weights))
    return css, {f"./{name}": body for name, body in files.items()}


def logo(slug: str, cache: Path) -> str | None:
    # 13 still has the logos that left later. The same two as in build.py.
    for version in ("13.21.0", "latest"):
        found = package("simple-icons", version, cache).get(f"icons/{slug}.svg")
        if found:
            return found.decode()
    return None
