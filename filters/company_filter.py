"""Company blocklist filter — removes jobs from tech/cybersecurity vendors."""


def load_blocklist(path: str = "config/blocklist.txt") -> list[str]:
    """Read blocklist file. Returns lowercase patterns, ignoring comments and blanks."""
    with open(path) as f:
        return [
            line.strip().lower()
            for line in f
            if line.strip() and not line.startswith("#")
        ]


def is_blocked(company_name: str, blocklist: list[str]) -> bool:
    """Return True if company matches any blocklist pattern (substring match)."""
    if not company_name:
        return False
    normalized = company_name.lower().strip()
    return any(pattern in normalized for pattern in blocklist)
