# Security policy

## Reporting a vulnerability

Please **don't open a public issue**. Use GitHub's private reporting instead: **Security → Report a vulnerability** on this repository. You should get a reply within a week.

Please treat these as vulnerabilities:
- session tokens, passwords or credential-bearing URLs appearing in logs, diagnostics, events, entity attributes or the card;
- ways to read or change RecipeSage data without Home Assistant authorization, or to get around the integration's "who can make changes" settings;
- changes that overwrite or delete RecipeSage data the user didn't ask to change;
- injection through recipe, shopping list or meal plan content into Home Assistant's UI.

## Supported versions

Only the latest release receives fixes.

## How the integration handles your account

**What it stores**
- The RecipeSage **session token**, the account's email (needed to sign in again), the server address and the account ID. These are kept in the Home Assistant config entry.
- The password is used once to sign in and is never stored. Re-authentication asks for it again.

**Where the token goes**
- The token is sent only to your RecipeSage server, as a Bearer header.
- The realtime connection also carries it, as a query parameter of the websocket address (RecipeSage requires this). That address is never logged.
- It never reaches the browser. The card talks only to Home Assistant's own websocket commands.
- Log messages, errors and diagnostics leave out the token, password, email, server address and account ID. Errors from the HTTP library aren't chained into exceptions, because they can include request headers.

**Writes**
- Every change goes through one write gateway. In order, it:
  1. checks the Home Assistant user against the "who can make changes" settings;
  2. re-reads the items and refuses if they changed since the caller saw them;
  3. sends only what changed;
  4. records the change in the change history.
- No code path creates, edits or deletes recipes, shopping lists or meal plans themselves; only items inside existing lists and plans change.
- Meal plan calendars are read-only, because Home Assistant's calendar panel doesn't say which user is acting.

**Limits that come from RecipeSage**
- The token can do anything the account can. The permission settings only apply to changes made through Home Assistant; anyone with the RecipeSage login can still change anything in RecipeSage's own apps.
- RecipeSage lets anyone who knows a recipe's ID read that recipe. The integration shows IDs only inside Home Assistant (in entity attributes and action responses). Don't post them publicly.
- RecipeSage offers an iCal feed of meal plans that needs no login. The integration never uses or links to it.

**Network**
- If the server address redirects, the integration uses the final address, but never one that drops from https to http.
- Turning off "Verify SSL certificate" is for self-signed certificates only. Without verification, anyone who can intercept the connection can read the token.

The design is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), with the decisions behind it in [docs/decisions/](docs/decisions/).
