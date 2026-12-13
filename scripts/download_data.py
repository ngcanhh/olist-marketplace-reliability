"""Download the original Olist release, or import a manually downloaded ZIP.

Uses only Python's standard library so source acquisition does not depend on
having pandas installed. Existing raw files are never silently overwritten.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import ssl
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
SOURCE_PAGE = "https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
DOWNLOAD_URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
EXPECTED_FILES = {
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, help="Import a ZIP downloaded from the official Kaggle page")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    archive = RAW / "olist_original.zip"
    manifest_path = ROOT / "outputs" / "source_manifest.json"
    existing = sorted(name for name in EXPECTED_FILES if (RAW / name).exists())
    if existing:
        print("Raw CSVs already exist. No files were changed.")
        print("Run python scripts/inventory_raw.py to verify them.")
        return 0 if len(existing) == len(EXPECTED_FILES) else 1

    with tempfile.TemporaryDirectory(prefix="olist_download_", dir=RAW) as temporary:
        staged = Path(temporary) / "source.zip"
        if args.zip:
            if not args.zip.is_file():
                parser.error(f"ZIP does not exist: {args.zip}")
            shutil.copyfile(args.zip, staged)
            method = "manual_zip_import"
        elif archive.is_file():
            shutil.copyfile(archive, staged)
            method = "existing_original_archive"
        else:
            print("Downloading the original public Olist dataset from Kaggle...")
            try:
                request = Request(DOWNLOAD_URL, headers={"User-Agent": "olist-learning-project/1.0"})
                # Some macOS Python installations have no system CA bundle.
                # certifi supplies public CAs; certificate verification stays on.
                try:
                    import certifi
                    tls_context = ssl.create_default_context(cafile=certifi.where())
                except ImportError:
                    tls_context = ssl.create_default_context()
                with urlopen(request, context=tls_context, timeout=90) as response, staged.open("wb") as output:
                    shutil.copyfileobj(response, output)
            except (HTTPError, URLError, TimeoutError, OSError) as exc:
                print(f"Download did not complete ({type(exc).__name__}).", file=sys.stderr)
                print(f"Open {SOURCE_PAGE}, download its ZIP, then run:", file=sys.stderr)
                print('python scripts/download_data.py --zip "/absolute/path/to/archive.zip"', file=sys.stderr)
                return 1
            method = "official_public_download"

        try:
            with ZipFile(staged) as source:
                csv_members = [info for info in source.infolist() if not info.is_dir() and info.filename.endswith(".csv")]
                by_name = {Path(info.filename).name: info for info in csv_members}
                if len(by_name) != len(csv_members) or set(by_name) != EXPECTED_FILES:
                    raise ValueError("Archive CSV filenames differ from the expected original nine files")
                if sum(info.file_size for info in csv_members) > 1024 ** 3:
                    raise ValueError("Archive is unexpectedly large")
                bad_member = source.testzip()
                if bad_member:
                    raise ValueError("Archive failed its CRC integrity check")
                # Write only allow-listed basenames; do not extract archive paths.
                for name, info in by_name.items():
                    with source.open(info) as incoming, (Path(temporary) / name).open("wb") as outgoing:
                        shutil.copyfileobj(incoming, outgoing)
        except (BadZipFile, ValueError, RuntimeError) as exc:
            print(f"Source archive rejected: {exc}", file=sys.stderr)
            return 1

        archive_hash = sha256(staged)
        if archive.exists() and sha256(archive) != archive_hash:
            print("Existing source archive has a different checksum; no raw files changed.", file=sys.stderr)
            return 1
        if not archive.exists():
            shutil.move(str(staged), archive)
        for name in sorted(EXPECTED_FILES):
            shutil.move(str(Path(temporary) / name), RAW / name)
        manifest = {
            "dataset": "olistbr/brazilian-ecommerce",
            "source_page": SOURCE_PAGE,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "retrieval_method": method,
            "release_version": "not reported by this download; identify this snapshot by checksums",
            "licence_on_source_card": "CC BY-NC-SA 4.0",
            "archive_sha256": archive_hash,
            "files": [{"name": name, "bytes": (RAW / name).stat().st_size, "sha256": sha256(RAW / name)} for name in sorted(EXPECTED_FILES)],
        }
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(EXPECTED_FILES)} unchanged CSV files in {RAW}")
    print(f"Source manifest: {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
