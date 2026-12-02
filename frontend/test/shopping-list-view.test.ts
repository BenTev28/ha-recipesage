import { describe, expect, it } from "vitest";

import "../src/recipesage-card";
import type { RecipeSageCard } from "../src/recipesage-card";
import { configFromForm } from "../src/recipesage-card-editor";
import { groupByCategory, type RecipeSageShoppingListView } from "../src/shopping-list-view";
import type { HomeAssistant, ShoppingItem } from "../src/types";

const item = (id: string, title: string, category: string | null, completed = false): ShoppingItem => ({
  id,
  title,
  category,
  completed,
  created_by: "Sam",
  last_edited_by: null,
  updated_at: `t-${id}`,
});

const ITEMS = [item("1", "Milk", "dairy"), item("2", "Basil", null), item("3", "Eggs", "dairy", true)];
const LISTS = [
  { entry_id: "e1", account: "Me", list_id: "L", title: "Groceries" },
  { entry_id: "e2", account: "Partner", list_id: "L", title: "Groceries" },
  { entry_id: "e1", account: "Me", list_id: "Other", title: "Hardware" },
];

function fakeHass() {
  const calls: Record<string, unknown>[] = [];
  let push: ((msg: { items: ShoppingItem[] }) => void) | undefined;
  const hass: HomeAssistant = {
    callWS: async <T,>(msg: Record<string, unknown>) => {
      calls.push(msg);
      if (msg.type === "recipesage/shopping/lists") return LISTS as T;
      if (String(msg.type).startsWith("recipesage/shopping/")) return { journal_id: "j1" } as T;
      if (msg.type === "recipesage/undo") return {} as T;
      throw new Error("unexpected " + String(msg.type));
    },
    connection: {
      subscribeMessage: async <T,>(cb: (m: T) => void, msg: Record<string, unknown>) => {
        calls.push(msg);
        push = cb as unknown as typeof push;
        push!({ items: ITEMS });
        return () => {};
      },
    },
  };
  return { hass, calls, push: (items: ShoppingItem[]) => push?.({ items }) };
}

async function settle(): Promise<void> {
  for (let i = 0; i < 6; i++) await new Promise((r) => setTimeout(r, 0));
}

async function mount(config: Record<string, unknown> = {}) {
  await customElements.whenDefined("recipesage-card");
  const fake = fakeHass();
  const card = document.createElement("recipesage-card") as RecipeSageCard;
  card.setConfig({ type: "custom:recipesage-card", view: "shopping_list", entry_id: "e1", list_id: "L", ...config });
  card.hass = fake.hass;
  document.body.appendChild(card);
  await settle();
  const view = card.shadowRoot!.querySelector("recipesage-shopping-list-view") as RecipeSageShoppingListView;
  await settle();
  return { view, ...fake };
}

describe("shopping list view", () => {
  it("subscribes to the configured list and groups items", async () => {
    const { view, calls } = await mount();
    expect(calls).toContainEqual({ type: "recipesage/shopping/subscribe", entry_id: "e1", list_id: "L" });
    const headings = [...view.shadowRoot!.querySelectorAll("h4")].map((h) => h.textContent);
    expect(headings).toEqual(["dairy", "Other", "Checked (1)"]);
  });

  it("checks an item with the version it showed, then offers undo", async () => {
    const { view, calls } = await mount();
    (view.shadowRoot!.querySelector('li[data-id="1"] input[type=checkbox]') as HTMLInputElement).click();
    await settle();
    expect(calls).toContainEqual({
      type: "recipesage/shopping/update",
      entry_id: "e1",
      list_id: "L",
      item_id: "1",
      updated_at: "t-1",
      completed: true,
    });
    const toast = view.shadowRoot!.querySelector(".toast")!;
    expect(toast.textContent).toContain("Checked Milk");
    (toast.querySelector("button") as HTMLButtonElement).click();
    await settle();
    expect(calls[calls.length - 1]).toEqual({ type: "recipesage/undo", entry_id: "e1", journal_id: "j1" });
  });

  it("acts as another account that shares the list", async () => {
    const { view, calls } = await mount();
    const select = view.shadowRoot!.querySelector(".acting select") as HTMLSelectElement;
    expect([...select.options].map((o) => o.textContent)).toEqual(["Me", "Partner"]);
    select.value = "e2";
    select.dispatchEvent(new Event("change"));
    await view.add("Bread");
    expect(calls[calls.length - 1]).toMatchObject({ type: "recipesage/shopping/add", entry_id: "e2", title: "Bread" });
  });

  it("renames once, even though Enter is followed by blur", async () => {
    const { view, calls } = await mount();
    (view.shadowRoot!.querySelector('li[data-id="1"] button.icon') as HTMLButtonElement).click();
    await settle();
    const input = view.shadowRoot!.querySelector("input.rename") as HTMLInputElement;
    input.value = "Oat milk";
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
    input.dispatchEvent(new Event("blur"));
    await settle();
    const renames = calls.filter((c) => c.type === "recipesage/shopping/update" && c.title === "Oat milk");
    expect(renames.length).toBe(1);
  });

  it("removes checked items in one change", async () => {
    const { view, calls } = await mount();
    (view.shadowRoot!.querySelector(".done-header button") as HTMLButtonElement).click();
    await settle();
    expect(calls[calls.length - 1]).toMatchObject({ type: "recipesage/shopping/delete", items: { "3": "t-3" } });
  });

  it("can hide checked items", async () => {
    const { view } = await mount({ show_checked: false });
    expect(view.shadowRoot!.querySelector("ul.done")).toBeNull();
  });

  it("follows live updates", async () => {
    const { view, push } = await mount();
    push([item("9", "Bread", null)]);
    await settle();
    expect(view.shadowRoot!.textContent).toContain("Bread");
    expect(view.shadowRoot!.textContent).not.toContain("Milk");
  });
});

describe("helpers", () => {
  it("groups by category with uncategorised last", () => {
    expect(groupByCategory(ITEMS).map(([c, items]) => [c, items.map((i) => i.title)])).toEqual([
      ["dairy", ["Milk", "Eggs"]],
      ["Other", ["Basil"]],
    ]);
  });

  it("turns the list picker into entry and list IDs", () => {
    expect(configFromForm({ type: "t", view: "shopping_list", list: "e2|L", show_checked: false })).toEqual({
      type: "t",
      view: "shopping_list",
      entry_id: "e2",
      list_id: "L",
      show_checked: false,
    });
    expect(configFromForm({ type: "t", view: "overview", entry_id: "e1", list_id: "L" })).toEqual({ type: "t" });
  });
});
