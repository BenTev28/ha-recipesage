import { describe, expect, it } from "vitest";

import "../src/recipesage-card";
import type { RecipeSageCard } from "../src/recipesage-card";
import { configFromForm, editorSchema } from "../src/recipesage-card-editor";
import { isoDate } from "../src/meal-plan-view";
import { sectionHeader, type RecipeSageRecipesView } from "../src/recipes-view";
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
  ingredients: ["[Soup]", "1 cup lentils", "2 carrots", "Salt"],
  instructions: ["Rinse.", "[Finish]", "Season."],
  notes: "",
};

const MEALS = [
  { value: "breakfast", label: "Breakfast" },
  { value: "dinner", label: "Dinner" },
];
const LISTS = [
  { entry_id: "e1", account: "Me", list_id: "L1", title: "Groceries" },
  { entry_id: "e1", account: "Me", list_id: "L2", title: "Costco" },
  { entry_id: "e2", account: "Partner", list_id: "L3", title: "Theirs" },
];
const PLANS = [{ entry_id: "e1", account: "Me", plan_id: "P1", title: "Dinners", meals: MEALS }];

function fakeHass(targets = true) {
  const calls: Record<string, unknown>[] = [];
  const hass: HomeAssistant = {
    callWS: async <T,>(msg: Record<string, unknown>) => {
      calls.push(msg);
      if (msg.type === "recipesage/recipes/sources") return SOURCES as T;
      if (msg.type === "recipesage/recipes/list") return { total: 1, recipes: [SOUP] } as T;
      if (msg.type === "recipesage/recipes/get") return FULL as T;
      if (msg.type === "recipesage/shopping/lists") return (targets ? LISTS : []) as T;
      if (msg.type === "recipesage/meal_plan/plans") return (targets ? PLANS : []) as T;
      if (msg.type === "recipesage/shopping/add" || msg.type === "recipesage/meal_plan/add") return { journal_id: "j1" } as T;
      if (msg.type === "recipesage/undo") return {} as T;
      throw new Error("unexpected " + String(msg.type));
    },
  };
  return { hass, calls };
}

async function settle(): Promise<void> {
  for (let i = 0; i < 5; i++) await new Promise((r) => setTimeout(r, 0));
}

async function mountRecipes(config: Record<string, unknown> = {}, targets = true) {
  await customElements.whenDefined("recipesage-card");
  const { hass, calls } = fakeHass(targets);
  const card = document.createElement("recipesage-card") as RecipeSageCard;
  card.setConfig({ type: "custom:recipesage-card", view: "recipes", ...config });
  card.hass = hass;
  document.body.appendChild(card);
  await settle();
  const view = card.shadowRoot!.querySelector("recipesage-recipes-view") as RecipeSageRecipesView;
  await settle();
  return { view, calls };
}

const last = <T,>(list: T[]): T => list[list.length - 1];

async function openSoup(config: Record<string, unknown> = {}, targets = true) {
  const mounted = await mountRecipes(config, targets);
  (mounted.view.shadowRoot!.querySelector("ul.recipes button") as HTMLButtonElement).click();
  await settle();
  return { ...mounted, root: mounted.view.shadowRoot! };
}

function button(root: ShadowRoot, text: string): HTMLButtonElement {
  const found = [...root.querySelectorAll("button")].find((b) => b.textContent!.trim().startsWith(text));
  if (!found) throw new Error(`no button "${text}"`);
  return found as HTMLButtonElement;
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
    expect(calls.find((c) => c.type === "recipesage/recipes/get")).toMatchObject({ recipe_id: "r1" });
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

describe("acting on an open recipe", () => {
  it("adds only the ticked ingredients, as edited, linked to the recipe", async () => {
    const { root, calls } = await openSoup();
    button(root, "Add to shopping list").click();
    await settle();
    const rows = [...root.querySelectorAll("ul.pick li")];
    // The section header can't be ticked.
    expect(rows[0].classList.contains("section")).toBe(true);
    expect(rows[0].querySelector("input")).toBeNull();
    expect(button(root, "Add 0 items").disabled).toBe(true);

    // Tick "1 cup lentils"; editing "2 carrots" ticks it too.
    (rows[1].querySelector('input[type="checkbox"]') as HTMLInputElement).click();
    const carrots = rows[2].querySelector("input.line") as HTMLInputElement;
    carrots.value = "carrots";
    carrots.dispatchEvent(new Event("input"));
    await settle();
    button(root, "Add 2 items").click();
    await settle();
    expect(last(calls)).toEqual({
      type: "recipesage/shopping/add",
      entry_id: "e1",
      list_id: "L1",
      titles: ["1 cup lentils", "carrots"],
      recipe_id: "r1",
    });

    // The panel closes and offers undo.
    expect(root.querySelector("ul.pick")).toBeNull();
    button(root, "Undo").click();
    await settle();
    expect(last(calls)).toEqual({ type: "recipesage/undo", entry_id: "e1", journal_id: "j1" });
  });

  it("selects all, and lists only this account's lists, starting on the configured one", async () => {
    const { root, calls } = await openSoup({ list_id: "L2" });
    button(root, "Add to shopping list").click();
    await settle();
    const picker = root.querySelector('select[aria-label="Shopping list"]') as HTMLSelectElement;
    expect([...picker.options].map((o) => o.value)).toEqual(["L1", "L2"]);
    expect(picker.value).toBe("L2");
    button(root, "Select all").click();
    await settle();
    button(root, "Add 3 items").click();
    await settle();
    expect(last(calls)).toMatchObject({ list_id: "L2", titles: ["1 cup lentils", "2 carrots", "Salt"] });
  });

  it("adds the recipe to a meal plan", async () => {
    const { root, calls } = await openSoup();
    button(root, "Add to meal plan").click();
    await settle();
    const form = root.querySelector("form.meal-form") as HTMLFormElement;
    expect((form.querySelector('input[name="date"]') as HTMLInputElement).value).toBe(isoDate(new Date()));
    expect((form.querySelector('select[name="meal"]') as HTMLSelectElement).value).toBe("dinner");
    (form.querySelector('input[name="date"]') as HTMLInputElement).value = "2026-12-24";
    form.dispatchEvent(new Event("submit", { cancelable: true }));
    await settle();
    expect(last(calls)).toEqual({
      type: "recipesage/meal_plan/add",
      entry_id: "e1",
      plan_id: "P1",
      date: "2026-12-24",
      meal: "dinner",
      title: "Lentil soup",
      recipe_id: "r1",
    });
    expect(root.querySelector(".toast")!.textContent).toContain("Added Lentil soup to Dinners");
  });

  it("offers no actions when the account has no lists or plans", async () => {
    const { root } = await openSoup({}, false);
    expect(root.querySelector(".actions")).toBeNull();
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
    expect(editorSchema({ type: "x", view: "recipes" }).map((s) => s.name)).toEqual([
      "title",
      "view",
      "entry_id",
      "label",
      "list_id",
      "plan_id",
    ]);
  });

  it("keeps the recipes view's list and plan defaults", () => {
    expect(configFromForm({ view: "recipes", entry_id: "e1", list_id: "L2", plan_id: "P1", show_checked: true })).toEqual({
      view: "recipes",
      entry_id: "e1",
      list_id: "L2",
      plan_id: "P1",
    });
    expect(configFromForm({ view: "overview", list_id: "L2", plan_id: "P1" })).toEqual({});
  });
});
