import { describe, expect, it } from "vitest";

import "../src/recipesage-card";
import type { RecipeSageCard } from "../src/recipesage-card";
import type { Account, HomeAssistant } from "../src/types";

function fakeHass(result: Account[] | Error): HomeAssistant & { calls: unknown[] } {
  const calls: unknown[] = [];
  return {
    calls,
    callWS: async <T,>(msg: unknown) => {
      calls.push(msg);
      if (result instanceof Error) throw result;
      return result as T;
    },
  };
}

async function mount(hass: HomeAssistant): Promise<RecipeSageCard> {
  await customElements.whenDefined("recipesage-card");
  const card = document.createElement("recipesage-card");
  card.setConfig({ type: "custom:recipesage-card" });
  card.hass = hass;
  document.body.appendChild(card);
  await card.updateComplete;
  await card.loadAccounts();
  await card.updateComplete;
  return card;
}

describe("recipesage-card", () => {
  it("asks the integration for accounts, not RecipeSage", async () => {
    const hass = fakeHass([]);
    await mount(hass);
    expect(hass.calls).toContainEqual({ type: "recipesage/accounts" });
  });

  it("lists accounts and their status", async () => {
    const card = await mount(
      fakeHass([
        { entry_id: "a", title: "Account A", loaded: true },
        { entry_id: "b", title: "Account B", loaded: false },
      ]),
    );
    const text = card.shadowRoot!.textContent!;
    expect(text).toContain("Account A");
    expect(text).toContain("Connected");
    expect(text).toContain("Not connected");
  });

  it("says when nothing is set up", async () => {
    const card = await mount(fakeHass([]));
    expect(card.shadowRoot!.textContent).toContain("No RecipeSage accounts");
  });

  it("shows an error if the command fails", async () => {
    const card = await mount(fakeHass(new Error("unknown command")));
    expect(card.shadowRoot!.textContent).toContain("Could not load");
  });

  it("registers itself in the card picker", () => {
    expect(window.customCards?.some((c) => c.type === "recipesage-card")).toBe(true);
  });
});
