# oui — MAC Address Vendor Lookup

A zero-dependency Python CLI tool that looks up network hardware vendors by MAC address using the IEEE OUI database. Runs entirely offline after the initial database download.

## Requirements

- Python 3.10+
- macOS (or any Unix-like OS)

## Installation

No `sudo` required — everything lives in your home directory.

```bash
mkdir -p ~/.local/bin
cp mac_lookup.py ~/.local/bin/oui
chmod +x ~/.local/bin/oui
```

Add `~/.local/bin` to your PATH if it isn't already:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

## Usage

```bash
# Single lookup
oui AA:BB:CC:DD:EE:FF

# Multiple MACs at once
oui aa-bb-cc-dd-ee-ff aabb.ccdd.eeff 00:1A:2B

# OUI prefix only (first 3 bytes)
oui AA:BB:CC

# Read from a file or pipe
cat macs.txt | oui --stdin

# Refresh the OUI database
oui --update

# Check database cache age and size
oui --info
```

## Accepted MAC Formats

| Format | Example |
|---|---|
| Colon-separated | `AA:BB:CC:DD:EE:FF` |
| Hyphen-separated | `aa-bb-cc-dd-ee-ff` |
| Cisco dot notation | `aabb.ccdd.eeff` |
| Raw hex | `AABBCCDDEEFF` |
| OUI only (3 bytes) | `AA:BB:CC` |

All formats are case-insensitive.

## How It Works

On first run, the tool downloads the IEEE MA-L (OUI) vendor database from `standards-oui.ieee.org` and caches it locally at `~/.mac_lookup/oui.csv`. All subsequent lookups are offline against this local copy.

Run `oui --update` periodically to refresh the database. Use `oui --info` to check how old your cached copy is.

## Uninstall

```bash
rm ~/.local/bin/oui
rm -rf ~/.mac_lookup
```
