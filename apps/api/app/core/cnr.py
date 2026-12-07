import re

# Assumed CNR format: 4 letters, 2 digits, 6-digit serial, 4-digit year (16 total).
# Unconfirmed against the court's real data. Change the pattern here only.
CNR_PATTERN = re.compile(r"^[A-Z]{4}[0-9]{2}[0-9]{6}[0-9]{4}$")

def normalize_cnr(raw: str) -> str:
    """Strip spaces and hyphens, then uppercase"""
    return raw.replace(" ", "").replace("-", "").upper()


def is_valid_cnr(cnr: str) -> bool:
    """Format check only. No checksum"""
    return CNR_PATTERN.fullmatch(cnr) is not None
