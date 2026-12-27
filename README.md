# Authflew

Authflew is an auth toolkit for agents.

## Why

AI agents are quite good at handling web browsers but handing password to them securely is still challenging.

Authflew is my experimental project to think about it.

## Usage

Install with uv:

```shell
uv tool install authflew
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
| authflew add <domain> | Register an account |
| authflew list | Show registered accounts |
| authflew remove <domain> | Delete an account |

### Use it from an agent

Authflew runs as a local MCP server. 

Your agent and Authflew connect to the same browser: the agent tells Authflew where's the input field, and Authflew fills in accordingly.

Your auth information is not shared with AI models.

All you need to do is connect your favorite AI to local MCP server and ask them like this:

> Get this month's receipt from GitHub.

## How it works

1. Your agent reaches a login page and calls Authflew.
2. Authflew checks that the page's domain matches the registered one. If it doesn't, Authflew stops.
3. Authflew fills in the ID and password, and generates the 2FA code if the site asks for one.
4. Your agent gets the result, never the credentials.

## Security

Credentials are stored in your operating system's keychain. Authflew has no server.

**What Authflew is designed to prevent**

- Passwords and 2FA secrets ending up in prompts, model context, or logs
- Credentials being filled in on a domain you didn't register

**What it does not prevent**

- **An agent that can run commands as you.** A coding agent with shell access may be able to read the same keychain. Run it as a separate user or on a separate machine.
- **Misuse after sign-in.** Once signed in, the agent can do whatever the account can do. Give it its own account with the fewest permissions it needs.
- **A compromised browser.** With a cloud browser, credentials are sent to that browser when the form is filled in.

Keeping a password and its 2FA secret in one place also means that a single leak exposes both. This is another reason to use a dedicated account.

## What's supported

| Sign-in method | Support |
| --- | --- |
| ID and password | First version |
| Authenticator app codes (TOTP) | First version |
| Email codes | Planned |
| Google and other SSO | Not planned for now |
| SMS codes | Not planned for now |

## Roadmap

- [ ] Generate TOTP codes, tested against RFC 6238
- [ ] `add`, `list`, `remove`
- [ ] `test` and `authflew.login()`
- [ ] MCP server, so agents can request a login directly
- [ ] `authflew log`: see which agent signed in, where, and when
- [ ] Email codes

## License

MIT
