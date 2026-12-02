/**
 * Visual editor for the RecipeSage card. The view is chosen here, in edit
 * mode; viewers can filter within a view but not switch it.
 */
import { LitElement, html } from "lit";
import { property, state } from "lit/decorators.js";

import type { HomeAssistant, MealPlanRef, RecipeSageCardConfig, ShoppingListRef } from "./types";

const LABELS: Record<string, string> = {
  title: "Title",
  view: "Show",
  entry_id: "Account",
  label: "Start with label",
  list: "Shopping list",
  show_checked: "Show checked items",
  plan: "Meal plan",
  list_id: "Shopping list for ingredients",
  plan_id: "Meal plan for recipes",
  days: "Days to show",
  start: "Start on",
};

const SEP = "|";

/** The editor's form fields for a config. `lists` and `plans` are the shopping lists and meal plans to offer. */
export function editorSchema(config: RecipeSageCardConfig, lists: ShoppingListRef[] = [], plans: MealPlanRef[] = []) {
  const schema: Record<string, unknown>[] = [
    { name: "title", selector: { text: {} } },
    {
      name: "view",
      selector: {
        select: {
          mode: "dropdown",
          options: [
            { value: "overview", label: "Connected accounts" },
            { value: "recipes", label: "Recipes" },
            { value: "shopping_list", label: "Shopping list" },
            { value: "meal_plan", label: "Meal plan" },
          ],
        },
      },
    },
  ];
  const view = config.view ?? "overview";
  if (view === "recipes") {
    // Defaults for the open recipe's "Add to shopping list" and "Add to meal plan" pickers.
    const ofAccount = <T extends { entry_id: string }>(all: T[]) =>
      all.filter((x) => !config.entry_id || x.entry_id === config.entry_id);
    const unique = (options: { value: string; label: string }[]) =>
      options.filter((o, i) => options.findIndex((p) => p.value === o.value) === i);
    schema.push(
      { name: "entry_id", selector: { config_entry: { integration: "recipesage" } } },
      { name: "label", selector: { text: {} } },
      {
        name: "list_id",
        selector: {
          select: {
            mode: "dropdown",
            options: unique(ofAccount(lists).map((l) => ({ value: l.list_id, label: `${l.title} (${l.account})` }))),
          },
        },
      },
      {
        name: "plan_id",
        selector: {
          select: {
            mode: "dropdown",
            options: unique(ofAccount(plans).map((p) => ({ value: p.plan_id, label: `${p.title} (${p.account})` }))),
          },
        },
      },
    );
  }
  if (view === "shopping_list") {
    schema.push(
      {
        name: "list",
        selector: {
          select: {
            mode: "dropdown",
            options: lists.map((l) => ({ value: `${l.entry_id}${SEP}${l.list_id}`, label: `${l.title} (${l.account})` })),
          },
        },
      },
      { name: "show_checked", selector: { boolean: {} } },
    );
  }
  if (view === "meal_plan") {
    schema.push(
      {
        name: "plan",
        selector: {
          select: {
            mode: "dropdown",
            options: plans.map((p) => ({ value: `${p.entry_id}${SEP}${p.plan_id}`, label: `${p.title} (${p.account})` })),
          },
        },
      },
      { name: "days", selector: { number: { min: 1, max: 31, mode: "box" } } },
      {
        name: "start",
        selector: {
          select: {
            mode: "dropdown",
            options: [
              { value: "week", label: "The start of the week" },
              { value: "today", label: "Today" },
            ],
          },
        },
      },
    );
  }
  return schema;
}

/** Form data → card config: the list and plan pickers set `entry_id` and `list_id` or `plan_id`. */
export function configFromForm(value: Record<string, unknown>): RecipeSageCardConfig {
  const { list, plan, ...rest } = value;
  const config = { ...rest } as RecipeSageCardConfig & Record<string, unknown>;
  if (config.view === "shopping_list" && typeof list === "string" && list.includes(SEP)) {
    const [entryId, listId] = list.split(SEP);
    config.entry_id = entryId;
    config.list_id = listId;
  }
  if (config.view === "meal_plan" && typeof plan === "string" && plan.includes(SEP)) {
    const [entryId, planId] = plan.split(SEP);
    config.entry_id = entryId;
    config.plan_id = planId;
  }
  for (const key of Object.keys(config)) {
    if (config[key] === "" || config[key] === undefined) delete config[key];
  }
  if (config.view === "overview") delete config.view;
  if (config.view !== "shopping_list") delete config.show_checked;
  // The recipes view keeps list_id and plan_id as defaults for adding from a recipe.
  if (config.view !== "shopping_list" && config.view !== "recipes") delete config.list_id;
  if (config.view !== "meal_plan") {
    delete config.days;
    delete config.start;
  }
  if (config.view !== "meal_plan" && config.view !== "recipes") delete config.plan_id;
  if (config.view !== "recipes") delete config.label;
  if (!config.view) delete config.entry_id;
  return config;
}

export class RecipeSageCardEditor extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @state() private config?: RecipeSageCardConfig;
  @state() private lists: ShoppingListRef[] = [];
  @state() private plans: MealPlanRef[] = [];
  private loadedLists = false;

  setConfig(config: RecipeSageCardConfig): void {
    this.config = config;
  }

  protected updated(): void {
    if (this.hass && !this.loadedLists) {
      this.loadedLists = true;
      this.hass
        .callWS<ShoppingListRef[]>({ type: "recipesage/shopping/lists" })
        .then((lists) => (this.lists = lists))
        .catch(() => (this.lists = []));
      this.hass
        .callWS<MealPlanRef[]>({ type: "recipesage/meal_plan/plans" })
        .then((plans) => (this.plans = plans))
        .catch(() => (this.plans = []));
    }
  }

  protected render() {
    if (!this.config) return html``;
    const data: Record<string, unknown> = { view: "overview", show_checked: true, days: 7, start: "week", ...this.config };
    if (this.config.entry_id && this.config.list_id) data.list = `${this.config.entry_id}${SEP}${this.config.list_id}`;
    if (this.config.entry_id && this.config.plan_id) data.plan = `${this.config.entry_id}${SEP}${this.config.plan_id}`;
    return html`
      <ha-form
        .hass=${this.hass}
        .data=${data}
        .schema=${editorSchema(this.config, this.lists, this.plans)}
        .computeLabel=${(s: { name: string }) => LABELS[s.name] ?? s.name}
        @value-changed=${this.valueChanged}
      ></ha-form>
    `;
  }

  private valueChanged(ev: CustomEvent<{ value: Record<string, unknown> }>): void {
    const config = configFromForm(ev.detail.value);
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }
}
