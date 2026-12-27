import keyring
import pytest
from keyring.backend import KeyringBackend

from authflew import cli, store
from authflew.browser import allowed
from authflew.totp import decode_secret, totp


class MemoryKeyring(KeyringBackend):
    priority = 1

    def __init__(self):
        self.data = {}

    def get_password(self, service, username):
        return self.data.get((service, username))

    def set_password(self, service, username, password):
        self.data[service, username] = password


@pytest.fixture(autouse=True)
def memory_keyring():
    before = keyring.get_keyring()
    keyring.set_keyring(MemoryKeyring())
    yield
    keyring.set_keyring(before)


@pytest.mark.parametrize(
    "now, code",
    # RFC 6238, appendix B (the last 6 of its 8 digits)
    [
        (59, "287082"),
        (1111111109, "081804"),
        (1111111111, "050471"),
        (1234567890, "005924"),
        (2000000000, "279037"),
        (20000000000, "353130"),
    ],
)
def test_totp_matches_the_rfc(now, code):
    assert totp(b"12345678901234567890", now) == code


def test_secret_as_sites_show_it():
    assert decode_secret("gezd gnbv gy3t qojq gezd gnbv gy3t qojq") == b"12345678901234567890"


@pytest.mark.parametrize(
    "url, ok",
    [
        ("https://github.com/login", True),
        ("https://www.github.com/login", True),
        ("http://github.com/login", False),
        ("https://evil.github.com/login", False),
        ("https://github.com.evil.com/login", False),
        ("https://github.com@evil.com/login", False),
        ("https://evil.com/github.com", False),
    ],
)
def test_domain_check(url, ok):
    assert allowed(url, "github.com") is ok


def test_add_list_remove(monkeypatch, capsys):
    secrets = iter(["hunter2", "GEZDGNBVGY3TQOJQ"])
    monkeypatch.setattr("builtins.input", lambda _: "my-agent")
    monkeypatch.setattr(cli, "getpass", lambda _: next(secrets))

    cli.add("https://GitHub.com/login")
    cli.list_accounts()
    shown = capsys.readouterr().out
    assert "github.com\tmy-agent\t2FA" in shown
    assert "hunter2" not in shown and "GEZD" not in shown

    cli.remove("github.com")
    assert store.load() == {}
