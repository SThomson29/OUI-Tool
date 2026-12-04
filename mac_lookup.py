#!/usr/bin/env python3
"""
mac_lookup - Terminal MAC address vendor lookup tool.

Downloads and caches the IEEE OUI database locally for fast offline lookups.
Supports multiple input formats, batch queries, and clipboard paste.

Usage:
    python3 mac_lookup.py AA:BB:CC:DD:EE:FF
    python3 mac_lookup.py aa-bb-cc-dd-ee-ff aabb.ccdd.eeff
    python3 mac_lookup.py --update
    echo "aa:bb:cc:dd:ee:ff" | python3 mac_lookup.py --stdin
"""

import argparse
import csv
import re
import ssl
import subprocess
import sys
import urllib.request
from pathlib import Path

# IEEE MA-L (OUI) CSV — smaller and faster to parse than the .txt
OUI_URL = "https://standards-oui.ieee.org/oui/oui.csv"
CACHE_DIR = Path.home() / ".mac_lookup"
CACHE_FILE = CACHE_DIR / "oui.csv"

# ──────────────────────────────────────────────
# Colours (ANSI, disabled when piped)
# ──────────────────────────────────────────────
USE_COLOUR = sys.stdout.isatty()

def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOUR else text

def green(t: str) -> str:  return _c("32", t)
def cyan(t: str) -> str:   return _c("36", t)
def yellow(t: str) -> str: return _c("33", t)
def red(t: str) -> str:    return _c("31", t)
def dim(t: str) -> str:    return _c("2", t)
def bold(t: str) -> str:   return _c("1", t)

# ──────────────────────────────────────────────
# Database management
# ──────────────────────────────────────────────
def _build_ssl_context() -> ssl.SSLContext:
    """
    Build an SSL context that works on macOS where the bundled Python
    often lacks root CA certificates.

    Tries in order:
      1. Default context (works if certs are installed)
      2. certifi CA bundle (pip install certifi)
      3. macOS system cert store via security CLI
    """
    # 1. Default — works on most Linux and post-Install-Certificates macOS
    ctx = ssl.create_default_context()
    try:
        ctx.load_default_certs()
    except Exception:
        pass
    # Quick test: if we can already verify, use it
    try:
        urllib.request.urlopen("https://standards-oui.ieee.org", context=ctx, timeout=5)
        return ctx
    except Exception:
        pass

    # 2. certifi bundle
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
        return ctx
    except ImportError:
        pass

    # 3. Export macOS system roots via the security CLI
    try:
        pem = subprocess.run(
            ["security", "find-certificate", "-a", "-p",
             "/System/Library/Keychains/SystemRootCertificates.keychain"],
            capture_output=True, text=True, check=True,
        ).stdout
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(cadata=pem)
        return ctx
    except Exception:
        pass

    # Nothing worked — return default and let the caller surface the error
    return ssl.create_default_context()


def download_oui_db() -> None:
    """Download the IEEE OUI CSV and cache it locally."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    print(f"{cyan('↓')} Downloading IEEE OUI database …", end=" ", flush=True)
    try:
        ctx = _build_ssl_context()
        req = urllib.request.Request(OUI_URL)
        with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
            CACHE_FILE.write_bytes(resp.read())
        print(green("done"))
    except Exception as e:
        print(red("failed"))
        print(f"  {red('Error:')} {e}", file=sys.stderr)
        print(f"\n  {yellow('Hint:')} If this is an SSL error on macOS, try one of:", file=sys.stderr)
        print(f"    • pip3 install certifi", file=sys.stderr)
        print(f"    • Run 'Install Certificates.command' from your Python install folder", file=sys.stderr)
        sys.exit(1)


def load_oui_db() -> dict[str, str]:
    """
    Parse the cached CSV into a dict mapping normalised OUI prefixes
    (uppercase hex, no separators) → vendor name.
    """
    if not CACHE_FILE.exists():
        download_oui_db()

    db: dict[str, str] = {}
    with open(CACHE_FILE, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            assignment = row.get("Assignment", "").strip().upper()
            org = row.get("Organization Name", "").strip()
            if assignment and org:
                db[assignment] = org
    if not db:
        print(red("Error: OUI database appears empty. Try --update."), file=sys.stderr)
        sys.exit(1)
    return db

# ──────────────────────────────────────────────
# MAC parsing
# ──────────────────────────────────────────────
_HEX = re.compile(r"[0-9A-Fa-f]")

def normalise_mac(raw: str) -> str | None:
    """
    Accept any common MAC format and return uppercase hex-only string.
    Returns None if the input doesn't look like a valid MAC / OUI.
    
    Accepted formats:
        AA:BB:CC:DD:EE:FF   aa-bb-cc-dd-ee-ff   aabb.ccdd.eeff
        AABBCCDDEEFF        AA:BB:CC  (OUI-only)
    """
    hex_chars = _HEX.findall(raw)
    if len(hex_chars) not in (6, 12):  # 3-byte OUI or 6-byte full MAC
        return None
    return "".join(hex_chars).upper()


def format_mac(hex_str: str) -> str:
    """Pretty-print a normalised MAC/OUI with colons."""
    return ":".join(hex_str[i:i+2] for i in range(0, len(hex_str), 2))

# ──────────────────────────────────────────────
# Lookup
# ──────────────────────────────────────────────
def lookup(mac: str, db: dict[str, str]) -> str | None:
    """Look up the vendor for a normalised MAC string."""
    oui = mac[:6]  # first 3 bytes
    return db.get(oui)


def print_result(raw: str, db: dict[str, str]) -> None:
    norm = normalise_mac(raw)
    if norm is None:
        print(f"  {red('✗')} {raw}  {dim('— invalid MAC format')}")
        return

    vendor = lookup(norm, db)
    formatted = format_mac(norm)
    oui_part = format_mac(norm[:6])

    if vendor:
        print(f"  {green('✓')} {bold(formatted)}")
        print(f"    Vendor : {cyan(vendor)}")
        print(f"    OUI    : {dim(oui_part)}")
    else:
        print(f"  {yellow('?')} {bold(formatted)}")
        print(f"    Vendor : {yellow('Unknown')}  {dim(f'(OUI {oui_part} not in database)')}")

# ──────────────────────────────────────────────
# CLI
# ──────────────────────────────────────────────
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="oui",
        description="Look up network hardware vendors by MAC address (IEEE OUI database).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
examples:
  %(prog)s AA:BB:CC:DD:EE:FF
  %(prog)s aa-bb-cc-dd-ee-ff aabb.ccdd.eeff 00:1A:2B
  %(prog)s --update
  cat macs.txt | %(prog)s --stdin
  %(prog)s --info""",
    )
    p.add_argument("macs", nargs="*", metavar="MAC", help="One or more MAC addresses (any common format)")
    p.add_argument("--update", action="store_true", help="Download / refresh the OUI database")
    p.add_argument("--stdin", action="store_true", help="Read MAC addresses from stdin (one per line)")
    p.add_argument("--info", action="store_true", help="Show database cache info")
    return p


def show_info() -> None:
    if CACHE_FILE.exists():
        import time
        stat = CACHE_FILE.stat()
        age_days = (time.time() - stat.st_mtime) / 86400
        size_mb = stat.st_size / (1024 * 1024)
        print(f"  Cache    : {CACHE_FILE}")
        print(f"  Size     : {size_mb:.1f} MB")
        print(f"  Age      : {age_days:.0f} days")
        if age_days > 90:
            print(f"  {yellow('Hint')}: database is over 90 days old — consider running --update")
    else:
        print(f"  {yellow('No cached database.')} Run with --update or query a MAC to auto-download.")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # --update
    if args.update:
        download_oui_db()
        db = load_oui_db()
        print(f"  {green('✓')} Loaded {len(db):,} OUI entries")
        return

    # --info
    if args.info:
        show_info()
        return

    # Collect MAC addresses from args and/or stdin
    macs: list[str] = list(args.macs)
    if args.stdin or (not macs and not sys.stdin.isatty()):
        for line in sys.stdin:
            stripped = line.strip()
            if stripped:
                macs.append(stripped)

    if not macs:
        parser.print_help()
        sys.exit(0)

    # Load DB and run lookups
    db = load_oui_db()

    if len(macs) > 1:
        print()
    for mac in macs:
        print_result(mac, db)
        if len(macs) > 1:
            print()


if __name__ == "__main__":
    main()