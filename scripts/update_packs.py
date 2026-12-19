#!/usr/bin/env python3
"""Refresh one or all registered nutrition packs from sources.json, rebuild index.json, and validate."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES_PATH = ROOT / "sources.json"
PACKS_DIR = ROOT / "packs"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


def download_file(url: str, dest: Path, referer: str | None = None) -> None:
    headers = {"User-Agent": USER_AGENT}
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=120) as resp:
        dest.write_bytes(resp.read())


def refresh_pack(entry: dict, today: str) -> None:
    pack_id = entry["packId"]
    fetch_mode = entry["fetchMode"]
    out_path = PACKS_DIR / f"{pack_id}.json"

    print(f"\n==> Refreshing {pack_id} ({fetch_mode}) from {entry['sourceURL']}...")
    if fetch_mode == "live-http":
        builder = ROOT / entry["builder"]
        cmd = [sys.executable, str(builder), "--output", str(out_path), "--source-date", today]
        subprocess.run(cmd, check=True)
    elif fetch_mode == "pdf-report":
        if sys.platform != "darwin":
            print(f"Skipping {pack_id}: PDFKit extractor requires macOS (current platform: {sys.platform}).")
            return
        with tempfile.TemporaryDirectory(prefix=f"cielvita-{pack_id}-") as tmp:
            tmp_dir = Path(tmp)
            pdf_path = tmp_dir / f"{pack_id}.pdf"
            raw_json = tmp_dir / f"{pack_id}_raw.json"
            download_file(entry["sourceURL"], pdf_path, referer=entry.get("portalURL"))
            env = os.environ.copy()
            env.setdefault("CLANG_MODULE_CACHE_PATH", "/tmp/swift-modcache")
            subprocess.run(
                [
                    "swift",
                    "-module-cache-path",
                    env["CLANG_MODULE_CACHE_PATH"],
                    str(ROOT / entry["extractor"]),
                    str(pdf_path),
                    str(raw_json),
                ],
                check=True,
                env=env,
            )
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / entry["builder"]),
                    "--input-json",
                    str(raw_json),
                    "--output",
                    str(out_path),
                ],
                check=True,
            )
    elif fetch_mode == "pdf-multi-report":
        if sys.platform != "darwin":
            print(f"Skipping {pack_id}: PDFKit extractor requires macOS (current platform: {sys.platform}).")
            return
        with tempfile.TemporaryDirectory(prefix=f"cielvita-{pack_id}-") as tmp:
            tmp_dir = Path(tmp)
            pdf1 = tmp_dir / f"{pack_id}_primary.pdf"
            pdf2 = tmp_dir / f"{pack_id}_secondary.pdf"
            raw_json = tmp_dir / f"{pack_id}_raw.json"
            download_file(entry["sourceURL"], pdf1, referer=entry.get("portalURL"))
            download_file(entry["secondarySourceURL"], pdf2, referer=entry.get("portalURL"))
            env = os.environ.copy()
            env.setdefault("CLANG_MODULE_CACHE_PATH", "/tmp/swift-modcache")
            subprocess.run(
                [
                    "swift",
                    "-module-cache-path",
                    env["CLANG_MODULE_CACHE_PATH"],
                    str(ROOT / entry["extractor"]),
                    str(pdf1),
                    str(pdf2),
                    str(raw_json),
                ],
                check=True,
                env=env,
            )
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / entry["builder"]),
                    "--input-json",
                    str(raw_json),
                    "--output",
                    str(out_path),
                ],
                check=True,
            )
    else:
        raise ValueError(f"Unsupported fetchMode: {fetch_mode}")

    entry["lastFetchedAt"] = today


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", help="Refresh only this packId (default: all eligible packs)")
    parser.add_argument("--live-only", action="store_true", help="Only refresh live-http sources (for Linux CI)")
    args = parser.parse_args()

    registry = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    sources = registry.get("sources") or []
    today = dt.date.today().isoformat()

    matched = 0
    for entry in sources:
        if args.pack and entry["packId"] != args.pack:
            continue
        if args.live_only and entry.get("fetchMode") != "live-http":
            continue
        matched += 1
        refresh_pack(entry, today)

    if args.pack and matched == 0:
        print(f"Error: packId '{args.pack}' not found in {SOURCES_PATH}", file=sys.stderr)
        return 1

    SOURCES_PATH.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "scripts/rebuild_index.py")], check=True)
    subprocess.run([sys.executable, str(ROOT / "scripts/validate_packs.py")], check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
