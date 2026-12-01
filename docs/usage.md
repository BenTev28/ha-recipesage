# Using the RecipeSage integration

> **Beta.** So far the integration connects your RecipeSage account and adds an empty card. Recipes, shopping lists and meal plans arrive in later releases (see [ARCHITECTURE.md](ARCHITECTURE.md)).

## Install

The repository isn't public yet. Once it is, add it to HACS as a custom repository (category: Integration), install **RecipeSage**, and restart Home Assistant.

To install by hand, copy `custom_components/recipesage` into your Home Assistant `config/custom_components/` folder and restart.

## Connect an account

1. Go to **Settings → Devices & services → Add integration** and choose **RecipeSage**.
2. Enter:
   - **RecipeSage address:** the address you open RecipeSage at.
     - Self-hosted: your instance's address, such as `https://recipes.example.com`. The integration finds the API under `/api` itself.
     - Hosted service: `https://api.recipesage.com`.
   - **Email** and **password** for the RecipeSage account.
   - **Verify SSL certificate:** leave this on unless your instance uses a self-signed certificate.
3. The entry is named after the account's RecipeSage profile name. You can rename it.

Add the integration again for each RecipeSage account you want to connect, for example one per household member.

### What is stored

- Your password is used once to sign in and is **not stored**.
- The integration keeps the session token RecipeSage gives it, the account's email (needed to sign in again), the address, and the account ID.
- The token stays valid as long as Home Assistant keeps using it. It expires only after 60 days without use. If it does expire, Home Assistant asks you to sign in again.
- Removing the integration signs that session out of RecipeSage.
- Changing your RecipeSage password also ends the session, and Home Assistant then asks you to sign in again.

### Accounts that sign in with Google or Apple

RecipeSage's API only accepts email and password sign-in. If your account was created with Google or Apple, set a password in RecipeSage first.

## The card

The integration adds the card to Home Assistant itself, so you don't need to add a dashboard resource.

- In a dashboard, choose **Add card → RecipeSage**. For YAML:
  ```yaml
  type: custom:recipesage-card
  title: Kitchen  # optional
  ```
- For now the card lists the connected accounts and whether each is working.

## Troubleshooting

- **The card isn't in the card picker, or a dashboard says "Custom element doesn't exist: recipesage-card":** your browser is still using a copy of Home Assistant's page from before the integration was added. Reload the page with **Ctrl+Shift+R** (Cmd+Shift+R on a Mac). If that doesn't help, clear the site data for your Home Assistant address in the browser's settings, or restart the companion app.
- **"No RecipeSage API was found at this address":** check the address opens RecipeSage in a browser. For self-hosted instances behind a reverse proxy, make sure `/api` is passed through.
- **Diagnostics:** **Settings → Devices & services → RecipeSage → ⋮ → Download diagnostics.** The download leaves out the token, email, address and account ID.
- **Debug logs:** these never contain the session token or your password.
