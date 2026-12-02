# RecipeSage for Home Assistant

A Home Assistant integration for the [RecipeSage](https://github.com/julianpoy/RecipeSage) recipe manager, self-hosted or hosted.

> **1.0.** The integration connects your RecipeSage account, shows your recipe book, and manages your shopping lists and meal plans.

This is an unofficial, community project. It isn't affiliated with or endorsed by RecipeSage.

## Documentation

| | |
|---|---|
| [Usage](docs/usage.md) | Installing, connecting an account, the card |
| [Requirements](docs/REQUIREMENTS.md) | What the integration will do |
| [Architecture](docs/ARCHITECTURE.md) | How the integration is put together |
| [Decisions](docs/decisions/) | Design decisions and why they were made |
| [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md) | |

## Related

Want AI help with your recipes too? [recipesage-mcp](https://github.com/BenTev28/recipesage-mcp) is a companion MCP server. With it, Claude and other AI assistants can search and read your recipes, and manage recipes, shopping lists and meal plans. It works alongside this integration, connecting to the same RecipeSage account. Changes made through it go straight to RecipeSage, so this integration's permissions, change history and undo don't apply to them. Home Assistant still sees those changes as "changed elsewhere".

## Support

Found a bug or have an idea? [Open an issue](https://github.com/BenTev28/ha-recipesage/issues/new/choose). Report security problems privately, as described in [SECURITY.md](SECURITY.md).

If this project is useful to you, you can [support my work on Ko-fi](https://ko-fi.com/han_duo). Donations are entirely voluntary, and everything here stays free.

MIT licensed.
