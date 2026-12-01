# 0001: Authentication and token storage

Status: accepted (2026-12-01)

## Context

RecipeSage's public API has one way for a third-party client to sign in: `POST /compat/v2/users/login` with an email and password. It returns a session token that:

- is valid for 60 days;
- is extended back to 60 days by any request made after the first two days;
- has no refresh endpoint;
- is sent as `Authorization: Bearer`, and as `?token=` on the websocket.

Personal access tokens exist in RecipeSage's unreleased code, but only its MCP endpoint accepts them. Accounts created with Google or Apple sign-in have no password, so login returns CONFLICT.

## Decision

- The config flow asks for the instance URL, email and password, logs in once, and **stores only the session token** (plus the user ID and email) in the config entry. The password is discarded.
- Because the integration polls and holds a websocket open, the token stays alive indefinitely. If RecipeSage rejects it (401), the entry starts HA's re-auth flow, which asks for the password again.
- The token is redacted everywhere it could leak:
  - the API client's `repr` and exceptions;
  - log messages, which only ever say "token" and never contain the value;
  - diagnostics (the token, email, websocket URL and any credentials in the base URL);
  - events and entity attributes, which never contain it.
- The websocket URL contains the token, so it is never logged, even at DEBUG.
- Unloading an entry does not call `logout`. Removing one does, best-effort, so a deleted integration leaves no live session behind.
- For a Google/Apple-only account, the config flow shows an error explaining that the account needs a RecipeSage password set.

## Consequences

- If HA's storage leaks, the attacker gets a token that is valid until it is revoked or goes 60 days unused, not a reusable password. Users can end the session by changing their RecipeSage password.
- Re-auth needs the user to type the password again, which is expected to happen rarely.
- When RecipeSage releases scoped personal access tokens for the REST API, add them as the preferred option. They would allow, for example, read-only recipe scope. Record that in a new decision.
