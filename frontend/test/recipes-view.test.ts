import { describe, expect, it } from "vitest";

import "../src/recipesage-card";
import type { RecipeSageCard } from "../src/recipesage-card";
import { editorSchema } from "../src/recipesage-card-editor";
import { sectionHeader } from "../src/recipes-view";
import type { HomeAssistant } from "../src/types";

const SOURCES = { entry_id: "e1", labels: ["Baking", "Dinner"], friends: [{ id: "f1", name: "Sam" }] };
const SOUP = { id: "r1", title: "Lentil soup", owner_id: "u", owner_name: "Me", labels: ["Dinner"], rating: null };
const FULL = {
  ...SOUP,
  description: "A weeknight soup.",
  servings: "4",
  active_time: "",
  total_time: "40 min",
  source: "",
  source_url: "",
  ingredients: ["[Soup]", "1 cup lentils"],
  instructions: ["Rinse.", "[Finish]", "Season."],
  notes: "",
};

function fakeHass() {
  const calls: Record<string, unknown>[] = [];
  const hass: HomeAssistant = {
    callWS: async <T,>(msg: Record<string, unknown>) => {
      calls.push(msg);
      if (msg.type === "recipesage/recipes/sources") return SOURCES as T;
      if (msg.type === "recipesage/recipes/list") return { total: 1, recipes: [SOUP] } as T;
      if (msg.type === "recipesage/recipes/get") return FULL as T;
      throw new Error("unexpected " + String(msg.type));
    },
  };
  return { hass, calls };
}

async function settle(): Promise<void> {
  for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0));
}

async function mountRecipes(config: Record<string, unknown> = {}) {
  await customElements.whenDefined("recipesage-card");
  const { hass, calls } = fakeHass();
  const card = document.createElement("recipesage-card") as RecipeSageCard;
  card.setConfig({ type: "custom:recipesage-card", view: "recipes", ...config });
  card.hass = hass;
  document.body.appendChild(card);
  await settle();
  const view = card.shadowRoot!.querySelector("recipesage-recipes-view")!;
  await settle();
  return { view, calls };
}

describe("recipes view", () => {
  it("lists recipes using the integration's commands only", async () => {
    const { view, calls } = await mountRecipes();
    expect(view.shadowRoot!.textContent).toContain("Lentil soup");
    expect(calls.map((c) => c.type)).toEqual(["recipesage/recipes/sources", "recipesage/recipes/list"]);
    expect(calls[1]).toMatchObject({ entry_id: "e1", source: "mine" });
  });

  it("starts with the label and account from the card config", async () => {
    const { calls } = await mountRecipes({ entry_id: "e9", label: "Dinner" });
    expect(calls[0]).toMatchObject({ entry_id: "e9" });
    expect(calls[1]).toMatchObject({ entry_id: "e9", label: "Dinner" });
  });

  it("opens a recipe with ingredients and numbered directions", async () => {
    const { view, calls } = await mountRecipes();
    (view.shadowRoot!.querySelector("ul.recipes button") as HTMLButtonElement).click();
    await settle();
    expect(calls[calls.length - 1]).toMatchObject({ type: "recipesage/recipes/get", recipe_id: "r1" });
    const root = view.shadowRoot!;
    expect(root.querySelector("h2")!.textContent).toBe("Lentil soup");
    expect(root.querySelector("li.section")!.textContent).toBe("Soup");
    expect([...root.querySelectorAll("h4")].map((h) => h.textContent)).toEqual(["Finish"]);
    expect(root.querySelectorAll("ol.steps li").length).toBe(2);
  });

  it("offers friends as a source", async () => {
    const { view } = await mountRecipes();
    const options = [...view.shadowRoot!.querySelectorAll("select")[0].querySelectorAll("option")].map((o) => o.textContent);
    expect(options).toEqual(["My recipes", "Sam"]);
  });
});

describe("helpers", () => {
  it("recognises section headers", () => {
    expect(sectionHeader("[Sauce]")).toBe("Sauce");
    expect(sectionHeader("1 cup [heaped] flour")).toBeUndefined();
  });

  it("only asks for account and label in the recipes view", () => {
    expect(editorSchema({ type: "x" }).map((s) => s.name)).toEqual(["title", "view"]);
    expect(editorSchema({ type: "x", view: "shopping_list" }).map((s) => s.name)).toEqual([
      "title",
      "view",
      "list",
      "show_checked",
    ]);
    expect(editorSchema({ type: "x", view: "recipes" }).map((s) => s.name)).toEqual(["title", "view", "entry_id", "label"]);
  });
});
