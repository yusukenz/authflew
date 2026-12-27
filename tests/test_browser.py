"""Runs the real MCP server against a real Chrome and a small local login site."""

import asyncio
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs
from urllib.request import urlopen

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from playwright.async_api import async_playwright

from authflew.totp import decode_secret, totp

CHROME = next(
    (
        path
        for path in [
            shutil.which("google-chrome"),
            shutil.which("chromium"),
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ]
        if path and os.path.exists(path)
    ),
    None,
)
pytestmark = pytest.mark.skipif(not CHROME, reason="needs Chrome")

PASSWORD = "correct-horse"
SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"
LOGIN = (
    "<form method=post action=/password><input name=user><input type=password name=pass>"
    "<input id=search><button>Sign in</button></form>"
)
CODE = "<form method=post action=/code><input name=otp><button>Verify</button></form>"
# A page that ignores the submit, so the typed password would stay in the field.
STUCK = LOGIN.replace("<form", "<form onsubmit='return false'")


class Site(BaseHTTPRequestHandler):
    def reply(self, body):
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        self.reply(STUCK if self.path == "/stuck" else LOGIN)

    def do_POST(self):
        form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        if self.path == "/password":
            ok = form.get("user") == ["my-agent"] and form.get("pass") == [PASSWORD]
            self.reply(CODE if ok else "Wrong password")
        else:
            key, now = decode_secret(SECRET), time.time()
            ok = form.get("otp", [""])[0] in (totp(key, now), totp(key, now - 30))
            self.reply("Welcome" if ok else "Wrong code")

    def log_message(self, *args):
        pass


@pytest.fixture
def site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def endpoint(tmp_path):
    chrome = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            "--no-sandbox",
            "--no-first-run",
            "--remote-debugging-port=0",
            f"--user-data-dir={tmp_path}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    port_file = tmp_path / "DevToolsActivePort"
    for _ in range(100):
        if port_file.exists() and port_file.read_text().strip():
            break
        time.sleep(0.1)
    yield f"http://127.0.0.1:{port_file.read_text().split()[0]}"
    chrome.terminate()
    chrome.wait()


def run(endpoint, tmp_path, scenario):
    """Start `authflew mcp` with an in-memory keychain and hand over a page and a caller."""
    account = {"username": "my-agent", "password": PASSWORD, "secret": SECRET}
    script = tmp_path / "server.py"
    script.write_text(
        "import sys\n"
        "from authflew import cli, store\n"
        f"store.load = lambda: {json.dumps({'127.0.0.1': account})}\n"
        f"sys.argv = ['authflew', 'mcp', '--cdp-endpoint', {endpoint!r}]\n"
        "cli.main()\n"
    )

    async def main():
        params = StdioServerParameters(
            command=sys.executable, args=[str(script)], env=dict(os.environ)
        )
        async with async_playwright() as p, stdio_client(params) as (read, write):
            page = (await p.chromium.connect_over_cdp(endpoint)).contexts[0].pages[0]
            async with ClientSession(read, write) as session:
                await session.initialize()

                async def call(name, **arguments):
                    result = await session.call_tool(name, arguments)
                    text = " ".join(part.text for part in result.content)
                    assert PASSWORD not in text and SECRET not in text
                    return text

                await scenario(page, call)

    asyncio.run(main())


def test_password_then_code(site, endpoint, tmp_path):
    async def scenario(page, call):
        await page.goto(site)
        assert "127.0.0.1" in await call("list_accounts")
        answer = await call(
            "login",
            domain="127.0.0.1",
            username_selector="input[name=user]",
            password_selector="input[type=password]",
        )
        assert answer.startswith("Submitted")
        await page.wait_for_selector("input[name=otp]")
        await call("login", domain="127.0.0.1", code_selector="input[name=otp]")
        await page.wait_for_selector("text=Welcome")

    run(endpoint, tmp_path, scenario)


def test_password_is_not_left_on_the_page(site, endpoint, tmp_path):
    async def scenario(page, call):
        await page.goto(f"{site}/stuck")
        await call("login", domain="127.0.0.1", password_selector="input[type=password]")
        assert await page.input_value("input[type=password]") == ""

    run(endpoint, tmp_path, scenario)


def test_refuses_unsafe_requests(site, endpoint, tmp_path):
    async def scenario(page, call):
        await page.goto(site)
        # A visible field would show the password to the agent.
        answer = await call("login", domain="127.0.0.1", password_selector="#search")
        assert answer.startswith("Failed")
        assert await page.input_value("#search") == ""

        # The same site under a name that isn't registered.
        await page.goto(site.replace("127.0.0.1", "localhost"))
        answer = await call(
            "login", domain="127.0.0.1", password_selector="input[type=password]"
        )
        assert "found 0" in answer
        assert await page.input_value("input[type=password]") == ""

    run(endpoint, tmp_path, scenario)
