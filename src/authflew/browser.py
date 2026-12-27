"""Fill in a login form in a browser that the agent is also connected to."""

from urllib.parse import urlsplit

from playwright.async_api import Error, async_playwright

from . import store
from .totp import decode_secret, totp


class LoginError(Exception):
    """A message that is safe to show to the agent."""


def allowed(url: str, domain: str) -> bool:
    """Exact host only: a match on github.com must not cover evil.github.com."""
    parts = urlsplit(url)
    if parts.hostname not in (domain, f"www.{domain}"):
        return False
    return parts.scheme == "https" or parts.hostname in ("localhost", "127.0.0.1")


async def login(
    endpoint: str,
    domain: str,
    username: str | None = None,
    password: str | None = None,
    code: str | None = None,
) -> None:
    """Fill the fields at the given selectors, then submit."""
    domain = store.normalize(domain)
    account = store.load().get(domain)
    if not account:
        raise LoginError(f"No account registered for {domain}.")

    # Submitting from the last field, so the order matters.
    fields = [
        (name, selector)
        for name, selector in [("username", username), ("password", password), ("code", code)]
        if selector
    ]
    if not fields:
        raise LoginError("Give a selector for at least one field.")
    if code and not account["secret"]:
        raise LoginError(f"No 2FA secret registered for {domain}.")

    try:
        async with async_playwright() as p:
            browser = await p.chromium.connect_over_cdp(endpoint)
            await _fill(browser, domain, account, fields)
    except Error:
        # Playwright's messages can contain the text being typed. Never pass them on.
        raise LoginError("The browser could not complete the sign-in.") from None


async def _fill(browser, domain, account, fields) -> None:
    pages = [p for c in browser.contexts for p in c.pages if allowed(p.url, domain)]
    if len(pages) != 1:
        raise LoginError(f"Expected one open tab on {domain}, found {len(pages)}.")
    page = pages[0]

    # Look up every field before typing anything. These handles belong to the
    # current document, so they stop working if the page navigates away.
    targets = []
    for name, selector in fields:
        found = await page.query_selector_all(selector)
        if len(found) != 1:
            raise LoginError(f"The {name} selector matched {len(found)} elements, expected 1.")
        kind = await found[0].evaluate("e => e.tagName === 'INPUT' ? e.type : ''")
        if not kind or (name == "password" and kind != "password"):
            raise LoginError(f"The {name} selector does not point to a {name} input.")
        targets.append((name, found[0]))
    if not allowed(page.url, domain):
        raise LoginError(f"The page left {domain}.")

    try:
        for name, element in targets:
            value = totp(decode_secret(account["secret"])) if name == "code" else account[name]
            await element.fill(value, timeout=5000)
        try:
            await element.press("Enter", timeout=5000)
            await element.wait_for_element_state("hidden", timeout=5000)
        except Error:
            pass  # Some pages submit by themselves, others stay put.
    finally:
        # A page snapshot includes the text in password fields, so leave none behind.
        for name, element in targets:
            if name != "username":
                try:
                    await element.fill("", timeout=1000)
                except Error:
                    pass  # The field is gone, which is what we want.
