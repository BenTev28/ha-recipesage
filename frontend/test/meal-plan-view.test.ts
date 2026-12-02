import { describe, expect, it } from "vitest";

import "../src/recipesage-card";
import type { RecipeSageCard } from "../src/recipesage-card";
import { configFromForm, editorSchema } from "../src/recipesage-card-editor";
import {
  addDays,
  firstWeekday,
  groupByDay,
  isoDate,
  startOfWeek,
  type RecipeSageMealPlanView,
} from "../src/meal-plan-view";
import type { HomeAssistant, MealItem, MealPlanPush } from "../src/types";

const MEALS = ["breakfast", "lunch", "dinner"].map((m) => ({ value: m, label: m[0].toUpperCase() + m.slice(1) }));
const TODAY = isoDate(new Date());

const item = (id: string, title: string, date: string, meal: string): MealItem => ({
  id,
  title,
  date,
  meal,
  recipe_id: null,
  recipe_title: null,
  notes: "",
  created_by: "Sam",
  last_edited_by: null,
  updated_at: `t-${id}`,
});

const PLANS = [
  { entry_id: "e1", account: "Me", plan_id: "P", title: "Dinners", meals: MEALS },
  { entry_id: "e2", account: "Partner", plan_id: "P", title: "Dinners", meals: MEALS },
  { entry_id: "e1", account: "Me", plan_id: "Other", title: "Lunches", meals: MEALS },
];

describe("dates", () => {
  it("adds days across months", () => {
    expect(addDays("2026-01-30", 3)).toBe("2026-02-02");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });

  it("finds the start of the week", () => {
    // 2026-12-02 is a Wednesday.
    expect(startOfWeek("2026-12-02", 1)).toBe("2026-11-30");
    expect(startOfWeek("2026-12-02", 0)).toBe("2026-11-29");
    expect(startOfWeek("2026-11-30", 1)).toBe("2026-11-30");
  });

  it("uses Home Assistant's first weekday, Monday by default", () => {
    expect(firstWeekday(undefined)).toBe(1);
    expect(firstWeekday({ locale: { first_weekday: "language" } } as HomeAssistant)).toBe(1);
    expect(firstWeekday({ locale: { first_weekday: "sunday" } } as HomeAssistant)).toBe(0);
  });
});

describe("groupByDay", () => {
  it("keeps every day and sorts meals in the plan's order", () => {
    const items = [item("1", "Stew", "2026-12-01", "dinner"), item("2", "Toast", "2026-12-01", "Breakfast"), item("3", "Cake", "2026-12-01", "party")];
    const days = groupByDay(items, ["2026-12-01", "2026-12-02"], MEALS);
    expect(days.map((d) => d.date)).toEqual(["2026-12-01", "2026-12-02"]);
    expect(days[0].meals.map((m) => m.label)).toEqual(["Breakfast", "Dinner", "party"]);
    expect(days[1].meals).toEqual([]);
  });
});

describe("editor", () => {
  it("offers meal plans and stores the plan's account", () => {
    const schema = editorSchema({ type: "x", view: "meal_plan" }, [], PLANS);
    expect(schema.map((s) => s.name)).toEqual(["title", "view", "plan", "days", "start"]);
    expect(configFromForm({ view: "meal_plan", plan: "e2|P", days: 3, start: "today", list: "e1|L" })).toEqual({
      view: "meal_plan",
      entry_id: "e2",
      plan_id: "P",
      days: 3,
      start: "today",
    });
    // Switching to a view that doesn't use them drops the meal plan settings.
    expect(configFromForm({ view: "shopping_list", plan_id: "P", days: 3, start: "today", entry_id: "e1" })).toEqual({
      view: "shopping_list",
      entry_id: "e1",
    });
    // The recipes view keeps the plan, as the default for "Add to meal plan".
    expect(configFromForm({ view: "recipes", plan_id: "P", days: 3, start: "today", entry_id: "e1" })).toEqual({
      view: "recipes",
      entry_id: "e1",
      plan_id: "P",
    });
  });
});

function fakeHass(items: MealItem[]) {
  const calls: Record<string, unknown>[] = [];
  let push: ((msg: MealPlanPush) => void) | undefined;
  const window = { start: addDays(TODAY, -180), end: addDays(TODAY, 400) };
  const hass: HomeAssistant = {
    callWS: async <T,>(msg: Record<string, unknown>) => {
      calls.push(msg);
      if (msg.type === "recipesage/meal_plan/plans") return PLANS as T;
      if (msg.type === "recipesage/recipes/list")
        return { total: 1, recipes: [{ id: "r1", title: "Lentil soup", owner_id: "u", owner_name: null, labels: [], rating: null }] } as T;
      if (String(msg.type).startsWith("recipesage/meal_plan/")) return { journal_id: msg.type === "recipesage/meal_plan/reorder" ? null : "j1" } as T;
      if (msg.type === "recipesage/undo") return {} as T;
      throw new Error("unexpected " + String(msg.type));
    },
    connection: {
      subscribeMessage: async <T,>(cb: (m: T) => void, msg: Record<string, unknown>) => {
        calls.push(msg);
        push = cb as unknown as typeof push;
        push!({ items, window });
        return () => {};
      },
    },
  };
  return { hass, calls, push: (next: MealItem[]) => push?.({ items: next, window }) };
}

const last = <T,>(list: T[]): T => list[list.length - 1];

async function settle(): Promise<void> {
  for (let i = 0; i < 6; i++) await new Promise((r) => setTimeout(r, 0));
}

async function mount(items: MealItem[], config: Record<string, unknown> = {}) {
  await customElements.whenDefined("recipesage-card");
  const fake = fakeHass(items);
  const card = document.createElement("recipesage-card") as RecipeSageCard;
  card.setConfig({ type: "custom:recipesage-card", view: "meal_plan", entry_id: "e1", plan_id: "P", start: "today", ...config });
  card.hass = fake.hass;
  document.body.appendChild(card);
  await settle();
  const view = card.shadowRoot!.querySelector("recipesage-meal-plan-view") as RecipeSageMealPlanView;
  await view.updateComplete;
  return { card, view, ...fake, root: view.shadowRoot! };
}

describe("meal plan view", () => {
  const ITEMS = [
    item("1", "Lentil soup", TODAY, "dinner"),
    item("2", "Porridge", addDays(TODAY, 1), "breakfast"),
    item("3", "Salad", addDays(TODAY, 1), "dinner"),
    item("4", "Bread", addDays(TODAY, 1), "dinner"),
  ];

  it("subscribes to the shown days and lists items by day and meal", async () => {
    const { calls, root } = await mount(ITEMS, { days: 3 });
    const sub = calls.find((c) => c.type === "recipesage/meal_plan/subscribe")!;
    expect(sub).toMatchObject({ entry_id: "e1", plan_id: "P", start: TODAY, end: addDays(TODAY, 2) });
    const days = root.querySelectorAll("section.day");
    expect(days.length).toBe(3);
    expect(days[0].classList.contains("today")).toBe(true);
    expect([...days[1].querySelectorAll("h5")].map((h) => h.textContent)).toEqual(["Breakfast", "Dinner"]);
    expect(days[1].querySelectorAll("li").length).toBe(3);
    // Two accounts share the plan: offer to act as either.
    expect(root.querySelectorAll(".acting option").length).toBe(2);
  });

  it("adds a recipe by its title and offers undo", async () => {
    const { view, calls, root } = await mount(ITEMS);
    // The recipe search fills in suggestions; a matching title links the recipe.
    (view as unknown as { suggestions: unknown[] }).suggestions = [{ id: "r1", title: "Lentil soup" }];
    await view.add(addDays(TODAY, 2), "dinner", "lentil soup");
    expect(last(calls)).toEqual({
      type: "recipesage/meal_plan/add",
      entry_id: "e1",
      plan_id: "P",
      date: addDays(TODAY, 2),
      meal: "dinner",
      title: "lentil soup",
      recipe_id: "r1",
    });
    await view.updateComplete;
    const undo = [...root.querySelectorAll(".toast button")].find((b) => b.textContent === "Undo") as HTMLButtonElement;
    undo.click();
    await settle();
    expect(last(calls)).toEqual({ type: "recipesage/undo", entry_id: "e1", journal_id: "j1" });
  });

  it("moves an item to another day by dropping it, and sends only what changed", async () => {
    const { view, calls } = await mount(ITEMS);
    await view.drop(ITEMS[0], addDays(TODAY, 1), "dinner");
    expect(last(calls)).toEqual({
      type: "recipesage/meal_plan/update",
      entry_id: "e1",
      plan_id: "P",
      item_id: "1",
      updated_at: "t-1",
      date: addDays(TODAY, 1),
    });
  });

  it("reorders within a meal (kept in Home Assistant)", async () => {
    const { view, calls, root } = await mount(ITEMS);
    // Dropping Bread on Salad puts it first.
    await view.drop(ITEMS[3], addDays(TODAY, 1), "dinner", ITEMS[2]);
    expect(last(calls)).toMatchObject({ type: "recipesage/meal_plan/reorder", meal: "dinner", item_ids: ["4", "3"] });
    // The ↓ button on Salad moves it after Bread.
    const down = root.querySelector('button[aria-label="Move Salad down"]') as HTMLButtonElement;
    down.click();
    await settle();
    expect(last(calls)).toMatchObject({ type: "recipesage/meal_plan/reorder", item_ids: ["4", "3"] });
  });

  it("edits title, date, meal and notes in one change", async () => {
    const { view, calls, root } = await mount(ITEMS);
    (view as unknown as { editing: string }).editing = "3";
    await view.updateComplete;
    const form = root.querySelector("li.edit form") as HTMLFormElement;
    (form.querySelector('input[name="title"]') as HTMLInputElement).value = "Greek salad";
    (form.querySelector('select[name="meal"]') as HTMLSelectElement).value = "lunch";
    (form.querySelector('textarea[name="notes"]') as HTMLTextAreaElement).value = "Feta";
    form.dispatchEvent(new Event("submit", { cancelable: true }));
    await settle();
    expect(last(calls)).toEqual({
      type: "recipesage/meal_plan/update",
      entry_id: "e1",
      plan_id: "P",
      item_id: "3",
      updated_at: "t-3",
      title: "Greek salad",
      meal: "lunch",
      notes: "Feta",
    });
  });

  it("doesn't treat a meal's letter case as a move", async () => {
    const { view, calls } = await mount(ITEMS);
    await view.updateItem(ITEMS[2], { title: "Green salad", meal: "Dinner" });
    expect(last(calls)).toEqual({
      type: "recipesage/meal_plan/update",
      entry_id: "e1",
      plan_id: "P",
      item_id: "3",
      updated_at: "t-3",
      title: "Green salad",
    });
  });

  it("opens the add form at the top of the day, ready to type", async () => {
    const { view, root } = await mount(ITEMS);
    const day = root.querySelectorAll("section.day")[1];
    (day.querySelector("header button") as HTMLButtonElement).click();
    await view.updateComplete;
    const form = day.querySelector("form.add") as HTMLFormElement;
    expect(form.previousElementSibling?.tagName).toBe("HEADER");
    expect(view.shadowRoot!.activeElement).toBe(form.querySelector("input"));
  });

  it("removes an item", async () => {
    const { calls, root } = await mount(ITEMS);
    (root.querySelector('button[aria-label="Remove Porridge"]') as HTMLButtonElement).click();
    await settle();
    expect(last(calls)).toMatchObject({ type: "recipesage/meal_plan/delete", items: { "2": "t-2" } });
  });

  it("moves by whole pages of days", async () => {
    const { calls, root } = await mount(ITEMS, { days: 7 });
    (root.querySelector('button[aria-label="Later"]') as HTMLButtonElement).click();
    await settle();
    expect(last(calls)).toMatchObject({ type: "recipesage/meal_plan/subscribe", start: addDays(TODAY, 7) });
  });
});
