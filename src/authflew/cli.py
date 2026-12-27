import argparse
from getpass import getpass

from mcp.server import MCPServer

from . import browser, store
from .totp import decode_secret


def add(domain: str) -> None:
    domain = store.normalize(domain)
    username = input("ID: ").strip()
    password = getpass("Password: ")
    secret = getpass("2FA secret (press Enter to skip): ").strip()
    if not username or not password:
        raise ValueError("ID and password are required.")
    try:
        decode_secret(secret)
    except ValueError:
        raise ValueError("That 2FA secret is not valid Base32.") from None

    accounts = store.load()
    if domain in accounts and input(f"Replace {domain}? [y/N] ").lower() != "y":
        return
    accounts[domain] = {"username": username, "password": password, "secret": secret}
    store.save(accounts)
    print(f"✓ Added {domain}")


def list_accounts() -> None:
    for domain, account in sorted(store.load().items()):
        print(domain, account["username"], "2FA" if account["secret"] else "", sep="\t")


def remove(domain: str) -> None:
    domain = store.normalize(domain)
    accounts = store.load()
    if domain not in accounts:
        raise ValueError(f"No account registered for {domain}.")
    del accounts[domain]
    store.save(accounts)
    print(f"✓ Removed {domain}")


def serve(endpoint: str) -> None:
    server = MCPServer("authflew")

    @server.tool(name="list_accounts")
    def accounts() -> list[str]:
        """List the domains Authflew can sign in to."""
        return sorted(store.load())

    @server.tool()
    async def login(
        domain: str,
        username_selector: str | None = None,
        password_selector: str | None = None,
        code_selector: str | None = None,
    ) -> str:
        """Fill in and submit the login form in the open browser tab.

        Open the login page first. Give a CSS selector for each field that is on
        the page now, such as input[type=password], and leave out the rest. If the
        site shows the next field on another page, call this again there.
        Never ask the user for the password or the code.
        """
        try:
            await browser.login(
                endpoint, domain, username_selector, password_selector, code_selector
            )
        except (browser.LoginError, ValueError) as error:
            return f"Failed: {error}"
        return "Submitted. Check the page to see whether the sign-in worked."

    server.run()


def main() -> None:
    parser = argparse.ArgumentParser(prog="authflew", description="An auth toolkit for agents")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("add", help="Register an account").add_argument("domain")
    commands.add_parser("list", help="Show registered accounts")
    commands.add_parser("remove", help="Delete an account").add_argument("domain")
    mcp = commands.add_parser("mcp", help="Run the local MCP server")
    mcp.add_argument("--cdp-endpoint", default="http://localhost:9222")
    args = parser.parse_args()

    try:
        if args.command == "add":
            add(args.domain)
        elif args.command == "list":
            list_accounts()
        elif args.command == "remove":
            remove(args.domain)
        else:
            serve(args.cdp_endpoint)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    except (KeyboardInterrupt, EOFError):
        parser.exit(130, "\n")
