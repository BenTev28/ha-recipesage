# Architecture

To be written with the first feature. Requirements are being drafted.

What's fixed already (see `CLAUDE.md`):
- The integration talks to a self-hosted RecipeSage only through its public HTTP API (`<base>/api`, OpenAPI spec at `<base>/api/openapi.json`). Realtime updates, if used, come over its websocket (`wss://<host>/grip/ws`).
- Domain: `recipesage`. Code lives in `custom_components/recipesage/`.
