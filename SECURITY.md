# Security policy

This integration stores credentials for your RecipeSage instance (account password or session token) in a Home Assistant config entry.

## Reporting a vulnerability

Please **don't open a public issue**. Use GitHub's private reporting instead: **Security → Report a vulnerability** on this repository. You should get a reply within a week.

Please treat these as vulnerabilities:
- credentials, session tokens or credential-bearing URLs appearing in logs, diagnostics, events or entity attributes
- ways to read or change RecipeSage data without Home Assistant authorisation
- injection through recipe or shopping-list content into Home Assistant's UI

## Supported versions

Only the latest release receives fixes.
