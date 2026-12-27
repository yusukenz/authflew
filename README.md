# Authflew

Authflew is an auth toolkit for agents.

## Why

AI agents are quite good at handling web browsers but handing password to them securely is still challenging.

Authflew is my experimental project to think about it.

## Usage

Install with uv:

```shell
uv tool install git+https://github.com/yusukenz/authflew
```

### Manage your passwords

```bash
$ authflew add github.com

ID: my-agent
Password: ******
2FA secret (press Enter to skip): ******

✓ Added github.com
```

#### Commands

| Command | What it does |
| --- | --- |
| `authflew add <domain>` | Register an account |
| `authflew list` | Show registered accounts |
| `authflew remove <domain>` | Delete an account |
| `authflew mcp` | Run the local MCP server |

### Use it from an agent

Authflew runs as a local MCP server. 

Your agent and Authflew connect to the same browser: the agent tells Authflew where the input fields are, and Authflew fills them in and submits the form.

Your auth information is not shared with AI models.

Start Chrome so that both can connect to it. On macOS:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
  --remote-debugging-port=9222 \
  --user-data-dir="$HOME/.authflew/chrome"
```

Then add both servers to your AI app's MCP settings:

```json
{
  "mcpServers": {
    "browser": {
      "command": "npx",
      "args": ["@playwright/mcp@latest", "--cdp-endpoint", "http://localhost:9222"]
    },
    "authflew": {
      "command": "authflew",
      "args": ["mcp", "--cdp-endpoint", "http://localhost:9222"]
    }
  }
}
```

Block the browser tools that can reveal a password (see [Security](#security)). In Claude Code:

```bash
claude --disallowedTools "Bash,mcp__browser__browser_network_request,mcp__browser__browser_evaluate,mcp__browser__browser_run_code_unsafe"
```

And ask like this:

> Get this month's receipt from GitHub.

## How it works

1. Your agent reaches a login page and calls Authflew.
2. Authflew checks that the page's domain matches the registered one. If it doesn't, Authflew stops.
3. Authflew fills in the ID and password, and generates the 2FA code if the site asks for one. It submits the form right away and clears anything left in the password field, because browser tools can show an agent what is typed there.
4. Your agent gets the result, never the credentials.

## Security

Credentials are stored in your operating system's keychain. Authflew runs on your machine and has no cloud service.

**What Authflew is designed to prevent**

- Passwords and 2FA secrets ending up in prompts, model context, or logs
- Credentials being filled in on a domain you didn't register

**What it does not prevent**

- **An agent that can run commands as you.** A coding agent with shell access may be able to read the same keychain. Run it as a separate user or on a separate machine.
- **An agent that can inspect the page or its network traffic.** Playwright MCP's `browser_network_request` shows submitted forms, password included. `browser_evaluate` and `browser_run_code_unsafe` can read what gets typed. Block all three in your AI app.
- **Misuse after sign-in.** Once signed in, the agent can do whatever the account can do. Give it its own account with the fewest permissions it needs.
- **A compromised browser.** With a cloud browser, credentials are sent to that browser when the form is filled in.

Keeping a password and its 2FA secret in one place also means that a single leak exposes both. This is another reason to use a dedicated account.

## What's supported

| Sign-in method | Support |
| --- | --- |
| ID and password | Yes |
| Authenticator app codes (TOTP) | Yes |
| Email codes | Planned |
| Google and other SSO | Not planned for now |
| SMS codes | Not planned for now |

## Roadmap

- [x] Generate TOTP codes, tested against RFC 6238
- [x] `add`, `list`, `remove`
- [x] MCP server, so agents can request a login directly
- [ ] `authflew log`: see which agent signed in, where, and when
- [ ] Email codes

## License

MIT
