"""Accounts, saved as a single JSON entry in the operating system's keychain."""

import json
from urllib.parse import urlsplit

import keyring

SERVICE = "authflew"
ENTRY = "accounts"


def normalize(domain: str) -> str:
    """Accept "github.com" or "https://github.com/login" and return "github.com"."""
    domain = domain.strip()
    host = urlsplit(domain if "://" in domain else f"//{domain}").hostname
    if not host:
        raise ValueError(f"Not a domain: {domain}")
    return host


def load() -> dict[str, dict[str, str]]:
    return json.loads(keyring.get_password(SERVICE, ENTRY) or "{}")


def save(accounts: dict[str, dict[str, str]]) -> None:
    keyring.set_password(SERVICE, ENTRY, json.dumps(accounts))
