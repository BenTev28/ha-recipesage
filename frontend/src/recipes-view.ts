/**
 * Recipes view: browse the account's (or a friend's) recipes and read one.
 * Recipes are read-only: there is no way to add, edit or delete them here.
 * An open recipe can send chosen ingredients to a shopping list, or itself to
 * a meal plan; those go through the write gateway as the viewing HA user.
 */
import { LitElement, css, html, nothing } from "lit";
import { property, state } from "lit/decorators.js";

import { isoDate } from "./meal-plan-view";
import type {
  HomeAssistant,
  MealPlanRef,
  Recipe,
  RecipeList,
  RecipeSageCardConfig,
  RecipeSources,
  ShoppingListRef,
  WriteResult,
} from "./types";

const MINE = "mine";
const SEARCH_DELAY_MS = 250;
const UNDO_SECONDS = 8;

type Panel = "shopping" | "meal";

/** RecipeSage marks section headers in ingredients and directions as `[Header]`. */
export function sectionHeader(line: string): string | undefined {
  const match = /^\[(.+)\]$/.exec(line.trim());
  return match ? match[1] : undefined;
}

export class RecipeSageRecipesView extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @property({ attribute: false }) config?: RecipeSageCardConfig;

  @state() private sources?: RecipeSources;
  @state() private list?: RecipeList;
  @state() private recipe?: Recipe;
  @state() private source = MINE;
  @state() private label = "";
  @state() private query = "";
  @state() private error?: string;
  @state() private busy = false;
  // Acting on an open recipe
  @state() private lists: ShoppingListRef[] = [];
  @state() private plans: MealPlanRef[] = [];
  @state() private panel?: Panel;
  @state() private picked: boolean[] = [];
  @state() private edited: string[] = [];
  @state() private listId?: string;
  @state() private planId?: string;
  @state() private toast?: { text: string; journalId: string | null; entryId: string };
  private targetsLoaded = false;
  private toastTimer?: ReturnType<typeof setTimeout>;

  private started = false;
  private searchTimer?: ReturnType<typeof setTimeout>;
  private request = 0;

  protected updated(changed: Map<string, unknown>): void {
    if ((changed.has("hass") || changed.has("config")) && this.hass && this.config && !this.started) {
      this.started = true;
      this.source = this.config.source ?? MINE;
      this.label = this.config.label ?? "";
      void this.load();
    }
  }

  private get entryId(): string | undefined {
    return this.config?.entry_id || this.sources?.entry_id;
  }

  async load(): Promise<void> {
    if (!this.hass) return;
    try {
      this.sources = await this.hass.callWS<RecipeSources>({
        type: "recipesage/recipes/sources",
        ...(this.config?.entry_id ? { entry_id: this.config.entry_id } : {}),
      });
      await this.loadList();
    } catch (err) {
      this.error = errorText(err, "Could not load recipes.");
    }
  }

  async loadList(): Promise<void> {
    if (!this.hass) return;
    const request = ++this.request;
    this.busy = true;
    try {
      const list = await this.hass.callWS<RecipeList>({
        type: "recipesage/recipes/list",
        entry_id: this.entryId,
        source: this.source,
        ...(this.label ? { label: this.label } : {}),
        ...(this.query ? { query: this.query } : {}),
      });
      // Ignore answers to requests that a newer filter has replaced.
      if (request === this.request) {
        this.list = list;
        this.error = undefined;
      }
    } catch (err) {
      if (request === this.request) this.error = errorText(err, "Could not load recipes.");
    } finally {
      if (request === this.request) this.busy = false;
    }
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    clearTimeout(this.toastTimer);
    clearTimeout(this.searchTimer);
  }

  async open(recipeId: string): Promise<void> {
    if (!this.hass) return;
    this.busy = true;
    try {
      this.recipe = await this.hass.callWS<Recipe>({
        type: "recipesage/recipes/get",
        entry_id: this.entryId,
        recipe_id: recipeId,
      });
      this.panel = undefined;
      this.error = undefined;
      void this.loadTargets();
    } catch (err) {
      this.error = errorText(err, "Could not open that recipe.");
    } finally {
      this.busy = false;
    }
  }

  /** The account's shopping lists and meal plans, to add to. Loaded once, when a recipe is first opened. */
  async loadTargets(): Promise<void> {
    if (!this.hass || this.targetsLoaded) return;
    this.targetsLoaded = true;
    const mine = <T extends { entry_id: string }>(all: T[]) => all.filter((x) => x.entry_id === this.entryId);
    const [lists, plans] = await Promise.all([
      this.hass.callWS<ShoppingListRef[]>({ type: "recipesage/shopping/lists" }).catch(() => []),
      this.hass.callWS<MealPlanRef[]>({ type: "recipesage/meal_plan/plans" }).catch(() => []),
    ]);
    this.lists = mine(lists);
    this.plans = mine(plans);
    this.listId = (this.lists.find((l) => l.list_id === this.config?.list_id) ?? this.lists[0])?.list_id;
    this.planId = (this.plans.find((p) => p.plan_id === this.config?.plan_id) ?? this.plans[0])?.plan_id;
  }

  private openPanel(panel: Panel): void {
    this.panel = this.panel === panel ? undefined : panel;
    if (panel === "shopping" && this.recipe) {
      this.picked = this.recipe.ingredients.map(() => false);
      this.edited = [...this.recipe.ingredients];
    }
  }

  /** The ticked ingredient lines, as edited, without blanks or section headers. */
  get chosenIngredients(): string[] {
    const lines = this.recipe?.ingredients ?? [];
    return lines
      .map((line, i) => (this.picked[i] && !sectionHeader(line) ? (this.edited[i] ?? line).trim() : ""))
      .filter(Boolean);
  }

  private selectAll(on: boolean): void {
    this.picked = (this.recipe?.ingredients ?? []).map((line) => on && !sectionHeader(line));
  }

  async addIngredients(): Promise<boolean> {
    const titles = this.chosenIngredients;
    if (!this.hass || !this.recipe || !this.listId || titles.length === 0) return false;
    const describe = titles.length === 1 ? `Added ${titles[0]}` : `Added ${titles.length} items`;
    return this.write(
      { type: "recipesage/shopping/add", list_id: this.listId, titles, recipe_id: this.recipe.id },
      describe,
    );
  }

  async addToMealPlan(date: string, meal: string): Promise<boolean> {
    if (!this.hass || !this.recipe || !this.planId || !date || !meal) return false;
    const plan = this.plans.find((p) => p.plan_id === this.planId);
    return this.write(
      {
        type: "recipesage/meal_plan/add",
        plan_id: this.planId,
        date,
        meal,
        title: this.recipe.title,
        recipe_id: this.recipe.id,
      },
      `Added ${this.recipe.title} to ${plan?.title ?? "the meal plan"}`,
    );
  }

  private async write(msg: { type: string; [key: string]: unknown }, describe: string): Promise<boolean> {
    const entryId = this.entryId;
    if (!this.hass || !entryId) return false;
    try {
      const result = await this.hass.callWS<WriteResult>({ ...msg, entry_id: entryId });
      this.error = undefined;
      this.panel = undefined;
      clearTimeout(this.toastTimer);
      this.toast = { text: describe, journalId: result.journal_id, entryId };
      this.toastTimer = setTimeout(() => (this.toast = undefined), UNDO_SECONDS * 1000);
      return true;
    } catch (err) {
      this.error = errorText(err, "That change wasn't made.");
      return false;
    }
  }

  private async undo(): Promise<void> {
    const toast = this.toast;
    if (!this.hass || !toast?.journalId) return;
    this.toast = undefined;
    try {
      await this.hass.callWS({ type: "recipesage/undo", entry_id: toast.entryId, journal_id: toast.journalId });
      this.error = undefined;
    } catch (err) {
      this.error = errorText(err, "Couldn't undo that.");
    }
  }

  private onSource(ev: Event): void {
    this.source = (ev.target as HTMLSelectElement).value;
    this.label = "";
    void this.loadList();
  }

  private onLabel(ev: Event): void {
    this.label = (ev.target as HTMLSelectElement).value;
    void this.loadList();
  }

  private onQuery(ev: Event): void {
    this.query = (ev.target as HTMLInputElement).value;
    clearTimeout(this.searchTimer);
    this.searchTimer = setTimeout(() => void this.loadList(), SEARCH_DELAY_MS);
  }

  /** Labels to offer: the account's own, or those on the friend's recipes. */
  private get labelOptions(): string[] {
    if (this.source === MINE) return this.sources?.labels ?? [];
    const labels = new Set<string>();
    for (const recipe of this.list?.recipes ?? []) recipe.labels.forEach((l) => labels.add(l));
    if (this.label) labels.add(this.label);
    return [...labels].sort((a, b) => a.localeCompare(b));
  }

  protected render() {
    if (this.recipe) return this.renderRecipe(this.recipe);
    return html`
      <div class="filters">
        ${this.sources && this.sources.friends.length
          ? html`<select aria-label="Whose recipes" @change=${this.onSource}>
              <option value=${MINE} ?selected=${this.source === MINE}>My recipes</option>
              ${this.sources.friends.map(
                (f) => html`<option value=${f.id} ?selected=${this.source === f.id}>${f.name}</option>`,
              )}
            </select>`
          : nothing}
        <select aria-label="Label" @change=${this.onLabel}>
          <option value="" ?selected=${!this.label}>All labels</option>
          ${this.labelOptions.map((l) => html`<option value=${l} ?selected=${this.label === l}>${l}</option>`)}
        </select>
        <input type="search" placeholder="Search titles" aria-label="Search titles" .value=${this.query} @input=${this.onQuery} />
      </div>
      ${this.error ? html`<p class="error">${this.error}</p>` : nothing}
      ${this.renderList()}
    `;
  }

  private renderList() {
    if (!this.list) return html`<p class="muted">Loading…</p>`;
    if (this.list.recipes.length === 0) return html`<p class="muted">No recipes match.</p>`;
    const more = this.list.total - this.list.recipes.length;
    return html`
      <ul class="recipes">
        ${this.list.recipes.map(
          (r) => html`
            <li>
              <button @click=${() => void this.open(r.id)}>
                <span class="title">${r.title}</span>
                ${r.labels.length ? html`<span class="labels">${r.labels.join(" · ")}</span>` : nothing}
              </button>
            </li>
          `,
        )}
      </ul>
      ${more > 0 ? html`<p class="muted">${more} more. Search or pick a label to narrow the list.</p>` : nothing}
    `;
  }

  private renderRecipe(r: Recipe) {
    const facts = [
      r.servings && `Serves: ${r.servings}`,
      r.active_time && `Active: ${r.active_time}`,
      r.total_time && `Total: ${r.total_time}`,
    ].filter(Boolean);
    return html`
      <button class="back" @click=${() => (this.recipe = undefined)}>← All recipes</button>
      <h2>${r.title}</h2>
      ${this.renderActions(r)}
      ${this.error ? html`<p class="error">${this.error}</p>` : nothing}
      ${this.toast
        ? html`<div class="toast" role="status">
            <span>${this.toast.text}</span>
            ${this.toast.journalId ? html`<button class="link" @click=${() => void this.undo()}>Undo</button>` : nothing}
          </div>`
        : nothing}
      ${r.owner_name && this.source !== MINE ? html`<p class="muted">From ${r.owner_name}</p>` : nothing}
      ${r.description ? html`<p>${r.description}</p>` : nothing}
      ${facts.length ? html`<p class="facts">${facts.join(" · ")}</p>` : nothing}
      ${r.labels.length ? html`<p class="labels">${r.labels.join(" · ")}</p>` : nothing}
      ${r.ingredients.length && this.panel === "shopping"
        ? this.renderIngredientPicker(r)
        : r.ingredients.length
        ? html`<h3>Ingredients</h3>
            <ul class="ingredients">
              ${r.ingredients.map((line) => {
                const header = sectionHeader(line);
                return header ? html`<li class="section">${header}</li>` : html`<li>${line}</li>`;
              })}
            </ul>`
        : nothing}
      ${r.instructions.length ? html`<h3>Directions</h3>${this.renderSteps(r.instructions)}` : nothing}
      ${r.notes ? html`<h3>Notes</h3><p class="notes">${r.notes}</p>` : nothing}
      ${r.source || r.source_url ? html`<p class="muted">Source: ${r.source || r.source_url}</p>` : nothing}
    `;
  }

  private renderActions(r: Recipe) {
    const canShop = this.lists.length > 0 && r.ingredients.some((line) => !sectionHeader(line));
    const canPlan = this.plans.length > 0;
    if (!canShop && !canPlan) return nothing;
    return html`
      <div class="actions">
        ${canShop
          ? html`<button class="action ${this.panel === "shopping" ? "on" : ""}" @click=${() => this.openPanel("shopping")}>
              Add to shopping list
            </button>`
          : nothing}
        ${canPlan
          ? html`<button class="action ${this.panel === "meal" ? "on" : ""}" @click=${() => this.openPanel("meal")}>
              Add to meal plan
            </button>`
          : nothing}
      </div>
      ${this.panel === "meal" ? this.renderMealForm() : nothing}
    `;
  }

  private renderIngredientPicker(r: Recipe) {
    const count = this.chosenIngredients.length;
    return html`
      <h3>Ingredients</h3>
      <div class="pick-tools">
        <button class="link" @click=${() => this.selectAll(true)}>Select all</button>
        <button class="link" @click=${() => this.selectAll(false)}>Clear</button>
      </div>
      <ul class="pick">
        ${r.ingredients.map((line, i) => {
          const header = sectionHeader(line);
          if (header) return html`<li class="section">${header}</li>`;
          return html`<li>
            <input
              type="checkbox"
              .checked=${this.picked[i] ?? false}
              aria-label="Add ${line}"
              @change=${(e: Event) => {
                const picked = [...this.picked];
                picked[i] = (e.target as HTMLInputElement).checked;
                this.picked = picked;
              }}
            />
            <input
              type="text"
              class="line"
              maxlength="254"
              .value=${this.edited[i] ?? line}
              aria-label="Item text"
              @input=${(e: Event) => {
                const edited = [...this.edited];
                edited[i] = (e.target as HTMLInputElement).value;
                this.edited = edited;
                if (!this.picked[i]) {
                  // Editing a line means you want it.
                  const picked = [...this.picked];
                  picked[i] = true;
                  this.picked = picked;
                }
              }}
            />
          </li>`;
        })}
      </ul>
      <div class="form-row">
        ${this.lists.length > 1
          ? html`<select aria-label="Shopping list" @change=${(e: Event) => (this.listId = (e.target as HTMLSelectElement).value)}>
              ${this.lists.map((l) => html`<option value=${l.list_id} ?selected=${l.list_id === this.listId}>${l.title}</option>`)}
            </select>`
          : html`<span class="muted">To ${this.lists[0]?.title}</span>`}
        <button ?disabled=${count === 0} @click=${() => void this.addIngredients()}>
          Add ${count} ${count === 1 ? "item" : "items"}
        </button>
        <button class="link" @click=${() => (this.panel = undefined)}>Cancel</button>
      </div>
    `;
  }

  private renderMealForm() {
    const plan = this.plans.find((p) => p.plan_id === this.planId) ?? this.plans[0];
    const meals = plan?.meals ?? [];
    const defaultMeal = (meals.find((m) => m.value.toLowerCase() === "dinner") ?? meals[0])?.value ?? "";
    const submit = (e: Event) => {
      e.preventDefault();
      const form = new FormData(e.target as HTMLFormElement);
      void this.addToMealPlan(String(form.get("date") ?? ""), String(form.get("meal") ?? ""));
    };
    return html`
      <form class="meal-form" @submit=${submit}>
        ${this.plans.length > 1
          ? html`<select aria-label="Meal plan" @change=${(e: Event) => (this.planId = (e.target as HTMLSelectElement).value)}>
              ${this.plans.map((p) => html`<option value=${p.plan_id} ?selected=${p.plan_id === this.planId}>${p.title}</option>`)}
            </select>`
          : nothing}
        <input name="date" type="date" aria-label="Date" .value=${isoDate(new Date())} required />
        <select name="meal" aria-label="Meal">
          ${meals.map((m) => html`<option value=${m.value} ?selected=${m.value === defaultMeal}>${m.label}</option>`)}
        </select>
        <button type="submit">Add</button>
        <button type="button" class="link" @click=${() => (this.panel = undefined)}>Cancel</button>
      </form>
    `;
  }

  /** Numbered steps; a `[Header]` line starts a new section and restarts the numbering. */
  private renderSteps(lines: string[]) {
    const groups: { header?: string; steps: string[] }[] = [{ steps: [] }];
    for (const line of lines) {
      const header = sectionHeader(line);
      if (header) groups.push({ header, steps: [] });
      else groups[groups.length - 1].steps.push(line);
    }
    return groups
      .filter((g) => g.header || g.steps.length)
      .map(
        (g) => html`
          ${g.header ? html`<h4>${g.header}</h4>` : nothing}
          <ol class="steps">
            ${g.steps.map((step) => html`<li>${step}</li>`)}
          </ol>
        `,
      );
  }

  static styles = css`
    :host {
      display: block;
    }
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 8px;
    }
    select,
    input:not([type="checkbox"]) {
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, var(--ha-card-background));
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 6px 8px;
      min-width: 0;
    }
    .filters input {
      flex: 1 1 140px;
    }
    ul.recipes {
      list-style: none;
      margin: 0;
      padding: 0;
      max-height: 420px;
      overflow-y: auto;
    }
    ul.recipes button {
      all: unset;
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      width: 100%;
      padding: 8px 4px;
      cursor: pointer;
      border-bottom: 1px solid var(--divider-color);
    }
    ul.recipes button:hover,
    ul.recipes button:focus-visible {
      background: var(--secondary-background-color);
    }
    .labels,
    .muted,
    .facts {
      color: var(--secondary-text-color);
      font-size: 0.9em;
    }
    .back {
      all: unset;
      cursor: pointer;
      color: var(--primary-color);
    }
    h2 {
      margin: 8px 0 4px;
      font-size: 1.3em;
    }
    h3 {
      margin: 16px 0 4px;
      font-size: 1.05em;
    }
    h4 {
      margin: 8px 0 2px;
    }
    li.section {
      list-style: none;
      font-weight: 500;
      margin: 8px 0 2px -1em;
    }
    .steps li {
      margin-bottom: 6px;
    }
    .notes {
      white-space: pre-line;
    }
    .error {
      color: var(--error-color);
    }
    .actions,
    .form-row,
    .meal-form,
    .pick-tools {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
      margin: 8px 0;
    }
    button.action,
    .form-row button:not(.link),
    .meal-form button:not(.link) {
      font: inherit;
      cursor: pointer;
      color: var(--primary-color);
      background: none;
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 4px 10px;
    }
    button.action.on {
      border-color: var(--primary-color);
    }
    button:disabled {
      opacity: 0.4;
      cursor: default;
    }
    button.link {
      font: inherit;
      cursor: pointer;
      color: var(--primary-color);
      background: none;
      border: none;
      padding: 2px 4px;
    }
    ul.pick {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    ul.pick li {
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 2px 0;
    }
    ul.pick li.section {
      margin: 8px 0 2px;
    }
    ul.pick input.line {
      flex: 1;
    }
    .toast {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin: 8px 0;
      padding: 6px 10px;
      border-radius: 6px;
      background: var(--secondary-background-color);
    }
  `;
}

function errorText(err: unknown, fallback: string): string {
  const message = (err as { message?: string } | undefined)?.message;
  return message ? `${fallback} (${message})` : fallback;
}
