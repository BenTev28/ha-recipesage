import { expect, it } from "vitest";

// The committed bundle is what users get; check that loading it defines the card.
it("built bundle defines the card and registers it in the picker", async () => {
  // @ts-expect-error: plain JS bundle without types
  await import("../../custom_components/recipesage/www/recipesage-card.js");
  await customElements.whenDefined("recipesage-card");
  expect(customElements.get("recipesage-card")).toBeDefined();
  expect(customElements.get("recipesage-card-editor")).toBeDefined();
  expect(window.customCards?.some((c) => c.type === "recipesage-card")).toBe(true);
});
